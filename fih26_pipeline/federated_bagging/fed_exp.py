"""Federated mule ensemble experiment (runs after the submission pipeline; does not touch FINAL).

    python fed_exp.py SHARED_DIR ENS_RES_DIR OUT_DIR [--fast]

Question: the pooled ensemble trains on all five banks' rows together. If each bank kept its data and only
models moved (federated bagging), how close do we get?

Setup (same data, splits, bags and model code as ens_train.py):
  train = T1+T2 minus val fold, val = fold 4 (early stopping), holdout = T3 (all metrics below).
  LOCAL      each bank trains the 9-model ensemble (LightGBM x5, CatBoost x2, XGBoost x2) on its own rows only,
             scores its own T3 accounts.
  FED-EQ     the five bank ensembles are shipped to the server (models only, no rows); every T3 account is scored
             by all five and the rank scores are averaged.
  FED-W      same, weighted by each bank's number of training mules (FedAvg-style weights).
  POOLED     the submission ensemble's own T3 predictions (ens_holdout_preds.parquet) = upper bound; a lossless
             federated histogram GBDT (gradient histograms summed on the server) reproduces pooled training.
Two feature views: 'all' (as submitted) and 'local' (the 5 cross-bank 'network' features removed, i.e. what a bank
can compute with no cross-bank matching).
"""
import gc
import json
import os
import sys
import time

import duckdb
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

SH, ENS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
FAST = "--fast" in sys.argv
os.makedirs(OUT, exist_ok=True)
TH = int(os.environ.get("FED_THREADS", "6"))
t0 = time.time()


def log(*a):
    print(f"{round(time.time() - t0)}s |", *a, flush=True)


BANKS = {"BNK_1HVW7FN4W8": "Sahyadri", "BNK_39NSYXAQ6V": "Meridian", "BNK_3KC40AK69X": "Unnati",
         "BNK_0D317PCJEW": "Deccan", "BNK_1DKTCR5W5B": "Swift"}
NETWORK = ["net_n_other_banks_pan", "net_n_other_banks_aadhaar", "net_n_other_banks_mobile",
           "net_max_payee_n_banks", "net_mean_payee_n_banks"]

con = duckdb.connect()
con.execute(f"SET memory_limit='{os.environ.get('FED_MEM', '6GB')}'; SET threads={TH}")
FEAT = f"read_parquet('{SH}/features.parquet')"
meta = joblib.load(f"{ENS}/models/mule_meta.pkl")
X_ALL, CATS, cat_levels, W = meta["features"], meta["categorical"], meta["cat_levels"], meta["blend_weights"]
NUM = [c for c in X_ALL if c not in CATS]
FVIEWS = {"all": X_ALL, "local": [c for c in X_ALL if c not in NETWORK]}
log("features", len(X_ALL), "| local view", len(FVIEWS["local"]), "| blend weights", W)


def load(where, neg_frac=1.0, seed=0):
    q = f"""select f.*, l.y, s.bank_id, s.is_val, s.is_holdout from {FEAT} f
        join read_parquet('{SH}/splits.parquet') s using(account_id, snap)
        left join read_parquet('{SH}/labels.parquet') l using(account_id, snap)
        where {where} and (coalesce(l.y, 0) = 1 or {neg_frac} >= 1 or (hash(f.account_id || f.snap || '{seed}') % 1000000) < {int(neg_frac * 1e6)})"""
    d = con.execute(q).df()
    for c in CATS:
        d[c] = pd.Categorical(d[c], categories=cat_levels[c])
    for c in NUM:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype("float32")
    keep = list(dict.fromkeys(["account_id", "snap", "y", "bank_id"] + X_ALL))
    return d[keep]


# identical splits to ens_train.py
pool = load("s.snap in ('T1','T2') and not s.is_val and l.y is not null", neg_frac=0.25 if not FAST else 0.05, seed=1)
val = load("s.snap in ('T1','T2') and s.is_val and l.y is not null", neg_frac=0.2 if FAST else 1.0, seed=6)
hold = load("s.snap = 'T3' and l.y is not null", neg_frac=0.1 if FAST else 1.0, seed=7)
log("pool", len(pool), int(pool.y.sum()), "| val", len(val), int(val.y.sum()), "| holdout", len(hold), int(hold.y.sum()))

import catboost as cb
import lightgbm as lgb
import xgboost as xgb

cbcat = lambda x: np.where(x.isna(), "NA", x.astype(object)).astype(str)
NEG_PER_BAG = 60
PLAN = {"lgb": 5, "cb": 2, "xgb": 2} if not FAST else {"lgb": 1, "cb": 1, "xgb": 1}
PLAN = {k: n for k, n in PLAN.items() if float(W.get(k, 0)) > 0}   # same components as the submitted blend (weight-0 kinds add nothing)
W = {k: float(v) for k, v in W.items()}


