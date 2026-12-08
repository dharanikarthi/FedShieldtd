# FIH26: initial data analysis (read-only)

Date: 2026-12-03. Scripts: `analysis/01..06_*.py` (DuckDB, 4 GB cap). Tables: `reports/tables/`. Figures: `reports/figs/`.
Tags: **[C]** = CONFIRMED (seen in data or docs), **[A]** = ASSUMED.

**Scope note:** all 9 datasets are local, in `D:/datasets/archive*` (not `./data/`), so the Kaggle profiling notebook was not needed.
Folder mapping [C]: `archive (8)`=D1, `archive (2)`=D2-A, `archive (4)`=D2-B, `archive (1)`=D2-C, `archive`=D2-D, `archive (3)`=D2-E, `archive (7)`=D3, `archive (6)`=D4, `archive (5)`=D5.

## Top 10 findings
1. **The documents state no task, metric, submission format or rules** [C]. Only the README/MANIFEST timeline is given: `train_end=2025-09-30`, `label_cutoff=2025-12-31`, `snapshot=2025-12-31`. Data runs Apr-2024 to Mar-2026, and labels for Oct-2025 to Mar-2026 are withheld. That window is the likely test period [A].
2. **The main target is account-level mule detection** [A, strong]. There are 8,018 mule-flagged accounts (`mule_flags_<bank>`, 0.70% of 1.14M accounts). There are also 43,408 reported fraud transactions. These are all **debits on victim accounts**: only 337 (0.8%) sit on mule accounts. This makes a second task, victim-side transaction fraud detection, possible.
3. **Mule rate per bank** [C]: D Deccan 0.25% (143), C Unnati 0.35% (468), A Sahyadri 0.70% (3,295), B Meridian 0.76% (2,534), E Swift 1.07% (1,545). Deccan and Unnati are small and positive-poor, so federation should help most there. `figs/mule_rate_per_bank.png`
4. **Severe leakage in the 2025-12-31 snapshot** [C]:
   - `status=debit_freeze` is 59.9% mule (6,199 of the 8,018 mules), against 0.08% for active accounts.
   - `status=closed` is 3.3% mule.
   - Accounts with `lien_amount>0` are 21–37% mule.
   - D3 `negative_registry`: 94.8% of its accounts are mules.
   - Alerts with `status ∈ {1, Y, Confirmed}` are 100% mule.

   These are all post-outcome fields. `figs/leak_status_vs_mule.png`
5. **Mule flag dates run to 2025-12-31** [C], past `train_end` (2025-09-30). 1,499 flags fall in Oct–Dec 2025. The label is "known by 2025-12-31", so flagging lags the activity.
6. **Raw formats differ a lot between banks** [C]:
   - Mixed date formats at Deccan (`dd/mm/yy`, `dd-mm-yyyy`) and Swift (Oracle `DD-MON-YY HH.MI.SS.FF AM` and ISO).
   - Swift amounts are stored as strings.
   - Sahyadri's UPI log is in paise, and its ledger is double-entry with deleted, unposted and reversal legs.
   - Meridian has date-only timestamps and no running balance (`balance_after` is 100% null).

   D1 already provides a harmonised version of everything, so D2 is optional.
7. **Strong cross-bank identity signal** [C]:
   - 89,000 PAN hashes, 182k Aadhaar hashes and 202k mobile hashes appear at 2 or more banks (up to 5).
   - Of the 4,292 mule PANs, 1,657 also hold a customer record at another bank, yet only 18 are flagged at two banks.
   - 2.26M of the 3.14M distinct payee UPI IDs (72%) are paid from 2 or more banks.
8. **Digital context is uneven** [C]:
   - App sessions exist only for Sahyadri, Meridian and Unnati: none for Deccan or Swift.
   - D4 has no loans for Swift.
   - 69% of mule accounts have a session, against 26% of all accounts. This is a coverage bias.
