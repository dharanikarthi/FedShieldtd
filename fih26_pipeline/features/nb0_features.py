"""NB0 step 8: label-free features as of each snapshot T (one row per account x snapshot).
Dev: D5 (+ full D4). Full: D1 + D3 + D4 (Kaggle).  python -I nb0_features.py [--full]"""
import sys, os, glob, json, time, re
import duckdb, pandas as pd

FULL = "--full" in sys.argv
ROOT = os.environ.get("FIH_ROOT", "D:/datasets"); KAGGLE = os.path.exists("/kaggle/input")
def find(part, local):
    return [p for p in glob.glob("/kaggle/input/*") if part in p][0] if KAGGLE else f"{ROOT}/{local}"
if FULL:
    D1, D3 = find("d1-core", "archive (8)"), find("d3-digital", "archive (7)")
    TX = f"read_parquet('{D1}/transactions_*/*/*.parquet', hive_partitioning=true, union_by_name=true)"
    def TXB(bank): return f"read_parquet('{D1}/transactions_{bank}/*/*.parquet', hive_partitioning=true)"
else:
    D1 = D3 = find("d5-lite", "archive (5)")
    TX = f"read_parquet('{D1}/transactions/harmonised/*/*/*.parquet', hive_partitioning=true)"
    def TXB(bank): return f"read_parquet('{D1}/transactions/harmonised/bank_id={bank}/*/*.parquet', hive_partitioning=true)"
D4 = find("d4-lending", "archive (6)")
ACC_SRC = "(select * from '" + D1 + "/customers/accounts_snapshot.parquet'" + (" union all by name select * from '" + D1 + "/customers/accounts_opened_after_snapshot.parquet'" if os.path.exists(D1 + '/customers/accounts_opened_after_snapshot.parquet') else '') + ")"
OUT = "/kaggle/working/shared/v1" if KAGGLE else f"{ROOT}/work/{'full' if FULL else 'dev'}/shared/v1"
OUT = os.environ.get("FIH_OUT") or OUT
TMP = "/tmp/duckdb_tmp" if KAGGLE else f"{ROOT}/analysis/tmp"
MEM = os.environ.get("FIH_MEM", "14GB" if KAGGLE else "5GB")
c = duckdb.connect(); c.execute(f"SET memory_limit='{MEM}'; SET threads={os.environ.get('FIH_THREADS', '8')}; SET preserve_insertion_order=false; SET temp_directory='{TMP}'; SET max_temp_directory_size='60GiB'")
T0 = time.time(); log = {}
CK = f"{OUT}/_ckpt"; os.makedirs(CK, exist_ok=True)   # every finished piece is saved here; a re-run resumes from it
def by_snap_sql(sql, snap):
    sql = re.sub(r"\bent e\b", f"(select * from ent where snap = '{snap}') e", sql)
    sql = re.sub(r"\bsnaps s\b", f"(select * from snaps where snap = '{snap}') s", sql)
    return sql.replace("from snaps)", f"from snaps where snap = '{snap}')")
def step(name, sql, by_snap=False):
    t = time.time(); m = re.match(r"\s*create table (\w+) as\s", sql)
    if m is None or name in ("assemble", "write"):
        c.execute(sql)
    elif by_snap:
        tab, body = m.group(1), sql[m.end():]
        for snap in [r[0] for r in c.execute("select snap from snaps order by 1").fetchall()]:
            ck = f"{CK}/{tab}_{snap}.parquet"
            if not os.path.exists(ck):
                c.execute(f"copy ({by_snap_sql(body, snap)}) to '{ck}.tmp' (format parquet)"); os.replace(ck + ".tmp", ck)
            print(f"  {name} {snap} {round(time.time() - t)}s", flush=True)
        c.execute(f"create table {tab} as select * from read_parquet('{CK}/{tab}_*.parquet', union_by_name=true)")
    else:
        tab = m.group(1); ck = f"{CK}/{tab}.parquet"
        if os.path.exists(ck):
            c.execute(f"create table {tab} as select * from '{ck}'")
        else:
            c.execute(sql); c.execute(f"copy {tab} to '{ck}.tmp' (format parquet)"); os.replace(ck + ".tmp", ck)
    log[name] = round(time.time() - t, 1); print(f"{name}: {log[name]}s", flush=True)

