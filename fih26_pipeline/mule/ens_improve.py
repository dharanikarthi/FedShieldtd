"""Mule (D1 Task 1) improvement step, run after the baseline submission exists.

    python ens_improve.py SHARED_DIR RES_DIR D1_DIR

1) Search on the validation fold only (fold 4 of T1/T2; same splits as ens_train.py). The baseline blend picked
   LightGBM alone, so every candidate is a 3-bag LightGBM rank average:
     base     the submitted setting (25% negative pool, 60 negatives per mule per bag)
     fullneg  same setting, bags drawn from the full negative pool (more variety between bags)
     neg120   full pool, 120 negatives per mule per bag
     deep     63 leaves, 50 min rows, lr 0.02
     shallow  15 leaves, 200 min rows, lr 0.03, stronger L2
     extra    extremely randomised splits + path smoothing (more robust to drift)
2) Adopt the best candidate only if its val AP beats base by >= 0.003.
3) Safety check on the T3 holdout (5 bags trained on T1+T2): adopt only if T3 AP >= the submitted ensemble's T3 AP.
4) Refit on T1+T2+T3, score T5/T6, write submission_ENS_v2.csv with exactly the same tiers as ens_train.py.
Writes ens_improve_report.json; prints IMPROVE ADOPTED or IMPROVE KEPT BASELINE.
"""
import gc
import glob
import json
import os
import sys
import time

import duckdb
import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

SH, RES, D1 = sys.argv[1], sys.argv[2], sys.argv[3]
TH = int(os.environ.get("ENS_THREADS", "6"))
SMOKE = os.environ.get("IMPROVE_SMOKE") == "1"   # tiny end-to-end test: sampled rows, few rounds, output in RES/_smoke
OUTD = f"{RES}/_smoke" if SMOKE else RES
os.makedirs(OUTD, exist_ok=True)
MARGIN = -1.0 if SMOKE else 0.003
ROUNDS, ES = (30, 10) if SMOKE else (5000, 200)
t0 = time.time()


def log(*a):
    print(f"{round(time.time() - t0)}s |", *a, flush=True)


con = duckdb.connect(); con.execute(f"SET memory_limit='{os.environ.get('ENS_MEM', '5GB')}'; SET threads=4")
FEAT = f"read_parquet('{SH}/features.parquet')"
meta = joblib.load(f"{RES}/models/mule_meta.pkl")
X, CATS, cat_levels = meta["features"], meta["categorical"], meta["cat_levels"]
NUM = [c for c in X if c not in CATS]
base_rep = json.load(open(f"{RES}/ens_report.json"))
BASE_T3 = -1.0 if SMOKE else float(base_rep["holdout"]["blend_ap"])
log("features", len(X), "| submitted T3 AP", BASE_T3)


def load(where, neg_frac=1.0, seed=0):
    q = f"""select f.*, l.y, s.bank_id from {FEAT} f
        join read_parquet('{SH}/splits.parquet') s using(account_id, snap)
        left join read_parquet('{SH}/labels.parquet') l using(account_id, snap)
        where {where} and (coalesce(l.y, 0) = 1 or {neg_frac} >= 1 or (hash(f.account_id || f.snap || '{seed}') % 1000000) < {int(neg_frac * 1e6)})"""
    d = con.execute(q).df()
    for c in CATS:
        d[c] = pd.Categorical(d[c], categories=cat_levels[c])
    for c in NUM:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype("float32")
    return d[list(dict.fromkeys(["account_id", "snap", "y", "bank_id"] + X))]


TRAIN = "s.snap in ('T1','T2') and not s.is_val and l.y is not null"
full = load(TRAIN, neg_frac=0.05 if SMOKE else 1.0, seed=5)                                                     # every negative
h25 = (pd.util.hash_pandas_object(full.account_id + full.snap + "1", index=False) % 4 == 0).values
pools = {"p25": full[(full.y == 1).values | h25], "full": full}
val = load("s.snap in ('T1','T2') and s.is_val and l.y is not null", neg_frac=0.2 if SMOKE else 1.0, seed=6)
log("pool full", len(full), int(full.y.sum()), "| p25", len(pools["p25"]), "| val", len(val), int(val.y.sum()))

