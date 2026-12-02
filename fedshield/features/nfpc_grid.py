"""Multi-scale window grid — the full rolling-window feature family at account level.

For every transaction we evaluate a grid of look-back windows (hours, days and
lagged day ranges) and, per window, velocity / volume / profile / channel /
concurrency statistics. Each per-transaction value is reduced to the account's
PEAK (max over its history), giving one row per account.

    windows : 1-6h, 12h | 1-7d | 0-90d, 7-30d, 7-90d, 30-90d (lagged ranges)
    per window (40): count/sum/avg x {all, credit, debit}, std amount,
                     avg digit count, avg digit sum,
                     {UPI, IMPS, NEFT, ATM} x {count, sum} x {all, credit, debit},
                     concurrent (<=3 / <=15 min since previous same-side txn) x {credit, debit}
    extras  : night counts (day/range windows), unique counterparties
              (1d, 7d, 7-30d, 7-90d, 0-90d), digit dispersion (0-90d, 7d)

Fast path: every additive statistic is a difference of running totals. Running
totals are computed once per batch; each window then needs only an ASOF join to
find the running total just before the window opens (and, for lagged ranges,
just before it closes). Averages and standard deviations follow from sums,
counts and sums of squares. Only distinct-counterparty counts use a true
rolling window. Output is checkpointed per batch.

    python -m fedshield.features.nfpc_grid --limit 1   # one batch, timed
    python -m fedshield.features.nfpc_grid             # all
    python -m fedshield.features.nfpc_grid --merge     # -> work/nfpc/grid_full.parquet
"""
import argparse
import glob
import time

from fedshield.config import NFPC_SHARDS, SHARD_SIZE, WORK
from fedshield.features.nfpc_v2 import connect

OUT = WORK / "nfpc" / "grid2"
BATCH = 2_500

# (name, start offset, end offset or None = current row); window = (t - start, t - end]
WINDOWS = ([(f"{h}h", f"INTERVAL {h} HOUR", None) for h in (1, 2, 3, 4, 5, 6, 12)]
           + [(f"{d}d", f"INTERVAL {d} DAY", None) for d in range(1, 8)]
           + [("0_90d", "INTERVAL 90 DAY", None),
              ("7_30d", "INTERVAL 30 DAY", "INTERVAL 7 DAY"),
              ("7_90d", "INTERVAL 90 DAY", "INTERVAL 7 DAY"),
              ("30_90d", "INTERVAL 90 DAY", "INTERVAL 30 DAY")])
NIGHT = {"1d", "2d", "3d", "4d", "5d", "6d", "7d", "0_90d", "7_30d", "7_90d"}
PARTY = {"1d": ("INTERVAL 1 DAY PRECEDING", "CURRENT ROW"),
         "7d": ("INTERVAL 7 DAY PRECEDING", "CURRENT ROW"),
         "0_90d": ("INTERVAL 90 DAY PRECEDING", "CURRENT ROW"),
         "7_30d": ("INTERVAL 30 DAY PRECEDING", "INTERVAL 7 DAY PRECEDING"),
         "7_90d": ("INTERVAL 90 DAY PRECEDING", "INTERVAL 7 DAY PRECEDING")}
DIGIT_STD = {"0_90d", "7d"}
CHANNELS = {"upi": "channel IN ('UPC','UPD')", "imps": "channel = 'IPM'",
            "neft": "channel = 'NTD'", "atm": "(channel = 'ATW' OR atm IS NOT NULL)"}


def _indicators():
    """Row-level additive columns: name -> SQL expression over the transaction row."""
    x = {"n": "1", "n_cr": "is_credit::INT", "n_dr": "(NOT is_credit)::INT",
         "a": "amt", "a_cr": "CASE WHEN is_credit THEN amt ELSE 0 END",
         "a_dr": "CASE WHEN NOT is_credit THEN amt ELSE 0 END", "a2": "amt * amt",
         "nd": "nd", "sd": "sd", "nd2": "nd * nd", "sd2": "sd * sd", "night": "night::INT"}
    for ch, hit in CHANNELS.items():
        for side, pred in (("", hit), ("_cr", f"{hit} AND is_credit"), ("_dr", f"{hit} AND NOT is_credit")):
            x[f"{ch}_n{side}"] = f"({pred})::INT"
            x[f"{ch}_a{side}"] = f"CASE WHEN {pred} THEN amt ELSE 0 END"
    for mins, secs in (("3m", 180), ("15m", 900)):
        x[f"c{mins}_cr"] = f"(is_credit AND gap <= {secs})::INT"
        x[f"c{mins}_dr"] = f"(NOT is_credit AND gap <= {secs})::INT"
    return x


