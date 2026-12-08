import sys; sys.path.insert(0, r"D:/datasets/analysis")
from common import *
c=con(); T=f"{ROOT}/reports/tables"
D1=f"{ROOT}/{DS['D1']}"
c.execute(f"""create view acc as select * from '{D1}/customers/accounts_snapshot.parquet';
create view cus as select * from '{D1}/customers/customers.parquet';
create view lnk as select * from '{D1}/customers/customer_account_linkage.parquet';
create view mule as select *, regexp_extract(filename,'(BNK_[A-Z0-9]+)',1) fbank from read_parquet('{D1}/labels_train/mule_flags_*.parquet', filename=true);
create view alerts as select *, regexp_extract(filename,'(BNK_[A-Z0-9]+)',1) fbank from read_parquet('{D1}/labels_train/alerts_*.parquet', filename=true);
create view frd as select * from '{D1}/labels_train/fraud_transactions_reported.parquet';
create view liens as select * from '{D1}/labels_train/liens.parquet';
create view cmp as select * from '{D1}/labels_train/complaints.parquet';""")
def q(name, sql, show=True):
    df=c.execute(sql).df(); df.to_csv(f"{T}/{name}.csv",index=False)
    if show: print(f"\n### {name}\n", df.to_string(max_rows=60, max_colwidth=40))
    return df
q("key_uniqueness", """
select 'customers.customer_id' k, count(*) n, count(distinct customer_id) nd from cus union all
select 'accounts.account_id', count(*), count(distinct account_id) from acc union all
select 'accounts.native_acct_no', count(*), count(distinct native_acct_no) from acc union all
select 'accounts.(bank,native_acct_no)', count(*), count(distinct bank_id||native_acct_no) from acc union all
select 'customers.(bank,native_cif_no)', count(*), count(distinct bank_id||native_cif_no) from cus union all
select 'linkage.(cust,acct)', count(*), count(distinct customer_id||account_id) from lnk union all
select 'mule.account_id', count(*), count(distinct account_id) from mule union all
select 'alerts.alert_id', count(*), count(distinct alert_id) from alerts union all
select 'fraud.txn_id', count(*), count(distinct txn_id) from frd union all
select 'liens.lien_id', count(*), count(distinct lien_id) from liens union all
select 'complaints.complaint_id', count(*), count(distinct complaint_id) from cmp""")
q("accounts_per_bank", """select a.bank_id, count(*) accounts, count(distinct customer_id) customers,
 min(open_date) min_open, max(open_date) max_open, any_value(snapshot_date) snap,
 sum((status<>'active')::int) non_active, sum((lien_amount>0)::int) with_lien from acc a group by 1 order by accounts""")
q("acc_status", "select bank_id,status,status_code_raw,count(*) n from acc group by all order by 1,4 desc")
q("acc_product_family","select product_family,count(*) n from acc group by 1 order by 2 desc")
q("link_roles","select role,count(*) n from lnk group by 1 order by 2 desc")
q("joins_master","""
select 'acc.customer_id in cus' chk, avg((customer_id in (select customer_id from cus))::int) pct from acc union all
select 'lnk.account_id in acc', avg((account_id in (select account_id from acc))::int) from lnk union all
select 'lnk.customer_id in cus', avg((customer_id in (select customer_id from cus))::int) from lnk union all
select 'mule.account_id in acc', avg((account_id in (select account_id from acc))::int) from mule union all
select 'alerts.account_id in acc', avg((account_id in (select account_id from acc))::int) from alerts union all
select 'liens.account_id in acc', avg((account_id in (select account_id from acc))::int) from liens union all
select 'cmp.account_id in acc', avg((account_id in (select account_id from acc))::int) from cmp union all
select 'acc bank = cus bank', avg((a.bank_id=c.bank_id)::int) from acc a join cus c using(customer_id) union all
select 'mule file bank = acc bank', avg((m.fbank=a.bank_id)::int) from mule m join acc a using(account_id)""")
q("mule_per_bank","""select a.bank_id, count(distinct a.account_id) accounts, count(distinct m.account_id) mule_accts,
 round(100.0*count(distinct m.account_id)/count(distinct a.account_id),3) pct,
 min(m.flag_date) min_flag, max(m.flag_date) max_flag from acc a left join mule m using(account_id) group by 1 order by accounts""")