c.execute(f"create table ent as select account_id, customer_id, bank_id, snap, T::timestamp T from '{OUT}/splits.parquet'")
c.execute("create table snaps as select distinct snap, T from ent")
c.execute(f"create table mule as select account_id, min(flag_date) fd from read_parquet('{D1}/labels_train/mule_flags_*.parquet') group by 1")
c.execute(f"create table acc as select * from {ACC_SRC}")
c.execute(f"create table cus as select * from '{D1}/customers/customers.parquet'")

# ---------- transactions in the 180-day window before each T (behaviour excludes system entries) ----------
# Processed one (snapshot, bank) chunk at a time: the full 4-snapshot window table does not fit in Kaggle's disk/RAM.
def win(d):
    f = f"(ago < {d} and not sys and st = 'SUCCESS')"
    return f"""count(*) filter (where {f} and dc='C') n_cr_{d}, count(*) filter (where {f} and dc='D') n_dr_{d},
      coalesce(sum(amount) filter (where {f} and dc='C'),0) sum_cr_{d}, coalesce(sum(amount) filter (where {f} and dc='D'),0) sum_dr_{d},
      max(amount) filter (where {f} and dc='C') max_cr_{d}, max(amount) filter (where {f} and dc='D') max_dr_{d},
      count(distinct cp) filter (where {f} and dc='C') ncp_in_{d}, count(distinct cp) filter (where {f} and dc='D') ncp_out_{d},
      count(distinct txn_ts::date) filter (where {f}) active_days_{d}"""