9. **Every side table has 2–3% orphan IDs** [C]: linkage, sessions, network, alerts and D4 hold account or customer IDs that are missing from the master. This is a deliberate data-quality issue.
10. **D5 Lite is a clean 15% customer subset** [C]. 100% of its customers, accounts and mules are in D1, and its mule rates per bank are close to D1's (0.26/0.32/0.72/0.75/1.17%). It also includes a raw-export sample for every bank, so it is a good dev and dry-run dataset.

## 1. Documentation
- **READMEs** (one per dataset) [C]: the data is synthetic, published by RBIH for the "FIH 2026 finale". It covers 5 fictional banks, Apr-2024 to Mar-2026.
- **Shared IDs** [C]: `customer_id`, `account_id`, `bank_id`, `txn_id`.
- **Notes repeated in every README** [C]:
  - "Identifiers are opaque. File order, partitioning and identifier characters carry no information."
  - "Data quality issues present in real bank data are present here as well."
  - "Do not redistribute."
- **Labels** [C]: "training labels only, as known on 2025-12-31 for events up to 2025-09-30 … Absence of a label does not mean an event was verified as genuine." This is a stated trap: unflagged accounts are unlabelled, not negative (positive-unlabelled setting).
- **LEAK_AUDIT.json** (D1/D5) [C]: AUC values of about 0.50–0.54 for "nuisance" fields (accounts, transactions, session_id characters, device_id characters). The organisers checked that ID strings do not leak. Transactions reach 0.54 at Deccan and Unnati.
- **MANIFEST.json** [C]: version v2. It lists 8,192 transaction files and 48.7 GB of transactions, which is the organisers' internal layout. The Kaggle copy holds 24 month partitions per bank.
- **Other labels** [C]: `TIER.json` (lite, 15%, 210,713 accounts). D4 `credit_targets` holds default_12m (2.35%) and dpd30_6m (1.57%), which points to a credit-risk side task [A].
- **Not found anywhere** [C]: problem statement, evaluation metric, submission format, test IDs, timelines, rules on internet or external data.

## 2. Inventory
The full table is in `tables/inventory.csv`, and every column with its type is in `tables/schemas.csv`. All data files are Parquet (checked by magic bytes): Snappy for small files, ZSTD for large ones. The rest are 4 CSV reference files and 3 JSON files. The data is about 45 GB on disk.

| DS | Main tables (rows) | Size |
|---|---|---|
| D1 | customers 1.00M; accounts 1.14M; linkage 1.29M; harmonised txns 454.5M (5 banks × 24 months); 13 label files; reference | 12 GB |
| D2-A Sahyadri | ledger 225.4M (23 cols); upi_switch_log 65.5M | 11 GB |
| D2-B Meridian | transactions 184.7M; upi_txn 73.6M; daily_balance 84.0M | 6.7 GB |
| D2-C Unnati | ledger 46.6M | 1.1 GB |
| D2-D Deccan | ledger 11.2M | 0.18 GB |
| D2-E Swift | hub_log 109.1M | 2.8 GB |
| D3 | sessions 66.3M; session_txn 13.1M; events 17.2M; network 160.0M; payee_registry 7.6M; payee_daily_payers 98.0M; bindings 0.47M; negative_registry 8,084 | 4.2 GB |
| D4 | loans 117k; applications 269k; schedule/repayments 916k; monthly_perf 1.01M; mandates 210k; FDs 89k; OD/CC 9k + 196k; credit_targets 54.5k | 73 MB |
| D5 | 15% sample of D1 + D3 + raw (harmonised txns 78.3M) | 6.7 GB |

- **Date range** [C]: transactions run 2024-04-01 to 2026-03-31 in every bank, with no rows outside the period.
- **Null rates** [C]: `pan_hash` 42% null; `aadhaar_hash` 4.9%; income and occupation about 2.5%; `close_date` 97.6% null (expected).