def bag(d, seed):
    pos = d[d.y == 1]; neg = d[d.y == 0]
    n = min(len(neg), NEG_PER_BAG * len(pos))
    return pd.concat([pos, neg.sample(n, random_state=seed)]).sample(frac=1, random_state=seed)


def xgb_frame(d, X, labelled=True):
    return xgb.DMatrix(d[X], label=d.y if labelled else None, enable_categorical=True, nthread=TH)


def fit(kind, tr, X, seed, va):
    """early stopping on the bank's own validation fold when it has mules, else a fixed budget."""
    cats = [c for c in CATS if c in X]
    es = va is not None and va.y.sum() >= 5
    if kind == "lgb":
        p = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_child_samples=100, feature_fraction=0.6, bagging_fraction=0.8,
                 bagging_freq=1, lambda_l2=10.0, cat_smooth=50, min_data_per_group=200, max_cat_to_onehot=8, verbose=-1, num_threads=TH, seed=seed)
        dt = lgb.Dataset(tr[X], tr.y, categorical_feature=cats)
        if es:
            return lgb.train({**p, "metric": "average_precision"}, dt, 30 if FAST else 4000, valid_sets=[lgb.Dataset(va[X], va.y, reference=dt)],
                             callbacks=[lgb.early_stopping(10 if FAST else 200, verbose=False)])
        return lgb.train(p, dt, 400)
    if kind == "cb":
        p = dict(loss_function="Logloss", learning_rate=0.05, depth=6, l2_leaf_reg=10, random_seed=seed, thread_count=TH, verbose=0,
                 one_hot_max_size=8, border_count=128)
        trp = cb.Pool(tr[X].assign(**{c: cbcat(tr[c]) for c in cats}), tr.y, cat_features=cats)
        if es:
            m = cb.CatBoostClassifier(**p, iterations=30 if FAST else 4000, eval_metric="PRAUC", od_type="Iter", od_wait=10 if FAST else 200, use_best_model=True)
            m.fit(trp, eval_set=cb.Pool(va[X].assign(**{c: cbcat(va[c]) for c in cats}), va.y, cat_features=cats))
            return m
        m = cb.CatBoostClassifier(**p, iterations=400); m.fit(trp); return m
    p = dict(objective="binary:logistic", eta=0.03, max_depth=6, min_child_weight=5, subsample=0.8, colsample_bytree=0.6, reg_lambda=10,
             tree_method="hist", max_cat_to_onehot=8, nthread=TH, seed=seed, eval_metric="aucpr")
    if es:
        return xgb.train(p, xgb_frame(tr, X), 30 if FAST else 4000, evals=[(xgb_frame(va, X), "va")], early_stopping_rounds=10 if FAST else 200, verbose_eval=False)
    return xgb.train(p, xgb_frame(tr, X), 400)


def predict(kind, m, d, X):
    if kind == "lgb":
        return m.predict(d[X], num_iteration=m.best_iteration or None)
    if kind == "cb":
        cats = [c for c in CATS if c in X]
        return m.predict_proba(d[X].assign(**{c: cbcat(d[c]) for c in cats}))[:, 1]
    bi = getattr(m, "best_iteration", None)
    return m.predict(xgb_frame(d, X, labelled=False), iteration_range=(0, bi + 1) if bi is not None else (0, 0))


rank = lambda v: pd.Series(v).rank(pct=True).values


def metrics(y, s):
    y = np.asarray(y); s = np.asarray(s)
    if y.sum() == 0 or y.sum() == len(y):
        return None
    p, r, _ = precision_recall_curve(y, s)
    f = 2 * p * r / np.maximum(p + r, 1e-12); i = int(np.nanargmax(f))
    k = max(1, int(round(0.01 * len(s))))
    top = np.argsort(-s)[:k]
    return {"ap": round(float(average_precision_score(y, s)), 4), "auc": round(float(roc_auc_score(y, s)), 4),
            "precision": round(float(p[i]), 3), "recall": round(float(r[i]), 3), "f1": round(float(f[i]), 3),
            "top1pct_recall": round(float(y[top].sum() / y.sum()), 3), "rows": int(len(y)), "mules": int(y.sum())}


hb = hold.bank_id.values
res = {"setup": {"plan": PLAN, "neg_per_bag": NEG_PER_BAG, "blend_weights": W, "network_features": NETWORK,
                 "holdout_rows": int(len(hold)), "holdout_mules": int(hold.y.sum())}, "train_mules": {}, "views": {}}
for b in BANKS:
    res["train_mules"][BANKS[b]] = int(pool.y[pool.bank_id == b].sum())

