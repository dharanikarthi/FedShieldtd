"""Temporal check: train on T1 -> validate on T2, vs in-snapshot grouped CV on T1+T2 (same features, same model).
Optionally with per-snapshot rank normalisation of drifting features.  FedShield venv."""
import sys, json
sys.path.insert(0, "D:/FedShield")
import numpy as np, pandas as pd
from sklearn.metrics import average_precision_score
from fedshield.experiments.common import run_central
from fedshield.fl.federation import Bank
from fedshield.fl.gbdt import GBDTParams
OUT = "D:/datasets/work/dev/shared/v1"
f = pd.read_parquet(f"{OUT}/features.parquet"); sp = pd.read_parquet(f"{OUT}/splits.parquet"); lab = pd.read_parquet(f"{OUT}/labels.parquet")
fd = pd.read_csv(f"{OUT}/feature_dict.csv"); man = json.load(open(f"{OUT}/manifest.json"))
FEATS = [c for c in fd[(fd.scope == "local") & fd.headline].name if c in f.columns]
df = f.merge(sp[["account_id", "snap", "fold", "is_holdout", "is_test"]], on=["account_id", "snap"]).merge(lab[["account_id", "snap", "y"]], on=["account_id", "snap"])
df = df[~df.is_holdout & ~df.is_test].copy(); df["y"] = df.y.astype(int)
for c in FEATS:
    if not pd.api.types.is_numeric_dtype(df[c]): df[c] = df[c].astype("category").cat.codes
df[FEATS] = df[FEATS].astype("float64")
drift = list(man["adversarial"]["top_drift_without_clock"]) + list(man["adversarial"]["top_drift"])
drift = [c for c in dict.fromkeys(drift) if c in FEATS]
P = GBDTParams(n_trees=150); rng = np.random.RandomState(42)
def fit(a, F):
    keep = (a.y == 1) | (rng.rand(len(a)) < 0.1); a = a[keep]          # 1:10 sample, fixed weights
    X = a[F].to_numpy(np.float32); w = np.where(a.y == 1, 100.0, 10.0)
    return run_central([Bank("p", X, a.y.to_numpy(), w, X[:500], a.y.to_numpy()[:500])], P, F)
def ap(m, b, F): return float(average_precision_score(b.y, m.predict_proba(b[F].to_numpy(np.float32))))
def run(d, F):
    cv = [ap(fit(d[(d.fold != k) & (d.fold != 4)], F), d[d.fold == k], F) for k in range(4)]
    t1, t2 = d[d.snap == "T1"], d[d.snap == "T2"]
    tt = ap(fit(t1, F), t2, F)
    # in-snapshot reference with the same training size: CV within T2 only
    cv2 = [ap(fit(t2[(t2.fold != k) & (t2.fold != 4)], F), t2[t2.fold == k], F) for k in range(4)]
    return {"cv_T1T2_mean": float(np.mean(cv)), "cv_T1T2": [round(x, 4) for x in cv], "cv_T2only_mean": float(np.mean(cv2)),
            "T1_to_T2": tt, "drop_vs_cvT2_pct": round(100 * (1 - tt / np.mean(cv2)), 1)}
res = {"raw": run(df, FEATS)}
print("raw", res["raw"], flush=True)
rk = df.copy()
for c in drift: rk[c] = rk.groupby("snap")[c].rank(pct=True)
res["rank_normalised"] = run(rk, FEATS); res["rank_normalised_features"] = drift
print("rank", res["rank_normalised"], flush=True)
json.dump(res, open(f"{OUT}/_t1t2_check.json", "w"), indent=1)