## 3. Purpose of each dataset (guesses checked)
| DS | Guess | Verdict |
|---|---|---|
| D1 | customers, accounts, labels | **Correct and more** [C]: it also holds all transactions in harmonised form, the reference tables and every fraud/AML label. It is the core table set. |
| D2-A..E | raw per-bank exports, different schemas | **Correct** [C]. They are the same transactions as D1 in each bank's own format, so they add little except raw fields: narrations, VPAs, RRNs, Sahyadri's voucher/GL legs, Meridian's EOD balance, and the other bank's account in Swift's hub log. They mostly test harmonisation. |
| D3 | device/IP/session | **Correct, plus payments graph** [C]: monthly account→payee edges (network), payee registry with distinct payers per day, and the negative registry (leaky). |
| D4 | loans/deposits | **Correct** [C]. Also holds a credit-risk label (`credit_targets`). |
| D5 | smaller version of everything | **Partly** [C]: D1 + D3 + raw samples for 15% of customers. It does **not** include D4. `payee_registry` and `payee_daily_payers` are full copies, not samples (same row counts as D3). |

## 4. Bank schemas: side-by-side comparison
The column profile of the raw exports is in `tables/raw_column_profile.csv`, and the proposed common schema (bank → source column → common column → transform) is in `tables/schema_mapping.csv`.

| Common field | A Sahyadri (ledger + UPI log) | B Meridian (txn + UPI + EOD) | C Unnati | D Deccan | E Swift (hub log) |
|---|---|---|---|---|---|
| account | `cust_acct_no` / `acct_no` | `account_number` | `acct_no` | `acno` | `dr_account` **and** `cr_account` |
| timestamp | date `txn_dt`; `last_chg_ts`; UPI `txn_ts` | date-only `tran_date`; UPI `txn_time` | `txn_date` + text `txn_time` | text `trn_dt` in mixed formats + int `post_time` HHMMSS | text `txn_dt_str` in 2 formats |
| amount | INR `txn_amt`; UPI **paise** | INR | INR | split `credit_amt` / `debit_amt` | **string** |
| direction | `leg_dir` C/D | `cr_dr_indicator` CR/DR | `dr_cr` C/D | sign by column | dr/cr side |
| channel | `delivery_ch` (UPI/NET/SYS/BRN/MOB/ATM/BC) | `type_of_tran` (27% blank) | numeric `txn_mnemonic` + literal (FTC/FTD/NFC/ATW…) | numeric `tran_type` / `tran_code` | `use_case` / `hub_use_case` / `channel` (ANDROID/IOS/USSD/IVR…) |
| status | `deleted_flg`, `posted_flg`, `msg_typ` 420 | — (failed only in UPI) | — | — | SUCCESS/FAILED/PENDING/null |
| balance | — | separate `daily_balance` (can be negative) | — | — | — |

- **Timezone** [A]: all timestamps look like local IST with no offset. Card activity peaks in the evening.
- **Row counts vs D1** [C]: Sahyadri's raw ledger has about 2× the rows of D1 (225M vs 115M) because of double-entry legs. Meridian is 185M raw vs 175M in D1, plus a separate UPI file. Swift is 109M raw vs 106M in D1.
- **Account-number match** [C, from the first file of each table]: raw account numbers match D1 `native_acct_no` at 97–99%. For Swift, 61% of `dr_account` values are accounts at **other banks** (cross-bank counterparties).

## 5. Keys and joins
The key checks are in `tables/key_uniqueness.csv`, `joins_master.csv`, `d3_joins.csv` and `d4_joins.csv`.
- **Primary keys** [C]:
  - Unique: `customer_id`, `account_id`, `(bank_id, native_acct_no)`, `(bank_id, native_cif_no)`, `alert_id`, `lien_id`, `complaint_id`, `fraud.txn_id`.
  - Linkage `(customer_id, account_id)` has 1,975 duplicate rows.
  - `txn_id` has an approximate distinct count close to the row count. An exact check is still to do.
- **customer_id is per bank** [C]: it is described as a "bank-specific customer record", and each customer belongs to exactly one bank. A cross-bank person can only be linked through `pan_hash`, `aadhaar_hash`, `mobile_hash` or `address_token`.
- **Joins** [C]:
  - Accounts → customers is N:1 (100% match).
  - Linkage is N:M with roles: primary, joint, nominee, guardian.
  - Orphans are 1.6–4.5% depending on the table: linkage 2.7%, alerts 2.5%, sessions 2.3%, network 2.3%, od_cc 4.5%.
  - `network.payee_ref` → `payee_registry` matches 100%; `events` → `sessions` matches 100%; `credit_targets` → `loans` matches 100%.
