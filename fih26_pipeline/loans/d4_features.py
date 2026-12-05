"""D4 Task 1 (loan default within 12 months): one row per loan, using only what is known ON OR BEFORE disbursal.

    python d4_features.py ROOT OUT_PARQUET

Rows: training cohort (labels_train/credit_targets, disbursed 2024-04..2024-09) + evaluation scope
(sample_submission_loan_default.csv, disbursed 2024-10..2025-03).
Excluded on purpose (verified traps / rule breaks, see d4_README.md):
- loans.status (withheld for eval; npa/written_off = the label for training);
- loan_schedule shape (count of instalments vs tenure, schedule EMI vs loan EMI): rewritten after
  default/prepayment -> defaulters 0.87 vs 0.57 instalments/tenure; post-disbursal information;
- mandates.presentations/bounces (cumulative to 2025-09-30), FD closure after disbursal, any repayment or
  D1 transaction after disbursal (TASKS: outside the task);
- disbursal calendar month (train Apr-Sep vs eval Oct-Mar: pure season shift).
D1 cash-flow window: 90 days before disbursal, clipped at the D1 start (2024-04-01); amounts are per 30 days
over the covered days, NULL when fewer than 21 days are covered (early training loans), so train and eval
features mean the same thing.
"""
import os
import sys
import time

import duckdb

ROOT, OUT = sys.argv[1], sys.argv[2]
L, D1, D3 = f"{ROOT}/archive (6)", f"{ROOT}/archive (8)", f"{ROOT}/archive (7)"
c = duckdb.connect()
c.execute(f"SET memory_limit='{os.environ.get('D4_MEM', '1500MB')}'; SET threads={os.environ.get('D4_THREADS', '2')}; "
          f"SET preserve_insertion_order=false; SET temp_directory='{os.environ.get('D4_TMP', 'D:/datasets/analysis/tmp')}'")
t0 = time.time()
c.execute(f"""create table base as
  select l.*, t.target_default_12m::int y, t.target_dpd30_6m::int y30, 'train' part
    from '{L}/loans.parquet' l join '{L}/labels_train/credit_targets.parquet' t using(loan_id)
  union all by name
  select l.*, null y, null y30, 'test' part
    from '{L}/loans.parquet' l join (select loan_id from '{L}/sample_submission_loan_default.csv') e using(loan_id)""")
c.execute("alter table base drop column status")
print("base", c.execute("select part, count(*), sum(y) from base group by 1").fetchall(), flush=True)

# application + customer's credit history before this disbursal
c.execute(f"create table app as select * from '{L}/loan_applications.parquet'")
c.execute(f"create table allloans as select loan_id, customer_id, account_id, disbursal_date, principal, emi, product from '{L}/loans.parquet'")
c.execute(f"""create table hist as select b.loan_id,
   (select count(*) from app a where a.customer_id = b.customer_id and a.app_ts < b.disbursal_date - interval 1 day) n_apps_before,
   (select count(*) from app a where a.customer_id = b.customer_id and a.app_ts < b.disbursal_date - interval 1 day and a.decision = 'rejected') n_rej_before,
   (select count(*) from app a where a.customer_id = b.customer_id and a.app_ts between b.disbursal_date - interval 180 day and b.disbursal_date and a.application_id <> b.application_id) n_apps_180d,
   (select count(*) from allloans o where o.customer_id = b.customer_id and o.disbursal_date < b.disbursal_date) n_prior_loans,
   (select count(*) from allloans o where o.customer_id = b.customer_id and o.disbursal_date < b.disbursal_date and o.disbursal_date >= b.disbursal_date - interval 365 day) n_loans_365d,
   (select sum(o.emi) from allloans o where o.customer_id = b.customer_id and o.disbursal_date < b.disbursal_date and o.disbursal_date >= b.disbursal_date - interval 1095 day) prior_emi_3y
  from base b""")
# prior loans' delinquency and bounces, only months/payments before this disbursal
c.execute(f"""create table perfh as select b.loan_id, max(p.dpd) prior_max_dpd, avg((p.dpd > 0)::int) prior_share_dpd, count(*) prior_perf_months
  from base b join allloans o on o.customer_id = b.customer_id and o.loan_id <> b.loan_id
  join '{L}/loan_monthly_perf.parquet' p on p.loan_id = o.loan_id and p.month < strftime(b.disbursal_date, '%Y-%m') group by 1""")
c.execute(f"""create table reph as select b.loan_id, count(*) prior_inst_paid, sum(r.bounce_flag::int) prior_bounces, max(r.dpd_at_payment) prior_max_dpd_paid
  from base b join allloans o on o.customer_id = b.customer_id and o.loan_id <> b.loan_id
  join '{L}/loan_repayments.parquet' r on r.loan_id = o.loan_id and try_cast(r.paid_date as date) < b.disbursal_date::date group by 1""")
