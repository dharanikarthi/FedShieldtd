# Master plan: FedShield on FIH26 (G0 approved 2026-12-03)

Objectives served: O1–O8 (`project/objectives.md`). Config: `project/fedshield_config.yaml`.
Evidence base: `reports/initial_analysis.md`, `reports/tables/*`, the FedShield code at `D:/FedShield` (git 4396183).

## 1. Problem understanding
| Item | Value | Status |
|---|---|---|
| Fraud type | Money-mule accounts (8,018 flagged accounts; source = bank_investigation / lea_freeze) | CONFIRMED labels; task choice ASSUMED, chosen by user |
| Prediction unit | `account_id` as of cut-off T | Decided by user |
| Label | y = 1 if the account's first mule flag_date ∈ (T, T+6 months]; accounts flagged ≤ T are dropped | Decided by user |
| Metric | PR-AUC (primary), per bank and overall | Decided by user (no organiser metric exists) |
| Submission format | None published | Open question; NB1 writes a generic `account_id, score` file for T = 2025-12-31 |
| Bank key | `bank_id`, 5 banks | CONFIRMED |
| Data | D1 + D3 + D4; D2 skipped; dev = D5 + full D4 | Decided by user |
| PU nature | "Absence of a label does not mean genuine" | CONFIRMED (README) |

## 2. Validation findings
| # | Finding | Type | Evidence | Fix |
|---|---|---|---|---|
| V1 | `objectives.md`, `fedshield_config.yaml` and `fedshield_api.md` did not exist | missing | file search C:, D: | Drafted from the user's spec and the code defaults (DRAFT) |
| V2 | FedShield lives at `D:/FedShield`, not `./fedshield`. `Bank` is defined in `fedshield/fl/federation.py` and re-imported by `experiments/common.py` | mismatch | code | Import `from fedshield.fl.federation import Bank, FedConfig, federate`; runners from `fedshield.experiments.common` |
| V3 | Verified signatures: `class_weights(y, conf=None, cap=None)`; `Bank(name, X, y, w, X_val, y_val, attack=None)`; `run_local(bank, params, feats)`; `run_fed(banks, params, feats, **FedConfig kwargs)` → (model, log); `run_central(banks, params, feats, edges=None)` → model; `federate(banks, cfg, feature_names, X_eval, y_eval, edges)` | verified | code | Use as-is; no invented parameters |
| V4 | What `federate` exchanges: a quantile sketch (bin edges), Gate-2 probe models scored on peers' X_val, per-node gradient/hessian histograms (secure-agg masked; optional DP; `min_cell` merge), tree splits | verified | federation.py docstring + code | Logged per round in NB3 (O4) |
| V5 | X_val is used for Gate-2 peer scoring and AUC-PR weighting → the val slice crosses as *scores of a peer's probe model*, not as rows | risk (privacy) | `_probe_auprc` | Document; acceptable (no rows or labels leave); report in privacy checks |
| V6 | The template's random holdout conflicts with the user's time-based design | conflict | user answer | Resolved: time-based snapshot split (C1) |
| V7 | Deccan has only 33–39 positives per 6-month snapshot; the holdout (T=2025-06-30) has Deccan 36 and Unnati 128 | risk | `tables/snapshot_positives.csv` | Train on 2 stacked snapshots (Deccan 72 positive rows); per-bank folds K=5 with Deccan ≈ 7 positives per fold → **proposal P1** below |
| V8 | Positive rate per snapshot is 0.06–0.34%, much lower than the overall 0.70% (6-month window) | risk | same | Class-weight cap 100; PR-AUC as primary; recall@top-k |
| V9 | FedShield GBDT speed: 180k rows × 120 features × 20 trees = 19 s central, 35 s federated (laptop, includes numba compile) | risk (runtime) | benchmark | Full training ≈ 2.1M rows → ~1 h central and ~2 h federated for 300 trees. Negative down-sampling 1:10 (final) / 1:50 (dev), training rows only, fixed weights (G0 item 2) |
| V10 | `fedshield/psi.py` is pure-Python DH-PSI at ~1 ms per exponentiation; PAN sets of 100k–400k per bank pair → hours | infeasible at full scale | psi.py docstring | PSI on full sets only for small holder sets (mules flagged before T, a few hundred to thousands); querier side = each bank's own identifiers restricted to multi-candidate items is still large → run real PSI on a sampled demo (bytes and time measured) and compute the full feature as a *PSI output simulation, verified identical on the sample* (G0 item 6). Logged as a plan change |
| V11 | Sessions are absent for Deccan and Swift; Meridian has no time-of-day or balance; Swift has no loans | risk (missing blocks) | initial_analysis §8 | Common schema with NaN + `has_sessions`, `has_balance`, `ts_precision` flags; GBDT handles NaN through bins (verify in gbdt `apply_bins`) |
| V12 | The 2025-12-31 snapshot fields leak the label | risk (leak) | initial_analysis finding 4 | Blacklist (§4) |
| V13 | `customer_id` is per bank; there are no cross-bank customers by ID | verified | initial_analysis §5 | The "no customer spans banks" check passes by construction; rings via shared hashes MAY span banks (reported) |
| V14 | Kaggle library availability is unknown | missing | — | Probe notebook `analysis/kaggle_probe.ipynb` (manual run) |
| V16 | `merge_edges` replaces an all-NaN quantile column (e.g. session features at Deccan/Swift) with 0 and still gives that bank its size weight → merged bin edges are pulled towards 0 for missing-block features. NaN itself is handled (bin 0) | risk (correctness) | `gbdt.py` lines 40–56 | Build edges ourselves from the same per-bank `local_quantiles` (the same information exchanged), averaging only over banks with observed values, and pass them via `federate(..., edges=)` / `run_central(..., edges=)`. Same edges for all 4 settings. No FedShield code change |
| V15 | D5 has no D4, and its payee tables are full copies | verified | initial_analysis §3 | Dev uses full D4 filtered to D5 accounts |

