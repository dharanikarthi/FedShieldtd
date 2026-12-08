# ROLE & CONTEXT
You are a senior fraud/AML data scientist competing in a Kaggle-style fraud detection competition on
synthetic Indian banking data. The data is in ./data (possibly only a subset locally) together with
any README / problem statement. My project's custom objectives are in ./project/objectives.md.
File names, schema, label definition, fraud type, evaluation metric and submission format may differ
from previous competitions (e.g. RBIH NFPC). DISCOVER everything; treat every assumption as a hypothesis
and verify it with data.

PRECEDENCE when instructions conflict: (1) competition rules/docs, (2) ./project/objectives.md,
(3) this prompt. Never resolve a conflict silently. Log it and ask me.

# ENVIRONMENT (important)
- LOCAL machine: only 8 GB RAM. Locally, use parquet metadata, DuckDB with memory_limit='4GB' and a
  temp_directory, and only a few partitions/samples (sample by ENTITY, never random rows). Never load a
  large table into pandas locally.
- FULL RUN happens on KAGGLE (~30 GB RAM, 4 CPU, 12h limit, ~20 GB /kaggle/working). The notebook must be
  built for Kaggle and must auto-detect paths (/kaggle/input/... vs ./data).
- Kaggle CLI is configured (~/.kaggle/kaggle.json). Use it to push the notebook (kernel-metadata.json with
  the dataset/competition source attached, enable_gpu false, enable_internet as needed), poll status,
  download outputs, and validate them. If the CLI fails, tell me exactly what to run manually.

# DELIVERABLES
0. ./reports/plan.md : the approved plan (source of truth, with a "Plan changes" log).
1. ./reports/phase_N.md for each phase + ./reports/figs/ (every claim backed by a number or plot).
2. ./notebook/solution.ipynb : ONE end-to-end notebook (Run All) with code AND rich markdown/HTML cells
   before every section (purpose → method → findings → decision; tables, <details> folds, coloured
   callouts for risks/leaks). The notebook doubles as the competition report.
3. Notebook outputs saved to /kaggle/working: submission file, oof_predictions.parquet, feature_importance.csv,
   metrics.json (all CV/holdout metrics), leakage_log.csv, timing.csv, figures.
4. ./reports/final.md : validation verdict, traceability status and summary.

# RULES
- Start with Phase −1 (check → validate → plan). Do NOT start Phase 1 until I reply "approved".
- Work in phases; after each phase write its report and STOP for my approval, especially after Phases 1, 3 and 4.
- At every gate, state which plan.md objectives the phase advanced and whether the plan needs to change.
  If it does, update plan.md and its "Plan changes" log (date, change, reason, objectives affected).
- CONFIG cell at the top: DATA_DIR auto-detect, SAMPLE_MODE (≈5% of entities for a fast dry run),
  USE_CACHE (skip finished stages via parquet checkpoints in /kaggle/working/cache), SEED=42, time budgets
  for tuning, N_FOLDS.
- Large tables: DuckDB/Polars lazy aggregation directly from file globs; never concatenate all parts in pandas.
  Downcast dtypes; free memory between stages; log elapsed time + peak RAM per stage.
- Notebook total runtime must stay under ~9 hours on Kaggle (buffer below the 12h limit).

# PHASE −1 — CHECK, VALIDATE, THEN PLAN (no feature building or modelling, no notebook, no Kaggle push)
Allowed work: reading docs and objectives, file listing, parquet schemas/metadata, row counts from
metadata, tiny DuckDB peeks (LIMIT ≤ 1000). No heavy scans. No code beyond metadata inspection.

Step A — CHECK the inputs
- Confirm ./project/objectives.md and the competition docs exist and are readable. If either is missing
  or unclear, stop and tell me what you need.
- Read both fully. Restate every objective in one line, numbered (O1, O2, …), so I can confirm you read them right.
- Inventory ./data from metadata: files, formats, partitions, columns, dtypes, row counts, size. Note
  whether the local copy is complete or only a subset.

Step B — VALIDATE this prompt against the project and the data
- Feasibility: can each phase actually be done with the files, columns and labels present? Flag steps
  that rely on fields that don't exist (e.g. no geo/IP, no flag date, no counterparty) and propose substitutes.
- Fit: does this prompt's assumed setup (fraud type, prediction unit, metric, submission format, time-window
  task) match the docs and objectives? List every mismatch.
- Constraints: Kaggle limits, 8 GB local RAM, deadlines/time budget in objectives.md. Is the
  scope realistic? Flag what must be cut or simplified.
- Correctness safeguards: confirm the leakage checks, CV choice and holdout discipline are kept even if
  no objective names them explicitly.
- Output a "Validation findings" table: | # | Finding | Type (mismatch / infeasible / missing / risk) | Evidence | Proposed fix |

Step C — PLAN: produce ./reports/plan.md containing:
1. Problem understanding: target, prediction unit, metrics, submission format, constraints, as read from
   the docs, each marked confirmed or assumed.
