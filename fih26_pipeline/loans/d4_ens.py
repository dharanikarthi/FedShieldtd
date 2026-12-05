"""D4 Task 1 ensemble: LightGBM + CatBoost + XGBoost, blended by rank with weights chosen on out-of-fold ROC AUC.

    python d4_ens.py FEATURES_PARQUET SAMPLE_SUBMISSION OUT_DIR

Same features and rules as d4_train.py (only what is known at disbursal). Validation:
- 5-fold stratified CV x 2 seeds on the training cohort -> out-of-fold predictions per model -> blend weights (grid);
- out-of-time check: fit on Apr-Jul 2024 disbursals, score Aug-Sep 2024, for each model and the blend.
Final: each model refit on the full cohort (3 seeds), rank-blended with the chosen weights.
Writes submission_D4_task1_loan_default.csv (replaces the single-LightGBM file only if the blend's CV AUC is higher).
"""
import itertools
import json
import os
import sys

import catboost as cb
import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

FEAT, SAMPLE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
TH = int(os.environ.get("D4_THREADS", "2"))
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
month = tr.loan_id.map(disb).dt.strftime("%Y-%m").values
cbcat = lambda s: np.where(s.isna(), "NA", s.astype(object)).astype(str)
rank = lambda v: pd.Series(v).rank(pct=True).values


def fit_predict(kind, a, ya, b_frames, seed, iters=None, val=None):
    """train on frame a (labels ya); return (predictions for each frame in b_frames, iterations used)."""
    if kind == "lgb":
        p = dict(objective="binary", learning_rate=0.02, num_leaves=15, min_child_samples=40, feature_fraction=0.7, bagging_fraction=0.8,
                 bagging_freq=1, lambda_l2=5.0, cat_smooth=20, min_data_per_group=50, cat_l2=10, verbose=-1, num_threads=TH, seed=seed)
        dt = lgb.Dataset(a[X], ya, categorical_feature=CATS)
        if val is not None:
            m = lgb.train({**p, "metric": "auc"}, dt, 3000, valid_sets=[lgb.Dataset(val[0][X], val[1], reference=dt)],
                          callbacks=[lgb.early_stopping(200, verbose=False)]); iters = m.best_iteration
        else:
            m = lgb.train(p, dt, iters)
        return [m.predict(b[X], num_iteration=iters) for b in b_frames], iters
    if kind == "cb":
        p = dict(loss_function="Logloss", learning_rate=0.03, depth=5, l2_leaf_reg=10, random_seed=seed, thread_count=TH, verbose=0)
        pool = lambda f, lab=None: cb.Pool(f[X].assign(**{c: cbcat(f[c]) for c in CATS}), lab, cat_features=CATS)
        if val is not None:
            m = cb.CatBoostClassifier(**p, iterations=3000, eval_metric="AUC", od_type="Iter", od_wait=200, use_best_model=True)
            m.fit(pool(a, ya), eval_set=pool(val[0], val[1])); iters = max(m.get_best_iteration(), 50)
        else:
            m = cb.CatBoostClassifier(**p, iterations=iters); m.fit(pool(a, ya))
        return [m.predict_proba(pool(b))[:, 1] for b in b_frames], iters
    p = dict(objective="binary:logistic", eta=0.02, max_depth=4, min_child_weight=5, subsample=0.8, colsample_bytree=0.7, reg_lambda=5,
             tree_method="hist", max_cat_to_onehot=8, nthread=TH, seed=seed, eval_metric="auc")
    dm = lambda f, lab=None: xgb.DMatrix(f[X], label=lab, enable_categorical=True, nthread=TH)
    if val is not None:
        m = xgb.train(p, dm(a, ya), 3000, evals=[(dm(val[0], val[1]), "v")], early_stopping_rounds=200, verbose_eval=False)
        iters = m.best_iteration + 1
    else:
        m = xgb.train(p, dm(a, ya), iters)
    return [m.predict(dm(b), iteration_range=(0, iters)) for b in b_frames], iters


