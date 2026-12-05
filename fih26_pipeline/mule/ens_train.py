"""D1 Task 1 pooled ensemble on the window feature store (no FedShield).

    python ens_train.py SHARED_DIR RES_DIR D1_DIR [--fast]

Data (built by nb0_splits/features/contract, window design):
  train = T1, T2 snapshots (minus the validation fold), val = fold 4 of T1/T2 (customer-ring groups),
  holdout = T3 (out of time, used ONCE for reporting), test = T5, T6 (scored).
Models (each a bag over different negative samples; positives always all kept):
  LightGBM x5, CatBoost x2, XGBoost x2; feature sets: with and without the S5 columns (chosen on val).
Blend: rank average; weights picked on val by grid search (never on holdout).
Final: refit every component on T1+T2+T3 (T3 labels complete by 2025-09-28) with the val-chosen iterations,
score T5/T6, within-snapshot rank, mean over T5/T6, then the same tiers as score_win.py:
  bank-flagged (<= 2025-09-30) -> [0.95, 1.0]; shared-list only -> [0.90, 0.95); model -> [0, 0.90).
Dropped as features: account_id, snap, bank (flagging-process prior), sourced_by_type (14k-level agent id).
"""
import gc
import glob
import itertools
import json
import os
import sys
import time

import duckdb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

SH, RES, D1 = sys.argv[1], sys.argv[2], sys.argv[3]
FAST = "--fast" in sys.argv
os.makedirs(RES, exist_ok=True)
TH = int(os.environ.get("ENS_THREADS", "6"))
t0 = time.time()
log = lambda *a: print(f"{round(time.time() - t0)}s |", *a, flush=True)
DROP = {"account_id", "snap", "bank", "sourced_by_type"}
con = duckdb.connect(); con.execute(f"SET memory_limit='{os.environ.get('ENS_MEM', '4GB')}'; SET threads=4")
FEAT = f"read_parquet('{SH}/features.parquet')"
cols = [r[0] for r in con.execute(f"describe select * from {FEAT}").fetchall()]
types = dict(con.execute(f"select column_name, column_type from (describe select * from {FEAT})").fetchall())
CATS = [c for c in cols if c not in DROP and types[c] == "VARCHAR"]
NUM = [c for c in cols if c not in DROP and c not in CATS]
S5C = [c for c in NUM if c.startswith("s5_")]
cat_levels = {c: [r[0] for r in con.execute(f"select distinct {c} from {FEAT} where {c} is not null order by 1").fetchall()] for c in CATS}
log("features", len(NUM), "numeric", len(CATS), "categorical", "| S5:", S5C)


def load(where, neg_frac=1.0, seed=0):
    """rows of features + labels + split info; negatives subsampled with a deterministic hash."""
    q = f"""select f.*, l.y, s.bank_id, s.is_val, s.is_holdout from {FEAT} f
        join read_parquet('{SH}/splits.parquet') s using(account_id, snap)
        left join read_parquet('{SH}/labels.parquet') l using(account_id, snap)
        where {where} and (coalesce(l.y, 0) = 1 or {neg_frac} >= 1 or (hash(f.account_id || f.snap || '{seed}') % 1000000) < {int(neg_frac * 1e6)})"""
    d = con.execute(q).df()
    for c in CATS:
        d[c] = pd.Categorical(d[c], categories=cat_levels[c])
    for c in NUM:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype("float32")
    return d


TRAIN = "s.snap in ('T1','T2') and not s.is_val and l.y is not null"
VAL = "s.snap in ('T1','T2') and s.is_val and l.y is not null"
HOLD = "s.snap = 'T3' and l.y is not null"
pool = load(TRAIN, neg_frac=0.25 if not FAST else 1.0, seed=1)
val = load(VAL)
log("train pool", len(pool), int(pool.y.sum()), "| val", len(val), int(val.y.sum()))

import catboost as cb
cbcat = lambda x: np.where(x.isna(), "NA", x.astype(object)).astype(str)
import lightgbm as lgb
import xgboost as xgb

NEG_PER_BAG = 60   # negatives per positive in each bag


def bag(d, seed):
    pos = d[d.y == 1]; neg = d[d.y == 0]
    n = min(len(neg), NEG_PER_BAG * len(pos))
    return pd.concat([pos, neg.sample(n, random_state=seed)]).sample(frac=1, random_state=seed)


def xgb_frame(d, X):
    return xgb.DMatrix(d[X], label=d.y if ("y" in d and d.y.notna().all()) else None, enable_categorical=True, nthread=TH)