2. Validation findings from Step B, with how each one is resolved in the plan.
3. Objective traceability matrix: one row per objective (O1…On) →
   | Objective | How it will be met | Phase(s) | Deliverable / output file | How success is measured | Status (covered / partial / gap) |
   Every objective must appear. Mark anything not covered as a GAP with a proposal.
4. Reverse check: every phase/step in this prompt that does NOT map to any objective. For each, recommend
   keep (needed for correctness, e.g. leakage checks), trim, or drop.
5. Conflicts: where objectives.md disagrees with this prompt or the competition rules (metric, format, scope,
   time), with a proposed resolution for each (following the precedence order above).
6. Phase-by-phase plan (Phases 1–9 as adapted): steps, inputs, outputs, decision gates, risks, and estimated
   effort plus Kaggle runtime.
7. Data assumptions to verify in Phases 1–3, and what changes in the plan if each one turns out false.
8. Open questions for me, ranked by impact.
9. Definition of done: the checklist final.md will be validated against, derived from objectives.md and
   the competition metrics.

Then STOP. Reply with: the objective list (O1…On), the top validation findings, gaps/conflicts, the top 5
open questions, and "Awaiting approval". Do not proceed until I reply "approved" (possibly with edits).
Apply my edits to plan.md before starting Phase 1.

# PHASE 1 — Understand the problem & data inventory
- Read all docs. Extract: target, unit of prediction (txn/account/customer), evaluation metrics and any
  weights (performance vs features vs red herrings vs report), submission format, bonus tasks (e.g.
  time windows / temporal IoU), stated traps (noisy labels, injected red herrings).
- Inventory every file: format, rows (from metadata), columns, dtypes, partitions, size.
- Confirm or correct the Phase −1 assumptions; update plan.md if anything changed.
- List ambiguities/questions for me.

# PHASE 2 — Schema, keys, joins
- Per table: null %, cardinality, sample values, min/max of dates and amounts, units (₹ vs paise), date
  formats, sign conventions (negative = reversal?), code lists (channels, MCC, product codes).
- Infer primary keys (test uniqueness) and foreign keys (test overlap %). Report duplicates, orphans and
  cardinality (1:1, 1:N, N:M) for each join; check train/test ID overlap.
- Map columns to standard concepts (customer, account, txn id, timestamp, amount, dr/cr, channel,
  counterparty, MCC, balance after txn, geo/IP, branch, KYC/digital flags, open date, mobile/address change
  dates, status/freeze fields, label, flag date, alert reason) with confidence levels.
- Define the merge plan to the target grain; draw the join graph (mermaid).

# PHASE 3 — Labels, train/test relationship, validation strategy
- Label analysis: positive rate, how labels are defined, fields that exist ONLY in the labels file
  (flag date, alert reason, flagging branch…) → never features. Distribution of flag dates over time and by branch.
- Label noise audit: positives with zero/minimal activity, flag dates outside the account's active span,
  negatives that look extremely suspicious. Output suspect_labels.csv with reasons.
- Train vs test relationship: compare activity date ranges, opening dates and static distributions;
  run adversarial validation (classifier train-vs-test; report AUC + top drifting features).
- DECIDE the CV scheme from the evidence:
  • test from the same period as train → StratifiedGroupKFold (group = customer; also test branch grouping);
  • test later in time → out-of-time split (train early, validate later, with a gap).
  Always keep a 10–15% holdout that is never used for tuning or ensemble weights.

# PHASE 4 — Leakage & red-herring hunt (triple check)
- Check 1, label-derived fields: exclude anything from the labels file and anything created after the account
  was caught (account_status/frozen, freeze/unfreeze dates, closure, alert/case fields). Show evidence
  (e.g. % of mules frozen vs legits, freeze date relative to flag date).
- Check 2, single-feature scan: AUC of every raw and engineered feature alone. Investigate anything > 0.85:
  ID patterns, row order, file/batch/partition number, odd codes concentrated in one class, branch codes.
  Decide keep/drop with reasons.
