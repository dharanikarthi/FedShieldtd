"""Single-feature AUC of raw account/customer columns on training snapshots (pre-feature leakage scan)."""
import pandas as pd, numpy as np, duckdb
from sklearn.metrics import roc_auc_score
D = "D:/datasets/archive (5)"; OUT = "D:/datasets/work/dev/shared/v1"
e = pd.read_parquet(f"{OUT}/_ent_candidates.parquet"); t = e[e.role == "train"]
print("train y nulls", int(t.y.isna().sum()), "pos", int(t.y.sum()), "rows", len(t))
a = duckdb.sql(f"select * exclude(snapshot_date) from '{D}/customers/accounts_snapshot.parquet'").df()
cu = duckdb.sql(f"select * from '{D}/customers/customers.parquet'").df()
d = t.merge(a.drop(columns=["customer_id", "bank_id"]), on="account_id").merge(cu.drop(columns=["bank_id"]), on="customer_id")
y = d.y.astype(int); out = []
skip = {"y", "snap", "T", "role", "flag_date", "account_id", "customer_id", "ring_id", "cust_group"}
for col in d.columns:
    if col in skip or col.startswith("fold"): continue
    s = d[col]
    if pd.api.types.is_datetime64_any_dtype(s):
        v = (pd.to_datetime(d["T"]) - s).dt.days.astype(float)      # days before T (negative = after T)
    elif pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s):
        v = s.astype(float)
    else:
        v = s.astype("category").cat.codes.astype(float)
    v = v.fillna(-1e9)
    try:
        auc = roc_auc_score(y, v); out.append((col, round(max(auc, 1 - auc), 3), round(float(s.isna().mean()), 3)))
    except Exception as ex:
        pass
r = pd.DataFrame(out, columns=["column", "auc", "null_rate"]).sort_values("auc", ascending=False)
r.to_csv(f"{OUT}/_raw_auc.csv", index=False); print(r.head(20).to_string())
# post-T dated fields: share of values after T
for col in ["kyc_last_updated", "open_date", "close_date"]:
    if col in d: print(col, "share after T:", round(float((d[col] > pd.to_datetime(d["T"])).mean()), 4))