def fit(kind, tr, X, seed, va=None, iters=None):
    cats = [c for c in CATS if c in X]
    if kind == "lgb":
        p = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_child_samples=100, feature_fraction=0.6, bagging_fraction=0.8,
                 bagging_freq=1, lambda_l2=10.0, cat_smooth=50, min_data_per_group=200, max_cat_to_onehot=8, verbose=-1, num_threads=TH, seed=seed)
        dt = lgb.Dataset(tr[X], tr.y, categorical_feature=cats)
        if va is not None:
            m = lgb.train({**p, "metric": "average_precision"}, dt, 4000, valid_sets=[lgb.Dataset(va[X], va.y, reference=dt)],
                          callbacks=[lgb.early_stopping(200, verbose=False)])
            return m, m.best_iteration
        return lgb.train(p, dt, iters), iters
    if kind == "cb":
        p = dict(loss_function="Logloss", learning_rate=0.05, depth=6, l2_leaf_reg=10, random_seed=seed, thread_count=TH, verbose=0,
                 one_hot_max_size=8, border_count=128)
        trp = cb.Pool(tr[X].assign(**{c: cbcat(tr[c]) for c in cats}), tr.y, cat_features=cats)
        if va is not None:
            m = cb.CatBoostClassifier(**p, iterations=4000, eval_metric="PRAUC", od_type="Iter", od_wait=200, use_best_model=True)
            m.fit(trp, eval_set=cb.Pool(va[X].assign(**{c: cbcat(va[c]) for c in cats}), va.y, cat_features=cats))
            return m, max(m.get_best_iteration(), 50)
        m = cb.CatBoostClassifier(**p, iterations=iters); m.fit(trp); return m, iters
    if kind == "xgb":
        p = dict(objective="binary:logistic", eta=0.03, max_depth=6, min_child_weight=5, subsample=0.8, colsample_bytree=0.6, reg_lambda=10,
                 tree_method="hist", max_cat_to_onehot=8, nthread=TH, seed=seed, eval_metric="aucpr")
        if va is not None:
            m = xgb.train(p, xgb_frame(tr, X), 4000, evals=[(xgb_frame(va, X), "va")], early_stopping_rounds=200, verbose_eval=False)
            return m, m.best_iteration + 1
        return xgb.train(p, xgb_frame(tr, X), iters), iters


def predict(kind, m, d, X):
    if kind == "lgb":
        return m.predict(d[X])
    if kind == "cb":
        cats = [c for c in CATS if c in X]
        return m.predict_proba(d[X].assign(**{c: cbcat(d[c]) for c in cats}))[:, 1]
    return m.predict(xgb_frame(d, X))


rank = lambda v: pd.Series(v).rank(pct=True).values
PLAN = {"lgb": 5, "cb": 2, "xgb": 2} if not FAST else {"lgb": 2, "cb": 1, "xgb": 1}
FSETS = {"noS5": [c for c in NUM + CATS if c not in S5C], "S5": NUM + CATS}
rep = {"features": {"numeric": len(NUM), "categorical": CATS, "s5": S5C}, "val": {}, "holdout": {}}

# 1) pick the feature set with LightGBM on val (two bags each)
fs_score = {}
for fs, X in FSETS.items():
    pv = np.zeros(len(val))
    for s in range(2):
        m, it = fit("lgb", bag(pool, 100 + s), X, s, va=val)
        pv += rank(predict("lgb", m, val, X))
    fs_score[fs] = round(average_precision_score(val.y, pv), 4)
rep["val"]["feature_set_lgb_ap"] = fs_score
FS = max(fs_score, key=fs_score.get) if fs_score["S5"] > fs_score["noS5"] + 0.002 else "noS5"   # S5 must earn its place
X = FSETS[FS]
log("feature set", fs_score, "->", FS)

# 2) components on val (early stopping) -> iterations + val predictions
comp, vpred = [], {}
for kind, nb in PLAN.items():
    for b in range(nb):
        m, it = fit(kind, bag(pool, 1000 * b + len(kind)), X, b, va=val)
        vpred[(kind, b)] = rank(predict(kind, m, val, X))
        comp.append({"kind": kind, "bag": b, "iters": int(it)})
        log(kind, b, "iters", it, "val AP", round(average_precision_score(val.y, vpred[(kind, b)]), 4))
        del m; gc.collect()
kv = {k: np.mean([vpred[(kk, b)] for (kk, b) in vpred if kk == k], axis=0) for k in PLAN}
rep["val"]["component_ap"] = {k: round(average_precision_score(val.y, v), 4) for k, v in kv.items()}
best_w, best_ap = None, -1
for w in itertools.product(np.arange(0, 1.01, 0.1), repeat=len(kv)):
    if abs(sum(w) - 1) > 1e-6:
        continue
    ap = average_precision_score(val.y, sum(wi * kv[k] for wi, k in zip(w, kv)))
    if ap > best_ap:
        best_w, best_ap = dict(zip(kv, [round(x, 2) for x in w])), ap
rep["val"]["blend_weights"] = best_w; rep["val"]["blend_ap"] = round(best_ap, 4)
log("blend weights", best_w, "val AP", round(best_ap, 4))
del val; gc.collect()

# 3) holdout T3, reported once: models trained on T1+T2 (train pool), as chosen above
hold = load(HOLD)
hp = {}
for c_ in comp:
    m, _ = fit(c_["kind"], bag(pool, 1000 * c_["bag"] + len(c_["kind"])), X, c_["bag"], iters=c_["iters"])
    hp.setdefault(c_["kind"], []).append(rank(predict(c_["kind"], m, hold, X))); del m; gc.collect()
