# Plan NB0: data_and_features.ipynb (owner: Thanu)

Serves: O1, O2, O5, O6 (and the inputs for O3, O4, O7).

## Steps
1. **Problem and inventory:** re-confirm Stage 0 (mule, account × T, PR-AUC) from D1 metadata.
2. **Keys and joins:**
   - Reuse `initial_analysis` checks.
   - Add an exact `txn_id` uniqueness check per bank.
   - Orphans are flagged, not dropped.
   - Mermaid join graph.
3. **Data quality (2b):**
   - DOB vs open_date; open < relationship_start; txns before open_date.
   - Negative balance on non-OD products; exact-duplicate txns (account, ts, amount, dc).
   - Reversal share; system entries (`is_system_entry`, CHARGES/INTEREST) excluded from behaviour features but counted.
   - Monthly volume (quarterly spikes known); threshold spikes (₹10k/₹50k/₹2L/₹10L).
   - Every filter goes into data_card.md.
4. **Pre-feature leakage:**
   - Blacklist in plan_master §4.
   - Single-feature AUC of raw account/customer columns on the training snapshots, expecting status/lien to light up as proof.
5. **Labels:**
   - Per T: y and eligibility, positive rate by bank / product / open_channel / rural / KYC rating / open year.
   - Flag source and month.
   - `suspect_labels.csv`: positives with < 3 txns in the 90 days before T; positives whose flag is > 150 days after T with no activity after T−30; negatives in the top 0.1% on ≥ 3 typologies.
   - Adversarial validation: T1+T2 vs T3, static + txn features.
