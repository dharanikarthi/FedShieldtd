import sys; sys.path.insert(0, r"D:/datasets/analysis")
from common import *
c=con(); c.execute("SET memory_limit='2500MB'"); T=f"{ROOT}/reports/tables"
D1=f"{ROOT}/{DS['D1']}"; D3=f"{ROOT}/{DS['D3']}"; D4=f"{ROOT}/{DS['D4']}"; D5=f"{ROOT}/{DS['D5']}"
c.execute(f"create table acc as select account_id, customer_id, bank_id, native_acct_no from '{D1}/customers/accounts_snapshot.parquet'")
c.execute(f"create table cus as select customer_id, bank_id, native_cif_no from '{D1}/customers/customers.parquet'")
c.execute(f"create table mule as select distinct account_id from read_parquet('{D1}/labels_train/mule_flags_*.parquet')")
def q(name, sql):
    df=c.execute(sql).df(); df.to_csv(f"{T}/{name}.csv",index=False); print(f"\n### {name}\n", df.to_string(max_rows=80)); return df
# raw account number -> native_acct_no match, on first file of each raw table (sample)
raw=[("A_ledger","D2-A","raw_export/ledger","cust_acct_no","BNK_1HVW7FN4W8"),("A_upi","D2-A","raw_export/upi_switch_log","acct_no","BNK_1HVW7FN4W8"),
     ("B_txn","D2-B","raw_export/transactions","account_number","BNK_39NSYXAQ6V"),("B_upi","D2-B","raw_export/upi_txn","account_number","BNK_39NSYXAQ6V"),
     ("B_bal","D2-B","raw_export/daily_balance","account_number","BNK_39NSYXAQ6V"),("C_ledger","D2-C","raw_export/ledger","acct_no","BNK_3KC40AK69X"),
     ("D_ledger","D2-D","raw_export/ledger","acno","BNK_0D317PCJEW"),("E_hub_dr","D2-E","raw_export/hub_log","dr_account","BNK_1DKTCR5W5B"),("E_hub_cr","D2-E","raw_export/hub_log","cr_account","BNK_1DKTCR5W5B")]
sqls=[]
for k,ds,rel,col,b in raw:
    f=sorted(glob.glob(f"{ROOT}/{DS[ds]}/{rel}/*.parquet"))[0].replace("\\","/")
    sqls.append(f"""select '{k}' tbl, count(*) n_distinct_acct, sum((a.account_id is not null)::int) matched_same_bank,
      sum((x.account_id is not null and a.account_id is null)::int) matched_other_bank,
      sum((r.v is null or r.v='')::int) blank
      from (select distinct "{col}"::varchar v from (select "{col}" from '{f}' limit 3000000)) r
      left join acc a on a.native_acct_no=r.v and a.bank_id='{b}' left join acc x on x.native_acct_no=r.v""")
q("raw_acct_match", " union all ".join(sqls))
q("raw_vs_harmonised_rows", f"""select * from (values
 ('A Sahyadri',225350558+0,65485257,115275537),('B Meridian',184671770,73631060,174799882),('C Unnati',46627353,0,47093142),
 ('D Deccan',11192052,0,11480064),('E Swift',109136756,0,105821675)) t(bank,raw_main_rows,raw_upi_side_rows,d1_harmonised_rows)""")
# D3 joins
c.execute(f"create view sess as select * from read_parquet('{D3}/devices/sessions/*.parquet')")
q("d3_joins", f"""
select 'sessions.account_id in acc' chk, avg((account_id in (select account_id from acc))::int) pct, count(*) n from (select distinct account_id from sess) union all
select 'sessions.customer_id in cus', avg((customer_id in (select customer_id from cus))::int), count(*) from (select distinct customer_id from sess) union all
select 'bindings.account_id in acc', avg((account_id in (select account_id from acc))::int), count(*) from (select distinct account_id from read_parquet('{D3}/devices/bindings/*.parquet')) union all
select 'network.account_id in acc', avg((account_id in (select account_id from acc))::int), count(*) from (select distinct account_id from read_parquet('{D3}/network/*/*.parquet')) union all
select 'network.payee_ref in payee_registry', avg((payee_ref in (select payee_ref from '{D3}/payees/payee_registry.parquet'))::int), count(*) from (select distinct payee_ref from read_parquet('{D3}/network/*/*.parquet')) union all
select 'neg_registry.account_id in acc', avg((account_id in (select account_id from acc))::int), count(*) from (select distinct account_id from '{D3}/payees/negative_registry.parquet' where account_id is not null) union all
select 'neg_registry.account_id is mule', avg((account_id in (select account_id from mule))::int), count(*) from (select distinct account_id from '{D3}/payees/negative_registry.parquet' where account_id is not null) union all
select 'events.session_id in sessions', avg((session_id in (select session_id from sess))::int), count(*) from (select distinct session_id from read_parquet('{D3}/interaction_logs/events/*.parquet')) union all
select 'mule acct has any session', avg((account_id in (select account_id from sess))::int), count(*) from mule union all
select 'any acct has any session', avg((account_id in (select account_id from sess))::int), count(*) from acc""")
q("d3_sessions_profile", """select bank_id, count(*) n, count(distinct device_id) devices, min(start_ts) mn, max(start_ts) mx,
 avg(active_call_flag::int)*100 pct_call, avg(screen_share_flag::int)*100 pct_share, avg(new_payee_added::int)*100 pct_newpayee,
 avg((ip_address is null)::int)*100 pct_ip_null, avg((geo_lat is null)::int)*100 pct_geo_null from sess group by 1""")
