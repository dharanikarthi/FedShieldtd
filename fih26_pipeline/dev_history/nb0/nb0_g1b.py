"""G1b: post-feature leakage scan, lien/alert lead time, as-of spot check, feature_dict, quick CV with/without event-history features.
Run with the FedShield venv."""
import sys, json, re
sys.path.insert(0, "D:/FedShield")
import numpy as np, pandas as pd, duckdb
from sklearn.metrics import roc_auc_score, average_precision_score
from fedshield.experiments.common import run_central
from fedshield.fl.federation import Bank
from fedshield.fl.gbdt import GBDTParams
ROOT = "D:/datasets"; D = f"{ROOT}/archive (5)"; OUT = f"{ROOT}/work/dev/shared/v1"
f = pd.read_parquet(f"{OUT}/features_raw.parquet")
sp = pd.read_parquet(f"{OUT}/splits.parquet"); lab = pd.read_parquet(f"{OUT}/_labels_raw.parquet")
df = f.merge(sp[["account_id", "snap", "fold", "is_val", "is_holdout", "is_test"]], on=["account_id", "snap"]).merge(lab[["account_id", "snap", "y"]], on=["account_id", "snap"])
cats = [c for c in f.columns if not pd.api.types.is_numeric_dtype(f[c]) and c not in ("account_id", "snap", "bank")]
for c in cats: df[c] = df[c].astype("category").cat.codes.astype(float)
df["bank_code"] = df.bank.astype("category").cat.codes.astype(float)
FEATS = [c for c in f.columns if c not in ("account_id", "snap", "bank")] + ["bank_code"]
df[FEATS] = df[FEATS].astype("float64")
tr = df[(df.fold >= 0) & ~df.is_holdout & ~df.is_test].copy(); tr["y"] = tr.y.astype(int)

# 1) single-feature AUC
rows = []
for c in FEATS:
    v = tr[c].fillna(-1e12)
    if v.nunique() < 2: rows.append((c, np.nan, tr[c].isna().mean())); continue
    a = roc_auc_score(tr.y, v); rows.append((c, max(a, 1 - a), tr[c].isna().mean()))
auc = pd.DataFrame(rows, columns=["feature", "auc", "null_rate"]).sort_values("auc", ascending=False)
auc.to_csv(f"{OUT}/_feature_auc.csv", index=False); print(auc.head(20).to_string())

# 2) lien/alert lead time before the flag (positives only)
pos = tr[tr.y == 1]
lead = {}
for col in ["days_since_lien", "days_since_alert"]:
    s = pos[col].dropna()
    lead[col] = {"pos_with_event_share": float(pos[col].notna().mean()), "neg_with_event_share": float(tr[tr.y == 0][col].notna().mean())}
c = duckdb.connect()
m = c.execute(f"select account_id, min(flag_date) fd from read_parquet('{D}/labels_train/mule_flags_*.parquet') group by 1").df()
L = c.execute(f"select account_id, marked_ts from '{D}/labels_train/liens.parquet'").df().merge(m, on="account_id")
L["gap"] = (pd.to_datetime(L.fd) - pd.to_datetime(L.marked_ts)).dt.days
A = c.execute(f"select account_id, alert_date from read_parquet('{D}/labels_train/alerts_*.parquet')").df().merge(m, on="account_id")
A["gap"] = (pd.to_datetime(A.fd) - pd.to_datetime(A.alert_date)).dt.days
for name, X in [("lien_to_flag_days", L), ("alert_to_flag_days", A)]:
    g = X[X.gap >= 0].groupby("account_id").gap.min()
    lead[name] = {"n_mules_with_prior_event": int(len(g)), "median": float(g.median()), "p25": float(g.quantile(.25)),
                  "share_within_7d": float((g <= 7).mean()), "share_within_30d": float((g <= 30).mean())}
print(json.dumps(lead, indent=1))

# 3) as-of spot check: recompute n_cr_180 / sum_dr_30 for 500 rows directly with a hard T filter
smp = tr.sample(500, random_state=1)[["account_id", "snap"]].merge(sp[["account_id", "snap", "T"]], on=["account_id", "snap"])
c.register("smp", smp)
chk = c.execute(f"""select s.account_id, s.snap,
  count(*) filter (where t.dc='C' and not t.is_system_entry and t.status_std='SUCCESS' and t.txn_ts >= s.T::timestamp - interval 180 day) n_cr_180_chk,
  coalesce(sum(t.amount) filter (where t.dc='D' and not t.is_system_entry and t.status_std='SUCCESS' and t.txn_ts >= s.T::timestamp - interval 30 day),0) sum_dr_30_chk,
  count(*) filter (where t.txn_ts >= s.T::timestamp) must_be_zero
  from smp s left join read_parquet('{D}/transactions/harmonised/*/*/*.parquet', hive_partitioning=true) t
    on t.account_id = s.account_id and t.txn_ts < s.T::timestamp group by all""").df().merge(f[["account_id", "snap", "n_cr_180", "sum_dr_30"]], on=["account_id", "snap"])
