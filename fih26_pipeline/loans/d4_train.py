"""D4 Task 1: train + validate + write submission_D4_task1_loan_default.csv (loan_id,score).

    python d4_train.py FEATURES_PARQUET SAMPLE_SUBMISSION OUT_DIR

Validation (metric = ROC AUC, as in TASKS.md):
- 3x repeated stratified 5-fold CV on the training cohort (choose settings);
- out-of-time check: fit on loans disbursed Apr-Jul 2024, score Aug-Sep 2024 (the eval cohort is later still).
Final model: bag of 5-fold models x 3 seeds trained on the whole cohort, averaged (rank) for the eval loans.
"""
import json
import os
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

FEAT, SAMPLE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
d = pd.read_parquet(FEAT)
CATS = [c for c in ["bank_id", "product", "collateral_type", "app_channel", "purpose_text", "gender", "occupation",
                    "income_band", "rural_urban", "acct_family", "scheme_type"] if c in d]
for c in CATS:
    d[c] = pd.Categorical(d[c].astype("string"))
X = [c for c in d.columns if c not in ("loan_id", "part", "y", "y30")]
for c in X:
    if c not in CATS:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype("float64")
tr, te = d[d.part == "train"].reset_index(drop=True), d[d.part == "test"].reset_index(drop=True)
y = tr.y.astype(int).values
disb = pd.read_parquet("C:/fih_v3/archive (6)/loans.parquet", columns=["loan_id", "disbursal_date"]).set_index("loan_id").disbursal_date
tr_month = tr.loan_id.map(disb).dt.strftime("%Y-%m").values

P = dict(objective="binary", learning_rate=0.02, num_leaves=15, min_child_samples=40, feature_fraction=0.7,
         bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, cat_smooth=20, min_data_per_group=50, cat_l2=10,
         verbose=-1, num_threads=int(os.environ.get("D4_THREADS", "2")))


def cv(params, extra_pos=False, seeds=(0, 1, 2)):
    oof = np.zeros(len(tr)); iters = []
    for s in seeds:
        for f, (a, b) in enumerate(StratifiedKFold(5, shuffle=True, random_state=s).split(tr, y)):
            ya = y[a] if not extra_pos else np.maximum(y[a], tr.y30.astype(int).values[a])
            dt = lgb.Dataset(tr.loc[a, X], ya, categorical_feature=CATS)
            dv = lgb.Dataset(tr.loc[b, X], y[b], categorical_feature=CATS, reference=dt)
            m = lgb.train({**params, "metric": "auc", "seed": s}, dt, 3000, valid_sets=[dv],
                          callbacks=[lgb.early_stopping(200, verbose=False)])
            oof[b] += m.predict(tr.loc[b, X], num_iteration=m.best_iteration) / len(seeds); iters.append(m.best_iteration)
    return roc_auc_score(y, oof), average_precision_score(y, oof), int(np.median(iters)), oof


rep = {}
for name, kw in {"base": {}, "aux_dpd30": {"extra_pos": True}}.items():
    auc, ap, it, _ = cv(P, **kw)
    rep[name] = {"cv_auc": round(auc, 4), "cv_ap": round(ap, 4), "iters": it}
    print(name, rep[name], flush=True)
best = max(("base", "aux_dpd30"), key=lambda k: rep[k]["cv_auc"])
extra = best == "aux_dpd30"
n_iter = rep[best]["iters"]

# out-of-time check: Apr-Jul -> Aug-Sep
early, late = tr_month <= "2024-07", tr_month >= "2024-08"
ya = y[early] if not extra else np.maximum(y[early], tr.y30.astype(int).values[early])
m = lgb.train({**P, "seed": 0}, lgb.Dataset(tr.loc[early, X], ya, categorical_feature=CATS), n_iter)
p = m.predict(tr.loc[late, X])
pd.DataFrame({"loan_id": tr.loan_id[late].values, "y": y[late], "p": p}).to_parquet(f"{OUT}/d4_oot_preds.parquet", index=False)
rep["oot_aug_sep"] = {"rows": int(late.sum()), "pos": int(y[late].sum()), "auc": round(roc_auc_score(y[late], p), 4),
                      "ap": round(average_precision_score(y[late], p), 4)}
# simple baseline for reference: product default rate only
pr = tr.loc[early].groupby("product", observed=True).y.mean()
rep["oot_product_only_auc"] = round(roc_auc_score(y[late], tr.loc[late, "product"].map(pr).astype(float).fillna(y.mean())), 4)
print("chosen", best, "| out-of-time", rep["oot_aug_sep"], "| product-only", rep["oot_product_only_auc"], flush=True)

# final: full-cohort models, 3 seeds, rank-averaged
yf = y if not extra else np.maximum(y, tr.y30.astype(int).values)
score = np.zeros(len(te)); imp = pd.Series(0.0, index=X)
for s in (0, 1, 2):
    m = lgb.train({**P, "seed": s}, lgb.Dataset(tr[X], yf, categorical_feature=CATS), n_iter)
    score += pd.Series(m.predict(te[X])).rank(pct=True).values / 3
    imp += pd.Series(m.feature_importance("gain"), index=X)
rep["top_features"] = (100 * imp / imp.sum()).round(2).sort_values(ascending=False).head(15).to_dict()
sub = pd.DataFrame({"loan_id": te.loan_id, "score": score})
scope = pd.read_csv(SAMPLE, usecols=["loan_id"])
sub = scope.merge(sub, on="loan_id", how="left")
rep["rows"], rep["scope"], rep["missing"], rep["dups"] = len(sub), len(scope), int(sub.score.isna().sum()), int(sub.loan_id.duplicated().sum())
sub["score"] = sub.score.fillna(0.0)
sub.to_csv(f"{OUT}/submission_D4_task1_loan_default.csv", index=False)
json.dump(rep, open(f"{OUT}/d4_report.json", "w"), indent=1)
print("D4 DONE", json.dumps({k: rep[k] for k in ("rows", "scope", "missing", "dups")}), json.dumps(rep["top_features"]))
