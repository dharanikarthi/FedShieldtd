"""Train/validate/score D1 Task 2 and derive D3 Task 1.

    python t2_train.py FEAT_DIR OUT_DIR D3_DIR [--d1 D1_DIR]

- LightGBM on the 'train' rows (2024-07..2025-06; negatives sampled 1/50 and weighted 50), early stopping on the
  'valid' rows (2025-07; negatives 1/10, weight 10) with weighted average precision = Kaggle's metric on a full month.
- Bank identity is not a feature (labels are reports, whose rates differ by bank; the score must rank all banks together).
- D1 Task 2 submission: txn_id,score for every candidate debit in 2025-10..2026-03 (SUCCESS debits to individuals).
  Other in-scope debits are not listed = lowest score (no reported fraud payment ever went to a non-individual).
- D3 Task 1 submission: session_id,score for every session in D3's scope = max score of its linked transactions
  (0 when none of its transactions is a candidate debit).
"""
import glob
import json
import os
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

FEAT, OUT, D3 = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
CATS = ["ch", "ses_auth", "gender", "occupation", "income_band", "rural_urban", "kyc_risk_rating"]
DROP = {"txn_id", "bank_id", "account_id", "month", "txn_ts", "y", "part", "w"}
files = sorted(glob.glob(f"{FEAT}/t2_*.parquet"))
tv = pd.concat([pd.read_parquet(f, filters=[("part", "in", ["train", "valid"])]) for f in files], ignore_index=True)
cats = {c: sorted(tv[c].dropna().astype(str).unique()) for c in CATS}
def prep(d):
    for c in CATS:
        d[c] = pd.Categorical(d[c].astype("string"), categories=cats[c])
    for c in d.columns:   # DuckDB DECIMAL -> object in pandas: make numeric
        if c not in CATS and c not in ("txn_id", "bank_id", "account_id", "month", "part") and d[c].dtype == object:
            d[c] = pd.to_numeric(d[c], errors="coerce").astype("float64")
    return d
tv = prep(tv)
X = [c for c in tv.columns if c not in DROP]
tr, va = tv[tv.part == "train"], tv[tv.part == "valid"]
print("train", len(tr), int(tr.y.sum()), "| valid", len(va), int(va.y.sum()), "| features", len(X), flush=True)
params = dict(objective="binary", learning_rate=0.05, num_leaves=63, min_child_samples=50, feature_fraction=0.8,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=int(os.environ.get("T2_THREADS", "6")))
dtr = lgb.Dataset(tr[X], tr.y, weight=tr.w, categorical_feature=CATS, free_raw_data=False)
dva = lgb.Dataset(va[X], va.y, weight=va.w, categorical_feature=CATS, reference=dtr)
m = lgb.train({**params, "metric": "average_precision"}, dtr, num_boost_round=3000, valid_sets=[dva],
              callbacks=[lgb.early_stopping(100, verbose=False), lgb.log_evaluation(200)])
pv = m.predict(va[X], num_iteration=m.best_iteration)
pd.DataFrame({"txn_id": va.txn_id.values, "y": va.y.values, "w": va.w.values, "p": pv}).to_parquet(f"{OUT}/t2_valid_preds.parquet", index=False)
rep = {"best_iter": int(m.best_iteration), "valid_rows": int(len(va)), "valid_pos": int(va.y.sum()),
       "valid_ap_weighted": round(float(average_precision_score(va.y, pv, sample_weight=va.w)), 4),
       "valid_auc_weighted": round(float(roc_auc_score(va.y, pv, sample_weight=va.w)), 4),
       "valid_base_rate": round(float(np.average(va.y, weights=va.w)), 6)}
imp = pd.Series(m.feature_importance("gain"), index=X).sort_values(ascending=False)
rep["top_features"] = (100 * imp / imp.sum()).round(2).head(15).to_dict()
print(json.dumps(rep, indent=1), flush=True)
m.save_model(f"{OUT}/t2_lgb.txt")

