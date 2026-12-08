# Stage 1 validation: full-data contract v1 (G1)

**Status: PASSED.** The user pre-approved this gate on 2026-12-03, so the run went straight on to the models.
Built on this PC on 2026-12-04 at 02:21, by the same scripts as the D5 dry run, with `--full`.

## What was built

| Item | Value |
|---|---|
| Rows (account × snapshot) | 4,203,425 |
| Train / val / holdout / test rows | 1,624,294 / 405,768 / 1,064,250 / 1,109,113 |
| Features | 147 label-free features (+ `bank`), 150 columns in total; 5 of them are network-scope (cross-bank / PSI) |
| Training sample (final, 1:10) | 164,796 rows: 2,761 positives (weight 100) and 162,035 negatives (weight 10) |
| Hashes | holdout `ff205af7f40826ed` · val `8e93acee6e55a549` · feature_version v1 |

## Labels per date and bank

Mules are accounts flagged within 6 months after the date.

| Bank | T1 30-Sep-24 | T2 31-Dec-24 | T3 holdout 30-Jun-25 |
|---|---|---|---|
| Sahyadri | 733 / 432,541 | 709 / 437,278 | 798 / 447,202 |
| Meridian | 541 / 294,925 | 550 / 300,080 | 717 / 311,082 |
| Unnati | 82 / 115,166 | 103 / 118,046 | 127 / 124,102 |
| Deccan | 33 / 55,296 | 39 / 55,565 | 36 / 56,139 |
| Swift | 292 / 107,703 | 304 / 113,462 | 436 / 125,725 |

T4 (31-Dec-25) is the unlabelled test date: 1,109,113 accounts.

## Positives per fold (T1+T2; fold 4 = validation)

| Bank | 0 | 1 | 2 | 3 | 4 (val) |
|---|---|---|---|---|---|
| Sahyadri | 312 | 244 | 303 | 312 | 271 |
| Meridian | 201 | 238 | 228 | 230 | 194 |
| Unnati | 32 | 51 | 32 | 47 | 23 |
| Deccan | 15 | 15 | 11 | 15 | 16 |
| Swift | 121 | 121 | 133 | 100 | 121 |

Every bank has positives in every fold, in validation and in the holdout.
The fold sizes stay balanced even though rings are much bigger on the full data (largest 332 accounts; 66% of training positives sit in rings that span 2+ banks).

## Contract checks: all 11 passed

- y is binary with no nulls for eligible rows; y is null on the test date
- no label or fold columns among the features
- one row per (account, snapshot)
- the splits cover every feature row
- every feature has a scope
- each ring sits in a single fold
- each customer belongs to a single bank
- positives are present in every bank × fold, in validation and in the holdout

## Drift and leakage

- **Adversarial AUC** (training dates vs holdout) is 0.993; without the clock-type features it is 0.949. This is the same pattern as D5: real growth over time (KYC age, tenure, payee-graph size), not leakage.
- **Top drifting features:** `days_since_kyc_update`, `max_payee_own_payers`, `tenure_days`, `net_mean_payee_n_banks`, `n_payees_shared_with_prior_mules`, `branch_prior_mule_rate`, `days_since_last_txn`.
- **Rank normalisation:** not applied in v1, per the decision approved earlier. The T1→T2 check on D5 showed no drop. The full-data models will show whether the holdout result holds up despite this drift.
- **has_sessions:**
  - overall AUC 0.69
  - **within a bank:** Sahyadri 0.80, Unnati 0.81, Meridian 0.64
  - **no session data at all:** Deccan and Swift (on the full data, this is a missing block for these two banks)
  - Session presence is behaviour inside a bank, not a bank-mix artefact.
- **Suspect labels (analysis only; metrics are not changed):**
  - 415 positives had fewer than 3 transactions in the 90 days before T
  - 57 were flagged more than 150 days after T and were inactive in the last 30 days

## Deviations and engineering changes made during the run (disclosed)

1. **Kaggle run abandoned; built locally instead.** Three platform problems on Kaggle:
   - datasets can't be attached in a non-interactive session
   - DuckDB reserved word `role`
   - out of temp disk

   The fixes were kept: `role` is quoted, and temp files go to `/tmp`.
2. **The feature build was made chunked and resumable.** It works per snapshot × bank, checkpoints to `_ckpt/`, and writes the final table straight to parquet.
   - On D5 the output is identical to the original: 765,718 × 150, 0 differing values.
   - The first full attempt ran out of memory at the payee step and was restarted with this design.
3. **The models are saved** so FedShield can serve them, and **the PSI check uses the full D1 identifier hashes.**
4. **FedShield serving thresholds** use the F1-best threshold on the bank's own validation slice, but alert on no more than 1% of the bank's accounts. Reason: Deccan's 16 validation positives make the F1 optimum unstable. This affects only the bank consoles' alert queue, not any reported metric.
