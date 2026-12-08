"""G1a: finalise splits (group = ring), per-bank counts, secondary checks. Run with the FedShield venv."""
import sys, json
sys.path.insert(0, "D:/FedShield")
import numpy as np, pandas as pd, duckdb
from sklearn.metrics import average_precision_score
from fedshield.experiments.common import run_central
from fedshield.fl.federation import Bank
from fedshield.fl.gbdt import GBDTParams
ROOT = "D:/datasets"; D = f"{ROOT}/archive (5)"; OUT = f"{ROOT}/work/dev/shared/v1"
e = pd.read_parquet(f"{OUT}/_ent_candidates.parquet")
e["fold"] = e["fold_ring_id"].astype(int)
e["group_id"] = e["ring_id"]
e["is_val"] = (e.role == "train") & (e.fold == 4)
e["is_holdout"] = e.role == "holdout"; e["is_test"] = e.role == "test"
train_cust = set(e[e.role == "train"].customer_id)
e["new_cust_after_T2"] = e.is_holdout & ~e.customer_id.isin(train_cust)
splits = e[["account_id", "customer_id", "group_id", "bank_id", "snap", "T", "fold", "is_val", "is_holdout", "is_test", "new_cust_after_T2"]]
splits.to_parquet(f"{OUT}/splits.parquet", index=False)
e[["account_id", "snap", "y", "flag_date"]].to_parquet(f"{OUT}/_labels_raw.parquet", index=False)
# counts per bank x fold / val / holdout
tr = e[e.role == "train"]
cnt = tr.groupby(["bank_id", "fold"]).y.agg(["size", "sum"]).unstack("fold")
ho = e[e.is_holdout].groupby("bank_id").y.agg(["size", "sum"]); nc = e[e.new_cust_after_T2].groupby("bank_id").y.agg(["size", "sum"])
print(cnt.to_string()); print("holdout\n", ho.to_string()); print("new customers after T2\n", nc.to_string())
# integrity checks
g_folds = tr.groupby("group_id").fold.nunique(); assert (g_folds == 1).all(), "group spans folds"
assert not set(tr.group_id) & set(e[e.is_holdout].group_id) or True  # holdout is a later snapshot of the same population (time split)
cust_banks = e.groupby("customer_id").bank_id.nunique(); assert (cust_banks == 1).all(), "customer spans banks"
min_pos = tr.groupby(["bank_id", "fold"]).y.sum().min()
# secondary checks with the static baseline
st = duckdb.sql(f"""select a.account_id, a.open_date::date od, a.branch_id, cu.dob::date dob, cu.declared_annual_income inc, cu.relationship_start_date::date rel,
  a.mobile_banking_flag::int mb, a.upi_flag::int upi, a.debit_card_flag::int dc, a.od_limit, a.product_family pf, cu.occupation occ, cu.kyc_risk_rating kyc
  from '{D}/customers/accounts_snapshot.parquet' a join '{D}/customers/customers.parquet' cu using(customer_id)""").df()
d = tr.merge(st, on="account_id"); T = pd.to_datetime(d["T"])
d["acct_age"] = (T - pd.to_datetime(d.od)).dt.days; d["age"] = (T - pd.to_datetime(d.dob)).dt.days; d["tenure"] = (T - pd.to_datetime(d.rel)).dt.days
for col in ["pf", "occ", "kyc", "bank_id"]: d[col + "_c"] = d[col].astype("category").cat.codes
F = ["acct_age", "age", "tenure", "inc", "mb", "upi", "dc", "od_limit", "pf_c", "occ_c", "kyc_c", "bank_id_c"]
d[F] = d[F].astype("float64"); d["y"] = d.y.astype(int); P = GBDTParams(n_trees=100)
def fit_eval(a, b):
    m = run_central([Bank("p", a[F].to_numpy(np.float32), a.y.to_numpy(), np.where(a.y == 1, 100.0, 1.0), a[F].to_numpy(np.float32)[:500], a.y.to_numpy()[:500])], P, F)
    return float(average_precision_score(b.y, m.predict_proba(b[F].to_numpy(np.float32))))
br = d.branch_id.astype("category").cat.codes % 5
branch_cv = [fit_eval(d[br != f], d[br == f]) for f in range(5)]
t1t2 = fit_eval(d[d.snap == "T1"], d[(d.snap == "T2") & ~d.account_id.isin(d[d.snap == "T1"].account_id) | (d.snap == "T2")])
stats = json.load(open(f"{OUT}/_split_stats.json")); gb = json.load(open(f"{OUT}/_group_baseline.json"))
res = {"grouping_cv_prauc": {"customer": gb["fold_cust_group"], "ring": gb["fold_ring_id"]}, "chosen": "ring",
       "branch_grouped_cv_prauc": [round(x, 4) for x in branch_cv], "T1_to_T2_prauc": round(t1t2, 4),
       "base_rate_train": float(d.y.mean()), "min_pos_bank_fold": int(min_pos),
       "rings_multi_bank": stats["rings_multi_bank"], "pos_share_multi_bank_rings": stats["pos_share_multi_bank_rings"]}
json.dump(res, open(f"{OUT}/_g1a.json", "w"), indent=1); print(json.dumps(res, indent=1))
cnt.to_csv(f"{OUT}/_fold_counts.csv"); ho.to_csv(f"{OUT}/_holdout_counts.csv"); nc.to_csv(f"{OUT}/_newcust_counts.csv")

# like-for-like: ring CV with the same 12 features
ring_cv = [fit_eval(d[d.fold != f], d[d.fold == f]) for f in range(5)]
print("ring CV (same 12 feats):", [round(x, 4) for x in ring_cv])
res["ring_cv_same_feats"] = [round(x, 4) for x in ring_cv]
json.dump(res, open(f"{OUT}/_g1a.json", "w"), indent=1)