OK = "(not sys and st = 'SUCCESS')"
SNAPS = c.execute("select snap, T from snaps order by snap").fetchall()
BANKS = [r[0] for r in c.execute("select distinct bank_id from ent order by 1").fetchall()]
t_tx = time.time()
for snap, T in SNAPS:
    lo = (pd.Timestamp(T) - pd.Timedelta(days=181)).strftime("%Y-%m"); hi = pd.Timestamp(T).strftime("%Y-%m")
    for bank in BANKS:
        if all(os.path.exists(f"{CK}/{t}_{snap}_{bank}.parquet") for t in ("f_tx", "f_pt")):
            continue
        c.execute(f"""create or replace temp table tw as
          select e.snap, e.T, t.account_id, t.txn_ts, t.ts_precision, t.amount, t.dc, t.channel_std ch, t.status_std st,
                 t.cp_identifier cp, t.cp_type, t.balance_after bal, t.is_system_entry sys,
                 date_diff('day', t.txn_ts, e.T) ago
          from {TXB(bank)} t join (select * from ent where snap = '{snap}' and bank_id = '{bank}') e on e.account_id = t.account_id
          where t.month between '{lo}' and '{hi}' and t.txn_ts < e.T and t.txn_ts >= e.T - interval 180 day""")
        for tab, sql in (("f_tx", f""" select snap, account_id, {win(30)}, {win(90)}, {win(180)},
  stddev(amount) filter (where {OK}) amt_std_180, avg(amount) filter (where {OK}) amt_mean_180,
  avg((amount >= 1000 and amount % 1000 = 0)::int) filter (where {OK}) round_1k_share,
  avg((amount >= 10000 and amount % 10000 = 0)::int) filter (where {OK}) round_10k_share,
  avg(((amount between 45000 and 49999.99) or (amount between 9000 and 9999.99) or (amount between 190000 and 199999.99))::int) filter (where {OK}) near_threshold_share,
  count(*) filter (where {OK} and amount between 45000 and 49999.99) n_near_50k,
  avg((hour(txn_ts) < 6)::int) filter (where {OK} and ts_precision <> 'date') night_share,
  avg((dayofweek(txn_ts) in (0,6))::int) filter (where {OK}) weekend_share,
  avg((day(txn_ts) <= 5 or day(txn_ts) >= 28)::int) filter (where {OK}) salary_day_share,
  avg((st = 'FAILED')::int) filter (where not sys) failed_share, avg((st = 'REVERSAL')::int) filter (where not sys) reversal_share,
  avg((ch in ('CASH','ATM','AEPS'))::int) filter (where {OK}) cash_share,
  avg((ch = 'UPI')::int) filter (where {OK}) upi_share, avg((ch in ('IMPS','NEFT','RTGS'))::int) filter (where {OK}) neft_imps_share,
  avg((ch = 'POS')::int) filter (where {OK}) pos_share, avg((ch = 'CHEQUE')::int) filter (where {OK}) cheque_share,
  avg((cp_type = 'individual')::int) filter (where {OK}) cp_individual_share, avg((cp_type = 'merchant')::int) filter (where {OK}) cp_merchant_share,
  min(bal) filter (where {OK} and dc='D') min_bal_after_dr, avg(bal) filter (where {OK}) mean_bal,
  avg((bal < 100)::int) filter (where {OK} and dc='D') low_bal_after_dr_share,
  min(ago) days_since_last_txn,
  count(*) filter (where {OK} and dc='C' and amount < 2000) n_small_cr_180,
  any_value(ts_precision) ts_precision
  from tw group by all"""), ("f_pt", f""" with d as (
  select snap, account_id, txn_ts::date dt, coalesce(sum(amount) filter (where dc='C'),0) cr, coalesce(sum(amount) filter (where dc='D'),0) dr
  from tw where {OK} group by all),
  d2 as (select *, lead(dr) over (partition by snap, account_id order by dt) dr_next, lead(dt) over (partition by snap, account_id order by dt) dt_next,
         lag(dt) over (partition by snap, account_id order by dt) dt_prev from d)
  select snap, account_id,
    sum(least(cr, dr + case when dt_next = dt + 1 then dr_next else 0 end)) / nullif(sum(cr),0) passthrough_48h_share,
    sum(least(cr, dr)) / nullif(sum(cr),0) passthrough_24h_share,
    max(cr + dr) / nullif(sum(cr + dr),0) peak_day_share,
    max(date_diff('day', dt_prev, dt)) longest_gap_days
  from d2 group by all""")):
            ck = f"{CK}/{tab}_{snap}_{bank}.parquet"; c.execute(f"copy ({sql}) to '{ck}.tmp' (format parquet)"); os.replace(ck + ".tmp", ck)
        c.execute("drop table tw")
        print(f"tx {snap} {bank}: {round(time.time() - t_tx)}s", flush=True)
for tab in ("f_tx", "f_pt"):
    c.execute(f"create table {tab} as select * from read_parquet('{CK}/{tab}_*.parquet', union_by_name=true)")
log["tx_chunks"] = round(time.time() - t_tx, 1)