hk = {k: np.mean(v, axis=0) for k, v in hp.items()}
blend = sum(best_w[k] * hk[k] for k in hk)
rep["holdout"]["rows"], rep["holdout"]["pos"] = int(len(hold)), int(hold.y.sum())
rep["holdout"]["component_ap"] = {k: round(average_precision_score(hold.y, v), 4) for k, v in hk.items()}
rep["holdout"]["blend_ap"] = round(average_precision_score(hold.y, blend), 4)
rep["holdout"]["blend_auc"] = round(roc_auc_score(hold.y, blend), 4)
rep["holdout"]["per_bank_ap"] = {b: round(average_precision_score(hold.y[hold.bank_id == b], blend[(hold.bank_id == b).values]), 4)
                                 for b in sorted(hold.bank_id.unique()) if hold.y[hold.bank_id == b].sum() > 0}
log("HOLDOUT T3", rep["holdout"])
hold[["account_id", "snap", "y", "bank_id"]].assign(ens=blend).to_parquet(f"{RES}/ens_holdout_preds.parquet", index=False)

# 4) final: refit on T1+T2+T3 pool, score T5/T6
pool = pd.concat([pool, hold[(hold.y == 1) | (pd.util.hash_pandas_object(hold.account_id, index=False) % 4 == 0).values]], ignore_index=True)
del hold; gc.collect()
final = []
for c_ in comp:
    m, _ = fit(c_["kind"], bag(pool, 7 + 1000 * c_["bag"] + len(c_["kind"])), X, c_["bag"], iters=int(c_["iters"] * 1.1))
    final.append((c_["kind"], m))
log("final models refit on T1+T2+T3", len(final))
import joblib
os.makedirs(f"{RES}/models", exist_ok=True)
for i, (kind, m) in enumerate(final):
    joblib.dump(m, f"{RES}/models/mule_{kind}_{i}.pkl")
joblib.dump({"features": X, "categorical": CATS, "cat_levels": cat_levels, "blend_weights": best_w, "feature_set": FS,
             "components": comp, "note": "rank-average each kind, then weight; see ens_train.py"}, f"{RES}/models/mule_meta.pkl")
log("saved", len(final), "model pkl files + meta")
del pool; gc.collect()
parts = []
for snap in ("T5", "T6"):
    d = load(f"s.snap = '{snap}'")
    pk = {}
    for kind, m in final:
        pk.setdefault(kind, []).append(rank(predict(kind, m, d, X)))
    sc = sum(best_w[k] * np.mean(v, axis=0) for k, v in pk.items())
    parts.append(pd.DataFrame({"account_id": d.account_id.values, "snap": snap, "ens": sc}))
    log("scored", snap, len(d)); del d; gc.collect()
sc = pd.concat(parts, ignore_index=True)
sc["ens_rank"] = sc.groupby("snap").ens.rank(pct=True)
sc.to_parquet(f"{RES}/ens_test_scores.parquet", index=False)

# 5) submission with the same tiers as score_win.py
scope = pd.read_csv(os.path.join(D1, "sample_submission_mule_accounts.csv"), usecols=["account_id"])
flags = pd.concat([pd.read_parquet(p) for p in glob.glob(os.path.join(D1, "labels_train", "mule_flags_*.parquet"))])
flags["t"] = pd.to_datetime(flags.flag_date)
known = flags[flags.t <= "2025-09-30"].groupby("account_id").t.max()
NEG = os.environ.get("FIH_NEG") or os.path.join(os.path.dirname(D1), "archive (7)", "payees", "negative_registry.parquet")
extra = pd.Series(dtype="datetime64[ns]")
if os.path.exists(NEG):
    neg = pd.read_parquet(NEG).dropna(subset=["account_id"])
    neg = neg[(neg.listed_ts <= "2025-09-30 23:59:59") & ~neg.account_id.isin(known.index)]
    extra = neg.groupby("account_id").listed_ts.max()
known_score = pd.concat([(0.95 + 0.05 * known.rank(pct=True)), (0.90 + 0.0499 * extra.rank(pct=True))]).rename("known_score")
agg = sc.groupby("account_id").ens_rank.mean().rename("model").reset_index()
s = scope.merge(agg, on="account_id", how="left").merge(known_score, left_on="account_id", right_index=True, how="left")
s["score"] = np.where(s.known_score.notna(), s.known_score, 0.9 * s.model.fillna(0.0) * (1 - 1e-9))
s[["account_id", "score"]].to_csv(f"{RES}/submission_ENS.csv", index=False)
rep["submission"] = {"rows": int(len(s)), "scope": int(len(scope)), "dups": int(s.account_id.duplicated().sum()),
                     "known_top": int(s.known_score.notna().sum()), "model_scored": int((s.known_score.isna() & s.model.notna()).sum()),
                     "no_row_score0": int((s.known_score.isna() & s.model.isna()).sum())}
rep["components"], rep["feature_set"] = comp, FS
json.dump(rep, open(f"{RES}/ens_report.json", "w"), indent=1, default=str)
log("ENS DONE", json.dumps(rep["submission"]), "| holdout AP", rep["holdout"]["blend_ap"])
