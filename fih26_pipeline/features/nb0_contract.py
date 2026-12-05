"""NB0 step 10: contract files + checks. Dev (D5) or full.  Run with the FedShield venv (needs sklearn, lightgbm optional).
python -I nb0_contract.py [--full]"""
import sys, os, json, hashlib, time, glob, subprocess
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score

FULL = "--full" in sys.argv
ROOT = os.environ.get("FIH_ROOT", "D:/datasets"); KAGGLE = os.path.exists("/kaggle/input")
OUT = "/kaggle/working/shared/v1" if KAGGLE else f"{ROOT}/work/{'full' if FULL else 'dev'}/shared/v1"
OUT = os.environ.get("FIH_OUT") or OUT
FEATURE_VERSION = "v1"; SEED = 42
NEG_RATIO = {"final": 10, "dev": 50}
W_POS = 100.0
t0 = time.time(); checks = {}

f = pd.read_parquet(f"{OUT}/features_raw.parquet")
f = f.drop(columns=[c for c in ['ts_precision', 'days_since_kyc_update'] if c in f.columns])   # post-snapshot leak (window mode)
if os.path.exists(f'{OUT}/s5_features.parquet'):   # S5, time-gated (window mode)
    _s5 = pd.read_parquet(f'{OUT}/s5_features.parquet'); f = f.merge(_s5, on=['account_id', 'snap'], how='left')
    for _c in [c for c in _s5.columns if c.startswith('s5_') and c != 's5_days_since_scam_credit']: f[_c] = f[_c].fillna(0)
sp = pd.read_parquet(f"{OUT}/splits.parquet")
lab = pd.read_parquet(f"{OUT}/_labels_raw.parquet")
key = ["account_id", "snap"]

# ---------- labels ----------
L = sp[key + ["bank_id", "fold", "is_val", "is_holdout", "is_test"]].merge(lab[key + ["y", "flag_date"]], on=key, how="left")
lab_rows = L[~L.is_test]
checks["y_binary_no_nulls_eligible"] = bool(lab_rows.y.notna().all() and set(lab_rows.y.unique()) <= {0, 1})
checks["test_y_null"] = bool(L[L.is_test].y.isna().all())
L["y"] = L.y.astype("float64")
L["sample_weight"] = np.where(L.y == 1, W_POS, 1.0)            # unsampled rows: pos 100 / neg 1 (val, holdout)

# ---------- suspect labels (regenerated after the label fix) ----------
F = f.set_index(key)
J = L.join(F[["n_cr_90", "n_dr_90", "days_since_last_txn", "passthrough_48h_share", "ncp_in_180", "recent_vs_base_amt", "turnover_to_income"]], on=key)
tr = J[~J.is_holdout & ~J.is_test].copy()
sus = []
p = tr[tr.y == 1]
sus.append(p[(p.n_cr_90 + p.n_dr_90) < 3].assign(reason="positive with <3 txns in 90d before T"))
gap = (pd.to_datetime(p.flag_date) - pd.to_datetime(p.snap.map({"T1": "2024-09-30", "T2": "2024-11-30"}))).dt.days
sus.append(p[(gap > 150) & (p.days_since_last_txn > 30)].assign(reason="positive flagged >150d after T and inactive in last 30d before T"))
n = tr[tr.y == 0]
typ = ["passthrough_48h_share", "ncp_in_180", "recent_vs_base_amt", "turnover_to_income"]
top = sum((n[c] >= tr[c].quantile(0.999)).astype(int) for c in typ)
sus.append(n[top >= 3].assign(reason="negative in top 0.1% on >=3 typologies"))
S = pd.concat(sus)[key + ["bank_id", "y", "reason"]]
S.to_csv(f"{OUT}/suspect_labels.csv", index=False)
L["suspect_label"] = L.set_index(key).index.isin(S.set_index(key).index)