BASEP = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_child_samples=100, feature_fraction=0.6, bagging_fraction=0.8,
             bagging_freq=1, lambda_l2=10.0, cat_smooth=50, min_data_per_group=200, max_cat_to_onehot=8, verbose=-1, num_threads=TH)
CONF = {
    "base": dict(pool="p25", neg=60, p={}),
    "fullneg": dict(pool="full", neg=60, p={}),
    "neg120": dict(pool="full", neg=120, p={}),
    "deep": dict(pool="full", neg=60, p=dict(num_leaves=63, min_child_samples=50, learning_rate=0.02)),
    "shallow": dict(pool="full", neg=60, p=dict(num_leaves=15, min_child_samples=200, lambda_l2=20.0)),
    "extra": dict(pool="full", neg=60, p=dict(extra_trees=True, path_smooth=10.0)),
}
if SMOKE:
    CONF = {k: CONF[k] for k in ("base", "extra")}
rank = lambda v: pd.Series(v).rank(pct=True).values


def bag(d, neg, seed):
    pos = d[d.y == 1]; ng = d[d.y == 0]
    n = min(len(ng), neg * len(pos))
    return pd.concat([pos, ng.sample(n, random_state=seed)]).sample(frac=1, random_state=seed)


def fit(cfg, tr, seed, va=None, iters=None):
    p = {**BASEP, **cfg["p"], "seed": seed}
    cats = [c for c in CATS if c in X]
    dt = lgb.Dataset(tr[X], tr.y, categorical_feature=cats)
    if va is not None:
        m = lgb.train({**p, "metric": "average_precision"}, dt, ROUNDS, valid_sets=[lgb.Dataset(va[X], va.y, reference=dt)],
                      callbacks=[lgb.early_stopping(ES, verbose=False)])
        return m, m.best_iteration
    return lgb.train(p, dt, iters), iters


# 1) validation search (3 bags each, same bag seeds for every candidate)
rep = {"submitted_t3_ap": BASE_T3, "val": {}, "iters": {}}
vpreds = {}
for name, cfg in CONF.items():
    pv, its = np.zeros(len(val)), []
    for b in range(3):
        m, it = fit(cfg, bag(pools[cfg["pool"]], cfg["neg"], 1000 * b + 3), b, va=val)
        pv += rank(m.predict(val[X], num_iteration=it)); its.append(int(it)); del m; gc.collect()
    vpreds[name] = pv / 3
    rep["val"][name] = round(float(average_precision_score(val.y, vpreds[name])), 4); rep["iters"][name] = its
    log("val", name, rep["val"][name], "iters", its)
    json.dump(rep, open(f"{OUTD}/ens_improve_report.json", "w"), indent=1)
best = max(rep["val"], key=rep["val"].get)
# within-bank ranking as a post-processing option (reported; adopted only on the same margin)
wb = pd.Series(vpreds[best]).groupby(val.bank_id.values).rank(pct=True).values
rep["val"][f"{best}+within_bank_rank"] = round(float(average_precision_score(val.y, wb)), 4)
use_wb = rep["val"][f"{best}+within_bank_rank"] >= rep["val"][best] + max(MARGIN, 0.003)
gain = rep["val"][f"{best}+within_bank_rank" if use_wb else best] - rep["val"]["base"]
rep["best"], rep["within_bank"], rep["val_gain"] = best, bool(use_wb), round(float(gain), 4)
log("best", best, "| within-bank", use_wb, "| val gain over base", round(gain, 4))
del val; gc.collect()
if not SMOKE and ((best == "base" and not use_wb) or gain < MARGIN):
    rep["decision"] = "kept baseline (val gain < 0.003)"
    json.dump(rep, open(f"{OUTD}/ens_improve_report.json", "w"), indent=1)
    log("IMPROVE KEPT BASELINE", json.dumps(rep["val"])); sys.exit(0)

