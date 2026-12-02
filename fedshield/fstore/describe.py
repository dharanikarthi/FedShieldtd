"""Plain-language description (what it is, why it matters for mules/fraud) and a written
formula for every feature shown in the Feature Store page, including the NFPC extras,
registry features, AMLworld adapter features and BAF application fields that are computed
in production code rather than as store definitions.

DESC[name] = (about, formula). formula=None means the store definition already carries one.
Used by fedshield/fstore/build.py (catalogue) and scripts/patch_feature_descriptions.py.
"""

# --------------------------------------------------------------------------- NFPC + AMLworld store definitions
STORE = {
    "n_txn": "How busy the account is. Mule accounts are often quiet, then suddenly carry many transactions.",
    "n_credit": "How many times money came in. Mules receive many small deposits from scam victims.",
    "n_debit": "How many times money went out. Mules forward or withdraw what they receive.",
    "sum_credit": "Total money received over the account's life. Compared with the balance, it shows money moving through rather than staying.",
    "sum_debit": "Total money sent out. For a mule this is close to what came in.",
    "mean_amt": "Average size of a payment.",
    "median_amt": "Typical payment size, not pulled up by one large payment.",
    "std_amt": "How much payment sizes vary. Very uniform amounts can mean scripted transfers.",
    "max_amt": "The single largest payment on the account.",
    "n_reversal": "Reversed or failed transactions. Disputes and chargebacks from victims often show up here.",
    "n_cp": "How many different people or accounts this account dealt with. Mules touch many strangers.",
    "n_cp_in": "How many different senders paid in. Many victims paying one account is a classic mule sign.",
    "n_cp_out": "How many different receivers were paid. A mule forwards to a few onward accounts.",
    "active_days": "On how many days the account was used.",
    "active_months": "In how many months the account was used. Short-lived mules have few.",
    "round_1k_share": "Share of payments that are round thousands. Scam payments are often round numbers.",
    "round_5k_share": "Share of payments that are round multiples of ₹5,000.",
    "n_struct_50k": "Payments just under ₹50,000, the PAN reporting limit. Splitting money to stay under it is 'structuring'.",
    "n_struct_10k": "Payments just under ₹10,000, another common threshold to dodge.",
    "ch_upi_credit": "How much of the activity is money received over UPI, the main channel scam victims pay through.",
    "ch_upi_debit": "How much of the activity is money sent over UPI.",
    "ch_imps": "Share of IMPS transfers: instant, so popular for moving scam money fast.",
    "ch_neft": "Share of NEFT transfers.",
    "ch_atm_wd": "Share of ATM cash withdrawals. Cashing out breaks the money trail.",
    "ch_cash_dep": "Share of cash deposits at the counter or a cash machine.",
    "n_channels": "How many different payment channels were used.",
    "n_mcc": "How many different kinds of merchants were paid. Real customers shop broadly; mules rarely shop at all.",
    "night_share": "Share of activity late at night (11 pm – 5 am).",
    "weekend_share": "Share of activity on weekends.",
    "month_edge_share": "Share of activity around salary days (25th – 5th). Normal salaried accounts peak here.",
    "bal_min": "Lowest balance ever seen. Mules are usually emptied to near zero.",
    "bal_mean": "Average balance after transactions.",
    "bal_max": "Highest balance ever seen.",
    "near_zero_bal_share": "How often a transaction leaves almost nothing in the account. Mules are kept close to empty.",
    "n_ip": "How many different internet addresses the account was used from.",
    "max_txn_day": "The busiest single day. A sudden spike suggests a burst of scam money.",
    "mh_max_txn_1h": "Most transactions packed into any one hour.",
    "mh_max_txn_12h": "Most transactions packed into any 12 hours.",
    "mh_max_txn_1d": "Most transactions in any 24 hours (a rolling window, not a calendar day).",
    "mh_max_txn_7d": "Most transactions in any 7 days.",
    "mh_max_credit_amt_1h": "Most money received within one hour. Victims of one scam often pay in a short burst.",
    "mh_max_credit_amt_1d": "Most money received within any 24 hours.",
    "mh_max_credit_amt_7d": "Most money received within any 7 days.",
    "mh_max_debit_amt_1d": "Most money sent out within any 24 hours.",
    "mh_max_debit_amt_7d": "Most money sent out within any 7 days.",
    "mh_max_upi_7d": "Most UPI payments in any 7 days.",
    "mh_max_atm_7d": "Most ATM transactions in any 7 days.",
    "passthrough_ratio": "How much of what came in also went out. Close to 1 means the account is a pipe, not a wallet.",
    "credit_debit_ratio": "Rupees sent out for every rupee received.",
    "fan_in_out_ratio": "Senders per receiver. Many payers collapsing to one onward account is the mule 'funnel'.",
    "txn_per_cp": "Transactions per party. Low values mean many one-off strangers, typical of scam collections.",
}

