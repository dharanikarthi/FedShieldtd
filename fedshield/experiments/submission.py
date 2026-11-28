"""NFPC submission for test_accounts:  account_id,is_mule,suspicious_start,suspicious_end

is_mule      : FedShield final-model probability (submission.csv) and 0/1 at the
               validation-chosen threshold (submission_binary.csv)
window       : from the daily activity table — the account's peak 7-day burst,
               widened while the rolling 7-day volume stays >= 30% of that peak.
               Start = first transaction in the window, end = last. Only filled for
               accounts predicted as mules (blank otherwise).

    python -m fedshield.experiments.submission
"""
import pickle

import duckdb
import numpy as np
import pandas as pd

from fedshield.config import NFPC_DIR, RESULTS, WORK
from fedshield.experiments.nfpc import splits_for
from fedshield.features.nfpc_master import OUT, build_master, derived, partition, registry_features, static_table

SUB_DIR = RESULTS / "submission"


def test_master(m_lab):
    test = pd.read_parquet(NFPC_DIR / "test_accounts.parquet")[["account_id"]]
    test["acct"] = test["account_id"].str[5:].astype(int)
    st = static_table(pd.Series(dtype="datetime64[ns]"))
    tx = pd.read_parquet(OUT / "txn_feats_full.parquet")
    t = test.merge(st, on=["acct", "account_id"], how="left").merge(tx, on="acct", how="left")
    t = derived(t)
    t["is_mule"] = 0
    t["split"] = "submit"
    return t


def windows(accts, ratio=0.30):
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'; SET threads=4; SET preserve_insertion_order=false")
    con.register("want", pd.DataFrame({"acct": np.asarray(accts, dtype=np.int64)}))
    d = con.execute(f"""SELECT d.acct, d.d, d.credit + d.debit vol, d.first_ts, d.last_ts
                        FROM '{(WORK / 'nfpc' / 'daily_full.parquet').as_posix()}' d JOIN want USING (acct)
                        ORDER BY acct, d""").df()
    out = {}
    for a, g in d.groupby("acct", sort=False):
        s = g.set_index(pd.to_datetime(g["d"]))["vol"].asfreq("D", fill_value=0.0)
        r = s.rolling(7, min_periods=1).sum().to_numpy()
        k = int(np.argmax(r))
        lo, hi = max(k - 6, 0), k
        while lo > 0 and r[lo - 1] >= ratio * r[k]:
            lo -= 1
        while hi < len(r) - 1 and r[hi + 1] >= ratio * r[k]:
            hi += 1
        days = s.index[lo], s.index[hi]
        inw = g[(pd.to_datetime(g["d"]) >= days[0]) & (pd.to_datetime(g["d"]) <= days[1])]
        out[a] = (pd.Timestamp(inw["first_ts"].min()), pd.Timestamp(inw["last_ts"].max()))
    return out


def windows_anomaly(accts, z=3.0, max_gap=14, ratio=None):
    """Window = the run of days that are anomalous against the account's OWN baseline.

    Daily volume and count are log-scaled and robust z-scored (median / MAD over the
    account's history, idle days included). Anomalous days (z >= z) are merged when
    they are at most max_gap days apart; the run holding the most anomalous volume is
    the window. Falls back to the peak-week rule when no day is anomalous."""
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'; SET threads=4; SET preserve_insertion_order=false")
    con.register("want", pd.DataFrame({"acct": np.asarray(accts, dtype=np.int64)}))
    d = con.execute(f"""SELECT d.acct, d.d, d.credit + d.debit vol, d.n, d.first_ts, d.last_ts
                        FROM '{(WORK / 'nfpc' / 'daily_full.parquet').as_posix()}' d JOIN want USING (acct)
                        ORDER BY acct, d""").df()
    fallback = windows(accts) if len(d) else {}
    out = {}
    for a, g in d.groupby("acct", sort=False):
        idx = pd.to_datetime(g["d"])
        v = pd.Series(np.log1p(g["vol"].to_numpy()), index=idx).asfreq("D", fill_value=0.0)
        n = pd.Series(np.log1p(g["n"].to_numpy().astype(float)), index=idx).asfreq("D", fill_value=0.0)
        score = np.zeros(len(v))
        for s in (v, n):
            x = s.rolling(3, min_periods=1).mean().to_numpy()
            med = np.median(x)
            mad = np.median(np.abs(x - med)) * 1.4826 + 1e-6
            score = np.maximum(score, (x - med) / max(mad, 0.25))
        hot = np.where(score >= z)[0]
        if len(hot) == 0:
            out[a] = fallback.get(a)
            continue
        runs, start = [], hot[0]
        for p, q in zip(hot[:-1], hot[1:]):
            if q - p > max_gap:
                runs.append((start, p))
                start = q
        runs.append((start, hot[-1]))
        raw = np.expm1(v.to_numpy())
        lo, hi = max(runs, key=lambda r: raw[r[0]:r[1] + 1].sum())
        days = v.index[lo], v.index[hi]
        inw = g[(idx >= days[0]) & (idx <= days[1])]
        out[a] = (pd.Timestamp(inw["first_ts"].min()), pd.Timestamp(inw["last_ts"].max()))
    return out