KINDS = ["lgb", "cb", "xgb"]
oof = {k: np.zeros(len(tr)) for k in KINDS}; its = {k: [] for k in KINDS}
for s in (0, 1):
    for a, b in StratifiedKFold(5, shuffle=True, random_state=s).split(tr, y):
        for k in KINDS:
            (pb,), it = fit_predict(k, tr.loc[a], y[a], [tr.loc[b]], s, val=(tr.loc[b], y[b]))
            oof[k][b] += rank(pb) / 2; its[k].append(it)
rep = {"cv_auc": {k: round(roc_auc_score(y, oof[k]), 4) for k in KINDS}, "iters": {k: int(np.median(its[k])) for k in KINDS}}
best_w, best = None, -1
for w in itertools.product(np.arange(0, 1.01, 0.1), repeat=3):
    if abs(sum(w) - 1) < 1e-6:
        auc = roc_auc_score(y, sum(wi * oof[k] for wi, k in zip(w, KINDS)))
        if auc > best:
            best, best_w = auc, dict(zip(KINDS, [round(x, 2) for x in w]))
blend_oof = sum(best_w[k] * oof[k] for k in KINDS)
rep.update(blend_w=best_w, blend_cv_auc=round(best, 4), blend_cv_ap=round(average_precision_score(y, blend_oof), 4))
print("CV", rep, flush=True)

# out-of-time: Apr-Jul -> Aug-Sep
e, l = month <= "2024-07", month >= "2024-08"
ot = {}
for k in KINDS:
    (pl,), _ = fit_predict(k, tr.loc[e], y[e], [tr.loc[l]], 0, iters=rep["iters"][k]); ot[k] = rank(pl)
bl = sum(best_w[k] * ot[k] for k in KINDS)
rep["oot_auc"] = {**{k: round(roc_auc_score(y[l], ot[k]), 4) for k in KINDS}, "blend": round(roc_auc_score(y[l], bl), 4)}
rep["oot_ap_blend"] = round(average_precision_score(y[l], bl), 4)
pd.DataFrame({"loan_id": tr.loan_id[l].values, "y": y[l], "p": bl}).to_parquet(f"{OUT}/d4_oot_preds_ens.parquet", index=False)
print("OOT", rep["oot_auc"], flush=True)

# final
score = np.zeros(len(te))
for k in KINDS:
    if best_w[k] == 0:
        continue
    for s in (0, 1, 2):
        (pt,), _ = fit_predict(k, tr, y, [te], s, iters=int(rep["iters"][k] * 1.1)); score += best_w[k] * rank(pt) / 3
scope = pd.read_csv(SAMPLE, usecols=["loan_id"])
sub = scope.merge(pd.DataFrame({"loan_id": te.loan_id, "score": score}), on="loan_id", how="left")
rep["rows"], rep["missing"], rep["dups"] = len(sub), int(sub.score.isna().sum()), int(sub.loan_id.duplicated().sum())
sub["score"] = sub.score.fillna(0.0)
sub.to_csv(f"{OUT}/submission_D4_task1_loan_default_ENS.csv", index=False)
single = json.load(open(f"{OUT}/d4_report.json"))["base"]["cv_auc"]
rep["single_lgb_cv_auc"] = single
if rep["blend_cv_auc"] > single:
    sub.to_csv(f"{OUT}/submission_D4_task1_loan_default.csv", index=False)
    os.replace(f"{OUT}/d4_oot_preds_ens.parquet", f"{OUT}/d4_oot_preds.parquet")
    rep["submitted"] = "ensemble"
else:
    rep["submitted"] = "single LightGBM (ensemble not better)"
json.dump(rep, open(f"{OUT}/d4_ens_report.json", "w"), indent=1)
print("D4 ENS DONE", json.dumps({k: rep[k] for k in ("blend_w", "blend_cv_auc", "single_lgb_cv_auc", "oot_auc", "submitted", "rows", "missing", "dups")}))