# ---------- static (blacklist excluded: status, status_code_raw, close_date, lien_amount) ----------
step("static", """create table f_st as select e.snap, e.account_id,
  date_diff('day', a.open_date, e.T) acct_age_days, date_diff('day', cu.dob, e.T)/365.25 cust_age_years,
  date_diff('day', cu.relationship_start_date, e.T) tenure_days, date_diff('day', cu.kyc_last_updated, e.T) days_since_kyc_update,
  a.product_family, a.product_code, a.scheme_type, a.open_channel, a.mode_of_operation, a.has_nomination,
  a.minor_flag::int minor, a.debit_card_flag::int debit_card, a.cheque_book_flag::int cheque_book, a.upi_flag::int upi_enabled,
  a.mobile_banking_flag::int mobile_banking, a.internet_banking_flag::int net_banking, a.sms_alert_flag::int sms_alert, a.od_limit,
  regexp_replace(a.sourced_by, '[0-9]+', '') sourced_by_type,
  cu.gender, cu.occupation, cu.declared_annual_income, cu.income_band, cu.rural_urban, cu.preferred_language, cu.kyc_flags,
  cu.kyc_risk_rating, cu.customer_type, cu.pan_available::int pan_available, cu.aadhaar_seeded::int aadhaar_seeded,
  cu.email_available::int email_available, (cu.pin <> b.pin)::int pin_differs_from_branch, b.rural_urban branch_rural_urban,
  count(*) over (partition by e.snap, a.customer_id) n_accounts_customer
  from ent e join acc a using(account_id) join cus cu on cu.customer_id = a.customer_id
  left join read_parquet('""" + f"{D1}/reference/branches.parquet" + """') b on b.branch_id = a.branch_id""")
step("roles", f"""create table f_role as select e.snap, e.account_id, count(*) filter (where "role"='joint') n_joint,
  count(*) filter (where "role"='nominee') n_nominee, count(*) filter (where "role"='guardian') n_guardian
  from ent e left join '{D1}/customers/customer_account_linkage.parquet' l using(account_id) group by all""")

# ---------- digital context (D3; absent for some banks -> NaN + has_sessions flag) ----------
step("sessions", f"""create table f_ses as select e.snap, e.account_id, count(*) n_sessions_180,
  count(distinct s.device_id) n_devices_180, count(distinct s.ip_address) n_ips_180,
  avg(s.active_call_flag::int) active_call_share, avg(s.screen_share_flag::int) screen_share_share,
  sum(s.new_payee_added::int) n_new_payee_sessions, count(distinct round(s.geo_lat,1)||'_'||round(s.geo_lon,1)) n_geo_cells,
  avg(date_diff('second', s.start_ts, s.end_ts)) mean_session_s, count(distinct s.auth_method) n_auth_methods,
  count(*) filter (where date_diff('day', s.start_ts, e.T) < 30) n_sessions_30
  from ent e join read_parquet('{D3}/devices/sessions/*.parquet') s on s.account_id = e.account_id
  where s.start_ts < e.T and s.start_ts >= e.T - interval 180 day group by all""", by_snap=True)
step("devices", f"""create table f_dev as with b as (select * from read_parquet('{D3}/devices/bindings/*.parquet')),
  dc as (select e.snap, b.device_id, count(distinct b.customer_id) n_cust from ent e join b on b.account_id = e.account_id
         where b.bind_ts < e.T and b.bind_ts >= e.T - interval 180 day group by all)
  select e.snap, e.account_id, count(distinct b.device_id) n_device_bindings, max(dc.n_cust) max_customers_per_device,
    date_diff('day', max(b.bind_ts), any_value(e.T)) days_since_last_binding
  from ent e join b on b.account_id = e.account_id and b.bind_ts < e.T and b.bind_ts >= e.T - interval 180 day left join dc on dc.snap = e.snap and dc.device_id = b.device_id
  group by all""")
step("mobile_changes", f"""create table f_mob as select e.snap, e.account_id, count(*) n_mobile_changes,
  date_diff('day', max(m.change_ts), any_value(e.T)) days_since_mobile_change
  from ent e join '{D3}/devices/mobile_number_changes.parquet' m on m.customer_id = e.customer_id where m.change_ts < e.T and m.change_ts >= e.T - interval 180 day group by all""")