- **ID collisions across banks** [C]: none. Account and customer IDs are global and unique.
- **Cross-bank presence** [C]: see Top finding 7.
  - Of 460,808 devices, 771 appear at 2 or more banks.
  - 1,527 devices have 2 or more customers (256 have 10 or more), which suggests device farms.

```mermaid
graph LR
  BANKS[reference/banks] --> CUS[customers]
  CUS -- customer_id 1:N --> ACC[accounts_snapshot]
  CUS -- N:M role --> LNK[customer_account_linkage] --> ACC
  ACC -- account_id 1:N --> TX[D1 transactions]
  ACC -. native_acct_no .- RAW[D2 raw exports]
  TX -- txn_id --> FRD[fraud_transactions_reported]
  TX -- txn_id --> ST[D3 session_txn] --> SES[D3 sessions] --> EV[events/location_pings]
  ACC --> MULE[mule_flags] & AL[alerts] & LI[liens] & CMP[complaints] & NEG[negative_registry]
  ACC --> NET[D3 network] -- payee_ref --> PR[payee_registry/daily_payers]
  ACC & CUS --> D4[D4 loans/FD/mandates/OD] --> CT[credit_targets]
  CUS -. pan/aadhaar/mobile hash .- CUS
```

## 6. Labels
| Label | Unit | Count | Dates | Notes |
|---|---|---|---|---|
| mule_flags_<bank> | account | 8,018 | flag 2024-04 → 2025-12-31 | `source`: bank_investigation 4,105 / lea_freeze 3,913 [C] |
| fraud_transactions_reported | txn (victim debit) | 43,408 | txns 2024-05-01 → 2025-09-30; median report lag 4 days | 15,433 victim accounts [C] |
| alerts_<bank> | account-alert | 331,977 | 2024-04 → 2025-09-30 | `status` codes differ per bank (see below) [C] |
| liens | account | 372,123 | 2024-04 → 2025-12-30 | authorities are police and cyber cells [C] |
| complaints | account (victim) | 12,812 | 2024-04 → 2025-12 | categories are scam types (purchase, KYC link, investment, task job, screen share…) [C] |
| credit_targets (D4) | loan | 54,508 | — | default 2.35%, dpd30 1.57% [C] |

**Alert status codes per bank** [C]:

| Bank | Positive | Negative | Inconclusive |
|---|---|---|---|
| Deccan | Confirmed | — | Inconclusive |
| Swift | 1 | — | 3 |
| Sahyadri | POSITIVE | NEGATIVE | — |
| Meridian | POSITIVE | NEGATIVE | — |
| Unnati | Y | N | — |

Blank status means the alert was not investigated (117k of 332k alerts).

**Meridian's `POSITIVE` is noisy** [C]: 101,752 alerts, but only 3.5% of those accounts are mules.

**Positive rate per bank**: see Top finding 3. **No train/test split file is provided** [C].

**Label noise** [C]:
- 33 mule account IDs are not in the account master.
- Most `lea_freeze` liens are released.
- The label is PU (positive-unlabelled): no confirmed negatives.
- Fewer flags in Apr–May 2024 (106 and 217, against about 350/month later) suggest a warm-up period.
- Fraud reports fall sharply after Sep-2025 (1,072 → 240) because of the report cutoff.

## 7. D5 Lite vs full
- 100% of D5 customers, accounts and mules are in D1 [C], and 100% of D1 mules on D5 accounts are present [C].
- The schema is identical, plus a `bank_id` hive partition column in the transactions [C].
- Mule rates match within ±0.1 percentage points [C].
- D5 contains no D4 [C]. D4 is only 73 MB, so use the full copy.
- **Verdict:** yes, use D5 as the dev and dry-run dataset for all notebooks.

## 8. Per-bank profile
The table is `tables/per_bank_profile.csv`; channel mix is in `figs/channel_mix.png` and monthly volume in `figs/txn_per_month.png`.