# improvement step: a 3-seed bag with a slower, more regularised setting. Used only if its weighted valid AP beats the
# single model by >= 0.005 (the margin guards against picking noise on the same month used for early stopping).
models = [m]
if os.environ.get("T2_IMPROVE", "1") == "1":
    vp = dict(params, learning_rate=0.03, num_leaves=127, min_child_samples=100, feature_fraction=0.6, lambda_l2=5.0)
    bag, bag_pv = [], []
    for s in (1, 2, 3):
        mb = lgb.train({**vp, "seed": s, "bagging_seed": s, "feature_fraction_seed": s, "metric": "average_precision"}, dtr,
                       num_boost_round=4000, valid_sets=[dva], callbacks=[lgb.early_stopping(150, verbose=False)])
        bag.append(mb); bag_pv.append(mb.predict(va[X], num_iteration=mb.best_iteration))
        print("bag model", s, "iters", mb.best_iteration, "valid AP",
              round(float(average_precision_score(va.y, bag_pv[-1], sample_weight=va.w)), 4), flush=True)
    cand = {"single": pv, "bag3": np.mean(bag_pv, axis=0), "single+bag3": np.mean([pv] + bag_pv, axis=0)}
    cap = {k: round(float(average_precision_score(va.y, v, sample_weight=va.w)), 4) for k, v in cand.items()}
    best = max(cap, key=cap.get)
    pick = best if cap[best] >= cap["single"] + 0.005 else "single"
    rep["improve"] = {"valid_ap": cap, "picked": pick,
                      "valid_auc_picked": round(float(roc_auc_score(va.y, cand[pick], sample_weight=va.w)), 4),
                      "bag_iters": [int(b.best_iteration) for b in bag]}
    models = {"single": [m], "bag3": bag, "single+bag3": [m] + bag}[pick]
    for i, b in enumerate(bag):
        b.save_model(f"{OUT}/t2_lgb_bag{i + 1}.txt")
    print("IMPROVE", json.dumps(rep["improve"]), flush=True)
    pd.DataFrame({"txn_id": va.txn_id.values, "y": va.y.values, "w": va.w.values, "p": cand[pick]}).to_parquet(f"{OUT}/t2_valid_preds_final.parquet", index=False)

# score the scored months bank by bank (memory), write D1 Task 2 submission (mean probability of the picked models)
parts = []
for f in files:
    te = prep(pd.read_parquet(f, filters=[("part", "==", "test")]))
    sc = np.mean([mm.predict(te[X], num_iteration=mm.best_iteration) for mm in models], axis=0)
    parts.append(pd.DataFrame({"txn_id": te.txn_id.values, "score": sc}))
    print("scored", os.path.basename(f), len(te), flush=True)
sub = pd.concat(parts, ignore_index=True)
sub.to_csv(f"{OUT}/submission_D1_task2_fraud_transactions.csv", index=False)
rep["task2_rows"] = int(len(sub)); rep["task2_dup_ids"] = int(sub.txn_id.duplicated().sum())

# D3 Task 1: session score = max over its linked transactions
scope = pd.read_csv(f"{D3}/sample_submission_payment_sessions.csv", usecols=["session_id"])
import duckdb
c = duckdb.connect(); c.register("sub", sub); c.register("scope", scope)
ss = c.execute(f"""select s.session_id, coalesce(max(sub.score), 0) score from scope s
   left join read_parquet('{D3}/devices/session_txn/*.parquet') st using(session_id) left join sub using(txn_id) group by 1""").df()
ss.to_csv(f"{OUT}/submission_D3_task1_payment_sessions.csv", index=False)
rep["d3_sessions"] = int(len(ss)); rep["d3_scope"] = int(len(scope)); rep["d3_with_scored_txn"] = int((ss.score > 0).sum())
json.dump(rep, open(f"{OUT}/t2_report.json", "w"), indent=1)
print("T2 DONE", json.dumps({k: rep[k] for k in ["valid_ap_weighted", "valid_auc_weighted", "task2_rows", "d3_sessions", "d3_with_scored_txn"]}))
