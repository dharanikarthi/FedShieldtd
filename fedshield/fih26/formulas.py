"""Exact definitions of the FIH26 contract-v1 features, transcribed from the feature build
(D:/datasets/analysis/nb0/nb0_features.py). Every feature is computed AS OF the snapshot date T, from data
strictly before T. Windows: d ∈ {30, 90, 180} days before T. "OK" = successful, non-system transactions
(status_std = 'SUCCESS' and not is_system_entry).

FORMULAS[name] = (plain-language formula, DuckDB expression, build step)."""

OK = "not is_system_entry and status_std = 'SUCCESS'"


def _windows():
    out = {}
    for d in (30, 90, 180):
        w = f"txn_ts in [T − {d}d, T) and {OK}"
        out.update({
            f"n_cr_{d}": (f"Number of credits (money in) in the {d} days before T", f"count(*) filter (where ago < {d} and OK and dc = 'C')", "transactions"),
            f"n_dr_{d}": (f"Number of debits (money out) in the {d} days before T", f"count(*) filter (where ago < {d} and OK and dc = 'D')", "transactions"),
            f"sum_cr_{d}": (f"Σ credit amounts (₹) in the {d} days before T", f"coalesce(sum(amount) filter (where ago < {d} and OK and dc = 'C'), 0)", "transactions"),
            f"sum_dr_{d}": (f"Σ debit amounts (₹) in the {d} days before T", f"coalesce(sum(amount) filter (where ago < {d} and OK and dc = 'D'), 0)", "transactions"),
            f"max_cr_{d}": (f"Largest single credit (₹) in the {d} days before T", f"max(amount) filter (where ago < {d} and OK and dc = 'C')", "transactions"),
            f"max_dr_{d}": (f"Largest single debit (₹) in the {d} days before T", f"max(amount) filter (where ago < {d} and OK and dc = 'D')", "transactions"),
            f"ncp_in_{d}": (f"Distinct counterparties paying in, {d} days before T", f"count(distinct cp_identifier) filter (where ago < {d} and OK and dc = 'C')", "transactions"),
            f"ncp_out_{d}": (f"Distinct counterparties paid, {d} days before T", f"count(distinct cp_identifier) filter (where ago < {d} and OK and dc = 'D')", "transactions"),
            f"active_days_{d}": (f"Distinct days with ≥1 transaction, {d} days before T", f"count(distinct txn_ts::date) filter (where ago < {d} and OK)", "transactions"),
            f"cr_dr_ratio_{d}": (f"sum_cr_{d} / (sum_dr_{d} + 1)", f"sum_cr_{d} / (sum_dr_{d} + 1)", "derived"),
            f"net_flow_{d}": (f"sum_cr_{d} − sum_dr_{d} (₹ kept in the account)", f"sum_cr_{d} - sum_dr_{d}", "derived"),
        })
    return out


