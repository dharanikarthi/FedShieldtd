"""D1 Task 2 (fraud transaction scoring) + D3 Task 1 (payment-session scoring): per-debit features, one bank at a time.

    python t2_features.py ROOT OUT [--d5] [--banks B1,B2]

Rules (D1/D3 TASKS.md, Kaggle v3): unit = SUCCESS debit, scored on 2025-10..2026-03; label = payment made by a fraud victim
(scam or account takeover), reported or not; training labels = fraud_transactions_reported (report_date <= 2025-09-30).
Verified on v3 before building (see t2_README.md):
- every reported fraud payment is a SUCCESS debit to cp_type='individual' -> candidates = individual debits (~3.7M/month);
- reporting lag: median 3-5 days, p90 45-66 days -> Aug/Sep 2025 are under-labelled -> train <= 2025-06, validate 2025-07;
- counterparty ids are masked per bank -> receiver behaviour is measured from the bank's own ledger (cp key within bank);
- eval-period transactions/sessions may be used (TASKS.md), so receiver fan-in also looks 7 days AHEAD; training rows use
  the same windows (data exists for them), so train and test features mean the same thing.
Not used as features: liens/alerts/complaints (stop 2025-09-30 -> would look empty in the scored months).
Rows written: train months 2024-07..2025-06 (all positives + 2% of negatives, weight 50), validation 2025-07 (all
positives + 10% of negatives, weight 10), scored months 2025-10..2026-03 (all candidates).
"""
import os
import sys
import time

import duckdb

ROOT, OUT = sys.argv[1], sys.argv[2]
D5 = "--d5" in sys.argv
BANKS = ["BNK_1HVW7FN4W8", "BNK_39NSYXAQ6V", "BNK_3KC40AK69X", "BNK_0D317PCJEW", "BNK_1DKTCR5W5B"]
if "--banks" in sys.argv:
    BANKS = sys.argv[sys.argv.index("--banks") + 1].split(",")
if D5:
    D1 = D3 = f"{ROOT}/archive (5)"
    TXB = lambda b: f"read_parquet('{D1}/transactions/harmonised/bank_id={b}/*/*.parquet', hive_partitioning=true)"
else:
    D1, D3 = f"{ROOT}/archive (8)", f"{ROOT}/archive (7)"
    TXB = lambda b: f"read_parquet('{D1}/transactions_{b}/*/*.parquet', hive_partitioning=true)"
os.makedirs(OUT, exist_ok=True)
TMP = os.environ.get("T2_TMP", "D:/datasets/analysis/tmp")
c = duckdb.connect()
c.execute(f"SET memory_limit='{os.environ.get('T2_MEM', '4GB')}'; SET threads={os.environ.get('T2_THREADS', '6')}; "
          f"SET preserve_insertion_order=false; SET temp_directory='{TMP}'")
t0 = time.time()
c.execute(f"create table rep as select txn_id, report_date from '{D1}/labels_train/fraud_transactions_reported.parquet' where report_date <= timestamp '2025-09-30 23:59:59'")
c.execute(f"create table acc as select account_id, customer_id, open_date from '{D1}/customers/accounts_snapshot.parquet'"
          + (f" union all by name select account_id, customer_id, open_date from '{D1}/customers/accounts_opened_after_snapshot.parquet'"
             if os.path.exists(f"{D1}/customers/accounts_opened_after_snapshot.parquet") else ""))
c.execute(f"create table cus as select customer_id, dob, gender, occupation, income_band, declared_annual_income, rural_urban, kyc_risk_rating from '{D1}/customers/customers.parquet'")
c.execute(f"create table mob as select customer_id, change_ts from '{D3}/devices/mobile_number_changes.parquet'")