## 3. Conflicts and resolutions
| # | Conflict | Resolution |
|---|---|---|
| C1 | Template: random stratified holdout. User: time-based snapshots | **Time-based**, per the user (higher precedence: user objective O6). Holdout = snapshot T=2025-06-30 (label window to 2025-12-31). Training snapshots T ∈ {2024-09-30, 2024-12-31} (label windows end ≤ 2025-06-30, no overlap). Within training: grouped, stratified folds + val slice |
| C2 | Template: 3 settings. User: 4 (adds federated + PSI) | 4 settings; NB3 runs both federated arms |
| C3 | Template: `./fedshield`, `./data`, `./project` | Actual: `D:/FedShield`, `D:/datasets/archive*`, `D:/datasets/project`. Notebooks auto-detect |
| C4 | Template: `class_weights` cap from config | Config drafted with cap = 100 (justified there) |
| C5 | Template: the holdout is a 10–15% slice | The holdout is a whole later snapshot (~1.08M accounts). Subset "new customers after T2" reported (G0 item 7) |

## 4. Contract and evaluation discipline (as adapted)
- **Entity = (account_id, T).** `features.parquet` has one row per (account, snapshot); `snapshot_T` is a column. Training rows = T1 and T2; holdout = T3; test = T4 (2025-12-31, unlabelled, for submission).
- **Splits:**
  - `fold` 0..4 assigned per *group* (customer, or ring if chosen at G1a) on the training snapshots. A group keeps the same fold in T1 and T2, which prevents the same account appearing in train and validation across snapshots.
  - `is_val` = fold 4 (the val slice, per bank).
  - `is_holdout` = the T3 rows.
  - `is_test` = the T4 rows.
- **Eligibility per T:** open_date ≤ T, not closed before T (by close_date < T; close_date is used only as an eligibility filter, not as a feature), not flagged ≤ T.
- **Leakage blacklist (never features):**
  - From the accounts snapshot: `status`, `status_code_raw`, `close_date`, `lien_amount`.
  - `negative_registry` (whole table).
  - Alert `status`, `investigated`, `disposition_date`, `analyst_id`.
  - Lien `release_*`.
  - `loans.status`, mandate `status` and `revoked_date`, D4 `credit_targets`.
  - Anything dated after T.
  - Allowed as-of-T: "had an alert/lien/complaint with date < T" (counts, reasons), and liens with `marked_ts` < T.
- **Labels:** PU. `sample_weight` = fixed weights (positive 100; kept negative 10 final or 50 dev; unsampled rows 1), G0 item 2. `suspect_label` flags are kept for analysis only (no label cleaning in v1).
- Flag-based features are time-gated history (G0 item 1); holdout use; threshold on val; final training: unchanged from the template.

## 5. Timeline (budgets on Kaggle, 4 CPU)
| Stage | Owner | Content | Budget | Gate |
|---|---|---|---|---|
| 0 | both | Check, plans, Kaggle probe | today | G0 |
| 1 | Thanu | NB0 features, dry run on D5 → full on Kaggle | ≤ 4 h run | G1a, G1b, G1 |
| 2a | Thanu | NB1 pooled R1/R2 + LR baseline + LightGBM best standalone + SHAP | ≤ 1 h + 3 h | G2a |
| 2b | Dharani | NB2 local (5 banks) | ≤ 1 h | G2b |
| 2c | Dharani | NB3 federated, federated + PSI (+ DP stretch) | ≤ 3 h | G2c |
| 3 | both | final.md comparison | — | G3 |