def windows_dense(accts, span=90, floor=30, flush=0.8):
    """Lifecycle window: the span-day stretch maximising volume x count (the exploitation phase),
    trimmed to its first/last active day, ended early at the exit flush (a day whose debit clears
    >= flush of the trailing 30-day credits, after the peak), and widened to at least floor days."""
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'; SET threads=4; SET preserve_insertion_order=false")
    con.register("want", pd.DataFrame({"acct": np.asarray(accts, dtype=np.int64)}))
    d = con.execute(f"""SELECT d.acct, d.d, d.credit, d.debit, d.n, d.first_ts, d.last_ts
                        FROM '{(WORK / 'nfpc' / 'daily_full.parquet').as_posix()}' d JOIN want USING (acct)
                        ORDER BY acct, d""").df()
    out = {}
    for a, g in d.groupby("acct", sort=False):
        idx = pd.to_datetime(g["d"])
        f = g.set_index(idx)[["credit", "debit", "n"]].asfreq("D", fill_value=0.0)
        vol = (f["credit"] + f["debit"]).to_numpy()
        score = pd.Series(vol).rolling(span, min_periods=1).sum().to_numpy() * \
            pd.Series(f["n"].to_numpy()).rolling(span, min_periods=1).sum().to_numpy()
        k = int(np.argmax(score))
        act = np.where(f["n"].to_numpy()[max(k - span + 1, 0):k + 1] > 0)[0] + max(k - span + 1, 0)
        lo, hi = int(act[0]), int(act[-1])
        cr30 = pd.Series(f["credit"].to_numpy()).rolling(30, min_periods=1).sum().to_numpy()
        peak = lo + int(np.argmax(vol[lo:hi + 1]))
        fl = np.where((f["debit"].to_numpy()[peak:hi + 1] >= flush * cr30[peak:hi + 1]) & (cr30[peak:hi + 1] > 0))[0]
        if len(fl):
            hi = peak + int(fl[-1])          # last exit flush inside the phase
        if hi - lo + 1 < floor:
            pad = floor - (hi - lo + 1)
            lo = max(lo - pad // 2, 0)
            hi = min(lo + floor - 1, len(vol) - 1)
        s, e = f.index[lo], f.index[hi]
        inw = g[(idx >= s) & (idx <= e)]
        st = pd.Timestamp(inw["first_ts"].min()) if len(inw) else s
        en = pd.Timestamp(inw["last_ts"].max()) if len(inw) else e
        out[a] = (min(st, s), max(en, e + pd.Timedelta(hours=23, minutes=59)))
    return out


def main():
    with open(WORK / "models" / "nfpc_full.pkl", "rb") as fh:
        art = pickle.load(fh)
    model, feats, thr = art["model"], art["features"], art["threshold"]
    print("building labelled + test master ...", flush=True)
    m = build_master("full")
    m["split"] = splits_for(m)
    m["bank"] = partition(m, "state")
    state_bank = m.groupby("branch_state")["bank"].agg(lambda s: s.mode().iat[0]).to_dict()
    t = test_master(m)
    t["bank"] = t["branch_state"].map(state_bank).fillna(0).astype(int)
    allm = pd.concat([m, t], ignore_index=True)
    reg = [f for f in feats if f.startswith("reg_")]
    if reg:   # same registry as training: confirmations = training-split mules, consortium scope
        confirmed = ((allm["split"] == "train") & (allm["is_mule"] == 1)).to_numpy()
        rf = registry_features(allm, allm["bank"].to_numpy(), confirmed, "fed", "full")
        allm = pd.concat([allm.reset_index(drop=True), rf], axis=1)
    sub = allm[allm["split"] == "submit"].reset_index(drop=True)
    missing = [f for f in feats if f not in sub.columns]
    assert not missing, f"features missing for test accounts: {missing[:10]}"
    p = model.predict_proba(sub[feats].astype("float32").to_numpy())
    flag = p >= thr
    print(f"  {len(sub):,} test accounts, {int(flag.sum()):,} predicted mules (threshold {thr:.3f})", flush=True)
    win = windows_dense(sub.loc[flag, "acct"])
    win = {a: w for a, w in win.items() if w is not None}
    fmt = lambda ts: "" if ts is None or pd.isna(ts) else ts.strftime("%Y-%m-%d %H:%M:%S")
    starts = [fmt(win.get(a, (None, None))[0]) if f else "" for a, f in zip(sub["acct"], flag)]
    ends = [fmt(win.get(a, (None, None))[1]) if f else "" for a, f in zip(sub["acct"], flag)]
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    base = pd.DataFrame({"account_id": sub["account_id"], "suspicious_start": starts, "suspicious_end": ends})
    base.insert(1, "is_mule", np.round(p, 6))
    base.to_csv(SUB_DIR / "submission.csv", index=False)
    b2 = base.copy()
    b2["is_mule"] = flag.astype(int)
    b2.to_csv(SUB_DIR / "submission_binary.csv", index=False)
    w = [(e - s).days for s, e in win.values()]
    print(f"  windows: {len(win):,}  median {np.median(w):.0f} days  p90 {np.percentile(w, 90):.0f} days")
    print(f"saved {SUB_DIR / 'submission.csv'} and submission_binary.csv")


if __name__ == "__main__":
    main()
