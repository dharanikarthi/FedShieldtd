"""Data-driven red-herring audit (label polarity check).

The static rules in nfpc_master.label_confidence catch labels that are impossible
(flag before opening, flag outside the data window, ...). This step catches labels
that are *implausible*: mule labels whose behaviour looks legitimate.

1. 5-fold out-of-fold LightGBM on the TRAIN split only (val/test never touched).
2. Group check: for each alert_reason / flagging branch / flag year, compare the
   OOF score of its mules with all mules. A group whose mules score like
   legitimate accounts (AUC of its mules vs non-mules < GROUP_AUC) is treated as
   a suspected mis-coded source and down-weighted as a whole.
3. Account check: a mule whose OOF score sits below the median legitimate score
   (confident-learning style) is down-weighted individually.

Each bank can run this locally on its own labels before joining a round, so no
label or score leaves the bank.

Output: work/nfpc/label_audit.parquet (acct, audit_factor, audit_reason), read by
build_master, and results/label_audit.json.

    python -m fedshield.experiments.label_audit
"""
import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

from fedshield.config import RESULTS, SEED, WORK
from fedshield.experiments.nfpc import NON_FEATURES, splits_for
from fedshield.features.nfpc_master import build_master

AUDIT = WORK / "nfpc" / "label_audit.parquet"
GROUP_AUC = 0.70        # a group's mules must separate from legit at least this well
GROUP_FACTOR = 0.3
ACCOUNT_FACTOR = 0.5
MIN_GROUP = 30


def oof_scores(X, y, w):
    oof = np.zeros(len(y))
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=SEED).split(X, y):
        clf = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.05, num_leaves=63, subsample=0.8,
                                 subsample_freq=1, colsample_bytree=0.7, random_state=SEED, verbose=-1)
        clf.fit(X[tr], y[tr], sample_weight=w[tr])
        oof[te] = clf.predict_proba(X[te])[:, 1]
    return oof


def main():
    if AUDIT.exists():
        AUDIT.unlink()             # audit the raw rule-based confidences, not a previous audit
    m = build_master("full")
    m["split"] = splits_for(m)
    tr = m[m["split"] == "train"].reset_index(drop=True)
    feats = [c for c in tr.columns if c not in NON_FEATURES and pd.api.types.is_numeric_dtype(tr[c])
             ]
    y = tr["is_mule"].to_numpy().astype(int)
    oof = oof_scores(tr[feats].astype("float32").to_numpy(), y, tr["label_conf"].to_numpy())
    print(f"OOF AUC on train split: {roc_auc_score(y, oof):.4f}")

    legit = oof[y == 0]
    tr["flag_year"] = pd.to_datetime(tr["mule_flag_date"], errors="coerce").dt.year.astype("Int64").astype(str)
    factor = np.ones(len(tr))
    reason = np.array([""] * len(tr), dtype=object)
    groups = {}
    for col in ("alert_reason", "flagged_by_branch", "flag_year"):
        groups[col] = {}
        for g, idx in tr[y == 1].groupby(col).groups.items():
            if len(idx) < MIN_GROUP:
                continue
            s = oof[idx]
            auc = float(roc_auc_score(np.r_[np.ones(len(s)), np.zeros(len(legit))], np.r_[s, legit]))
            bad = auc < GROUP_AUC
            groups[col][str(g)] = {"n": int(len(idx)), "auc_vs_legit": round(auc, 4), "suspect": bool(bad)}
            if bad:
                factor[idx] *= GROUP_FACTOR
                reason[idx] = [f"{r}|grp_{col}" if r else f"grp_{col}" for r in reason[idx]]
    low = (y == 1) & (oof < np.median(legit))
    factor[low] *= ACCOUNT_FACTOR
    reason[low] = [f"{r}|oof_low" if r else "oof_low" for r in reason[low]]

    pd.DataFrame({"acct": tr["acct"], "audit_factor": factor.astype("float32"),
                  "audit_reason": reason}).to_parquet(AUDIT, index=False)
    out = {"oof_auc_train": round(float(roc_auc_score(y, oof)), 4),
           "mules_train": int(y.sum()),
           "mules_downweighted": int(((factor < 1) & (y == 1)).sum()),
           "account_level_low": int(low.sum()),
           "suspect_groups": {c: [k for k, v in d.items() if v["suspect"]] for c, d in groups.items()},
           "groups": groups}
    (RESULTS / "label_audit.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "groups"}, indent=1))


if __name__ == "__main__":
    main()