# --------------------------------------------------------------------------- NFPC extras (production code)
_Y = "1 if the field is 'Y', else 0"
NFPC = {
    # account / product / KYC fields (as given by the bank)
    "product_code": ("The bank's code for the account product. Some products are used more by mules.", "product_code (categorical, as given)"),
    "avg_balance": ("Average balance the bank reports for the account; negative means overdraft. Mules hold very little.", "avg_balance (as given)"),
    "nomination_flag": ("Whether a nominee is registered. Genuine long-term savers usually add one; throwaway accounts rarely do.", _Y),
    "cheque_allowed": ("Whether the account is allowed a cheque facility.", _Y),
    "cheque_availed": ("Whether the customer actually took a cheque book.", _Y),
    "num_chequebooks": ("Number of cheque books issued.", "count, as given"),
    "kyc_compliant": ("Whether the account's KYC (identity checks) is complete and up to date.", _Y),
    "rural_branch": ("Whether the home branch is rural.", _Y),
    "monthly_avg_balance": ("Average balance over the month (MAB). Low MAB with high flow = money passing through.", "MAB, as given"),
    "quarterly_avg_balance": ("Average balance over the quarter.", "QAB, as given"),
    "daily_avg_balance": ("Average end-of-day balance.", "DAB, as given"),
    "pan_available": ("PAN card on file. Missing documents are more common on mule accounts.", _Y),
    "aadhaar_available": ("Aadhaar on file.", _Y),
    "passport_available": ("Passport on file.", _Y),
    "mobile_banking_flag": ("Mobile banking registered. Mule operators need app access to move money fast.", _Y),
    "internet_banking_flag": ("Internet banking registered.", _Y),
    "atm_card_flag": ("Debit/ATM card issued. Needed to cash out at ATMs.", _Y),
    "demat_flag": ("Demat (investment) account linked. A sign of a real, invested customer.", _Y),
    "credit_card_flag": ("Holds a credit card from the bank. Another sign of an established customer.", _Y),
    "fastag_flag": ("FASTag linked: the customer owns a vehicle. Signals a genuine everyday customer.", _Y),
    "joint_account_flag": ("Whether the account is held jointly.", _Y),
    "nri_flag": ("Customer is a Non-Resident Indian.", _Y),
    "loan_sum": ("Total outstanding loans with the bank. Real customers often borrow; mules usually don't.", "Σ loan outstanding (as given)"),
    "loan_count": ("Number of active loans.", "count, as given"),
    "cc_sum": ("Total credit-card outstanding.", "Σ card outstanding (as given)"),
    "cc_count": ("Number of credit cards.", "count, as given"),
    "od_sum": ("Total overdraft facility.", "Σ overdraft (as given)"),
    "od_count": ("Number of overdraft accounts.", "count, as given"),
    "ka_sum": ("Total balance across the customer's K-family accounts.", "Σ balance, K-family (as given)"),
    "ka_count": ("Number of K-family accounts the customer holds.", "count, as given"),
    "sa_sum": ("Total balance across the customer's savings accounts.", "Σ balance, savings (as given)"),
    "sa_count": ("Number of savings accounts the customer holds. Several fresh accounts can mean an account-renting customer.", "count, as given"),
    "branch_employee_count": ("Staff at the home branch: a proxy for branch size.", "as given"),
    "branch_turnover": ("Business volume of the home branch.", "as given"),
    "branch_asset_size": ("Asset size of the home branch.", "as given"),
    # derived lifecycle / KYC
    "account_age_days": ("How old the account is. Mules are often newly opened.", "as_of − account_opening_date (days)"),
    "customer_age_years": ("Customer's age. Students and the very young are often recruited as mules.", "(as_of − date_of_birth) / 365.25"),
    "relationship_days": ("How long the customer has banked here (across all accounts).", "as_of − relationship_start_date (days)"),
    "days_since_mobile_update": ("Days since the registered mobile number was last changed. A recent change can mean a fraudster took control.", "as_of − last_mobile_update (days; blank if after as_of)"),
    "mobile_changed_after_open": ("Whether the mobile number was changed after the account was opened.", "1 if days_since_mobile_update < account_age_days"),
    "gender_f": ("Customer is female (used only as a model input; fairness is checked separately).", "1 if gender = F"),
    "pin_mismatch_perm": ("Current address PIN differs from permanent address PIN.", "1 if customer_pin ≠ permanent_pin"),
    "pin_mismatch_branch": ("Customer lives in a different PIN code from the home branch.", "1 if customer_pin ≠ branch_pin"),
    "pin_region_mismatch": ("Customer lives in a different region (first 3 PIN digits) from the branch. Accounts opened far from home are a known mule sign.", "1 if ⌊customer_pin/1000⌋ ≠ ⌊branch_pin/1000⌋"),
    "n_accounts_customer": ("How many accounts this customer holds at the bank.", "|{accounts of customer_id}|"),
    "product_family_code": ("Product family: savings, K-family or overdraft.", "S→0, K→1, O→2"),
    "scheme_pmjdy": ("Opened under PM Jan Dhan Yojana (zero-balance inclusion scheme). These accounts are often targeted for renting.", "1 if scheme_code = PMJDY"),
    "scheme_pmsby": ("Enrolled in PM Suraksha Bima (accident insurance).", "1 if scheme_code = PMSBY"),
    "scheme_pmjjby": ("Enrolled in PM Jeevan Jyoti Bima (life insurance).", "1 if scheme_code = PMJJBY"),
    "scheme_apy": ("Enrolled in Atal Pension Yojana.", "1 if scheme_code = APY"),
    "scheme_scss": ("Senior Citizens Savings Scheme account.", "1 if scheme_code = SCSS"),
    "scheme_ssa": ("Sukanya Samriddhi (girl child savings) account.", "1 if scheme_code = SSA"),
    "branch_type_code": ("Home branch type.", "urban→0, semi-urban→1, rural→2"),
    "balance_gap_daily_monthly": ("Daily average balance minus monthly average. A big gap means money arrives and leaves within the month.", "DAB − MAB"),
    # transaction aggregates
    "struct_50k_share": ("Share of payments just under ₹50,000 (₹45k–50k): structuring to stay below the PAN limit.", "mean[45,000 ≤ |a| < 50,000]"),
    "ch_p2a": ("Share of pay-to-account transfers.", "mean[channel = P2A]"),
    "ch_pos": ("Share of card / e-commerce purchases. Genuine customers shop; mules rarely do.", "mean[channel = END]"),
    "ch_cheque": ("Share of cheque transactions.", "mean[channel = CHQ]"),
    "ch_fund_transfer": ("Share of internal fund transfers (in or out).", "mean[channel ∈ {FTD, FTC}]"),
    "bal_std": ("How much the balance swings. Big swings from near-zero = money in, money out.", "sd(balance after each transaction)"),
    "ip_share": ("Share of transactions that carry an IP address (done online rather than in branch/ATM).", "mean[ip is present]"),
    "n_locations": ("Number of distinct places (≈11 km grid) the account was used from.", "|{(round(lat,1), round(lon,1))}|"),
    "lat_std": ("North–south spread of where transactions happen.", "sd(latitude)"),
    "lon_std": ("East–west spread of where transactions happen.", "sd(longitude)"),
    "bank_induced_share": ("Share of bank-initiated entries (charges, interest) rather than customer actions. High = the customer barely uses the account.", "mean[part_txn_type = BI]"),
    "cash_sub_share": ("Share of transactions marked as cash.", "mean[sub_type = CLT_CASH]"),
    "loan_sub_share": ("Share of loan-related transactions.", "mean[sub_type = LOAN]"),
    "atm_deposit_share": ("Share of transactions that went through an ATM / cash machine.", "mean[atm id is present]"),
    "n_bidir": ("Parties the account both received from and sent to. Money going back and forth with the same people can be layering.", "|{cp : cp sent in} ∩ {cp : cp received}|"),
    "bidir_ratio": ("Share of all parties that are two-way.", "n_bidir / max(n_cp, 1)"),
    "top_beneficiary_share": ("Share of all money sent out that went to the single biggest receiver. Mules forward to one handler.", "max_cp Σ debit(cp) / Σ debit"),
    "passthrough_sameday": ("Share of money received that left on the same day.", "Σ_day min(in_d, out_d) / Σ in"),
    "max_gap_days": ("Longest silence between two active days. A long sleep followed by activity is a dormant account being reused.", "max gap between consecutive active days"),
    "median_txn_active_day": ("Typical number of transactions on a day the account is used.", "median_d |{t : day(t) = d}|"),
    "passthrough_48h": ("Share of money received that left the same day or the next.", "Σ_day min(in_d, out_d + out_{d+1}) / Σ in"),
    "txn_after_dormancy": ("Transactions in the 30 days after the account woke from a silence of 90+ days.", "|{t : wake ≤ t < wake + 30d}|, gap ≥ 90d"),
    "n_post_mobile_60d": ("Transactions in the 60 days after the mobile number was changed.", "|{t : m ≤ t < m + 60d}|"),
    "n_pre_mobile_60d": ("Transactions in the 60 days before the mobile number was changed (the baseline).", "|{t : m − 60d ≤ t < m}|"),
    # rolling-window peaks (nfpc_v2)
    "mh_max_credit_avg_ratio_7d_vs_90d": ("How much bigger the average incoming payment got in the last 7 days compared with the 83 days before, at its peak. Catches sudden change in behaviour.", "max_t (cr₇/ncr₇) / ((cr₉₀−cr₇)/(ncr₉₀−ncr₇))"),
    "mh_max_credit_vol_burst_7d_vs_90d": ("Money received in the last 7 days compared with a normal week of the previous 83 days, at its peak.", "max_t cr₇ / ((cr₉₀ − cr₇)/12)"),
    "mh_max_debit_vol_burst_7d_vs_90d": ("Money sent in the last 7 days compared with a normal week before, at its peak.", "max_t dr₇ / ((dr₉₀ − dr₇)/12)"),
    "mh_max_passthrough_1d": ("On the worst day, how much of the money received in 24 hours also went out in those 24 hours.", "max_t min(cr₁, dr₁) / cr₁"),
    "mh_max_upi_1d": ("Most UPI transactions in any 24 hours.", "max_t |{u ∈ UPI : t−1d ≤ u ≤ t}|"),
    "mh_max_imps_1d": ("Most IMPS transfers in any 24 hours.", "max_t |{u ∈ IMPS : t−1d ≤ u ≤ t}|"),
    "mh_max_imps_7d": ("Most IMPS transfers in any 7 days.", "max_t |{u ∈ IMPS : t−7d ≤ u ≤ t}|"),
    "mh_max_neft_1d": ("Most NEFT transfers in any 24 hours.", "max_t |{u ∈ NEFT : t−1d ≤ u ≤ t}|"),
    "mh_max_neft_7d": ("Most NEFT transfers in any 7 days.", "max_t |{u ∈ NEFT : t−7d ≤ u ≤ t}|"),
    "mh_max_atm_1d": ("Most ATM transactions in any 24 hours. Rapid cash-outs empty a mule account.", "max_t |{u ∈ ATM : t−1d ≤ u ≤ t}|"),
    "mh_max_upi_amt_7d": ("Most money moved over UPI in any 7 days.", "max_t Σ_{UPI, t−7d..t} |amount|"),
    "mh_max_atm_amt_7d": ("Most cash taken out at ATMs in any 7 days.", "max_t Σ_{ATM, t−7d..t} |amount|"),
    "mh_max_night_1d": ("Most late-night transactions (11 pm – 7 am) in any 24 hours.", "max_t |{u night : t−1d ≤ u ≤ t}|"),
    "mh_night_share_23_07": ("Share of all transactions between 11 pm and 7 am.", "mean[hour ≥ 23 ∨ hour < 7]"),
    "mh_num_digit_mean": ("Average number of digits in payment amounts (₹4,999 has 4). Shows the usual size band.", "mean(⌊log₁₀|a|⌋ + 1)"),
    "mh_num_digit_std": ("How much the number of digits varies.", "sd(⌊log₁₀|a|⌋ + 1)"),
    "mh_sum_digit_mean": ("Average sum of an amount's digits. Amounts like 49,999 have a very high digit sum: a fingerprint of 'just below the limit' payments.", "mean(Σ digits of |a|)"),
    "mh_sum_digit_std": ("How much the digit sum varies.", "sd(Σ digits of |a|)"),
    "mh_high_digitsum_5digit_share": ("Share of 5-digit payments with digit sum ≥ 30 (e.g. ₹49,9xx), i.e. amounts pushed right up to a threshold.", "mean[5 digits ∧ Σ digits ≥ 30]"),
    "mh_conc_credit_3m_max": ("Most other incoming payments that arrived within 3 minutes of one another. Many victims paying at once.", "max_t |{credits in (t−3min, t)}|"),
    "mh_conc_credit_15m_max": ("Most other incoming payments within 15 minutes.", "max_t |{credits in (t−15min, t)}|"),
    "mh_conc_credit_15m_mean": ("Average number of other incoming payments within 15 minutes of each one.", "mean_t |{credits in (t−15min, t)}|"),
    "mh_conc_debit_3m_max": ("Most other outgoing payments within 3 minutes. Rapid forwarding.", "max_t |{debits in (t−3min, t)}|"),
    "mh_conc_debit_15m_max": ("Most other outgoing payments within 15 minutes.", "max_t |{debits in (t−15min, t)}|"),
    "mh_conc_debit_15m_mean": ("Average number of other outgoing payments within 15 minutes of each one.", "mean_t |{debits in (t−15min, t)}|"),
    "mh_mcc_amount_outlier_share": ("Share of merchant payments whose size is far from normal for that kind of merchant (beyond 3 standard deviations).", "mean[|ln a − μ_mcc| > 3σ_mcc]"),
    "mh_mcc_amount_max_z": ("The most unusual merchant payment, measured against what is normal for that kind of merchant.", "max (ln a − μ_mcc) / σ_mcc"),
    "mh_max_unique_party_week": ("Most different parties dealt with in a single week.", "max_week |{cp}|"),
    "mh_max_unique_party_month": ("Most different parties dealt with in a single month.", "max_month |{cp}|"),
    "mh_mean_unique_party_month": ("Average different parties per active month.", "mean_month |{cp}|"),
    # inter-arrival and dwell time
    "ia_credit_gap_med_s": ("Typical time between two incoming payments, in seconds.", "median(gap between consecutive credits)"),
    "ia_credit_gap_p10_s": ("The short end of gaps between incoming payments (10th percentile). Very short = rapid-fire deposits.", "p10(gap between consecutive credits)"),
    "ia_debit_gap_med_s": ("Typical time between two outgoing payments, in seconds.", "median(gap between consecutive debits)"),
    "ia_debit_gap_p10_s": ("The short end of gaps between outgoing payments.", "p10(gap between consecutive debits)"),
    "ia_dwell_med_s": ("Typical time money sits before going out: seconds from the last credit to each debit.", "median(t_debit − t_last credit)"),
    "ia_dwell_lt1h_share": ("Share of debits that happen within an hour of money arriving.", "mean[dwell < 1h]"),
    "ia_dwell_lt1d_share": ("Share of debits that happen within a day of money arriving.", "mean[dwell < 24h]"),
    # derived ratios (nfpc_master)
    "span_days": ("Days between the first and last transaction.", "last_ts − first_ts (days)"),
    "txn_velocity": ("Transactions per day over the account's active life.", "n_txn / max(span_days, 1)"),
    "active_day_density": ("Share of days in the active span that had any activity.", "active_days / max(span_days, 1)"),
    "burst_ratio": ("Busiest day compared with a typical active day. High = sudden bursts.", "max_txn_day / max(median_txn_active_day, 1)"),
    "dormancy_wake_intensity": ("How intense activity was after waking from dormancy, compared with the account's normal monthly pace.", "txn_after_dormancy / max(n_txn / active_months, 1)"),
    "mobile_spike_ratio": ("Activity after a mobile number change compared with before. A spike suggests takeover or handing the account over.", "(n_post_mobile_60d + 1) / (n_pre_mobile_60d + 1)"),
    "volume_to_balance": ("Monthly money received compared with the monthly average balance. High = big flows through a nearly empty account.", "(sum_credit / active_months) / max(|MAB|, 100)"),
    "balance_drain": ("How completely the account gets emptied: 1 means it regularly hits zero.", "1 − clip(max(bal_min,0) / max(|bal_mean|,1), 0, 1)"),
    "geo_spread": ("Overall spread of transaction locations.", "lat_std + lon_std"),
    "ip_per_txn": ("Distinct IP addresses per transaction. Many IPs can mean several people operating the account.", "n_ip / max(n_txn, 1)"),
    # consortium registry (privacy-preserving; hashed in federation)
    "reg_cp_flagged": ("Number of this account's counterparties that also dealt with a confirmed mule elsewhere (own label excluded). Comes from the shared, hashed registry.", "Σ_cp [other confirmed mules touching cp > 0]"),
    "reg_cp_rare": ("Same as above, but each shared counterparty weighted by how rare it is. Big merchants count little; obscure shared accounts count a lot.", "Σ_cp hit(cp) × 1/deg(cp)"),
    "reg_cp_links": ("Total number of links to confirmed mules through shared counterparties.", "Σ_cp (# other confirmed mules touching cp)"),
    "reg_cp_share": ("Share of this account's counterparties that are linked to a confirmed mule.", "reg_cp_flagged / max(n_cp, 1)"),
    "reg_ip_shared_mule": ("Number of this account's IP addresses also used by a confirmed mule. The same device or network running several accounts.", "Σ_ip [other confirmed mules on ip > 0]"),
}