IND = _indicators()

ROWS_SQL = f"""
WITH r AS (
  SELECT acct, ts, cp, channel, atm, abs(amount) AS amt, is_credit,
         (hour(ts) >= 23 OR hour(ts) < 7) AS night,
         CASE WHEN abs(amount) >= 1 THEN floor(log10(abs(amount))) + 1 ELSE 1 END AS nd,
         (SELECT sum(floor(abs(amount) / pow(10, k)) % 10) FROM range(10) r(k)) AS sd,
         epoch(ts) - epoch(lag(ts) OVER (PARTITION BY acct, is_credit ORDER BY ts)) AS gap
  FROM shard
), x AS (
  SELECT acct, ts, cp, {", ".join(f"({e})::DOUBLE AS {k}" for k, e in IND.items())} FROM r
)
SELECT acct, ts, cp,
  {", ".join(f"sum({k}) OVER (PARTITION BY acct ORDER BY ts RANGE UNBOUNDED PRECEDING) AS {k}" for k in IND)}
FROM x
"""
# per-timestamp running totals (one row per acct, ts) for the ASOF lookups
CUM_SQL = f"SELECT acct, ts, {', '.join(f'max({k}) AS {k}' for k in IND)} FROM c GROUP BY acct, ts"


def _diff(name, start, end):
    """Window statistics for every row of c, then the account's peak of each."""
    if end is None:
        hi = {k: f"c.{k}" for k in IND}
        join_hi = ""
    else:
        hi = {k: f"coalesce(h.{k}, 0)" for k in IND}
        join_hi = f"ASOF LEFT JOIN cum h ON c.acct = h.acct AND c.ts - {end} >= h.ts"
    v = {k: f"({hi[k]} - coalesce(l.{k}, 0))" for k in IND}
    s = {}
    for side, n, a in (("", "n", "a"), ("_cr", "n_cr", "a_cr"), ("_dr", "n_dr", "a_dr")):
        s[f"count{side}"] = v[n]
        s[f"sum{side}"] = v[a]
        s[f"avg{side}"] = f"{v[a]} / nullif({v[n]}, 0)"
    s["std"] = f"sqrt(greatest({v['a2']} - {v['a']} * {v['a']} / nullif({v['n']}, 0), 0) / nullif({v['n']} - 1, 0))"
    s["avg_ndigit"] = f"{v['nd']} / nullif({v['n']}, 0)"
    s["avg_sdigit"] = f"{v['sd']} / nullif({v['n']}, 0)"
    for ch in CHANNELS:
        for side in ("", "_cr", "_dr"):
            s[f"{ch}_count{side}"] = v[f"{ch}_n{side}"]
            s[f"{ch}_sum{side}"] = v[f"{ch}_a{side}"]
    for mins in ("3m", "15m"):
        s[f"conc{mins}_cr"] = v[f"c{mins}_cr"]
        s[f"conc{mins}_dr"] = v[f"c{mins}_dr"]
    if name in NIGHT:
        s["night"] = v["night"]
    if name in DIGIT_STD:
        for d in ("nd", "sd"):
            s[f"std_{d}igit".replace("ndigit", "ndigit")] = (
                f"sqrt(greatest({v[d + '2']} - {v[d]} * {v[d]} / nullif({v['n']}, 0), 0) / nullif({v['n']} - 1, 0))")
    cols = ",\n  ".join(f"max({e}) AS g_{k}_{name}" for k, e in s.items())
    return f"""SELECT c.acct,\n  {cols}
FROM c ASOF LEFT JOIN cum l ON c.acct = l.acct AND c.ts - {start} > l.ts
{join_hi}
GROUP BY c.acct"""