# deposits / mandates / OD-CC held at disbursal (dated fields only)
c.execute(f"""create table fdh as select b.loan_id, count(*) n_fd, sum(f.amount) fd_amt
  from base b join '{L}/fixed_deposits.parquet' f on f.customer_id = b.customer_id and f.open_date < b.disbursal_date
   and (try_cast(f.closure_date as date) is null or try_cast(f.closure_date as date) >= b.disbursal_date::date) group by 1""")
c.execute(f"""create table mdh as select b.loan_id, count(*) n_mandates, sum(m.max_amount) mandate_max_amt,
   count(*) filter (where m.purpose ilike '%emi%' or m.purpose ilike '%loan%') n_loan_mandates
  from base b join '{L}/mandates.parquet' m on m.account_id = b.account_id and m.start_date < b.disbursal_date
   and (try_cast(m.revoked_date as date) is null or try_cast(m.revoked_date as date) >= b.disbursal_date::date) group by 1""")
c.execute(f"""create table odh as select b.loan_id, avg(o.avg_util) od_avg_util, max(o.max_util) od_max_util, sum(o.days_overdrawn) od_days_overdrawn
  from base b join '{L}/od_cc_facilities.parquet' f on f.account_id = b.account_id
  join '{L}/od_cc_monthly.parquet' o on o.account_id = f.account_id and o.month < strftime(b.disbursal_date, '%Y-%m')
   and o.month >= strftime(b.disbursal_date - interval 180 day, '%Y-%m') group by 1""")
print("loan history done", round(time.time() - t0), "s", flush=True)

# D1 cash flow of the loan's operative account, 90 days before disbursal
c.execute("create table win as select loan_id, account_id, bank_id, disbursal_date::date d1, greatest(disbursal_date::date - 90, date '2024-04-01') d0 from base")
c.execute("create table cf (loan_id varchar, n_cr int, amt_cr double, n_dr int, amt_dr double, n_fail_dr int, n_charges int, amt_charges double, "
          "amt_cash_wd double, amt_dr_bank double, n_cp_cr int, max_cr double, bal_mean double, bal_min double, bal_last double, n_days_low int, n_days int)")
for b in [r[0] for r in c.execute("select distinct bank_id from base").fetchall()]:
    months = [r[0] for r in c.execute(f"select distinct strftime(d, '%Y-%m') from (select unnest(generate_series(min(d0), max(d1), interval 1 day))::date d from win where bank_id = '{b}')").fetchall()]
    files = [f"'{D1}/transactions_{b}/month={m}/*.parquet'" for m in months if os.path.isdir(f"{D1}/transactions_{b}/month={m}")]
    c.execute(f"""insert into cf select w.loan_id,
        count(*) filter (where t.dc = 'C' and t.status_std = 'SUCCESS' and not t.is_system_entry),
        sum(t.amount) filter (where t.dc = 'C' and t.status_std = 'SUCCESS' and not t.is_system_entry),
        count(*) filter (where t.dc = 'D' and t.status_std = 'SUCCESS' and not t.is_system_entry),
        sum(t.amount) filter (where t.dc = 'D' and t.status_std = 'SUCCESS' and not t.is_system_entry),
        count(*) filter (where t.dc = 'D' and t.status_std = 'FAILED'),
        count(*) filter (where t.channel_std = 'CHARGES' and t.dc = 'D'),
        sum(t.amount) filter (where t.channel_std = 'CHARGES' and t.dc = 'D'),
        sum(t.amount) filter (where t.dc = 'D' and t.status_std = 'SUCCESS' and t.cp_type = 'cash'),
        sum(t.amount) filter (where t.dc = 'D' and t.status_std = 'SUCCESS' and t.cp_type = 'bank' and not t.is_system_entry),
        count(distinct t.cp_identifier) filter (where t.dc = 'C' and t.status_std = 'SUCCESS'),
        max(t.amount) filter (where t.dc = 'C' and t.status_std = 'SUCCESS' and not t.is_system_entry),
        avg(t.balance_after), min(t.balance_after), arg_max(t.balance_after, t.txn_ts),
        count(distinct t.txn_ts::date) filter (where t.balance_after < 1000),
        any_value(date_diff('day', w.d0, w.d1))
      from win w join read_parquet([{', '.join(files)}]) t on t.account_id = w.account_id
       and t.txn_ts >= w.d0 and t.txn_ts < w.d1
      where w.bank_id = '{b}' group by w.loan_id""")
    print("cash flow", b, len(files), "months", round(time.time() - t0), "s", flush=True)

