"""Find which snapshot field inflates the static baseline: add each extra field to the 12-feature base, 1 fold each."""
import sys
sys.path.insert(0, "D:/FedShield")
import numpy as np, pandas as pd, duckdb
from sklearn.metrics import average_precision_score
from fedshield.experiments.common import run_central
from fedshield.fl.federation import Bank
from fedshield.fl.gbdt import GBDTParams
ROOT = "D:/datasets"; D = f"{ROOT}/archive (5)"; OUT = f"{ROOT}/work/dev/shared/v1"
e = pd.read_parquet(f"{OUT}/_ent_candidates.parquet"); tr = e[e.role == "train"].copy(); tr["fold"] = tr.fold_ring_id
st = duckdb.sql(f"""select a.account_id, a.open_date::date od, cu.dob::date dob, cu.declared_annual_income inc, cu.relationship_start_date::date rel,
  a.mobile_banking_flag::int mb, a.upi_flag::int upi, a.debit_card_flag::int dc, a.od_limit, a.product_family pf, cu.occupation occ, cu.kyc_risk_rating kyc,
  a.open_channel, a.mode_of_operation, a.minor_flag::int minor, a.cheque_book_flag::int cb, a.internet_banking_flag::int ib, a.sms_alert_flag::int sms,
  cu.pan_available::int pan, cu.aadhaar_seeded::int aad, cu.email_available::int email, cu.customer_type, cu.rural_urban, a.sourced_by, a.has_nomination,
  cu.kyc_flags, cu.kyc_last_updated::date kycu
  from '{D}/customers/accounts_snapshot.parquet' a join '{D}/customers/customers.parquet' cu using(customer_id)""").df()
d = tr.merge(st, on="account_id"); T = pd.to_datetime(d["T"])
d["acct_age"] = (T - pd.to_datetime(d.od)).dt.days; d["age"] = (T - pd.to_datetime(d.dob)).dt.days; d["tenure"] = (T - pd.to_datetime(d.rel)).dt.days
d["kyc_upd_age"] = (T - pd.to_datetime(d.kycu)).dt.days
for col in ["pf", "occ", "kyc", "bank_id", "open_channel", "mode_of_operation", "customer_type", "rural_urban", "sourced_by", "has_nomination", "kyc_flags"]:
    d[col + "_c"] = d[col].astype("category").cat.codes
BASE = ["acct_age", "age", "tenure", "inc", "mb", "upi", "dc", "od_limit", "pf_c", "occ_c", "kyc_c", "bank_id_c"]
EXTRA = ["open_channel_c", "mode_of_operation_c", "minor", "cb", "ib", "sms", "pan", "aad", "email", "customer_type_c", "rural_urban_c",
         "sourced_by_c", "has_nomination_c", "kyc_flags_c", "kyc_upd_age"]
d[BASE + EXTRA] = d[BASE + EXTRA].astype("float64"); d["y"] = d.y.astype(int); P = GBDTParams(n_trees=100)
a, b = d[d.fold != 0], d[d.fold == 0]
def ev(F):
    m = run_central([Bank("p", a[F].to_numpy(np.float32), a.y.to_numpy(), np.where(a.y == 1, 100.0, 1.0), a[F].to_numpy(np.float32)[:500], a.y.to_numpy()[:500])], P, F)
    return round(float(average_precision_score(b.y, m.predict_proba(b[F].to_numpy(np.float32)))), 4)
print("base", ev(BASE), flush=True)
for x in EXTRA:
    print("+", x, ev(BASE + [x]), "| pos rate by value:", d.groupby(x).y.mean().round(4).head(6).to_dict() if d[x].nunique() < 12 else "", flush=True)