def _party_sql():
    sel = ",\n  ".join(f"count(DISTINCT cp) OVER (PARTITION BY acct ORDER BY ts RANGE BETWEEN {a} AND {b}) AS u_{n}"
                       for n, (a, b) in PARTY.items())
    agg = ", ".join(f"max(u_{n}) AS g_uniq_party_{n}" for n in PARTY)
    return f"SELECT acct, {agg} FROM (SELECT acct, {sel} FROM shard) GROUP BY acct"


def batch_sql():
    parts = [f"({_diff(n, s, e)}) w{i}" for i, (n, s, e) in enumerate(WINDOWS)]
    q = f"SELECT * FROM {parts[0]}"
    for p in parts[1:]:
        q += f" FULL JOIN {p} USING (acct)"
    return f"{q} FULL JOIN ({_party_sql()}) wp USING (acct)"


def main(limit=None, part=0, nparts=1):
    OUT.mkdir(parents=True, exist_ok=True)
    con = connect()
    shards = sorted(glob.glob(str(NFPC_SHARDS / "shard=*")), key=lambda p: int(p.split("=")[-1]))
    done_file = OUT / "_done.txt"
    done = set(done_file.read_text(encoding="utf-8").split()) if done_file.exists() else set()
    t0, n_run = time.time(), 0
    for s in shards:
        k = int(s.split("=")[-1])
        if k % nparts != part:      # parallel workers take disjoint shards
            continue
        for lo in range(k * SHARD_SIZE, (k + 1) * SHARD_SIZE, BATCH):
            hi, tag = lo + BATCH - 1, f"{lo:06d}"
            if tag in done:
                continue
            con.execute(f"""CREATE OR REPLACE TEMP TABLE shard AS
                            SELECT * FROM read_parquet('{s}/*.parquet') WHERE acct BETWEEN {lo} AND {hi}""")
            if con.execute("SELECT count(*) FROM shard").fetchone()[0] == 0:
                done.add(tag)
                continue
            con.execute(f"CREATE OR REPLACE TEMP TABLE c AS {ROWS_SQL}")
            con.execute(f"CREATE OR REPLACE TEMP TABLE cum AS {CUM_SQL}")
            for i, (n, st, en) in enumerate(WINDOWS):
                part = OUT / f"{tag}__{n}.parquet"
                if not part.exists():
                    con.execute(f"COPY ({_diff(n, st, en)}) TO '{part.as_posix()}' (FORMAT parquet)")
            con.execute(f"COPY ({_party_sql()}) TO '{(OUT / f'{tag}__party.parquet').as_posix()}' (FORMAT parquet)")
            con.execute("DROP TABLE shard; DROP TABLE c; DROP TABLE cum")
            with open(done_file, "a") as fh:
                fh.write(tag + "\n")
            done.add(tag)
            n_run += 1
            el = time.time() - t0
            print(f"  accounts {lo:>6}-{hi:<6} done  ({n_run} batches, {el / 60:.1f} min, "
                  f"{el / n_run:.0f}s/batch)", flush=True)
            if limit and n_run >= limit:
                return


def merge():
    con = connect()
    dst = WORK / "nfpc" / "grid_full.parquet"
    names = [n for n, _, _ in WINDOWS] + ["party"]
    q = f"SELECT * FROM read_parquet('{(OUT / f'*__{names[0]}.parquet').as_posix()}') t0"
    for i, n in enumerate(names[1:], 1):
        q += f" FULL JOIN read_parquet('{(OUT / f'*__{n}.parquet').as_posix()}') t{i} USING (acct)"
    con.execute(f"COPY ({q}) TO '{dst.as_posix()}' (FORMAT parquet)")
    cols = con.execute(f"SELECT count(*) FROM (DESCRIBE SELECT * FROM '{dst.as_posix()}')").fetchone()[0]
    print(f"grid_full: {cols - 1} features -> {dst}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--part", default="0/1", help="worker i/n: process shards with k %% n == i")
    a = ap.parse_args()
    i, n = map(int, a.part.split("/"))
    merge() if a.merge else main(a.limit, i, n)
