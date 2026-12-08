import sys, time; sys.path.insert(0, r"D:/datasets/analysis")
from common import *
import pandas as pd
c=con(); T=f"{ROOT}/reports/tables"; D1=f"{ROOT}/{DS['D1']}"
c.execute(f"create view acc as select * from '{D1}/customers/accounts_snapshot.parquet'")
c.execute(f"create view frd as select * from '{D1}/labels_train/fraud_transactions_reported.parquet'")
c.execute(f"create table mule as select account_id, flag_date from read_parquet('{D1}/labels_train/mule_flags_*.parquet')")
out=dict(month=[],chan=[],summ=[],cpt=[],stat=[],frd=[])
for b in BANK:
    t0=time.time()
    v=f"read_parquet('{D1}/transactions_{b}/*/*.parquet', hive_partitioning=true)"
    c.execute(f"create or replace temp view tx as select * from {v}")
    out['summ'].append(c.execute(f"""select '{b}' bank, count(*) n, approx_count_distinct(txn_id) txn_id_approx_distinct,
      count(distinct account_id) accts, min(txn_ts) min_ts, max(txn_ts) max_ts,
      sum((bank_id<>'{b}')::int) wrong_bank, avg((amount<=0)::int)*100 pct_amt_le0, avg((amount is null)::int)*100 pct_amt_null,
      quantile_cont(amount,[0.01,0.25,0.5,0.75,0.99]) amt_q, max(amount) amt_max,
      avg((dc='C')::int)*100 pct_credit, avg((balance_after is null)::int)*100 pct_bal_null, avg((balance_after<0)::int)*100 pct_bal_neg,
      avg(is_system_entry::int)*100 pct_system, avg((mcc is null)::int)*100 pct_mcc_null, avg((cp_identifier is null)::int)*100 pct_cp_null,
      string_agg(distinct ts_precision, ',') ts_prec, sum((txn_ts<'2024-04-01' or txn_ts>='2026-04-01')::int) out_of_period
      from tx""").df())
    out['month'].append(c.execute(f"select '{b}' bank, month, count(*) n, sum(amount) amt, count(distinct account_id) active_accts from tx group by all").df())
    out['chan'].append(c.execute(f"select '{b}' bank, channel_std, dc, count(*) n, median(amount) med_amt from tx group by all").df())
    out['cpt'].append(c.execute(f"select '{b}' bank, cp_type, count(*) n from tx group by all").df())
    out['stat'].append(c.execute(f"select '{b}' bank, status_std, count(*) n from tx group by all").df())
    out['frd'].append(c.execute(f"""select '{b}' bank, count(*) fraud_txns, count(distinct t.account_id) fraud_accts,
       sum((t.account_id in (select account_id from mule))::int) fraud_txn_on_mule_acct, string_agg(distinct t.dc,',') dcs,
       median(date_diff('day', t.txn_ts, f.report_date)) med_report_lag_days, min(t.txn_ts) mn, max(t.txn_ts) mx
       from tx t join frd f using(txn_id)""").df())
    print(b, round(time.time()-t0), "s", flush=True)
for k,v in out.items():
    df=pd.concat(v); df.to_csv(f"{T}/txn_{k}.csv",index=False); print(f"\n### {k}\n", df.to_string(max_rows=200))
