"""Analyst feedback loop: do reviewed alerts improve the next federation round? (results/feedback.json)

Simulation without leakage: the VALIDATION accounts play "this quarter's new accounts". Each bank's
analysts review its top 2% of them by score (the alert queue) and record outcomes: confirmed mule or
dismissed (false positive). The next round adds ONLY those reviewed accounts to training:
  confirmed  -> mule, full weight (confirmed by a human, so label confidence 1)
  dismissed  -> legitimate, weight x2 (a hard negative: the model was wrong about it)
Accounts nobody reviewed stay out. Threshold selection uses the remaining unreviewed validation accounts.
Evaluated on the untouched test accounts, against the current round.

    python -m fedshield.experiments.feedback
"""
import json
import time

import numpy as np
import pandas as pd

from fedshield.config import RESULTS
from fedshield.experiments.common import class_weights, evaluate, run_fed
from fedshield.experiments.nfpc import FED_KW, NAMES, NON_FEATURES, PARAMS, build, splits_for
from fedshield.features.nfpc_master import build_master, partition
from fedshield.fl.federation import Bank

REVIEW = 0.02
HARD_NEG = 1.0


def main():
    t0 = time.time()
    m = build_master("full")
    m["split"] = splits_for(m)
    bank = partition(m, "state")
    feats = [c for c in m.columns if c not in NON_FEATURES and pd.api.types.is_numeric_dtype(m[c])]
    banks, test, sp = build(m, feats, bank)
    print("== current round", flush=True)
    cur, _ = run_fed(banks, PARAMS, feats, **FED_KW)
    r0 = evaluate(cur, sp, test, "current round")
    X = m[feats].astype("float32").to_numpy()
    y = m["is_mule"].to_numpy().astype(int)
    va = (m["split"] == "val").to_numpy()
    nb, reviewed = [], {}
    keep_val = np.zeros(len(m), bool)
    for b, name in enumerate(NAMES):
        idx = np.where(va & (bank == b))[0]
        p = cur.predict_proba(X[idx])
        k = max(1, int(np.ceil(REVIEW * len(idx))))
        top = idx[np.argsort(-p)[:k]]
        rest = np.setdiff1d(idx, top)
        keep_val[rest] = True
        yt = y[top]
        reviewed[name] = {"reviewed": int(k), "confirmed": int(yt.sum()), "dismissed": int((yt == 0).sum())}
        B = banks[b]
        w_new = class_weights(np.concatenate([B.y, yt]))[len(B.y):]
        w_new = np.where(yt == 0, w_new * HARD_NEG, w_new)
        nb.append(Bank(name, np.vstack([B.X, X[top]]), np.concatenate([B.y, yt]), np.concatenate([B.w, w_new]),
                       X[rest], y[rest]))
    sp2 = {**sp, "X_val": X[keep_val], "y_val": y[keep_val]}
    print("== next round with reviewed alerts", flush=True)
    nxt, _ = run_fed(nb, PARAMS, feats, **FED_KW)
    r1 = evaluate(nxt, sp2, test, "next round + analyst feedback")
    out = {"review_budget": REVIEW, "hard_negative_weight": HARD_NEG, "reviewed": reviewed,
           "current": {"overall_auprc": round(r0["overall"]["auprc"], 4),
                       "per_bank": {k: round(v["auprc"], 4) for k, v in r0["per_bank"].items()},
                       "precision_at_1pct": round(r0["overall"]["precision_at_1pct"], 4)},
           "next_round": {"overall_auprc": round(r1["overall"]["auprc"], 4),
                          "per_bank": {k: round(v["auprc"], 4) for k, v in r1["per_bank"].items()},
                          "precision_at_1pct": round(r1["overall"]["precision_at_1pct"], 4)},
           "seconds": round(time.time() - t0)}
    out["gain"] = round(out["next_round"]["overall_auprc"] - out["current"]["overall_auprc"], 4)
    (RESULTS / "feedback.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