asof_ok = bool(((chk.n_cr_180 - chk.n_cr_180_chk).abs() < 1e-6).all() and ((chk.sum_dr_30 - chk.sum_dr_30_chk).abs() < 1e-3).all())
print("as-of spot check passes:", asof_ok, "mismatches:", int(((chk.n_cr_180 - chk.n_cr_180_chk).abs() > 0).sum()))

# 4) feature_dict with scope
def fam(c):
    rules = [("net_n_other", "network", "cross_bank", "network"), ("net_max_payee", "network", "cross_bank", "network"), ("net_mean_payee", "network", "cross_bank", "network"), ("prior_mule", "flag_history", "network_of_mules", "local"),
             ("n_alert", "event_history", "alerts", "local"), ("days_since_alert", "event_history", "alerts", "local"),
             ("lien", "event_history", "lea_liens", "local"), ("complaint", "event_history", "complaints", "local"),
             ("passthrough", "pass_through", "rapid_pass_through", "local"), ("ncp_", "fan_in_out", "fan_in_out", "local"),
             ("payee", "payee_graph", "fan_out", "local"), ("near_", "structuring", "structuring", "local"), ("round_", "round_amounts", "structuring", "local"),
             ("session", "digital", "account_takeover_or_remote", "local"), ("device", "digital", "device_sharing", "local"),
             ("mobile_change", "digital", "contact_change", "local"), ("new_acct", "new_account", "new_account_high_value", "local"),
             ("longest_gap", "dormancy", "dormant_reactivation", "local"), ("n_loans", "lending", "profile", "local"),
             ("n_fds", "lending", "profile", "local"), ("n_mandates", "lending", "profile", "local"), ("emi", "lending", "profile", "local"),
             ("_share", "behaviour_mix", "channel_profile", "local"), ("n_cr_", "volume", "volume_value", "local"),
             ("n_dr_", "volume", "volume_value", "local"), ("sum_", "volume", "volume_value", "local"), ("max_", "volume", "volume_value", "local")]
    for k, fm, ty, sc in rules:
        if k in c: return fm, ty, sc
    return "static", "profile", "local"
fd = pd.DataFrame([(c, *fam(c)) for c in FEATS], columns=["name", "family", "typology", "scope"])
fd["window"] = fd.name.str.extract(r"_(30|90|180)$")[0].fillna("as_of_T")
fd["local_variant"] = np.where(fd.scope == "network", fd.name.map({"net_max_payee_n_banks": "max_payee_own_payers",
                                "net_mean_payee_n_banks": "mean_payee_own_payers"}).fillna("none"), "")
fd.to_csv(f"{OUT}/feature_dict.csv", index=False)

# 5) quick CV: local-scope features, with vs without event-history (alerts/liens/complaints)
P = GBDTParams(n_trees=150)
loc = fd[fd.scope == "local"].name.tolist()
hist = fd[fd.family == "event_history"].name.tolist()
def cv(F):
    out = []
    for k in range(4):   # folds 0-3; fold 4 = val slice reserved
        a, b = tr[(tr.fold != k) & (tr.fold != 4)], tr[tr.fold == k]
        m = run_central([Bank("p", a[F].to_numpy(np.float32), a.y.to_numpy(), np.where(a.y == 1, 100.0, 1.0), a[F].to_numpy(np.float32)[:500], a.y.to_numpy()[:500])], P, F)
        out.append(average_precision_score(b.y, m.predict_proba(b[F].to_numpy(np.float32))))
    return [round(x, 4) for x in out]
res = {"local_all": cv(loc), "local_without_event_history": cv([x for x in loc if x not in hist]),
       "all_incl_network": cv(FEATS), "base_rate": float(tr.y.mean())}
print(json.dumps(res, indent=1))
json.dump({"lead": lead, "asof_ok": asof_ok, "cv": res, "top_auc": auc.head(15).to_dict("records")}, open(f"{OUT}/_g1b.json", "w"), indent=1, default=str)