6. **Splits (G1a, hard stop):**
   - Snapshots: T1 = 2024-09-30, T2 = 2024-12-31 (train); T3 = 2025-06-30 (holdout, labels to 2025-12-31); T4 = 2025-12-31 (test, unlabelled).
   - **Groups:** compare group = customer (primary-holder customer_id; joint accounts take the primary's) vs group = ring.
     - Ring = connected components on the account graph of shared device_id, mobile_hash, PAN hash and payee_ref with low degree (≤ 20 payers).
     - If a giant component appears: Leiden or Louvain with a size cap of 200.
     - Choose by the lower and more honest CV on a quick baseline (FedShield GBDT, 100 trees, static + volume features).
   - Folds: K = 5, stratified by bank × y, grouped; a group keeps one fold across T1 and T2. Fold 4 = val slice.
   - Check that every bank has positives in every fold, in val and in the holdout. Expected Deccan ≈ 14 positive rows per fold (72 / 5), holdout 36.
   - Report the number of rings spanning 2+ banks and their share of positives.
   - Secondary checks (reported only): branch-grouped CV; train on T1 → validate on T2.
   - **"New customers after T2" subset:** T3 accounts whose customer is absent from T1/T2. It overlaps with the new-account typology, so it is not a pure robustness check.
   - data_card states that ring grouping is an evaluation-design step, not a model input (O4 unaffected).
7. **EDA:** positives vs negatives per bank; typologies (pass-through, fan-in, new-account inflow, dormant reactivation, structuring) per bank.
8. **Features:** label-free, as of T, all windows end at T; 30/90/180-day windows (T1 has only 182 days of history: 180d ≈ full).
   - **Core** (scope local unless stated):

     | Family | Source |
     |---|---|
     | Static: account (product, scheme, open_channel, sourced_by type, mode_of_operation, flags debit_card/upi/mobile/net/sms, minor, od_limit, account age at T), customer (age, income, income band, occupation, kyc_flags, kyc_risk_rating, customer_type, rural_urban, pan_available, aadhaar_seeded, tenure, days since KYC update ≤ T), number of accounts per customer, joint/nominee roles | D1 |
     | Volume/value: count, sum, mean, max, std of credits/debits; credit/debit ratio; net flow; peak-day share | D1 txns |
     | Pass-through: share of credit value followed by a debit of ≥ 80% within 24h/48h; median credit→debit gap; balance_after after outflows (NaN at Meridian) | D1 txns |
     | Fan-in/fan-out: unique counterparties in/out, entropy, many-small-in → one-large-out | D1 `cp_identifier` |
     | Structuring and round amounts | D1 |
     | Dormancy: longest gap and the activity ratio after it | D1 |
     | New-account inflow in the first 30/90 days | D1 + open_date |
     | Contact change: mobile_number_changes ≤ T; activity after vs before; device bindings ≤ T | D3 |
     | Digital: sessions count, active-call share, screen-share share, new-payee-added share, distinct devices/IPs, device shared with N customers (own bank), geo spread; `has_sessions` flag | D3 (A, B, C only) |
     | Channels: shares; night/weekend share (NaN where ts_precision = date); reversal and failed share; cash share | D1 |
     | Income mismatch: turnover / declared income | D1 |
     | Salary cycle: day 1–5 and 28–31 shares | D1 |
     | Pre-T history (allowed): number of alerts with alert_date < T by reason; liens marked < T (count, amount); complaints naming the account < T | D1 labels_train (event existence only) |
     | Lending: loans/FDs/mandates/OD held at T, EMI bounce count < T | D4 |

   - **Network** (cross-bank; used only in R2, the PSI arm and the best standalone):

     | Feature | Local variant |
     |---|---|
     | `n_other_banks_same_pan` / `_aadhaar` / `_mobile` | none (0) |
     | `payee_n_banks` (max/mean over the account's payees) | own-bank payer count |
     | `payee_daily_payers` max ≤ T | — |
     | Device seen at other banks | own-bank only |

   - **Flag history (time-gated, stored as local features; G0 item 1):** own-bank mules flagged before T among counterparties, devices and branch. Cross-bank versions are computed in NB3 via PSI.
   - **Superseded (G0 item 1):**
     - Mules among own-bank counterparties / devices / branch flagged < T (nested OOF, own-bank labels).
     - **PSI arm:** "linked identity (PAN/Aadhaar/mobile) flagged as a mule at another bank before T", "payee also paid by a mule flagged at another bank before T". Time-gated to flag_date < T. Computed in NB3 via PSI.
   - **Extras** (only within budget, global + per-bank): payee-graph degree/PageRank on the D3 network ≤ T; IsolationForest on the core features (fitted on training rows).
   - Drop near-constant (> 99.9% one value) and duplicate (|ρ| > 0.995) features.
9. **Post-feature leakage (G1b):** lien/alert lead time to the flag + single-feature AUC; with/without variants if they act as proxies (G0 item 5). AUC > 0.85 → investigate; as-of check by recomputing 20 features for 1k accounts with a hard T filter (must match exactly); confirm no label-dependent columns are stored.
10. **Contract:** write the files, run the checks, full Kaggle run, write `reports/stage1_validation.md` (G1).

## SAMPLE_MODE
- D5 (15% customers) as the base. Then a further 1/3 of customers stratified by bank × y, plus all accounts within 1 hop through shared payee_ref/device. About 5% of D1.
- Graph features run on this sub-network, with the warning "not representative".

## Cache
`sha256(config yaml + git hash of analysis code + FEATURE_VERSION + input parquet footers (size, mtime, row count))` per artefact (per bank × T × family).

## Runtime
| Step | Estimate | Basis |
|---|---|---|
| Full D1 transaction scan | ~12 min per pass | laptop measurement |
| 4 snapshots × windowed features per bank | ~1.5–2.5 h | — |
| D3 sessions (66M) | ~20 min | — |

Total ≤ 4 h on Kaggle. Peak RAM < 12 GB (DuckDB limit 20 GB on Kaggle).

## Definition of done (NB0)
- [ ] `features.parquet` / `feature_dict.csv` / `splits.parquet` / `labels.parquet` / `leakage_log.csv` / `suspect_labels.csv` / `data_card.md` / `manifest.json` in `SHARED_DIR/v1`
- [ ] Contract checks: one row per (account, T); no label columns; scopes complete; groups not split; positives per bank in every fold, val and holdout; adversarial AUC reported
- [ ] G1a and G1b approved

## Plan changes
| Date | Change | Reason | Objectives |
|---|---|---|---|
| 2026-12-03 | Entity = (account, T) with 4 snapshots | Time-based design (C1) | O6 |
| 2026-12-03 | D2 not used | User decision; D1 is harmonised | — |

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
| 2026-12-03 | G0 edits 1–8 applied (flag features as time-gated history, 1:10 sampling with fixed weights, gap-closed rule, per-bank thresholds, proxy check, PSI disclosure, wording) | User review at G0 | O2–O6 |
| 2026-12-03 | Label null bug fixed; y∈{0,1} contract check added; grouping comparison redone (customer 0.0176 vs ring 0.0169) | Bug found at G1a | O6 |
| 2026-12-03 | Lien features excluded from headline (secondary row only); alerts kept | G1b: lien→flag median 6 days | O5, O6 |
| 2026-12-03 | Drift fixes: dropped days_since_first_txn_in_window, branch_prior_mules, n_system_180; rolling 6-month payee and prior-flag windows | Adversarial AUC 0.9995 | O6 |
| 2026-12-03 | Scope fix: net_banking and net_flow_* are local | Coverage review | O2 |
| 2026-12-03 | All event counts on 180-day windows (no since-data-start counts); temporal check T1→T2 shows no drop → no rank normalisation in v1 | Pre-launch review | O5, O6 |