# ---------- has_sessions: behaviour or bank mix ----------
Fh = tr.join(F[["has_sessions"]], on=key)
hs = {"overall": float(roc_auc_score(Fh.y, Fh.has_sessions))}
for b, g in Fh.groupby("bank_id"):
    if g.has_sessions.nunique() > 1 and g.y.nunique() > 1:
        hs[b] = {"auc": float(roc_auc_score(g.y, g.has_sessions)), "pos_rate_with": float(g[g.has_sessions == 1].y.mean()),
                 "pos_rate_without": float(g[g.has_sessions == 0].y.mean()), "share_with": float(g.has_sessions.mean())}
    else:
        hs[b] = {"auc": None, "note": "no session data at this bank"}

# ---------- features.parquet (label-free) ----------
feat = f.copy()
forbidden = {"y", "fold", "is_val", "is_holdout", "is_test", "flag_date", "sample_weight", "suspect_label"}
checks["no_label_or_fold_columns"] = not (forbidden & set(feat.columns))
checks["one_row_per_entity"] = bool(not feat.duplicated(key).any())
checks["splits_cover_features"] = bool(len(feat.merge(sp[key], on=key)) == len(feat) == len(sp))
fd = pd.read_csv(f"{OUT}/feature_dict.csv")
fd = fd[~fd.name.isin(['bank_code', 'ts_precision'])]   # bank-identity features out (window mode)
fd = pd.concat([fd, pd.DataFrame([{'name': c, 'family': 's5_scam_artefacts', 'typology': 'scam_receiver', 'scope': 'local', 'window': 'as_of_T-92d', 'local_variant': None, 'headline': False} for c in f.columns if c.startswith('s5_') and c not in set(fd.name)])], ignore_index=True)
# lien features get their own family (headline excludes them; G1b decision)
lien_cols = [c for c in fd.name if "lien" in c or c.startswith("s5_")]
fd.loc[fd.name.isin([c for c in lien_cols if "lien" in c]), ["family", "typology"]] = ["lien_history", "lea_freeze_process"]
fd["headline"] = ~fd.name.isin(lien_cols)
fd.to_csv(f"{OUT}/feature_dict.csv", index=False)
checks["every_feature_has_scope"] = bool(set(fd.name) - {"bank_code"} <= set(fd.name) and fd.scope.notna().all()
                                         and set(c for c in feat.columns if c not in ("account_id", "snap", "bank")) <= set(fd.name))
feat.to_parquet(f"{OUT}/features.parquet", index=False)

# ---------- split checks ----------
trs = sp[(sp.fold >= 0)]
checks["group_single_fold"] = bool((trs.groupby("group_id").fold.nunique() == 1).all())
checks["customer_single_bank"] = bool((sp.groupby("customer_id").bank_id.nunique() == 1).all())
pf = L[~L.is_holdout & ~L.is_test].groupby(["bank_id", "fold"]).y.sum().unstack()
ho = L[L.is_holdout].groupby("bank_id").y.sum()
warn_fold = bool((pf > 0).all().all())
warn_val = bool((pf[4] > 0).all())
checks["positives_every_bank_holdout"] = bool((ho > 0).all())
pf.to_csv(f"{OUT}/positives_per_fold.csv")

# ---------- train sample (shared, seeded; fixed weights) ----------
rng = np.random.RandomState(SEED)
trn = L[(L.fold >= 0) & (L.fold != 4) & ~L.is_holdout & ~L.is_test]
samples = {}
for tag, r in NEG_RATIO.items():
    # keep each negative with prob = 1/r  ->  kept negatives weight r ; positives weight 100
    keep = (trn.y == 1) | (rng.rand(len(trn)) < 1.0 / r)
    s = trn[keep][key + ["bank_id", "y"]].copy()
    s["w"] = np.where(s.y == 1, W_POS, float(r))
    s.to_parquet(f"{OUT}/train_sample_{tag}.parquet", index=False)
    samples[tag] = {"rows": int(len(s)), "pos": int(s.y.sum()), "neg_kept": int((s.y == 0).sum())}
L[key + ["bank_id", "y", "sample_weight", "suspect_label"]].to_parquet(f"{OUT}/labels.parquet", index=False)