q("device_multi_bank", """select nb, count(*) devices from (select device_id, count(distinct bank_id) nb from sess group by 1) group by 1 order by 1""")
q("device_multi_customer", """select least(nc,10) n_customers, count(*) devices from (select device_id, count(distinct customer_id) nc from sess group by 1) group by 1 order by 1""")
q("neg_registry", f"select source, count(*) n, min(listed_ts) mn, max(listed_ts) mx, sum((account_id is not null)::int) with_acct, sum((vpa is not null)::int) with_vpa from '{D3}/payees/negative_registry.parquet' group by 1")
q("payee_registry", f"select bank_id, payee_type, count(*) n from '{D3}/payees/payee_registry.parquet' group by all order by 1,3 desc")
q("payee_multi_bank", f"select nb, count(*) from (select payee_identifier, count(distinct bank_id) nb from '{D3}/payees/payee_registry.parquet' group by 1) group by 1 order by 1")
# D4 joins
q("d4_joins", f"""
select 'loans.account_id in acc' chk, avg((account_id in (select account_id from acc))::int) pct, count(*) n from '{D4}/loans.parquet' union all
select 'loans.customer_id in cus', avg((customer_id in (select customer_id from cus))::int), count(*) from '{D4}/loans.parquet' union all
select 'loan_apps.customer_id in cus', avg((customer_id in (select customer_id from cus))::int), count(*) from '{D4}/loan_applications.parquet' union all
select 'fd.account_id in acc', avg((account_id in (select account_id from acc))::int), count(*) from '{D4}/fixed_deposits.parquet' union all
select 'mandates.account_id in acc', avg((account_id in (select account_id from acc))::int), count(*) from '{D4}/mandates.parquet' union all
select 'od_cc.account_id in acc', avg((account_id in (select account_id from acc))::int), count(*) from '{D4}/od_cc_facilities.parquet' union all
select 'credit_targets.loan_id in loans', avg((loan_id in (select loan_id from '{D4}/loans.parquet'))::int), count(*) from '{D4}/labels_train/credit_targets.parquet' union all
select 'mule acct has a loan', avg((account_id in (select account_id from '{D4}/loans.parquet'))::int), count(*) from mule""")
q("d4_credit_targets", f"select avg(target_default_12m::int)*100 pct_default12m, avg(target_dpd30_6m::int)*100 pct_dpd30, count(*) n from '{D4}/labels_train/credit_targets.parquet'")
q("d4_loans_bank", f"select bank_id, count(*) loans, min(disbursal_date) mn, max(disbursal_date) mx from '{D4}/loans.parquet' group by 1")
# D5 subset checks
q("d5_subset", f"""
select 'D5 customers in D1' chk, avg((customer_id in (select customer_id from cus))::int) pct, count(*) n from '{D5}/customers/customers.parquet' union all
select 'D5 accounts in D1', avg((account_id in (select account_id from acc))::int), count(*) from '{D5}/customers/accounts_snapshot.parquet' union all
select 'D5 mule in D1 mule', avg((account_id in (select account_id from mule))::int), count(*) from read_parquet('{D5}/labels_train/mule_flags_*.parquet') union all
select 'D1 mule on D5 accts captured', avg((account_id in (select account_id from read_parquet('{D5}/labels_train/mule_flags_*.parquet')))::int), count(*) from mule where account_id in (select account_id from '{D5}/customers/accounts_snapshot.parquet')""")
q("d5_rates", f"""select a.bank_id, count(*) accts, sum((m.account_id is not null)::int) mule, round(100.0*avg((m.account_id is not null)::int),3) pct
 from '{D5}/customers/accounts_snapshot.parquet' a left join (select distinct account_id from read_parquet('{D5}/labels_train/mule_flags_*.parquet')) m using(account_id) group by 1 order by 2""")
q("d5_vs_d1_schema", f"""select 'harmonised txns' t, (select count(*) from (describe select * from read_parquet('{D5}/transactions/harmonised/*/*/*.parquet', hive_partitioning=true))) d5_cols, 14 d1_cols""")
