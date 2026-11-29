"""Cross-bank link alerts on NFPC, without a central registry (private set intersection).

For every ordered pair of banks (X -> Y): X's set = rare counterparties of its CONFIRMED training mules;
Y's set = counterparties of Y's own accounts. Y learns which of its counterparties X has seen with
confirmed mules (PSI), and raises a link alert on its accounts that touch them.

Reported per bank: how many held-out mules the link alerts catch, their precision, how many of those
the bank's own model missed, and the PSI cost (run for real on a sample, extrapolated to the pair).

    python -m fedshield.experiments.links
"""
import time

import numpy as np
import pandas as pd

from fedshield import psi
from fedshield.config import WORK
from fedshield.experiments.common import save

NAMES = ["Bank-A", "Bank-B", "Bank-C"]
RARE = 5       # a counterparty seen at more than 5 accounts is a merchant, utility or employer: little signal


def main():
    t0 = time.time()
    S = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet")
    loc = pd.read_parquet(WORK / "models" / "nfpc_full_local.parquet") if (WORK / "models" / "nfpc_full_local.parquet").exists() else None
    E = pd.read_parquet(WORK / "nfpc" / "edges_full.parquet", columns=["acct", "cp"]).drop_duplicates()
    E = E[E.acct.isin(S.acct)]
    deg = E.groupby("cp").acct.nunique()
    E = E[E.cp.map(deg) <= RARE].merge(S[["acct", "bank", "split", "is_mule"]], on="acct")
    if loc is not None:
        S = S.merge(loc, on="acct", how="left")
    out, psi_runs = {}, []
    for yb, yn in enumerate(NAMES):
        mine = E[E.bank == yb]
        y_cps = set(mine.cp)
        hit_cps = set()
        for xb, xn in enumerate(NAMES):
            if xb == yb:
                continue
            x_cps = set(E[(E.bank == xb) & (E.split == "train") & (E.is_mule == 1)].cp)
            hit_cps |= x_cps & y_cps
            # run the real protocol on a sample to measure cost and check it agrees with the set maths
            xs, ys = sorted(x_cps)[:300], sorted(y_cps)[:600]
            t = time.time()
            found, sent = psi.intersect(xs, ys)
            psi_runs.append({"from": xn, "to": yn, "sample_x": len(xs), "sample_y": len(ys), "found": len(found),
                             "expected": len(set(xs) & set(ys)), "seconds": round(time.time() - t, 2), "bytes": sent,
                             "full_x": len(x_cps), "full_y": len(y_cps)})
        te = S[(S.bank == yb) & (S.split == "test")]
        strength = mine[mine.cp.isin(hit_cps)].groupby("acct").cp.nunique()
        te = te.assign(link=te.acct.map(strength).fillna(0).to_numpy())
        mules = te[te.is_mule == 1]
        missed_alone = set(mules.acct[mules.local_score < mules.local_threshold]) if "local_score" in mules else set()
        levels = []
        for k in (1, 2, 3, 5):
            al = te[te.link >= k]
            caught = set(al.acct[al.is_mule == 1])
            levels.append({"min_links": k, "alerts": int(len(al)), "mules_caught": len(caught),
                           "precision": round(len(caught) / max(len(al), 1), 3), "recall": round(len(caught) / max(len(mules), 1), 3),
                           "caught_that_own_model_missed": len(caught & missed_alone)})
        out[yn] = {"test_accounts": int(len(te)), "test_mules": int(len(mules)), "own_model_missed": len(missed_alone),
                   "base_rate": round(len(mules) / max(len(te), 1), 4), "shared_counterparties": len(hit_cps), "levels": levels}
        print(yn, out[yn], flush=True)
    ok = all(r["found"] == r["expected"] for r in psi_runs)
    save("links", {"per_bank": out, "psi": psi_runs, "psi_correct": ok, "rare_threshold": RARE,
                   "base_rate": float(S[S.split == "test"].is_mule.mean()), "seconds": time.time() - t0})
    print("psi correct:", ok)


if __name__ == "__main__":
    main()