# ---------- adversarial validation (train vs holdout; regenerated after the fix) ----------
try:
    import lightgbm as lgb
    X = feat.merge(sp[key + ["fold", "is_holdout", "is_test"]], on=key)
    X = X[~X.is_test]
    cols = [c for c in feat.columns if c not in ("account_id", "snap", "bank") and pd.api.types.is_numeric_dtype(feat[c])]
    Xs = X.sample(min(200000, len(X)), random_state=SEED)
    yy = Xs.is_holdout.astype(int).values; idx = np.arange(len(Xs)) % 2 == 0
    m = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=31, verbose=-1).fit(Xs[cols][idx], yy[idx])
    adv_auc = float(roc_auc_score(yy[~idx], m.predict_proba(Xs[cols][~idx])[:, 1]))
    imp = pd.Series(m.booster_.feature_importance("gain"), index=cols).sort_values(ascending=False).head(10)
    clock = [x for x in cols if x in ("acct_age_days", "tenure_days", "days_since_kyc_update", "cust_age_years", "days_since_last_binding",
             "days_since_mobile_change", "days_since_alert", "days_since_lien")]
    c2 = [x for x in cols if x not in clock]
    m2 = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=31, verbose=-1).fit(Xs[c2][idx], yy[idx])
    adv_nc = float(roc_auc_score(yy[~idx], m2.predict_proba(Xs[c2][~idx])[:, 1]))
    imp2 = pd.Series(m2.booster_.feature_importance("gain"), index=c2).sort_values(ascending=False).head(10)
    adv = {"auc": adv_auc, "top_drift": imp.round(1).to_dict(), "auc_without_clock_features": adv_nc,
           "top_drift_without_clock": imp2.round(1).to_dict(), "clock_features": clock}
except ImportError:
    adv = {"auc": None, "note": "lightgbm not installed"}

# ---------- manifest ----------
def h(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
files = ["features.parquet", "splits.parquet", "labels.parquet", "feature_dict.csv", "train_sample_final.parquet", "train_sample_dev.parquet",
         "leakage_log.csv", "suspect_labels.csv", "data_card.md"]
code_hash = hashlib.sha256(b"".join(open(p, "rb").read() for p in sorted(glob.glob(os.path.join(os.path.dirname(__file__), "*.py"))))).hexdigest()[:16]
holdout_ids = sp[sp.is_holdout].sort_values(key)[key].astype(str).agg("|".join, axis=1)
val_ids = sp[sp.is_val].sort_values(key)[key].astype(str).agg("|".join, axis=1)
man = {"feature_version": FEATURE_VERSION, "mode": "full" if FULL else "dev(D5)", "created": time.strftime("%Y-%m-%d %H:%M:%S"),
       "rows": {"features": int(len(feat)), "train": int(len(trn)), "val": int(sp.is_val.sum()), "holdout": int(sp.is_holdout.sum()), "test": int(sp.is_test.sum())},
       "n_features": int(len(feat.columns) - 3), "files": {p: h(f"{OUT}/{p}") for p in files if os.path.exists(f"{OUT}/{p}")},
       "holdout_hash": hashlib.sha256("\n".join(holdout_ids).encode()).hexdigest()[:16],
       "val_hash": hashlib.sha256("\n".join(val_ids).encode()).hexdigest()[:16], "code_hash": code_hash,
       "settings": {"K": 5, "val_fold": 4, "group": "ring", "label_horizon_months": 6, "w_pos": W_POS, "neg_ratio": NEG_RATIO, "seed": SEED},
       "checks": checks, "samples": samples, "has_sessions_auc": hs, "adversarial": adv, "suspect_labels": S.reason.value_counts().to_dict(),
       "runtime_s": round(time.time() - t0)}
json.dump(man, open(f"{OUT}/manifest.json", "w"), indent=1, default=str)
print(json.dumps({k: man[k] for k in ["rows", "checks", "samples", "has_sessions_auc", "adversarial", "suspect_labels"]}, indent=1, default=str))
assert all(checks.values()), f"CONTRACT CHECK FAILED: {[k for k, v in checks.items() if not v]}"
print("CONTRACT OK")