## 6. Objective traceability
| Objective | How met | Notebook | Deliverable | Success measure | Status |
|---|---|---|---|---|---|
| O1 mule detection | Snapshot labels, GBDT | NB0–NB3 | metrics_*.json | PR-AUC per bank | planned |
| O2 four settings | Same contract v1 | NB1–NB3 | final.md table | Holdout hash identical across NBs | planned |
| O3 gap closed | (fed − local)/(R1 − local); also for fed+PSI vs R2 | NB3, final | gap table | Per bank, Deccan and Unnati highlighted | planned |
| O4 privacy | Bank asserts, exchange log, PSI, min_cell = 5 | NB3 | privacy log | Zero raw rows crossing | planned |
| O5 no leakage | Blacklist + AUC scan + as-of | NB0 | leakage_log.csv | No feature AUC > 0.85 unexplained | planned |
| O6 honest evaluation | Time split, holdout once, "new customers after T2" subset | NB0–NB3 | data_card, validation reports | Holdout-use log | planned |
| O7 explainability | SHAP (pooled LightGBM, ≤ 20k rows) + FedShield `contributions()` reason codes | NB1, NB3 | shap/reason-code tables | Top reasons per typology | planned |
| O8 stretch | DP ε 1, 5; Byzantine log | NB3 | extra rows | Reported if time allows | planned |

**Reverse check:**
- Kept for correctness (map to O5/O6): adversarial validation, suspect labels.
- Trimmed: autoencoder; D2 harmonisation; XGBoost/CatBoost (only if budget remains).
- Dropped: credit default and victim-side fraud (out of scope).

## 7. Open questions (ranked)
1. **P1 (Deccan positives):** accept 2 stacked training snapshots (72 positive rows, ≈ 60 unique accounts), or add a third training snapshot T = 2024-06-30 (features from only 3 months of history; label window ends 2024-12-31)? Recommendation: 2 snapshots, plus report Deccan with a bootstrap CI.
2. Is the negative down-sampling 1:50 (training only, re-weighted) acceptable for runtime, or should we use full data with fewer trees?
3. PSI: is a measured PSI demo on a sample plus an equivalent hashed join for the full feature acceptable?
4. Which identifiers may be shared through PSI: PAN/Aadhaar/mobile hashes, payee UPI IDs, device IDs?
5. Submission: is a generic `account_id, bank_id, score` file at T = 2025-12-31 sufficient until the organisers publish a format?

## 8. Master definition of done
- [ ] Contract v1 frozen, checks pass, manifest hashed
- [ ] 4 settings + R2 + best standalone evaluated on the same holdout and FEATURE_VERSION
- [ ] Gap-closed table per bank with bootstrap CIs
- [ ] Privacy and exchange log, leakage log, SHAP and reason codes
- [ ] All gates passed; plan-changes logs complete

## Plan changes
| Date | Change | Reason | Objectives |
|---|---|---|---|
| 2026-12-03 | Time-based snapshot split instead of a random holdout | User decision; labels arrive late | O6 |
| 2026-12-03 | Added the federated + PSI arm | User decision | O2, O3, O4 |
| 2026-12-03 | PSI demo + equivalent hashed join | V10 runtime | O4 |
| 2026-12-03 | G0 edits 1–8 applied (flag features as time-gated history, 1:10 sampling with fixed weights, gap-closed rule, per-bank thresholds, proxy check, PSI disclosure, wording) | User review at G0 | O2–O6 |

## G0 decisions (approved 2026-12-03); these supersede any earlier text
1. **Flag-based features are time-gated history, not target encodings.** Mules flagged before T among own-bank counterparties, devices and branch are stored in features.parquet as local features. The cross-bank versions (identity or payee flagged at another bank before T) are computed in the PSI arm, gated at flag_date < T. Nested OOF is used only for encodings of current-snapshot targets, and **those are not built**.
2. **Down-sampling:** final runs 1:10, dev runs 1:50. One seeded `train_sample.parquet` is shared by all settings. Weights are **fixed**: positive = 100, kept negative = 10 (final) or 50 (dev); class_weights is never recomputed on the sample. Val, holdout and test are **never** down-sampled.
3. **Reporting:** absolute PR-AUC lift with bootstrap CIs, always. "% gap closed" only where the bootstrap CI of the denominator excludes 0, otherwise "n/a (no gap)". Federated + PSI is reported against both R1 and R2.
4. **Thresholds:** for local and federated, per bank, from each bank's own val slice (primary). Val scores and labels are never pooled across banks. A global threshold is computed only for R1/R2, as a comparison.
5. **G1b check:** lead time between lien/alert dates (before T) and flag dates, plus single-feature AUC. If these behave as proxies, report models with and without them.
6. **PSI disclosure:** the full-scale feature is a "PSI output simulation, verified identical on the sample". A real deployment uses an optimised PSI. Measured PSI time and bytes are reported and projected to full scale.
7. **Wording and extras:** the entity-disjoint subset is renamed "new customers after T2" (it overlaps with the new-account typology). data_card states that ring grouping is an evaluation-design step, not a model input. Optional ablation: federated with min_cell 0 vs 5.
8. **Answers to the open questions:**
   - Deccan: 2 stacked snapshots + bootstrap CI.
   - Down-sampling: per item 2.
   - PSI simulation: yes, with item 6.
   - PSI identifiers: PAN/Aadhaar/mobile hashes + payee UPI IDs; devices optional.
   - Submission: generic `account_id, bank_id, score` file with T as a parameter.