# ---------- pre-T event history (existence only; outcomes are blacklisted) ----------
(lambda *a, **k: None)("alerts_liens", f"""create table f_hist as
  with al as (select e.snap, e.account_id, count(*) n_alerts_before_T,
      count(*) filter (where a.reason = 'RAPID_PASS_THROUGH') n_alert_passthrough,
      count(*) filter (where a.reason = 'NEW_ACCOUNT_HIGH_INFLOW') n_alert_newacct,
      count(*) filter (where a.reason = 'CREDIT_TURNOVER_ABOVE_PROFILE') n_alert_turnover,
      min(date_diff('day', a.alert_date, e.T)) days_since_alert
    from ent e join read_parquet('{D1}/labels_train/alerts_*.parquet') a on a.account_id = e.account_id and a.alert_date < e.T and a.alert_date >= e.T - interval 180 day group by all),
  li as (select e.snap, e.account_id, count(*) n_liens_before_T, sum(l.lien_amount) lien_amt_before_T, min(date_diff('day', l.marked_ts, e.T)) days_since_lien
    from ent e join '{D1}/labels_train/liens.parquet' l on l.account_id = e.account_id and l.marked_ts < e.T and l.marked_ts >= e.T - interval 180 day group by all),
  co as (select e.snap, e.account_id, count(*) n_complaints_before_T
    from ent e join '{D1}/labels_train/complaints.parquet' k on k.account_id = e.account_id and k.complaint_ts < e.T and k.complaint_ts >= e.T - interval 180 day group by all)
  select e.snap, e.account_id, al.* exclude (snap, account_id), li.* exclude (snap, account_id), co.* exclude (snap, account_id)
  from ent e left join al using(snap, account_id) left join li using(snap, account_id) left join co using(snap, account_id)""")

# ---------- own-bank flag history (time-gated: flags strictly before T; G0 item 1) ----------
(lambda *a, **k: None)("flag_history", f"""create table f_flag as
  with prior as (select e.snap, m.account_id from ent e join mule m on m.fd < e.T and m.account_id = e.account_id),
  mk as (select s.snap, s.T, m.account_id from snaps s join mule m on m.fd < s.T and m.fd >= s.T - interval 6 month),
  b as (select * from read_parquet('{D3}/devices/bindings/*.parquet')),
  dev_m as (select mk.snap, b.device_id from mk join b on b.account_id = mk.account_id where b.bind_ts < mk.T),
  br as (select mk.snap, a.branch_id, count(*) n_mule from mk join acc a using(account_id) group by all),
  brn as (select s.snap, a.branch_id, count(*) n_acc from snaps s join acc a on a.open_date <= s.T group by all),
  net as (select * from read_parquet('{D3}/network/*/*.parquet', hive_partitioning=true)),
  pay_m as (select distinct mk.snap, n.payee_ref from mk join net n on n.account_id = mk.account_id
            where n.month < date_diff('month', date '2024-04-01', mk.T) + 1),
  acct_dev as (select e.snap, e.account_id, count(distinct dm.device_id) n from ent e join b on b.account_id = e.account_id and b.bind_ts < e.T and b.bind_ts >= e.T - interval 180 day
               join dev_m dm on dm.snap = e.snap and dm.device_id = b.device_id group by all),
  acct_pay as (select e.snap, e.account_id, count(distinct n.payee_ref) n from ent e join net n on n.account_id = e.account_id
               and n.month < date_diff('month', date '2024-04-01', e.T) + 1 join pay_m pm on pm.snap = e.snap and pm.payee_ref = n.payee_ref group by all)
  select e.snap, e.account_id, coalesce(ad.n,0) n_devices_shared_with_prior_mules, coalesce(ap.n,0) n_payees_shared_with_prior_mules,
    coalesce(br.n_mule,0)::double / nullif(brn.n_acc,0) branch_prior_mule_rate
  from ent e join acc a using(account_id)
  left join acct_dev ad on ad.snap = e.snap and ad.account_id = e.account_id
  left join acct_pay ap on ap.snap = e.snap and ap.account_id = e.account_id
  left join br on br.snap = e.snap and br.branch_id = a.branch_id left join brn on brn.snap = e.snap and brn.branch_id = a.branch_id""", by_snap=True)