# --------------------------------------------------------------------------- AMLworld adapter
AML = {
    "n_out": ("Number of payments sent.", "|{legs : out}|"),
    "n_in": ("Number of payments received.", "|{legs : in}|"),
    "usd_out": ("Total value sent, in US dollars.", "Σ_out usd"),
    "usd_in": ("Total value received, in US dollars.", "Σ_in usd"),
    "usd_max": ("Largest single payment.", "max usd"),
    "usd_median": ("Typical payment size.", "median usd"),
    "deg_out": ("Number of different accounts paid.", "|{cp : out}|"),
    "deg_in": ("Number of different accounts that paid in.", "|{cp : in}|"),
    "cross_inst_share": ("Share of payments to or from another bank. Laundering crosses banks to break the trail, which is why federation matters.", "mean[cp_bank ≠ own bank]"),
    "self_share": ("Share of payments to the account itself (e.g. reinvestment).", "mean[cp = self]"),
    "fmt_ach": ("Share of ACH transfers.", "mean[format = ACH]"),
    "fmt_cheque": ("Share of cheque payments.", "mean[format = Cheque]"),
    "fmt_card": ("Share of credit-card payments.", "mean[format = Credit Card]"),
    "fmt_cash": ("Share of cash payments.", "mean[format = Cash]"),
    "fmt_wire": ("Share of wire transfers.", "mean[format = Wire]"),
    "fmt_btc": ("Share of Bitcoin payments.", "mean[format = Bitcoin]"),
    "fmt_reinvest": ("Share of reinvestments.", "mean[format = Reinvestment]"),
    "n_currencies": ("Number of currencies used.", "|{currency}|"),
    "fx_share": ("Share of payments that switch currency. Currency hops are a layering trick.", "mean[paid currency ≠ received currency]"),
    "round_share": ("Share of payments in round hundreds.", "mean[usd = round(usd, −2)]"),
    "night_share": ("Share of payments between 11 pm and 5 am.", "mean[hour ≥ 23 ∨ hour < 5]"),
    "active_days": ("Number of distinct days with activity.", "|{day}|"),
    "span_hours": ("Hours between first and last payment.", "(max ts − min ts) / 1h"),
    "n_bidir": ("Accounts that both paid this account and were paid by it.", "|{cp : in} ∩ {cp : out}|"),
    "bidir_ratio": ("Share of counterparties that are two-way.", "n_bidir / max(deg_out + deg_in, 1)"),
    "max_daily_fanout": ("Most different accounts paid in one day: the 'fan-out' laundering pattern.", "max_day |{cp : out}|"),
    "max_daily_fanin": ("Most different accounts paying in on one day: the 'fan-in' pattern.", "max_day |{cp : in}|"),
    "med_in_out_gap_h": ("Typical hours between money arriving and the next payment out.", "median(t_next out − t_in)"),
    "share_out_within_24h": ("Share of incoming payments forwarded within 24 hours.", "mean[t_next out − t_in < 24h]"),
    "out_in_ratio": ("Dollars sent for every dollar received.", "usd_out / max(usd_in, 1)"),
    "passthrough_ratio": ("How much of what came in also went out.", "min(in, out) / max(in, out, 1)"),
    "fan_in_out_ratio": ("Senders per receiver.", "deg_in / max(deg_out, 1)"),
}