| Bank | Type | Accounts | Customers | Txns | Mules (%) | ts precision | balance_after | Sessions |
|---|---|---|---|---|---|---|---|---|
| A Sahyadri | PSB | 473,688 | 406,594 | 115.3M | 3,295 (0.70) | second | 97.5% present | yes |
| B Meridian | Private | 333,709 | 282,519 | 174.8M | 2,534 (0.76) | **date** | **none** | yes |
| C Unnati | SFB | 134,856 | 120,414 | 47.1M | 468 (0.35) | second | yes | yes |
| D Deccan | UCB | 58,376 | 54,664 | 11.5M | 143 (0.25) | minute | yes | **no** |
| E Swift | Payments | 144,121 | 137,497 | 105.8M | 1,545 (1.07) | second | yes | **no** |

- **Volume** [C]: monthly volume grows steadily, with spikes in Jul/Oct/Jan/Apr. That looks like quarterly interest and charges in system entries (7–12%) [A].
- **Amounts** [C]: median ₹150 (Swift) to ₹1,000 (Deccan); P99 ₹75k–223k.
- **Status** [C]: failed transactions are 2.5–3.4%, reversals 0.1–0.2%.
- **Small banks:** Deccan and Unnati.

## 9. Data quality
- **Duplicates** [C]: linkage has 1,975 duplicate pairs. The exact `txn_id` duplicate check is pending.
- **Dates** [C]:
  - DOB ranges from 1900-01-01 (a placeholder) to 2014.
  - Account open dates start in 1984.
  - Sahyadri `last_chg_ts` goes up to 2026-05-10, after the period ends, which means records were edited later.
  - Loan disbursals go up to 2026-04-14.
- **Amounts** [C]: 0.006–0.08% of amounts are ≤0, and Sahyadri's raw data has `txn_amt=0`. Negative balances: 1.3% at Sahyadri, 2.3% at Deccan (overdrafts).
- **Raw-export noise** [C]:
  - Sahyadri: deleted legs 0.05%, unposted 0.02%.
  - Swift: status null 1%; `use_case` and `hub_use_case` disagree on about 3%.
- **No gaps** [C]: all 24 months are present in every bank.
- **Schema drift** [C]: product codes change during the period (e.g. SB130 → SB135 on 2025-10-01; Swift PB-SAV-MIN → LITE on 2025-07). IFSC changes for 140 Sahyadri branches on 2025-10-13.
- **Post-outcome columns, to exclude or time-gate** [C]:
  - `accounts_snapshot`: `status`, `status_code_raw`, `close_date`, `lien_amount`
  - liens; `negative_registry`; alert `status` and `disposition_date`
  - `loans.status`; mandate `status` and `revoked_date`

## 10. Usability for FedShield (local vs federated vs pooled)
- **The bank split is natural** [C]: `bank_id` is in every core table, and D1 transactions, labels and D3 network are already split one folder per bank. Bank key = `bank_id`.
- **Local to a bank:** transactions, raw exports, accounts, customers, alerts, mule flags, sessions, network, D4.
- **Shared across banks, or a privacy conflict:**
  - The common PAN/Aadhaar/mobile hashes ("common hash across banks") allow cross-bank linking. That is only valid via PSI or secure aggregation, not by pooling rows.
  - Payee UPI IDs are shared across banks (72% appear at 2 or more banks).
  - The negative registry includes a `shared_list` source, which is consortium data.
  - `fraud_transactions_reported` and `complaints` are cross-bank tables that need splitting by `bank_id`.
  - Swift's hub log exposes other banks' account numbers.
- **Feature asymmetry:** Deccan and Swift have no sessions; Meridian has no time-of-day or balance. Federated models must handle missing feature blocks.

## 11. Compute
Local measurements (8 GB laptop, DuckDB 4 GB, 4 threads) for a full aggregate scan of D1 transactions:

| Bank | Time |
|---|---|
| Deccan | 8 s |
| Unnati | 76 s |
| Swift | 219 s |
| Sahyadri | 156 s |
| Meridian | 249 s |
| **Total** | **about 12 min** |