q("mule_source","select fbank, source, count(*) n from mule group by all order by 1,3 desc")
q("mule_flag_month","select strftime(flag_date,'%Y-%m') m, count(*) n from mule group by 1 order by 1")
q("mule_vs_status","""select a.status, count(*) n_all, sum((m.account_id is not null)::int) n_mule,
 round(100.0*sum((m.account_id is not null)::int)/count(*),2) mule_pct from acc a left join mule m using(account_id) group by 1 order by 2 desc""")
q("mule_vs_lien","""select (a.lien_amount>0) has_lien_amt, (l.account_id is not null) in_liens, count(*) n, sum((m.account_id is not null)::int) mule,
 round(100.0*sum((m.account_id is not null)::int)/count(*),2) pct
 from acc a left join (select distinct account_id from liens) l using(account_id) left join mule m using(account_id) group by all order by 1,2""")
q("alerts_summary","select fbank, source, status, investigated, count(*) n from alerts group by all order by 1,5 desc")
q("alert_reasons","select reason, count(*) n, count(distinct account_id) accts from alerts group by 1 order by 2 desc")
q("alerts_vs_mule","""select a.status, count(*) n, sum((m.account_id is not null)::int) mule_acct, round(100.0*avg((m.account_id is not null)::int),2) pct
 from alerts a left join (select distinct account_id from mule) m using(account_id) group by 1 order by 2 desc""")
q("alert_date_range","select fbank,min(alert_date),max(alert_date),min(disposition_date),max(disposition_date) from alerts group by 1")
q("liens_summary","select authority, lien_type, release_reason is not null released, count(*) n, min(marked_ts) mn, max(marked_ts) mx from liens group by all order by 4 desc")
q("complaints_summary","select category, channel, count(*) n, min(complaint_ts), max(complaint_ts) from cmp group by all order by 3 desc")
q("fraud_report_month","select strftime(report_date,'%Y-%m') m, count(*) n from frd group by 1 order by 1")
q("cross_bank_identity","""
select 'pan_hash' id, count(*) n_ids, sum((nb>1)::int) multi_bank, max(nb) max_banks from (select pan_hash h, count(distinct bank_id) nb from cus where pan_hash is not null group by 1) union all
select 'aadhaar_hash', count(*), sum((nb>1)::int), max(nb) from (select aadhaar_hash h, count(distinct bank_id) nb from cus where aadhaar_hash is not null group by 1) union all
select 'mobile_hash', count(*), sum((nb>1)::int), max(nb) from (select mobile_hash h, count(distinct bank_id) nb from cus where mobile_hash is not null group by 1) union all
select 'address_token', count(*), sum((nb>1)::int), max(nb) from (select address_token h, count(distinct bank_id) nb from cus where address_token is not null group by 1)""")
q("same_bank_dup_identity","""select 'pan within bank' k, count(*) n from (select bank_id,pan_hash from cus where pan_hash is not null group by all having count(*)>1) union all
select 'mobile within bank', count(*) from (select bank_id,mobile_hash from cus where mobile_hash is not null group by all having count(*)>1)""")
q("mule_cross_bank","""with mc as (select distinct c.pan_hash from mule m join acc a using(account_id) join cus c on c.customer_id=a.customer_id where c.pan_hash is not null),
pb as (select pan_hash, count(distinct bank_id) nb from cus where pan_hash is not null group by 1)
select (pb.nb>1) multi_bank, count(*) mule_pans from mc join pb using(pan_hash) group by 1""")
q("mule_pan_other_bank_flagged","""with mp as (select c.pan_hash, a.bank_id from mule m join acc a using(account_id) join cus c on c.customer_id=a.customer_id where pan_hash is not null)
select count(distinct m1.pan_hash) pans_flagged_in_2plus_banks from mp m1 join mp m2 on m1.pan_hash=m2.pan_hash and m1.bank_id<m2.bank_id""")
q("cust_nulls","select "+",".join(f"round(100*avg(({col} is null)::int),2) \"{col}\"" for col in ["full_name","dob","pan_hash","aadhaar_hash","mobile_hash","address_token","declared_annual_income","occupation","kyc_risk_rating","pin"])+" from cus")
q("acc_nulls","select "+",".join(f"round(100*avg(({col} is null)::int),2) \"{col}\"" for col in ["branch_id","native_acct_no","open_date","close_date","sourced_by","od_limit","lien_amount","status_code_raw"])+" from acc")
q("cus_type_kyc","select customer_type,kyc_risk_rating,count(*) n from cus group by all order by 3 desc limit 30")
q("dob_check","select min(dob),max(dob), sum((dob>'2025-12-31')::int) future, sum((dob<'1900-01-01')::int) ancient from cus")