FORMULAS = {
    **_windows(),
    # ---- amounts, timing, channels (180 days before T, OK transactions)
    "amt_std_180": ("Standard deviation of transaction amounts, 180 days", "stddev(amount) filter (where OK)", "transactions"),
    "amt_mean_180": ("Mean transaction amount (₹), 180 days", "avg(amount) filter (where OK)", "transactions"),
    "round_1k_share": ("Share of transactions that are round thousands (≥ ₹1,000 and amount mod 1,000 = 0)", "avg((amount >= 1000 and amount % 1000 = 0)::int) filter (where OK)", "transactions"),
    "round_10k_share": ("Share of transactions that are round ten-thousands", "avg((amount >= 10000 and amount % 10000 = 0)::int) filter (where OK)", "transactions"),
    "near_threshold_share": ("Share of amounts just under a reporting limit: ₹45,000–49,999, ₹9,000–9,999 or ₹1.9–2 lakh",
                             "avg(((amount between 45000 and 49999.99) or (amount between 9000 and 9999.99) or (amount between 190000 and 199999.99))::int) filter (where OK)", "transactions"),
    "n_near_50k": ("Count of transactions of ₹45,000–49,999 (just under ₹50k)", "count(*) filter (where OK and amount between 45000 and 49999.99)", "transactions"),
    "night_share": ("Share of transactions between 00:00 and 06:00 (timestamped rows only)", "avg((hour(txn_ts) < 6)::int) filter (where OK and ts_precision <> 'date')", "transactions"),
    "weekend_share": ("Share of transactions on Saturday or Sunday", "avg((dayofweek(txn_ts) in (0, 6))::int) filter (where OK)", "transactions"),
    "salary_day_share": ("Share of transactions on days 1–5 or 28–31 of the month", "avg((day(txn_ts) <= 5 or day(txn_ts) >= 28)::int) filter (where OK)", "transactions"),
    "failed_share": ("Share of (non-system) transactions that failed", "avg((status_std = 'FAILED')::int) filter (where not is_system_entry)", "transactions"),
    "reversal_share": ("Share of (non-system) transactions that were reversed", "avg((status_std = 'REVERSAL')::int) filter (where not is_system_entry)", "transactions"),
    "cash_share": ("Share of transactions in cash, ATM or AEPS", "avg((channel_std in ('CASH','ATM','AEPS'))::int) filter (where OK)", "transactions"),
    "upi_share": ("Share of transactions over UPI", "avg((channel_std = 'UPI')::int) filter (where OK)", "transactions"),
    "neft_imps_share": ("Share over IMPS, NEFT or RTGS", "avg((channel_std in ('IMPS','NEFT','RTGS'))::int) filter (where OK)", "transactions"),
    "pos_share": ("Share of card (POS) transactions", "avg((channel_std = 'POS')::int) filter (where OK)", "transactions"),
    "cheque_share": ("Share of cheque transactions", "avg((channel_std = 'CHEQUE')::int) filter (where OK)", "transactions"),
    "cp_individual_share": ("Share of transactions with individuals (not merchants)", "avg((cp_type = 'individual')::int) filter (where OK)", "transactions"),
    "cp_merchant_share": ("Share of transactions with merchants", "avg((cp_type = 'merchant')::int) filter (where OK)", "transactions"),
    "min_bal_after_dr": ("Lowest balance left after a debit (₹), 180 days", "min(balance_after) filter (where OK and dc = 'D')", "transactions"),
    "mean_bal": ("Mean balance after each transaction (₹), 180 days", "avg(balance_after) filter (where OK)", "transactions"),
    "low_bal_after_dr_share": ("Share of debits that leave under ₹100 in the account", "avg((balance_after < 100)::int) filter (where OK and dc = 'D')", "transactions"),
    "days_since_last_txn": ("Days from the last transaction to T", "min(date_diff('day', txn_ts, T))", "transactions"),
    "n_small_cr_180": ("Number of small credits (< ₹2,000), 180 days", "count(*) filter (where OK and dc = 'C' and amount < 2000)", "transactions"),
    "ts_precision": ("Timestamp precision of the bank's feed (time or date only)", "any_value(ts_precision)", "transactions"),
    # ---- pass-through (daily credit/debit totals)
    "passthrough_48h_share": ("Σ min(credit_day, debit_day + debit_next_day) / Σ credits: share of money in that leaves within 48 h",
                              "sum(least(cr, dr + case when dt_next = dt + 1 then dr_next else 0 end)) / nullif(sum(cr), 0)", "pass-through"),
    "passthrough_24h_share": ("Σ min(credit_day, debit_day) / Σ credits: share of money in that leaves the same day", "sum(least(cr, dr)) / nullif(sum(cr), 0)", "pass-through"),
    "peak_day_share": ("Busiest day's (credit + debit) / total over 180 days", "max(cr + dr) / nullif(sum(cr + dr), 0)", "pass-through"),
    "longest_gap_days": ("Longest gap in days between two active days", "max(date_diff('day', dt_prev, dt))", "pass-through"),
    # ---- account and customer profile at T
    "acct_age_days": ("Days from account opening to T", "date_diff('day', open_date, T)", "static"),
    "cust_age_years": ("Customer age in years at T", "date_diff('day', dob, T) / 365.25", "static"),
    "tenure_days": ("Days since the customer relationship started", "date_diff('day', relationship_start_date, T)", "static"),
    "days_since_kyc_update": ("Days since the last KYC update", "date_diff('day', kyc_last_updated, T)", "static"),
    "product_family": ("Account product family (categorical)", "accounts_snapshot.product_family", "static"),
    "product_code": ("Bank product code (categorical)", "accounts_snapshot.product_code", "static"),
    "scheme_type": ("Scheme type, e.g. BSBDA / Jan Dhan (categorical)", "accounts_snapshot.scheme_type", "static"),
    "open_channel": ("Channel the account was opened through (categorical)", "accounts_snapshot.open_channel", "static"),
    "mode_of_operation": ("Single / joint operation (categorical)", "accounts_snapshot.mode_of_operation", "static"),
    "has_nomination": ("Nomination registered (categorical)", "accounts_snapshot.has_nomination", "static"),
    "minor": ("Minor's account (0/1)", "minor_flag::int", "static"),
    "debit_card": ("Debit card issued (0/1)", "debit_card_flag::int", "static"),
    "cheque_book": ("Cheque book issued (0/1)", "cheque_book_flag::int", "static"),
    "upi_enabled": ("UPI enabled (0/1)", "upi_flag::int", "static"),
    "mobile_banking": ("Mobile banking enabled (0/1)", "mobile_banking_flag::int", "static"),
    "net_banking": ("Internet banking enabled (0/1)", "internet_banking_flag::int", "static"),
    "sms_alert": ("SMS alerts enabled (0/1)", "sms_alert_flag::int", "static"),
    "od_limit": ("Overdraft limit (₹)", "accounts_snapshot.od_limit", "static"),
    "sourced_by_type": ("Who sourced the account (agent/branch/digital; digits stripped)", "regexp_replace(sourced_by, '[0-9]+', '')", "static"),
    "gender": ("Customer gender (categorical)", "customers.gender", "static"),
    "occupation": ("Customer occupation (categorical)", "customers.occupation", "static"),
    "declared_annual_income": ("Declared annual income (₹)", "customers.declared_annual_income", "static"),
    "income_band": ("Income band (categorical)", "customers.income_band", "static"),
    "rural_urban": ("Customer's area type (categorical)", "customers.rural_urban", "static"),
    "preferred_language": ("Preferred language (categorical)", "customers.preferred_language", "static"),
    "kyc_flags": ("KYC flags (categorical)", "customers.kyc_flags", "static"),
    "kyc_risk_rating": ("KYC risk rating (categorical)", "customers.kyc_risk_rating", "static"),
    "customer_type": ("Customer type (categorical)", "customers.customer_type", "static"),
    "pan_available": ("PAN on file (0/1)", "pan_available::int", "static"),
    "aadhaar_seeded": ("Aadhaar seeded (0/1)", "aadhaar_seeded::int", "static"),
    "email_available": ("Email on file (0/1)", "email_available::int", "static"),
    "pin_differs_from_branch": ("Customer PIN code differs from the branch's (0/1)", "(customers.pin <> branches.pin)::int", "static"),
    "branch_rural_urban": ("Branch area type (categorical)", "branches.rural_urban", "static"),
    "n_accounts_customer": ("Accounts the customer holds at this bank", "count(*) over (partition by snap, customer_id)", "static"),
    "n_joint": ("Joint holders linked to the account", "count(*) filter (where role = 'joint')", "roles"),
    "n_nominee": ("Nominees linked to the account", "count(*) filter (where role = 'nominee')", "roles"),
    "n_guardian": ("Guardians linked to the account", "count(*) filter (where role = 'guardian')", "roles"),
    # ---- digital (D3; NaN when the bank has no session feed → has_sessions = 0)
    "n_sessions_180": ("App/web sessions in the 180 days before T", "count(*) over sessions with start_ts in [T−180d, T)", "sessions"),
    "n_sessions_30": ("Sessions in the 30 days before T", "count(*) filter (where date_diff('day', start_ts, T) < 30)", "sessions"),
    "n_devices_180": ("Distinct devices used, 180 days", "count(distinct device_id)", "sessions"),
    "n_ips_180": ("Distinct IP addresses, 180 days", "count(distinct ip_address)", "sessions"),
    "active_call_share": ("Share of sessions with a phone call active (coached-victim / remote-control signal)", "avg(active_call_flag::int)", "sessions"),
    "screen_share_share": ("Share of sessions with screen sharing on", "avg(screen_share_flag::int)", "sessions"),
    "n_new_payee_sessions": ("Sessions in which a new payee was added", "sum(new_payee_added::int)", "sessions"),
    "n_geo_cells": ("Distinct ~10 km location cells of sessions", "count(distinct round(geo_lat,1) || '_' || round(geo_lon,1))", "sessions"),
    "mean_session_s": ("Mean session length (seconds)", "avg(date_diff('second', start_ts, end_ts))", "sessions"),
    "n_auth_methods": ("Distinct login methods used", "count(distinct auth_method)", "sessions"),
    "n_device_bindings": ("Devices bound to the account, 180 days", "count(distinct device_id) over bindings with bind_ts in [T−180d, T)", "devices"),
    "max_customers_per_device": ("Most customers bound to any one of the account's devices", "max(n distinct customer_id per device_id)", "devices"),
    "days_since_last_binding": ("Days since the last device binding", "date_diff('day', max(bind_ts), T)", "devices"),
    "n_mobile_changes": ("Registered mobile number changes, 180 days", "count(*) over mobile_number_changes with change_ts in [T−180d, T)", "mobile changes"),
    "days_since_mobile_change": ("Days since the last mobile number change", "date_diff('day', max(change_ts), T)", "mobile changes"),
    # ---- pre-T history (existence only; outcomes excluded)
    "n_alerts_before_T": ("Bank alerts on the account, 180 days before T", "count(*) over alerts with alert_date in [T−180d, T)", "alerts/liens"),
    "n_alert_passthrough": ("Alerts with reason RAPID_PASS_THROUGH", "count(*) filter (where reason = 'RAPID_PASS_THROUGH')", "alerts/liens"),
    "n_alert_newacct": ("Alerts with reason NEW_ACCOUNT_HIGH_INFLOW", "count(*) filter (where reason = 'NEW_ACCOUNT_HIGH_INFLOW')", "alerts/liens"),
    "n_alert_turnover": ("Alerts with reason CREDIT_TURNOVER_ABOVE_PROFILE", "count(*) filter (where reason = 'CREDIT_TURNOVER_ABOVE_PROFILE')", "alerts/liens"),
    "days_since_alert": ("Days since the most recent alert", "min(date_diff('day', alert_date, T))", "alerts/liens"),
    "n_liens_before_T": ("Liens marked on the account, 180 days before T (secondary analysis only)", "count(*) over liens with marked_ts in [T−180d, T)", "alerts/liens"),
    "lien_amt_before_T": ("Σ lien amounts (₹), 180 days before T (secondary analysis only)", "sum(lien_amount)", "alerts/liens"),
    "days_since_lien": ("Days since the most recent lien (secondary analysis only)", "min(date_diff('day', marked_ts, T))", "alerts/liens"),
    "n_complaints_before_T": ("Fraud complaints naming the account, 180 days before T", "count(*) over complaints with complaint_ts in [T−180d, T)", "alerts/liens"),
    # ---- own-bank flag history (time-gated: flags strictly before T)
    "n_devices_shared_with_prior_mules": ("Account's devices also bound to an account flagged as mule in the 6 months before T", "count(distinct device_id) ∩ devices of mules flagged in [T−6m, T)", "flag history"),
    "n_payees_shared_with_prior_mules": ("Account's payees also paid by a mule flagged in the 6 months before T", "count(distinct payee_ref) ∩ payees of mules flagged in [T−6m, T)", "flag history"),
    "branch_prior_mule_rate": ("Mules flagged at the account's branch in the 6 months before T / accounts open at the branch", "n_mule(branch, [T−6m, T)) / n_accounts(branch, open_date ≤ T)", "flag history"),
    # ---- own-bank payee graph (months before T)
    "n_payees": ("Distinct payees paid in the 6 months before T", "count(distinct payee_ref)", "payee graph"),
    "n_payee_txn": ("Payments to those payees", "sum(n_txn)", "payee graph"),
    "max_payee_own_payers": ("Most own-bank payers any one of the account's payees has", "max(n distinct account_id paying the payee)", "payee graph"),
    "mean_payee_own_payers": ("Average own-bank payers of the account's payees", "avg(n distinct account_id paying the payee)", "payee graph"),
    # ---- lending / deposits (D4) before T
    "n_loans": ("Loans disbursed to the customer before T", "count(*) over loans with disbursal_date < T", "lending"),
    "n_fds": ("Fixed deposits opened before T", "count(*) over fixed_deposits with open_date < T", "lending"),
    "n_mandates": ("Mandates (auto-debits) on the account before T", "count(*) over mandates with start_date < T", "lending"),
    "n_loan_apps": ("Loan applications before T", "count(*) over loan_applications with app_ts < T", "lending"),
    "n_emi_bounces": ("EMI bounces in the 180 days before T", "count(*) over loan_repayments where bounce_flag and paid_date in [T−180d, T)", "lending"),
    # ---- network scope (cross-bank; PSI-matched identifiers; used only in R2 / the PSI arm)
    "net_n_other_banks_pan": ("Other member banks where the same PAN (hashed) holds an account", "count(distinct bank_id) over customers with the same pan_hash − 1", "network (PSI)"),
    "net_n_other_banks_aadhaar": ("Other member banks with the same Aadhaar (hashed)", "count(distinct bank_id) over the same aadhaar_hash − 1", "network (PSI)"),
    "net_n_other_banks_mobile": ("Other member banks with the same mobile number (hashed)", "count(distinct bank_id) over the same mobile_hash − 1", "network (PSI)"),
    "net_max_payee_n_banks": ("Most banks whose customers pay any one of the account's payees (6 months)", "max(count(distinct bank_id) per payee_identifier)", "network (PSI)"),
    "net_mean_payee_n_banks": ("Average banks per payee of the account", "avg(count(distinct bank_id) per payee_identifier)", "network (PSI)"),
    # ---- derived
    "has_sessions": ("1 if the bank has session data for the account, else 0 (missing-block flag)", "(n_sessions_180 is not null)::bigint", "derived"),
    "has_balance": ("1 if balances are present, else 0", "(mean_bal is not null)::bigint", "derived"),
    "recent_vs_base_cnt": ("Transactions in last 30 d ÷ (monthly average over 180 d + 1)", "(n_cr_30 + n_dr_30) / ((n_cr_180 + n_dr_180) / 6 + 1)", "derived"),
    "recent_vs_base_amt": ("₹ moved in last 30 d ÷ (monthly average over 180 d + 1)", "(sum_cr_30 + sum_dr_30) / ((sum_cr_180 + sum_dr_180) / 6 + 1)", "derived"),
    "turnover_to_income": ("Annualised credits ÷ declared annual income", "(sum_cr_180 * 2) / (declared_annual_income + 1)", "derived"),
    "new_acct_flag_90": ("Account opened less than 90 days before T (0/1)", "coalesce(acct_age_days < 90, false)::bigint", "derived"),
    "new_acct_cr_90": ("Credits in 90 days, only for accounts younger than 90 days", "case when acct_age_days < 90 then sum_cr_90 end", "derived"),
    "small_in_large_out": ("Small credits × (largest debit ÷ average amount): many small in, large out", "n_small_cr_180 * (max_dr_180 / (amt_mean_180 + 1))", "derived"),
}