- Raw D2 scans should take about 2× longer because of string parsing.
- On Kaggle (30 GB RAM, 4 CPU), all datasets scan in under 1 h. Full-history per-account window features on 454M rows need per-bank or per-month chunking.
- **Risks:**
  - Sahyadri and Meridian (115M + 175M rows) will not fit in pandas.
  - String parsing of mixed date formats is slow.
  - Disk: about 45 GB input plus spill.

## Risks and red flags
| Finding | Evidence | Impact | Suggestion |
|---|---|---|---|
| Snapshot status and lien leak the label | debit_freeze 59.9% mule; lien_amount>0 21–37% | Inflated validation scores; fails on test | Drop status, close_date and lien fields, or rebuild them as-of the cut-off from the liens table with `marked_ts` < cut-off |
| negative_registry is the label | 94.8% mule | Same as above | Exclude, or use only entries with `listed_ts` < cut-off and source = shared_list |
| Alert outcome codes reveal mules | status 1/Y/Confirmed = 100% mule | Leak | Use only alert existence and reason before the cut-off; never the disposition |
| No task, metric or submission spec | all READMEs | Could optimise the wrong target | Ask the organisers |
| PU labels and flag lag | flags up to 2025-12-31; "absence ≠ genuine" | Noisy negatives | Treat as PU; use a time-aware split |
| Alert codes are heterogeneous | 5 code systems | Wrong joins | Map to a common outcome |
| Coverage gaps | no sessions for D, E; no loans for E; no time or balance for B | Bias; federated feature mismatch | Add missing-block indicators; per-bank models |
| Session bias | 69% of mules vs 26% of all accounts have sessions | "Has app" acts as a proxy | Check the effect within each bank |
| 2–3% orphan IDs | joins tables | Silent row loss | Left joins with orphan flags |
| Mixed formats in the raw exports | Deccan, Swift dates; paise; string amounts | Parsing errors | Use D1 harmonised as the source of truth |
| Cross-bank hashes | 89k PANs at 2+ banks | Privacy conflict under "no raw rows leave a bank" | Use PSI or hashed-token sharing only |

## Questions for the organisers
1. What is the official task: mule account detection, fraud transaction detection, credit default, or several? What metric, and what submission format?
2. Is the test set the accounts or transactions of Oct-2025 to Mar-2026? Which IDs need scoring, and at what as-of date?
3. Are the snapshot fields (status, lien_amount) and the negative registry allowed as features, given that they postdate train_end?
4. What do the per-bank alert statuses mean (Swift 1/3; Meridian POSITIVE on 96k rule alerts)?
5. Are participants expected to use the raw D2 exports, or is D1 harmonised authoritative? Is there a code list for Deccan `tran_code` and Unnati `txn_mnemonic`?
6. Does the federated setting allow cross-bank linking through the common PAN/Aadhaar/mobile hashes?
7. Rules on external data, internet use and compute limits; deadlines.

## Inputs for the plan
- **Fraud type:** money-mule accounts (account level) as the primary task [A, strong]. Secondary tasks: victim-side fraud transactions and credit default (D4).
- **Prediction unit:** `account_id`, scored as of a cut-off date.
- **Bank key:** `bank_id`, with 5 banks. The small ones are Deccan (143 positives) and Unnati (468).
- **Harmonised schema:** D1 transactions (14 columns) are ready to use. `tables/schema_mapping.csv` covers raw → common if needed.
- **Join keys:** `account_id`, `customer_id`, `txn_id`, `session_id`, `payee_ref`, `loan_id`. Cross-bank linking only through the hashes.
- **Label source:** `mule_flags_*` (positive = flagged, with `flag_date`; PU). Training window ends 2025-09-30, labels known to 2025-12-31.
- **Dev dataset:** D5 (plus full D4).
- **The plan must handle:**
  - a leakage blacklist and as-of feature construction
  - a time-based validation split
  - PU labels
  - extreme class imbalance at small banks
  - missing modality blocks per bank
  - per-bank code harmonisation
  - orphan IDs
  - compute chunking per bank and month
