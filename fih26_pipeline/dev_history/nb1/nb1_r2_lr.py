"""NB1 R2 (pooled, local + network/cross-bank features) and a logistic-regression baseline (pooled, local features).
Same contract, sample, shared edges, thresholds and metric schema as nb1_r1.py.  python -I nb1_r2_lr.py [shared_dir]  (FedShield venv)"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from fs_common import *
from fedshield.experiments.common import run_central
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

SHARED = sys.argv[1] if len(sys.argv) > 1 else "D:/datasets/work/dev/shared/v1"
OUTD = SHARED.replace("shared/v1", "nb1"); os.makedirs(OUTD, exist_ok=True)
SAMPLE = "dev" if "/dev/" in SHARED else "final"
cfg, P = load_config()
df, fd, man = load_contract(SHARED, sample=SAMPLE)
VER = man["feature_version"]; rows, preds = [], []
log = {"holdout_hash": man["holdout_hash"], "val_hash": man["val_hash"], "sample": SAMPLE, "holdout_looks": []}
va, ho = df[df.is_val], df[df.is_holdout]

def evaluate(name, scope, pva, pho):
    log["holdout_looks"].append(name)
    thr_g = pick_threshold(pva, va.y.to_numpy(int))
    thr_b = {b: pick_threshold(pva[(va.bank == b).to_numpy()], va.y.to_numpy(int)[(va.bank == b).to_numpy()]) for b in sorted(df.bank.unique())}
    rows.extend(metric_rows(name, "pooled", scope, VER, "holdout", "ALL", ho.y.to_numpy(int), pho, thr_g))
    for b in sorted(df.bank.unique()):
        m = (ho.bank == b).to_numpy()
        rows.extend(metric_rows(name, "pooled", scope, VER, "holdout", BANK_NAME[b], ho.y.to_numpy(int)[m], pho[m], thr_b[b]))
    nc = ho.new_cust_after_T2.to_numpy()
    rows.extend(metric_rows(name, "pooled", scope, VER, "holdout_new_cust_after_T2", "ALL", ho.y.to_numpy(int)[nc], pho[nc], thr_g))
    preds.append(pd.DataFrame({"account_id": ho.account_id, "snap": ho.snap, "bank": ho.bank, "y": ho.y, "p": pho, "model": name, "split": "holdout"}))
    preds.append(pd.DataFrame({"account_id": va.account_id, "snap": va.snap, "bank": va.bank, "y": va.y, "p": pva, "model": name, "split": "val"}))
    json.dump({"global": thr_g, "per_bank": thr_b}, open(f"{OUTD}/threshold_{name}.json", "w"), indent=1)

# R2: pooled GBDT with local + network features
feats = feature_list(fd, df, "network", headline=True); t0 = time.time()
banks = make_banks(df, feats); E = shared_edges(banks, P.n_bins)
m = run_central(banks, P, feats, edges=E)
log["R2"] = {"n_features": len(feats), "fit_s": round(time.time() - t0, 1)}
evaluate("R2", "network", m.predict_proba(va[feats].to_numpy(np.float32)), m.predict_proba(ho[feats].to_numpy(np.float32)))
if hasattr(m, "feature_gain"):
    pd.Series(m.feature_gain(), index=feats).sort_values(ascending=False).to_csv(f"{OUTD}/feature_importance_R2.csv", header=["gain"])
print("R2 done", log["R2"], flush=True)

# LR baseline: pooled, local headline features; median-impute + missing flags fitted on training rows; signed log1p; same fixed weights
feats = feature_list(fd, df, "local", headline=True); t0 = time.time()
tr = df[df.in_sample]
med = tr[feats].median()
def prep(d):
    X = d[feats].astype("float64"); miss = X.isna().astype("float64").add_suffix("_na")
    X = X.fillna(med).fillna(0); X = np.sign(X) * np.log1p(np.abs(X))
    return pd.concat([X, miss[[c + "_na" for c in feats if tr[c].isna().any()]]], axis=1).to_numpy()
sc = StandardScaler().fit(prep(tr))
lr = LogisticRegression(C=0.1, max_iter=2000).fit(sc.transform(prep(tr)), tr.y.to_numpy(int), sample_weight=tr.w.to_numpy(float))
log["LR"] = {"n_features": len(feats), "fit_s": round(time.time() - t0, 1)}
evaluate("LR", "local", lr.predict_proba(sc.transform(prep(va)))[:, 1], lr.predict_proba(sc.transform(prep(ho)))[:, 1])
print("LR done", log["LR"], flush=True)

met = pd.DataFrame(rows); met.to_json(f"{OUTD}/metrics_nb1_r2_lr.json", orient="records", indent=1)
pd.concat(preds).to_parquet(f"{OUTD}/predictions_R2_LR.parquet", index=False)
json.dump(log, open(f"{OUTD}/run_log_R2_LR.json", "w"), indent=1)
r1 = pd.read_json(f"{OUTD}/metrics_nb1.json")
allm = pd.concat([r1[r1.model == "R1"], met])
show = allm[allm.metric.isin(["auprc", "auprc_ci_lo", "auprc_ci_hi", "recall_at_5pct"]) & (allm.split != "val")]
print(show.pivot_table(index=["split", "bank"], columns=["metric", "model"], values="value").round(4).to_string())