# assemble
c.execute(f"""copy (select b.loan_id, b.part, b.y, b.y30, b.bank_id, b.product, b.principal, b.interest_rate, b.tenure_months, b.emi,
    b.collateral_type, b.collateral_value, b.ltv, ln(1 + b.principal) log_principal,
    a.requested_amount, a.sanctioned_amount, a.sanctioned_amount / nullif(a.requested_amount, 0) sanc_ratio, b.principal / nullif(a.sanctioned_amount, 0) disb_ratio,
    a.channel app_channel, a.declared_income, a.purpose_text, a.bureau_score_at_app, (a.bureau_score_at_app < 0)::int no_bureau,
    a.interest_rate - b.interest_rate rate_diff, date_diff('day', a.app_ts, b.disbursal_date) app_to_disb_days,
    12 * b.emi / nullif(a.declared_income, 0) emi_to_income, b.principal / nullif(a.declared_income, 0) principal_to_income,
    date_diff('day', cu.dob, b.disbursal_date) / 365.25 age, cu.gender, cu.occupation, cu.income_band, cu.declared_annual_income cust_income,
    cu.rural_urban, date_diff('day', ac.open_date, b.disbursal_date) acct_age_days, ac.product_family acct_family, ac.scheme_type,
    h.n_apps_before, h.n_rej_before, h.n_apps_180d, h.n_prior_loans, h.n_loans_365d, h.prior_emi_3y,
    (coalesce(h.prior_emi_3y, 0) + b.emi) * 12 / nullif(a.declared_income, 0) total_emi_to_income,
    ph.prior_max_dpd, ph.prior_share_dpd, ph.prior_perf_months, rh.prior_inst_paid, rh.prior_bounces, rh.prior_max_dpd_paid,
    coalesce(fd.n_fd, 0) n_fd, fd.fd_amt, coalesce(md.n_mandates, 0) n_mandates, md.mandate_max_amt, coalesce(md.n_loan_mandates, 0) n_loan_mandates,
    od.od_avg_util, od.od_max_util, od.od_days_overdrawn,
    case when cf.n_days >= 21 then 30.0 * cf.amt_cr / cf.n_days end cr_30d,
    case when cf.n_days >= 21 then 30.0 * cf.amt_dr / cf.n_days end dr_30d,
    case when cf.n_days >= 21 then 30.0 * cf.n_cr / cf.n_days end ncr_30d,
    case when cf.n_days >= 21 then 30.0 * cf.n_dr / cf.n_days end ndr_30d,
    case when cf.n_days >= 21 then 30.0 * cf.n_fail_dr / cf.n_days end fail_dr_30d,
    case when cf.n_days >= 21 then 30.0 * cf.n_charges / cf.n_days end charges_30d,
    case when cf.n_days >= 21 then cf.amt_dr / nullif(cf.amt_cr, 0) end dr_cr_ratio,
    case when cf.n_days >= 21 then cf.amt_cash_wd / nullif(cf.amt_dr, 0) end cash_wd_share,
    case when cf.n_days >= 21 then 30.0 * cf.amt_dr_bank / cf.n_days end dr_bank_30d,
    case when cf.n_days >= 21 then b.emi / nullif(30.0 * cf.amt_cr / cf.n_days, 0) end emi_to_inflow,
    case when cf.n_days >= 21 then cf.n_cp_cr end n_payers_cr, case when cf.n_days >= 21 then cf.max_cr end max_cr,
    case when cf.n_days >= 21 then cf.bal_mean end bal_mean, case when cf.n_days >= 21 then cf.bal_min end bal_min,
    case when cf.n_days >= 21 then cf.bal_last end bal_last,
    case when cf.n_days >= 21 then cf.n_days_low / cf.n_days end low_bal_day_share,
    case when cf.n_days >= 21 then b.emi / nullif(cf.bal_mean, 0) end emi_to_bal
  from base b left join app a using(application_id)
  left join '{D1}/customers/customers.parquet' cu on cu.customer_id = b.customer_id
  left join '{D1}/customers/accounts_snapshot.parquet' ac on ac.account_id = b.account_id
  left join hist h using(loan_id) left join perfh ph using(loan_id) left join reph rh using(loan_id)
  left join fdh fd using(loan_id) left join mdh md using(loan_id) left join odh od using(loan_id) left join cf using(loan_id)
  ) to '{OUT}' (format parquet)""")
print("D4 FEATURES DONE", c.execute(f"select part, count(*), sum(y) from '{OUT}' group by 1").fetchall(), round(time.time() - t0), "s")
