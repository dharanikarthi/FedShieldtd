"""Quick baseline for the G1a grouping choice: FedShield GBDT (100 trees) on static, non-blacklisted
features; 5-fold CV under group=customer vs group=ring. Run with the FedShield venv."""
import sys, os, time, json
sys.path.insert(0, "D:/FedShield")
import numpy as np, pandas as pd, duckdb
from sklearn.metrics import average_precision_score
from fedshield.experiments.common import run_central
from fedshield.fl.federation import Bank
from fedshield.fl.gbdt import GBDTParams

ROOT = "D:/datasets"; D = f"{ROOT}/archive (5)"; OUT = f"{ROOT}/work/dev/shared/v1"
ent = pd.read_parquet(f"{OUT}/_ent_candidates.parquet")
c = duckdb.connect()
# static features only; blacklist excluded (status, status_code_raw, close_date, lien_amount)
st = c.execute(f"""select a.account_id, a.open_date::date open_date, a.product_family, a.open_channel, a.mode_of_operation,
  a.minor_flag::int minor, a.debit_card_flag::int dc, a.cheque_book_flag::int cb, a.upi_flag::int upi, a.mobile_banking_flag::int mb,
  a.internet_banking_flag::int ib, a.sms_alert_flag::int sms, a.od_limit,
  cu.dob::date dob, cu.declared_annual_income inc, cu.occupation, cu.kyc_risk_rating, cu.customer_type, cu.rural_urban,
  cu.pan_available::int pan, cu.aadhaar_seeded::int aad, cu.email_available::int email, cu.relationship_start_date::date rel
  from '{D}/customers/accounts_snapshot.parquet' a join '{D}/customers/customers.parquet' cu using(customer_id)""").df()
df = ent.merge(st, on="account_id", how="left")
T = pd.to_datetime(df["T"])
df["acct_age"] = (T - pd.to_datetime(df.open_date)).dt.days
df["cust_age"] = (T - pd.to_datetime(df.dob)).dt.days / 365.25
df["tenure"] = (T - pd.to_datetime(df.rel)).dt.days
for col in ["product_family", "open_channel", "mode_of_operation", "occupation", "kyc_risk_rating", "customer_type", "rural_urban", "bank_id"]:
    df[col] = df[col].astype("category").cat.codes.astype(float)
feats = ["acct_age", "cust_age", "tenure", "inc", "od_limit", "minor", "dc", "cb", "upi", "mb", "ib", "sms", "pan", "aad", "email",
         "product_family", "open_channel", "mode_of_operation", "occupation", "kyc_risk_rating", "customer_type", "rural_urban", "bank_id"]
df[feats] = df[feats].astype("float64")
tr = df[df.role == "train"].reset_index(drop=True)
p = GBDTParams(n_trees=100)
res = {}
for g in ["fold_cust_group", "fold_ring_id"]:
    scores = []
    for f in range(5):
        a, b = tr[tr[g] != f], tr[tr[g] == f]
        X = a[feats].to_numpy(np.float32); y = a.y.fillna(0).to_numpy("float64").astype(int)
        w = np.where(y == 1, 100.0, 1.0)
        Xb = b[feats].to_numpy(np.float32); yb = b.y.fillna(0).to_numpy("float64").astype(int)
        m = run_central([Bank("pooled", X, y, w, Xb[:1000], yb[:1000])], p, feats)
        scores.append(average_precision_score(yb, m.predict_proba(Xb)))
    res[g] = {"mean": float(np.mean(scores)), "std": float(np.std(scores)), "folds": [round(s, 4) for s in scores]}
    print(g, res[g], flush=True)
res["base_rate"] = float(tr.y.mean())
json.dump(res, open(f"{OUT}/_group_baseline.json", "w"), indent=1)