# --------------------------------------------------------------------------- BAF (bank account opening applications)
BAF = {
    "income": ("Applicant's declared annual income, as a decile (0.1–0.9).", "as given"),
    "name_email_similarity": ("How similar the email address is to the applicant's name. Fraudsters use unrelated or random emails.", "string similarity (0–1), as given"),
    "prev_address_months_count": ("Months at the previous address.", "as given (−1 = missing)"),
    "current_address_months_count": ("Months at the current address. Very new addresses are riskier.", "as given"),
    "customer_age": ("Applicant's age, in decades.", "as given"),
    "days_since_request": ("Days from the application request to submission.", "as given"),
    "intended_balcon_amount": ("Initial amount the applicant plans to transfer in.", "as given"),
    "zip_count_4w": ("Applications from the same ZIP code in the last 4 weeks. A spike can be a fraud ring.", "count, as given"),
    "velocity_6h": ("Average applications per hour across the system over the last 6 hours.", "as given"),
    "velocity_24h": ("Average applications per hour over the last 24 hours.", "as given"),
    "velocity_4w": ("Average applications per hour over the last 4 weeks.", "as given"),
    "bank_branch_count_8w": ("Applications at the same branch in the last 8 weeks.", "count, as given"),
    "date_of_birth_distinct_emails_4w": ("Different emails used with the same date of birth in 4 weeks. Reused identities show up here.", "count, as given"),
    "credit_risk_score": ("The bank's internal credit-risk score for the applicant.", "as given"),
    "email_is_free": ("Email is from a free provider (e.g. Gmail) rather than a paid/work domain.", "1/0, as given"),
    "phone_home_valid": ("Home phone number is valid.", "1/0, as given"),
    "phone_mobile_valid": ("Mobile number is valid.", "1/0, as given"),
    "bank_months_count": ("How long the applicant has held a previous account.", "as given (−1 = none)"),
    "has_other_cards": ("Applicant has other cards with the bank.", "1/0, as given"),
    "proposed_credit_limit": ("Credit limit proposed for the applicant.", "as given"),
    "foreign_request": ("Application came from a different country from the bank's.", "1/0, as given"),
    "session_length_in_minutes": ("Time spent on the application website.", "as given"),
    "keep_alive_session": ("User chose to stay logged in.", "1/0, as given"),
    "device_distinct_emails_8w": ("Different emails used from the same device in 8 weeks. One device, many identities = fraud farm.", "count, as given"),
    "device_fraud_count": ("Past fraud applications from the same device.", "count, as given"),
}
_BAF_CAT = {
    "payment_type": ("Credit payment plan type", "anonymised plan code"),
    "employment_status": ("Employment status", "anonymised status code"),
    "housing_status": ("Residential status", "anonymised housing code"),
    "source": ("Application channel", "INTERNET = web, TELEAPP = phone"),
    "device_os": ("Operating system of the device used", "device OS"),
}