for b in BANKS:
    dst = f"{OUT}/t2_{b}.parquet"
    if os.path.exists(dst):
        print(b, "done already"); continue
    tb = time.time()
    # candidates: successful debits to individuals (bank-generated entries excluded)
    c.execute(f"""create or replace table deb as select txn_id, account_id, txn_ts, ts_precision, amount, channel_std ch,
        cp_identifier cp, balance_after bal, month from {TXB(b)}
        where dc = 'D' and status_std = 'SUCCESS' and cp_type = 'individual' and not is_system_entry and cp_identifier is not null""")
    # payer side: pair novelty, bursts, amount vs own history, balance drained (past windows only)
    c.execute("""create or replace table f1 as select *,
        row_number() over (partition by account_id, cp order by txn_ts, txn_id) - 1 pair_prior_n,
        date_diff('day', min(txn_ts) over (partition by account_id, cp), txn_ts) pair_age_days
        from deb""")
    c.execute("""create or replace table f2 as select txn_id, account_id, txn_ts, ts_precision, amount, ch, cp, month, pair_prior_n, pair_age_days,
        count(*) over w1 n_deb_24h, sum(amount) over w1 amt_deb_24h, sum((pair_prior_n = 0)::int) over w1 n_new_payees_24h,
        sum((pair_prior_n = 0)::int) over w7 n_new_payees_7d, count(*) over w30 n_deb_30d,
        avg(amount) over w90x avg_deb_90d, max(amount) over w90x max_deb_90d, count(*) over w90x n_deb_90d,
        amount / nullif(amount + coalesce(bal, 0), 0) drain_share, bal bal_after
        from f1 window
          w1 as (partition by account_id order by txn_ts range between interval 1 day preceding and current row),
          w7 as (partition by account_id order by txn_ts range between interval 7 day preceding and current row),
          w30 as (partition by account_id order by txn_ts range between interval 30 day preceding and current row),
          w90x as (partition by account_id order by txn_ts range between interval 90 day preceding and interval 1 second preceding)""")
    # receiver side (within this bank's ledger): payers per day -> past 30d and next 7d, receiver age
    c.execute("""create or replace table cpd as select cp, txn_ts::date d, count(distinct account_id) payers, sum(amount) amt
        from deb group by all""")
    c.execute("""create or replace table cpf as select cp, d,
        sum(payers) over (partition by cp order by d range between interval 30 day preceding and interval 1 day preceding) cp_payers_prev30,
        sum(payers) over (partition by cp order by d range between current row and interval 7 day following) cp_payers_next7,
        sum(amt) over (partition by cp order by d range between current row and interval 7 day following) cp_amt_next7,
        payers cp_payers_day, date_diff('day', min(d) over (partition by cp), d) cp_age_days from cpd""")
    # receiver's reported-fraud history: reports filed strictly before this payment (other payments to the same receiver)
    c.execute("""create or replace table rcp as select d.cp, r.report_date from rep r join deb d using(txn_id)""")
    c.execute("""create or replace table cprep as select f.txn_id, count(*) cp_reports_before, date_diff('day', max(r.report_date), any_value(f.txn_ts)) cp_days_since_report
        from deb f join rcp r on r.cp = f.cp and r.report_date < f.txn_ts group by 1""")
    # app session at the moment of payment (scam signs: active call, screen share, payee added) + device novelty
    c.execute(f"""create or replace table ses as select st.txn_id, max(s.active_call_flag::int) ses_active_call, max(s.screen_share_flag::int) ses_screen_share,
        max(s.new_payee_added::int) ses_new_payee, any_value(s.auth_method) ses_auth, max(date_diff('second', s.start_ts, s.end_ts)) ses_dur_s,
        max(s.events_count) ses_events, any_value(s.device_id) device_id, count(*) n_ses
        from read_parquet('{D3}/devices/session_txn/*.parquet') st join deb using(txn_id)
        join read_parquet('{D3}/devices/sessions/*.parquet') s using(session_id) group by 1""")
    c.execute(f"""create or replace table bnd as select account_id, device_id, min(bind_ts) first_bind from read_parquet('{D3}/devices/bindings/*.parquet')
        where account_id in (select distinct account_id from deb) group by all""")
    c.execute(f"""create or replace table bndn as select f.txn_id, count(*) n_binds_7d from deb f join read_parquet('{D3}/devices/bindings/*.parquet') bb
        on bb.account_id = f.account_id and bb.bind_ts <= f.txn_ts and bb.bind_ts > f.txn_ts - interval 7 day group by 1""")
    # assemble; rows: train sample, validation sample, all scored-period candidates
    c.execute(f"""copy (
      select f.txn_id, '{b}' bank_id, f.account_id, f.month, f.txn_ts,
        (rp.txn_id is not null)::int y,
        case when f.month between '2024-07' and '2025-06' then 'train' when f.month = '2025-07' then 'valid' else 'test' end part,
        case when f.month between '2024-07' and '2025-06' then (case when rp.txn_id is not null then 1.0 else 50.0 end)
             when f.month = '2025-07' then (case when rp.txn_id is not null then 1.0 else 10.0 end) else 1.0 end w,
        f.amount, ln(1 + f.amount) log_amount, (f.amount % 1000 = 0)::int round_1k, f.ch,
        case when f.ts_precision = 'date' then null else hour(f.txn_ts) end hr, dayofweek(f.txn_ts) dow,
        f.pair_prior_n, f.pair_age_days, f.n_deb_24h, f.amt_deb_24h, f.n_new_payees_24h, f.n_new_payees_7d, f.n_deb_30d,
        f.avg_deb_90d, f.max_deb_90d, f.n_deb_90d, f.amount / nullif(f.avg_deb_90d, 0) amt_vs_avg90, f.amount / nullif(f.max_deb_90d, 0) amt_vs_max90,
        f.drain_share, f.bal_after,
        cf.cp_payers_prev30, cf.cp_payers_next7, cf.cp_amt_next7, cf.cp_payers_day, cf.cp_age_days,
        coalesce(cr.cp_reports_before, 0) cp_reports_before, cr.cp_days_since_report,
        se.ses_active_call, se.ses_screen_share, se.ses_new_payee, se.ses_auth, se.ses_dur_s, se.ses_events, se.n_ses,
        (se.txn_id is not null)::int has_session,
        date_diff('day', bd.first_bind, f.txn_ts) device_age_days, coalesce(bn.n_binds_7d, 0) n_binds_7d,
        date_diff('day', m.change_ts, f.txn_ts) days_since_mobile_change,
        date_diff('day', a.open_date, f.txn_ts) acct_age_days, date_diff('day', cu.dob, f.txn_ts) / 365.25 cust_age_years,
        cu.gender, cu.occupation, cu.income_band, cu.declared_annual_income, cu.rural_urban, cu.kyc_risk_rating
      from f2 f
      left join rep rp using(txn_id)
      left join cpf cf on cf.cp = f.cp and cf.d = f.txn_ts::date
      left join cprep cr using(txn_id)
      left join ses se using(txn_id)
      left join bnd bd on bd.account_id = f.account_id and bd.device_id = se.device_id
      left join bndn bn using(txn_id)
      left join acc a on a.account_id = f.account_id
      left join cus cu on cu.customer_id = a.customer_id
      asof left join mob m on m.customer_id = a.customer_id and f.txn_ts >= m.change_ts
      where (f.month between '2024-07' and '2025-06' and (rp.txn_id is not null or hash(f.txn_id) % 50 = 0))
         or (f.month = '2025-07' and (rp.txn_id is not null or hash(f.txn_id) % 10 = 0))
         or f.month >= '2025-10'
    ) to '{dst}.tmp' (format parquet)""")
    os.replace(dst + ".tmp", dst)
    n = c.execute(f"select part, count(*), sum(y) from '{dst}' group by 1 order by 1").fetchall()
    print(b, round(time.time() - tb), "s", n, flush=True)
    for t in ["deb", "f1", "f2", "cpd", "cpf", "rcp", "cprep", "ses", "bnd", "bndn"]:
        c.execute(f"drop table if exists {t}")
print("T2 FEATURES DONE", round(time.time() - t0), "s")