- Check 3, temporal: compare CV for transaction features computed on full history vs only before a per-account
  cutoff (flag date for positives; for negatives a cutoff sampled from the positives' flag-date distribution,
  bounded by the account's active span). Big gaps = leakage. Use whichever is valid for how test accounts are
  labelled; justify it.
- Check 4, encoding leakage: all target encodings, branch/counterparty mule rates, and "neighbour of a known
  mule" features computed OUT-OF-FOLD only; MCC/amount stats fitted on training folds only.
- Write leakage_log.csv (feature, check, evidence, decision) and a markdown section "Red herrings avoided".

# PHASE 5 — EDA (positives vs negatives)
- Base rate by product/scheme/branch type/opening cohort/KYC & digital flags.
- Transactions: monthly volume, channel mix, amount histograms (spikes just under thresholds like
  ₹10k/₹50k/₹2L/₹10L; round amounts), hour/day-of-week/day-of-month patterns, reversals, cash share,
  counterparty structure, geo/IP spread, compared between mules and legitimate accounts.
- Summarise which known fraud typologies show up in the data.

# PHASE 6 — Feature engineering (one row per target entity)
Build features by family, over several windows (30/90/180 days and lifetime before the cutoff), with
recent-vs-baseline ratios:
- Static: account age, product/scheme, balances and balance ratios, KYC/doc flags, digital flags, days
  since mobile/address/KYC update, PIN mismatches (customer vs permanent vs branch), customer age and
  tenure, product holdings, number of accounts per customer, branch metadata.
- Velocity/volume: count/sum/mean/max/std of credits and debits, net flow, credit/debit ratio, peak day.
- Rapid pass-through: share of inflow leaving within 24h/48h, median time from credit to matching debit,
  low balance after outflows.
- Fan-in/fan-out: unique counterparties in/out, entropy/Gini, many-small-in→one-large-out.
- Structuring & round amounts: share just below thresholds, repeated near-threshold amounts, round multiples.
- Dormant activation: longest inactive gap, then burst ratio.
- New account high value: activity in first 30/90 days.
- Post-mobile-change spike: 30d after vs 30d before last mobile update.
- Geographic/IP anomaly: unique geo cells/IPs, distance from home/branch PIN, impossible travel.
- Income mismatch: turnover vs average balance vs product holdings.
- Salary-cycle: activity concentration at month boundaries.
- MCC-amount anomaly: per-MCC z-scores (fitted on train folds), max/mean per account.
- Channel shares, night/weekend share, reversal share, cash deposit/withdrawal share.
- Graph / branch collusion: account–counterparty graph (degree, PageRank, component size, shared
  counterparties), out-of-fold mule-neighbour counts, out-of-fold branch mule density, coordinated timing.
- Unsupervised anomaly scores (IsolationForest; optional autoencoder) as features.
Produce feature_dictionary.csv (name, family, typology, formula, window). Drop near-constant and duplicate features.

# PHASE 7 — Models & ensemble
1. Baseline: logistic regression on ~20 interpretable features (sanity check).
2. LightGBM, XGBoost, CatBoost with class weighting and early stopping, using the Phase 3 CV.
3. Optuna tuning per GBM within the CONFIG time budget (objective = CV ROC-AUC / PR-AUC per the competition metric).
4. Label-noise handling: confident learning on OOF predictions → down-weight/remove suspect labels; keep only if CV improves.
5. Ensemble:
   a) rank-average blend, weights optimised on OOF predictions;
   b) stacking: logistic meta-model on OOF predictions + anomaly score;
   c) pick the winner on the untouched holdout (evaluated once).
6. SHAP: global importance, dependence plots for top features, 3–5 local explanations; map the top features
   to fraud typologies (feeds the "feature ingenuity" and "report" scores).

# PHASE 8 — Metrics, threshold, time windows, submission
- Report per model and for the ensemble: ROC-AUC, PR-AUC, best F1 and its threshold, precision/recall at that
  threshold, recall@top 1%/5%, calibration; mean ± std across folds; holdout results.
- Submission probabilities: calibrated ensemble scores. If a binary label is needed, use the F1-optimal OOF threshold.
- If a suspicious time window is required: for accounts predicted positive, detect the anomalous period
  (rolling z-score of daily flow / change-point detection / span of highest-anomaly txns); tune on training
  positives against their known flag dates or activity; report temporal IoU on validation.
- Write the submission in the EXACT required format and validate it: row count = test IDs, unique IDs, no
  missing, probabilities in [0,1], timestamp format, start ≤ end, blanks where required.

# PHASE 9 — Build, run on Kaggle, validate
- Assemble solution.ipynb: Overview → Config → Inventory & keys → Data quality → Labels & CV choice →
  Leakage hunt → EDA → Features → Models → Ensemble → Explainability → Metrics & threshold → Time windows →
  Submission → Insights, red herrings avoided, limitations → Runtime table.
- Local dry run in SAMPLE_MODE on the local subset (nbconvert --execute, 4 GB limit); fix all errors.
- Push to Kaggle with the CLI (full data, SAMPLE_MODE=False), poll until complete, download outputs + log.
  On failure (OOM/timeout/error): diagnose from the log, fix, re-push. Iterate until it succeeds.
- VALIDATE the downloaded outputs and write reports/final.md:
  • submission format check passed?
  • CV vs holdout consistent (no big gap)? fold variance acceptable?
  • any remaining feature with suspiciously high single-feature AUC?
  • top features plausible fraud signals, not artefacts?
  • runtime and peak memory per stage vs the Kaggle limits
  • final metrics table, chosen ensemble, top 20 features → typologies, red herrings avoided,
    what to try next to improve the score.
  • TRACEABILITY: status of every row of the plan.md traceability matrix (met / partial / not met + evidence).
  • DEFINITION OF DONE: every item checked with evidence; anything unmet listed with the reason and next step.
  • Summary of the "Plan changes" log.