def describe(name, dataset):
    """-> (about, formula) or (None, None)."""
    n = name.split(":", 1)[1] if name.startswith("adapter:") else name
    if dataset == "aml" and name.startswith("adapter:"):
        return AML.get(n, (None, None))
    if n in STORE:
        return STORE[n], None
    if dataset == "nfpc" and n in NFPC:
        return NFPC[n]
    if dataset == "baf":
        if n in BAF:
            return BAF[n]
        if n.endswith("_missing"):
            base = n[: -len("_missing")]
            return (f"1 when '{base.replace('_', ' ')}' was not provided. Missing information is itself a fraud signal.", f"1 if {base} is missing (−1)")
        for k, (lbl, v) in _BAF_CAT.items():
            if n.startswith(k + "_"):
                code = n[len(k) + 1:]
                return (f"{lbl} is '{code}' ({v}).", f"1 if {k} = {code} (one-hot)")
    return None, None


def enrich(rows, dataset):
    """Fill 'about' on every row and 'formula' where missing. Returns the number of rows changed."""
    k = 0
    for r in rows:
        about, formula = describe(r["name"], dataset)
        if about:
            r["about"] = about
            k += 1
        if formula and not r.get("formula"):
            r["formula"] = formula
            r["formula_source"] = "documented"
    return k