# 2) T3 safety check: 5 bags of the chosen setting trained on T1+T2
cfg = CONF[best]; IT = int(np.mean(rep["iters"][best]))
hold = load("s.snap = 'T3' and l.y is not null", neg_frac=0.1 if SMOKE else 1.0, seed=7)
hp = np.zeros(len(hold))
for b in range(5):
    m, _ = fit(cfg, bag(pools[cfg["pool"]], cfg["neg"], 1000 * b + 3), b, iters=IT)
    hp += rank(m.predict(hold[X])); del m; gc.collect()
hp /= 5
if use_wb:
    hp = pd.Series(hp).groupby(hold.bank_id.values).rank(pct=True).values
rep["t3"] = {"ap": round(float(average_precision_score(hold.y, hp)), 4), "auc": round(float(roc_auc_score(hold.y, hp)), 4)}
log("T3 check", rep["t3"], "vs submitted", BASE_T3)
if rep["t3"]["ap"] < BASE_T3:
    rep["decision"] = f"kept baseline (T3 AP {rep['t3']['ap']} < submitted {BASE_T3})"
    json.dump(rep, open(f"{OUTD}/ens_improve_report.json", "w"), indent=1)
    log("IMPROVE KEPT BASELINE", rep["decision"]); sys.exit(0)
hold[["account_id", "snap", "y", "bank_id"]].assign(ens=hp).to_parquet(f"{OUTD}/ens_v2_holdout_preds.parquet", index=False)

# 3) refit on T1+T2+T3 and score T5/T6 (T3 rows added as in ens_train.py: all mules + 1/4 of negatives, or all for full pools)
h3 = (hold.y == 1).values | ((pd.util.hash_pandas_object(hold.account_id, index=False) % 4 == 0).values if cfg["pool"] == "p25" else True)
pool = pd.concat([pools[cfg["pool"]], hold[h3]], ignore_index=True)
del hold, full, pools; gc.collect()
final = []
for b in range(5):
    m, _ = fit(cfg, bag(pool, cfg["neg"], 7 + 1000 * b), b, iters=int(IT * 1.1)); final.append(m)
del pool; gc.collect()
os.makedirs(f"{OUTD}/models_v2", exist_ok=True)
for i, m in enumerate(final):
    m.save_model(f"{OUTD}/models_v2/mule_lgb_v2_{i}.txt")
parts = []
for snap in ("T5", "T6"):
    d = load(f"s.snap = '{snap}'")
    sc = np.mean([rank(m.predict(d[X])) for m in final], axis=0)
    if use_wb:
        sc = pd.Series(sc).groupby(d.bank_id.values).rank(pct=True).values
    parts.append(pd.DataFrame({"account_id": d.account_id.values, "snap": snap, "ens": sc}))
    log("scored", snap, len(d)); del d; gc.collect()
sc = pd.concat(parts, ignore_index=True)
sc["ens_rank"] = sc.groupby("snap").ens.rank(pct=True)
sc.to_parquet(f"{OUTD}/ens_v2_test_scores.parquet", index=False)

# 4) submission: identical tiers to ens_train.py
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
assert len(s) == len(scope) and not s.account_id.duplicated().any() and s.score.notna().all()
s[["account_id", "score"]].to_csv(f"{OUTD}/submission_ENS_v2.csv", index=False)
rep["submission"] = {"rows": int(len(s)), "known_top": int(s.known_score.notna().sum()), "model_scored": int((s.known_score.isna() & s.model.notna()).sum())}
rep["decision"] = f"adopted {best}{' + within-bank rank' if use_wb else ''}: val +{rep['val_gain']}, T3 AP {rep['t3']['ap']} vs {BASE_T3}"
json.dump(rep, open(f"{OUTD}/ens_improve_report.json", "w"), indent=1)
log("IMPROVE ADOPTED", rep["decision"])