for view, X in FVIEWS.items():
    bank_scores = {}   # bank -> rank score for every T3 row (its ensemble applied to all banks' accounts)
    for b, name in BANKS.items():
        tr, va = pool[pool.bank_id == b], val[val.bank_id == b]
        per_kind = {}
        for kind, nb in PLAN.items():
            for i in range(nb):
                m = fit(kind, bag(tr, 1000 * i + len(kind)), X, i, va)
                per_kind.setdefault(kind, []).append(rank(predict(kind, m, hold, X)))
                del m; gc.collect()
        bank_scores[b] = rank(sum(W.get(k, 0) * np.mean(v, axis=0) for k, v in per_kind.items()))
        log(view, name, "trained on", len(tr), "rows,", int(tr.y.sum()), "mules | own-T3 AP",
            (metrics(hold.y.values[hb == b], bank_scores[b][hb == b]) or {}).get("ap"))
    # LOCAL: each bank scores only its own accounts; within-bank ranks are concatenated for the overall view
    local = np.zeros(len(hold))
    for b in BANKS:
        local[hb == b] = rank(bank_scores[b][hb == b])
    wts = np.array([max(res["train_mules"][BANKS[b]], 1) for b in BANKS], dtype=float)
    fed_eq = np.mean([bank_scores[b] for b in BANKS], axis=0)
    fed_w = np.average(np.vstack([bank_scores[b] for b in BANKS]), axis=0, weights=wts)
    systems = {"local": local, "fed_equal": fed_eq, "fed_weighted": fed_w}
    out = {}
    for sname, s in systems.items():
        out[sname] = {"overall": metrics(hold.y.values, s),
                      "per_bank": {BANKS[b]: metrics(hold.y.values[hb == b], s[hb == b]) for b in BANKS}}
    res["views"][view] = out
    log(view, {k: v["overall"]["ap"] for k, v in out.items()})
    hold[["account_id", "snap", "bank_id", "y"]].assign(**{f"{k}_{view}": v for k, v in systems.items()}).to_parquet(
        f"{OUT}/fed_holdout_preds_{view}.parquet", index=False)
    json.dump(res, open(f"{OUT}/fed_report.json", "w"), indent=1)

# POOLED reference = the submission ensemble's T3 predictions (all features)
pp = f"{ENS}/ens_holdout_preds.parquet"
if os.path.exists(pp):
    ph = hold[["account_id", "snap", "bank_id", "y"]].merge(pd.read_parquet(pp, columns=["account_id", "snap", "ens"]), on=["account_id", "snap"], how="left")
    s = ph.ens.fillna(0).values
    res["pooled"] = {"overall": metrics(ph.y.values, s),
                     "per_bank": {BANKS[b]: metrics(ph.y.values[ph.bank_id.values == b], s[ph.bank_id.values == b]) for b in BANKS},
                     "matched_rows": int(ph.ens.notna().sum())}
json.dump(res, open(f"{OUT}/fed_report.json", "w"), indent=1)

# readable table
L = ["# Federated mule ensemble: T3 holdout (never trained on)", "",
     f"Holdout: {res['setup']['holdout_rows']:,} accounts, {res['setup']['holdout_mules']:,} mules. Training mules per bank: "
     + ", ".join(f"{k} {v:,}" for k, v in res["train_mules"].items()), "",
     "| System | Features | AP | ROC AUC | P | R | F1 | Top 1% recall |", "|---|---|---|---|---|---|---|---|"]
rows = [(f"Local only ({s})", v, res["views"][v][s]["overall"]) for v in FVIEWS for s in ("local", "fed_equal", "fed_weighted")]
if "pooled" in res:
    rows.append(("Pooled ensemble (submitted)", "all", res["pooled"]["overall"]))
for name, v, m in rows:
    name = name.replace("Local only (local)", "Local (each bank alone)").replace("Local only (fed_equal)", "Federated bagging, equal").replace(
        "Local only (fed_weighted)", "Federated bagging, mule-weighted")
    L.append(f"| {name} | {v} | {m['ap']} | {m['auc']} | {m['precision']} | {m['recall']} | {m['f1']} | {m['top1pct_recall']} |")
L += ["", "Per-bank AP (features: all)", "", "| Bank | Local | Fed equal | Fed weighted | Pooled |", "|---|---|---|---|---|"]
for name in BANKS.values():
    g = lambda d: (d or {}).get("ap")
    a = res["views"]["all"]
    L.append(f"| {name} | {g(a['local']['per_bank'][name])} | {g(a['fed_equal']['per_bank'][name])} | {g(a['fed_weighted']['per_bank'][name])} | "
             f"{g(res.get('pooled', {}).get('per_bank', {}).get(name))} |")
open(f"{OUT}/fed_results.md", "w", encoding="utf-8").write("\n".join(L) + "\n")
log("FED EXP DONE", json.dumps({v: {k: x["overall"]["ap"] for k, x in res["views"][v].items()} for v in FVIEWS}),
    "| pooled", res.get("pooled", {}).get("overall", {}).get("ap"))
