p = "D:/datasets/analysis/nb0/nb0_features.py"
s = open(p, encoding="utf-8").read()
i = s.index('step("alerts_liens"'); j = s.index("# ---------- own-bank flag history")
s = s[:i] + '''step("alerts_liens", f"""create table f_hist as
  with al as (select e.snap, e.account_id, count(*) n_alerts_before_T,
      count(*) filter (where a.reason = 'RAPID_PASS_THROUGH') n_alert_passthrough,
      count(*) filter (where a.reason = 'NEW_ACCOUNT_HIGH_INFLOW') n_alert_newacct,
      count(*) filter (where a.reason = 'CREDIT_TURNOVER_ABOVE_PROFILE') n_alert_turnover,
      min(date_diff('day', a.alert_date, e.T)) days_since_alert
    from ent e join read_parquet('{D1}/labels_train/alerts_*.parquet') a on a.account_id = e.account_id and a.alert_date < e.T group by all),
  li as (select e.snap, e.account_id, count(*) n_liens_before_T, sum(l.lien_amount) lien_amt_before_T, min(date_diff('day', l.marked_ts, e.T)) days_since_lien
    from ent e join '{D1}/labels_train/liens.parquet' l on l.account_id = e.account_id and l.marked_ts < e.T group by all),
  co as (select e.snap, e.account_id, count(*) n_complaints_before_T
    from ent e join '{D1}/labels_train/complaints.parquet' k on k.account_id = e.account_id and k.complaint_ts < e.T group by all)
  select e.snap, e.account_id, al.* exclude (snap, account_id), li.* exclude (snap, account_id), co.* exclude (snap, account_id)
  from ent e left join al using(snap, account_id) left join li using(snap, account_id) left join co using(snap, account_id)""")

''' + s[j:]
i = s.index('step("d4"'); j = s.index("# ---------- network scope")
s = s[:i] + '''step("d4", f"""create table f_d4 as
  with lo as (select e.snap, e.account_id, count(*) n_loans from ent e join '{D4}/loans.parquet' l on l.customer_id = e.customer_id and l.disbursal_date < e.T group by all),
  fd as (select e.snap, e.account_id, count(*) n_fds from ent e join '{D4}/fixed_deposits.parquet' f on f.customer_id = e.customer_id and f.open_date < e.T group by all),
  md as (select e.snap, e.account_id, count(*) n_mandates from ent e join '{D4}/mandates.parquet' m on m.account_id = e.account_id and m.start_date < e.T group by all),
  ap as (select e.snap, e.account_id, count(*) n_loan_apps from ent e join '{D4}/loan_applications.parquet' a on a.customer_id = e.customer_id and a.app_ts < e.T group by all),
  bo as (select e.snap, e.account_id, count(*) n_emi_bounces from ent e join '{D4}/loans.parquet' l on l.customer_id = e.customer_id
         join '{D4}/loan_repayments.parquet' r on r.loan_id = l.loan_id and try_cast(r.paid_date as date) < e.T and r.bounce_flag group by all)
  select e.snap, e.account_id, lo.n_loans, fd.n_fds, md.n_mandates, ap.n_loan_apps, bo.n_emi_bounces
  from ent e left join lo using(snap, account_id) left join fd using(snap, account_id) left join md using(snap, account_id)
  left join ap using(snap, account_id) left join bo using(snap, account_id)""")

''' + s[j:]
old = s[s.index('step("assemble"'):s.index('df = c.execute("select * from feats").df()')]
s = s.replace(old, '''step("assemble", f"""create table feats as select e.account_id, e.snap, e.bank_id bank,
  {", ".join(f"{t}.* exclude (snap, account_id)" for t in tabs)} from ent e {joins}""")
''')
s = s.replace('(select count(*) from acc a2 where a2.customer_id = a.customer_id and a2.open_date <= e.T) n_accounts_customer',
              'count(*) over (partition by e.snap, a.customer_id) n_accounts_customer')
open(p, "w", encoding="utf-8").write(s); print("patched")
