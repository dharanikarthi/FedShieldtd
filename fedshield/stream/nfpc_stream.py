"""Live-transactions feed built from real NFPC transactions (replaces the PaySim stream).

Takes held-out (test) accounts of all three banks, mules and genuine, and pulls their real
transactions from the NFPC shards: for a mule, the 14 days before it was flagged; for a genuine
account, its last 14 days. Each account's window is aligned to a common 14-day clock so the
three banks' feeds interleave. Every event carries the account's real FedShield (federated)
score and its top reasons from the model's tree attributions.

    python -m fedshield.stream.nfpc_stream      # writes work/nfpc/stream_nfpc.parquet
"""
import pickle

import duckdb
import numpy as np
import pandas as pd

from fedshield.config import SEED, WORK

OUT = WORK / "nfpc" / "stream_nfpc.parquet"
DAYS = 14
N_MULE, N_GOOD = 45, 255          # per the whole network; ~15% mules so the feed has something to stop


def main():
    rng = np.random.default_rng(SEED)
    sc = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet")
    te = sc[sc.split == "test"]
    mules = te[te.is_mule == 1].sample(N_MULE, random_state=SEED)
    good = te[te.is_mule == 0].sample(N_GOOD, random_state=SEED)
    pick = pd.concat([mules, good])[["acct", "account_id", "is_mule", "bank", "score", "mule_flag_date"]]
    con = duckdb.connect()
    con.register("pick", pick[["acct"]])
    tx = con.execute(f"""
        select t.acct, t.ts, t.amount, t.is_credit, t.channel, t.cp
        from read_parquet('{(WORK / 'nfpc' / 'shards').as_posix()}/shard=*/*.parquet', hive_partitioning=1) t
        join pick using (acct)""").df()
    tx = tx.merge(pick, on="acct")
    end = pd.to_datetime(tx.mule_flag_date, errors="coerce")
    last = tx.groupby("acct").ts.transform("max")
    end = end.where(end.notna() & (end <= last), last)
    tx = tx[(tx.ts <= end) & (tx.ts > end - pd.Timedelta(days=DAYS))].copy()
    tx["t"] = (tx.ts - (end[tx.index] - pd.Timedelta(days=DAYS))).dt.total_seconds()   # seconds on the common clock
    tx = tx.sort_values("t").reset_index(drop=True)

    # top reasons per account from the federated model's tree attributions
    with open(WORK / "models" / "nfpc_full.pkl", "rb") as fh:
        art = pickle.load(fh)
    from fedshield.api.reasons import TEMPLATES, _humanize
    feats = pd.read_parquet(WORK / "models" / "nfpc_full_features.parquet")
    feats = feats.set_index("acct") if "acct" in feats.columns else feats
    ids = pick.acct.to_numpy()
    X = feats.loc[ids, art["features"]].astype("float32").to_numpy()
    C = art["model"].contributions(X)
    lab = lambda f: TEMPLATES.get(f, (_humanize(f),))[0]
    why = {a: " · ".join(lab(art["features"][i]) for i in np.argsort(c)[::-1][:2] if c[i] > 0) for a, c in zip(ids, C)}
    tx["reasons"] = tx.acct.map(why).fillna("")
    tx["cp"] = tx.cp.map(lambda v: f"cp-{int(v) % 0xFFFF:04x}")
    tx["bank"] = tx.bank.map(lambda b: art["bank_names"][int(b)] if not isinstance(b, str) else b)
    tx = tx[["t", "acct", "account_id", "bank", "is_mule", "score", "amount", "is_credit", "channel", "cp", "reasons"]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tx.to_parquet(OUT, index=False)
    print(len(tx), "events,", tx.acct.nunique(), "accounts;", tx.groupby("bank").size().to_dict(), "mule events", int(tx.is_mule.sum()))


if __name__ == "__main__":
    main()