# own-bank payee graph view (local): payees of the account, how many own-bank payers they have (month < T)
step("payee_local", f"""create table f_pay as with net as (select * from read_parquet('{D3}/network/*/*.parquet', hive_partitioning=true)),
  mon as (select snap, date_diff('month', date '2024-04-01', T) + 1 mlim from snaps),
  pp as (select m.snap, n.payee_ref, count(distinct n.account_id) n_payers from mon m join net n on n.month < m.mlim and n.month >= m.mlim - 6 group by all)
  select e.snap, e.account_id, count(distinct n.payee_ref) n_payees, sum(n.n_txn) n_payee_txn, max(pp.n_payers) max_payee_own_payers,
    avg(pp.n_payers) mean_payee_own_payers
  from ent e join mon m on m.snap = e.snap join net n on n.account_id = e.account_id and n.month < m.mlim and n.month >= m.mlim - 6
  join pp on pp.snap = e.snap and pp.payee_ref = n.payee_ref group by all""", by_snap=True)

# ---------- lending/deposits (D4) as of T ----------
step("d4", f"""create table f_d4 as
  with lo as (select e.snap, e.account_id, count(*) n_loans from ent e join '{D4}/loans.parquet' l on l.customer_id = e.customer_id and l.disbursal_date < e.T group by all),
  fd as (select e.snap, e.account_id, count(*) n_fds from ent e join '{D4}/fixed_deposits.parquet' f on f.customer_id = e.customer_id and f.open_date < e.T group by all),
  md as (select e.snap, e.account_id, count(*) n_mandates from ent e join '{D4}/mandates.parquet' m on m.account_id = e.account_id and m.start_date < e.T group by all),
  ap as (select e.snap, e.account_id, count(*) n_loan_apps from ent e join '{D4}/loan_applications.parquet' a on a.customer_id = e.customer_id and a.app_ts < e.T group by all),
  bo as (select e.snap, e.account_id, count(*) n_emi_bounces from ent e join '{D4}/loans.parquet' l on l.customer_id = e.customer_id
         join '{D4}/loan_repayments.parquet' r on r.loan_id = l.loan_id and try_cast(r.paid_date as date) < e.T and try_cast(r.paid_date as date) >= e.T - interval 180 day and r.bounce_flag group by all)
  select e.snap, e.account_id, lo.n_loans, fd.n_fds, md.n_mandates, ap.n_loan_apps, bo.n_emi_bounces
  from ent e left join lo using(snap, account_id) left join fd using(snap, account_id) left join md using(snap, account_id)
  left join ap using(snap, account_id) left join bo using(snap, account_id)""")

# ---------- network scope (cross-bank; label-free; used in R2 / PSI arm only) ----------
step("network_identity", """create table f_netid as with cb as (
    select 'pan' k, pan_hash h, count(distinct bank_id) nb from cus where pan_hash is not null group by all union all
    select 'aad', aadhaar_hash, count(distinct bank_id) from cus where aadhaar_hash is not null group by all union all
    select 'mob', mobile_hash, count(distinct bank_id) from cus where mobile_hash is not null group by all)
  select e.snap, e.account_id, coalesce(p.nb,1)-1 net_n_other_banks_pan, coalesce(a2.nb,1)-1 net_n_other_banks_aadhaar,
    coalesce(m.nb,1)-1 net_n_other_banks_mobile
  from ent e join cus cu on cu.customer_id = e.customer_id
  left join cb p on p.k='pan' and p.h = cu.pan_hash left join cb a2 on a2.k='aad' and a2.h = cu.aadhaar_hash
  left join cb m on m.k='mob' and m.h = cu.mobile_hash""")
step("network_payee", f"""create table f_netpay as with net as (select * from read_parquet('{D3}/network/*/*.parquet', hive_partitioning=true)),
  pr as (select payee_ref, payee_identifier from '{D3}/payees/payee_registry.parquet'),
  mon as (select snap, T, date_diff('month', date '2024-04-01', T) + 1 mlim from snaps),
  nb as (select m.snap, p.payee_identifier, count(distinct r.bank_id) nb from mon m join '{D3}/payees/payee_registry.parquet' r on r.first_seen_ts < m.T and r.first_seen_ts >= m.T - interval 6 month
         join pr p on p.payee_ref = r.payee_ref group by all)
  select e.snap, e.account_id, max(nb.nb) net_max_payee_n_banks, avg(nb.nb) net_mean_payee_n_banks
  from ent e join mon m on m.snap = e.snap join net n on n.account_id = e.account_id and n.month < m.mlim and n.month >= m.mlim - 6
  join pr on pr.payee_ref = n.payee_ref join nb on nb.snap = e.snap and nb.payee_identifier = pr.payee_identifier group by all""", by_snap=True)

# ---------- assemble ----------
tabs = ["f_tx", "f_pt", "f_st", "f_role", "f_ses", "f_dev", "f_mob", "f_pay", "f_d4", "f_netid", "f_netpay"]
joins = " ".join(f"left join {t} using(snap, account_id)" for t in tabs)
step("assemble", f"""create table feats as select e.account_id, e.snap, e.bank_id bank,
  {", ".join(f"{t}.* exclude (snap, account_id)" for t in tabs)} from ent e {joins}""")
# derived ratios + missing-block flags, computed in DuckDB and written straight to parquet (no full pandas copy in RAM)
cols = [r[0] for r in c.execute("describe feats").fetchall()]
count_cols = [x for x in cols if x.startswith(("n_cr_", "n_dr_", "sum_cr_", "sum_dr_", "ncp_", "active_days_", "n_alert", "n_liens", "n_complaints",
             "n_joint", "n_nominee", "n_guardian", "n_loans", "n_fds", "n_mandates", "n_loan_apps", "n_emi", "n_mobile", "n_device_bindings"))]
der = ["(n_sessions_180 is not null)::bigint has_sessions", "(mean_bal is not null)::bigint has_balance"]
for d in (30, 90, 180):
    der += [f"sum_cr_{d} / (sum_dr_{d} + 1) cr_dr_ratio_{d}", f"sum_cr_{d} - sum_dr_{d} net_flow_{d}"]
der += ["(n_cr_30 + n_dr_30) / ((n_cr_180 + n_dr_180) / 6 + 1) recent_vs_base_cnt",
        "(sum_cr_30 + sum_dr_30) / ((sum_cr_180 + sum_dr_180) / 6 + 1) recent_vs_base_amt",
        "(sum_cr_180 * 2) / (declared_annual_income + 1) turnover_to_income",
        "coalesce(acct_age_days < 90, false)::bigint new_acct_flag_90",
        "case when acct_age_days < 90 then sum_cr_90 end new_acct_cr_90",
        "n_small_cr_180 * (max_dr_180 / (amt_mean_180 + 1)) small_in_large_out"]
sel = ", ".join(f"coalesce({x}, 0) {x}" if x in count_cols else f'"{x}"' for x in cols)
os.makedirs(OUT, exist_ok=True)
step("write", f"copy (select {sel}, {', '.join(der)} from feats) to '{OUT}/features_raw.parquet' (format parquet)")
info = c.execute(f"select * from read_parquet('{OUT}/features_raw.parquet') limit 0").df()
cats = info.select_dtypes(include=["object", "string"]).columns.difference(["account_id", "snap", "bank"])
nrows = c.execute(f"select count(*) from read_parquet('{OUT}/features_raw.parquet')").fetchone()[0]
json.dump({"runtime_s": round(time.time() - T0), "steps": log, "rows": nrows, "cols": info.shape[1], "categoricals": list(cats)},
          open(f"{OUT}/_features_log.json", "w"), indent=1)
print("rows", nrows, "cols", info.shape[1], "total", round(time.time() - T0), "s")
