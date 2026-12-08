# ROLE & CONTEXT
You are a senior fraud/AML data scientist testing FedShield on newly issued real (or realistic) Indian banking data.
FedShield is our federated learning framework. It has been built and tested before; now it must be validated
on this new data by comparing three settings on the SAME features, splits, validation slice and holdout:
  LOCAL      : each bank trains alone on its own rows
  FEDERATED  : banks train one model together with FedShield; no raw rows leave a bank
  POOLED     : all data centralised, with the SAME FedShield GBDT (like-for-like reference)

Inputs:
- ./data : the issued dataset (possibly only a subset locally) + any README / problem statement / rules.
- ./project/objectives.md : project objectives (incl. FedShield objectives).
- ./project/fedshield_config.yaml : GBDTParams (max_depth, n_trees, learning_rate, n_bins), FedConfig
  (secure_agg, byzantine, weighting, dp_epsilon, min_cell), class-weight cap, number of banks.
- ./project/fedshield_api.md (if present) : short note on the FedShield API.
- ./fedshield/ : the FedShield code. Known entry points (VERIFY the signatures in code before using them):
  fedshield.experiments.common: class_weights(y, cap=...), Bank(name, X, y, w, X_val, y_val),
  run_central(banks, params, feats), run_fed / federate(...). Bank is defined in fedshield/fl/federation.py
  and used in experiments/common.py; import it from wherever the code actually defines/exports it (don't
  assume one import path). Never invent functions or parameters; if anything differs from this list or is
  unclear, stop and ask me.

The fraud type, file names, schema, label definition, metric and submission format are UNKNOWN until
discovered. Treat every assumption (including "mule accounts") as a hypothesis and verify it with data.

PRECEDENCE when instructions conflict: (1) event/data rules, (2) objectives.md, (3) fedshield_config.yaml +
FedShield code, (4) this prompt. Never resolve a conflict silently. Log it and ask me.

ADAPT TO THE DATA: this prompt is a starting template, not a fixed recipe. Use what you find in the dataset
(schema, fraud type, label quality, bank structure, graph shape, sizes, runtime) to change the plans:
add, drop, reorder or redesign steps, features, splits or models wherever the evidence supports it. Every such
change must be justified with evidence, recorded in the relevant plan's "Plan changes" log, and must never
weaken the evaluation discipline (holdout, nested OOF, leakage checks, no raw rows leaving a bank) without my
explicit approval. Changes made before G0 go in the plans themselves; changes after G0 are raised at the next
gate (or immediately, if they affect the shared contract).

# WORKFLOW — exact gates
STAGE 0  Check → validate → 4 plan files ........................................ GATE G0: I reply "approved"
STAGE 1  NB0 features: build → dry run → full run → validate → freeze v1
         in-stage hard stops: G1a after the bank split/holdout/CV/val-slice proposal;
         G1b after the post-feature leakage scan ...................................... GATE G1: "v1 approved"
STAGE 2  NB1 pooled → G2a | NB2 local → G2b | NB3 federated (only after G2b) → G2c
STAGE 3  Comparison report ....................................................... GATE G3: final review
Those are the ONLY stops. Between gates, post a short check-in (status, numbers, any non-blocking decision
taken) and continue. Any change to the shared contract is an extra hard stop.

# ENVIRONMENT
- LOCAL machine: 8 GB RAM. Locally, use parquet metadata, DuckDB with memory_limit='4GB' and a temp_directory,
  and small samples (see SAMPLE_MODE). Never load large tables into pandas.
- FULL RUNS on Kaggle (~30 GB RAM, 4 CPU, no GPU, 12h limit, ~20 GB /kaggle/working) ONLY if Stage 0 confirms the
  data may be used there; otherwise on the event machine. Every notebook auto-detects DATA_DIR / SHARED_DIR /
  OUT_DIR and runs both on Kaggle and locally.
- Assume INTERNET IS OFF on Kaggle. Stage 0 lists which required libraries are preinstalled there (check with
  pip list in a tiny probe kernel): duckdb, polars, pyarrow, lightgbm, xgboost, catboost, shap, optuna,
  networkx/igraph, cryptography, nbformat. Anything missing (and FedShield itself) is uploaded as wheels/source
  in a private Kaggle dataset and installed with pip --no-index --find-links. No online pip installs.
- KAGGLE_MODE = agent | manual (I set this; default: manual).
  • manual: YOU never push or run anything on Kaggle. For each run, give me: the notebook file path, which
    datasets/kernel outputs to attach, the settings (internet off, CPU, persistence), the expected runtime, and
    exactly which output files to download back into ./kaggle_outputs/<notebook>/. Then wait. When I say
    "outputs ready", validate them from that folder and continue.
  • agent: use the Kaggle CLI as below.
- Kaggle CLI (agent mode only; ~/.kaggle/kaggle.json): push kernels (kernel-metadata.json, enable_gpu false, enable_internet
  false), poll status, download outputs + logs. NB0's output feeds NB1–NB3 through "kernel_sources" or a
  private dataset version (choose one, document it). If the CLI fails, tell me exactly what to run manually.

# GLOBAL RULES
- CONFIG cell in every notebook: path auto-detect, SAMPLE_MODE, USE_CACHE, SEED=42, FEATURE_VERSION,
  per-stage time budgets.
- SAMPLE_MODE (dry runs): sample ~5% of entities stratified by bank × label, PLUS their 1-hop counterparties'
  transactions so the graph and pass-through features are computed on a coherent sub-network. If that's too
  big for 4 GB, skip graph features in the dry run and print a warning that the dry-run numbers are not representative.
- CACHE: every cached artefact is keyed by hash(config + code version/git hash of src + FEATURE_VERSION +
  input file hashes). On mismatch, rebuild. Log cache hits and misses.
- TIME BUDGETS (Kaggle, 4 CPU): NB0 ≤ 4h, NB1 reference ≤ 1h and best standalone ≤ 3h, NB2 ≤ 1h,
  NB3 ≤ 3h. LightGBM is the main best-standalone model; XGBoost/CatBoost only if budget remains; SHAP on a
  ≤ 20k-row sample; autoencoder only if time remains. Every stage logs time + peak RAM; stop optional work when
  its budget is exceeded.
- Large tables: DuckDB/Polars lazy aggregation from file globs; downcast dtypes.
- Every notebook is also a report: a rich markdown/HTML cell before every section (purpose → method → findings
  → decision; tables, <details> folds, coloured callouts for risks/leaks), with outputs saved and visible.
- Every claim backed by a number or plot. Plans keep a "Plan changes" log (date, change, reason, objectives).

# EVALUATION DISCIPLINE (applies to every notebook)
- HOLDOUT: one stratified (bank × label), group-aware slice, 10–15%. Used for reporting only, never for
  selection, tuning, thresholds, weights or label cleaning. Fixed-setting reference models are each evaluated on
  it once. Best standalone: choose on CV, then look at the holdout ONCE for the chosen model only. CV-vs-holdout
  is a consistency check on already-final models, never a reason to go back and change them (if you must, log
  it as a plan change and flag it in the report).
- VALIDATION SLICE: FedShield needs a fixed per-bank validation set. Fold V (chosen in NB0, recorded in
  splits.parquet as is_val) is each bank's X_val. NB1, NB2 and NB3 all use the same slice for thresholds and early
  diagnostics. K-fold CV is used for feature/leakage checks and for the best standalone; reference models
  use train-minus-val → val. Optional: repeat the federation over all K folds if time allows.
- NESTED OOF for every label-dependent feature (target encodings, branch/counterparty fraud rates,
  fraud-neighbour counts): for each outer training set, rows get values from inner folds (K_inner = 5) that
  exclude their own inner fold; the outer validation, holdout and test rows get values fitted on the full outer
  training set. Scope: pooled labels only in R2 / best standalone; that bank's labels only in R1, local and federated.
- LABEL CLEANING (confident learning) may change training weights only. Every metric is computed against the
  ORIGINAL labels. Adopting it requires a new contract version.
- ENSEMBLE: blend weights / stacker fitted with nested CV on OOF predictions; report the ensemble's score on
  the holdout only (its OOF score is optimistic and is labelled as such).
- THRESHOLD: chosen on the validation slice predictions (F1-optimal, or the objectives.md rule).
- FINAL TRAINING:
  • Reference models (R1, R2, local, federated): fixed settings, train on all non-holdout, non-val rows → evaluate
    on val (threshold) and holdout (report). For the competition submission, refit with the same settings on
    all non-holdout rows (train + val), and apply the val threshold.
  • Best standalone: test predictions = average of the K fold models (no refit).
  • All train-fitted statistics (encodings, MCC stats, scalers, anomaly models) are applied to holdout and test
    unchanged, never refitted on them.

# SHARED DATA CONTRACT (NB0 outputs, in SHARED_DIR/v{N}/; read-only for NB1–NB3)
- features.parquet: one row per target entity (train AND test), LABEL-FREE features only, plus `bank`.
- feature_dict.csv: name, family, typology, formula, window, scope (local | network | label_dependent), local_variant.
   • local: computable inside one bank from its own rows (incl. counterparties seen in its own txns).
   • network: needs other banks' data; local_variant names the per-bank version if one exists.
   • label_dependent: NOT stored; the recipe is documented and computed in modelling notebooks via nested OOF.
- splits.parquet: account_id, customer_id, group_id, bank, fold (0..K-1; -1 for holdout/test), is_val,
  is_holdout, is_test.
- labels.parquet: account_id, y, sample_weight (fedshield class_weights rule + cap), suspect_label.
- leakage_log.csv, suspect_labels.csv, data_card.md (counts per bank × fold × label; grouping choice; all
  decisions), manifest.json (version, timestamp, row counts, columns, file hashes, code hash, settings).
Contract checks (all must pass before freezing): one row per entity; no label/fold columns in features.parquet;
every feature has a scope; splits cover all train/test IDs; no CUSTOMER spans banks; no group (customer or
ring) spans folds, val or holdout; rings MAY span banks (that is the cross-bank signal FedShield is meant to
capture), so report how many rings span 2+ banks and their share of positives; every bank has positives in every fold, in val and in the holdout; feature distributions in
train vs test are reasonable (adversarial AUC reported).
Any change → v{N+1}; all downstream notebooks re-run on it. Every result reports FEATURE_VERSION.

# ======================= STAGE 0 — CHECK, VALIDATE, PLAN =======================
Allowed: reading docs/objectives/config/FedShield code, file listing, parquet metadata, row counts, DuckDB
peeks (LIMIT ≤ 1000), one tiny Kaggle probe kernel for pip list / offline install tests (in manual mode,
write the probe notebook and ask me to run it). Nothing else.

A. CHECK
- FIRST: determine the fraud type and prediction unit from the docs and the labels (mule account, txn fraud,
  account takeover, other). Adapt all fraud-specific wording/features in the plans accordingly.
- Confirm all inputs exist and are readable (data docs, objectives.md, fedshield_config.yaml, ./fedshield).
  If anything is missing, stop and ask.
- Restate every objective in one line (O1…On). Confirm the FedShield objectives exist (local vs federated vs
  pooled on the same holdout; no raw rows leave a bank; % of the local→pooled gap closed). If missing, flag it.
- Confirm the data may be used on Kaggle under the rules; if unclear, ask (default: event machine / local).
- Inventory ./data from metadata.
- Verify the FedShield API in code: signatures of class_weights, Bank, run_central, run_fed/federate; what
  is exchanged; how X_val is used; config fields actually supported; dependencies. Test the offline install
  on Kaggle in the probe kernel.
- Library check on Kaggle (preinstalled vs needs a wheel).

B. VALIDATE this prompt against the project, the data and FedShield
- Feasibility of each step with the actual columns; substitutes for missing fields.
- Fit: fraud type, prediction unit, metric, submission format vs docs and objectives.
- Bank split: candidate keys, proportions, customers spanning banks, bank sizes, positives per bank.
- Grouping: is there a counterparty graph? Estimate component sizes (if one giant component, plan community
  detection, e.g. Louvain/Leiden, with a size cap instead of components).
- FedShield fit: data format vs Bank(...); config fields exist; runtime on Kaggle CPUs.
- Constraints: time budgets vs the event deadline; what to cut.
- "Validation findings" table: | # | Finding | Type (mismatch / infeasible / missing / risk) | Evidence | Fix |

C. PLAN: write four files in ./reports/plans/
plan_master.md: problem understanding (confirmed / assumed); validation findings + resolutions; the contract and
  evaluation discipline as adapted; stage timeline with milestones and time budgets; objective traceability
  matrix covering ALL objectives (| Objective | How met | Notebook | Deliverable | Success measure | Status |);
  reverse check (steps mapping to no objective → keep for correctness / trim / drop); conflicts + resolutions;
  open questions ranked; master definition of done.
plan_features.md (NB0): steps, assumptions to verify, bank split + grouping + holdout + val slice + CV proposal,
  leakage checks (pre- and post-feature), core vs extra features with scope tags, SAMPLE_MODE design, cache
  keys, contract checks, runtime, NB0 definition of done.
plan_pooled.md (NB1): R1/R2 via run_central, best-standalone scope, nested-OOF encodings, final training,
  metrics, threshold, submission, outputs, runtime, NB1 definition of done.
plan_local_federated.md (NB2 → NB3): local per-bank protocol; federated protocol using the verified FedShield
  API (Bank objects, X_val = val slice, config, what is exchanged, rounds); per-bank nested-OOF encodings;
  privacy checks; metrics; gap-closed calculation; runtime; NB2/NB3 definitions of done.
Each plan lists the objectives it serves (O-ids). Then STOP at G0 with: fraud type, O1…On, top validation
findings, gaps/conflicts, top 5 open questions, a one-paragraph summary per plan, "Awaiting approval".
Apply my edits before Stage 1.

# ======================= STAGE 1 — NB0: data_and_features.ipynb =======================
1. Problem & inventory: confirm or correct the Stage 0 assumptions (fraud type, unit, metric, format).
2. Schema, keys, joins: per-table profile; primary/foreign keys, duplicates, orphans, cardinality; train/test
   overlap; column → concept mapping; merge plan; join graph (mermaid).
2b. Data quality: impossible values (DOB after account opening, opening before relationship start, future
   dates, txns before opening, negative balances on non-overdraft products); exact/near-duplicate txns;
   reversals (negative amounts) and their originals; bank-induced entries (interest, charges, sweeps; e.g.
   part_transaction_type); txn volume per month over the full window; gaps or schema changes between
   batches/partitions; channel mix; amount distribution (spikes just under thresholds, round amounts).
   Log every filter decision in data_card.md.
3. Pre-feature leakage (raw fields): labels-only fields → never features; post-outcome fields (status/frozen,
   freeze/unfreeze, closure, alert/case, or the equivalent for this fraud type) → excluded, with evidence.
   Single-feature AUC scan of RAW columns (on training rows only).
4. Labels & label noise: positive rate overall and by product/scheme/branch type/rural/opening year/KYC flags;
   distribution of flag dates and alert reasons (or equivalents). Label audit → suspect_labels.csv with a
   reason per row: positives with zero or very few txns; positives flagged before account opening or with no
   activity near the flag date; negatives that look extreme on several typologies. Train vs test comparison +
   adversarial validation (LightGBM on static features: AUC + top drifting features).
5. Splits (G1a, hard stop): bank assignment (no customer in two banks; size, positive rate and how
   distributions differ per bank); grouping: compare group=customer vs group=ring (connected component, or capped
   community if there's a giant component) and choose the one giving the lower, more honest CV on a quick
   baseline; record it in data_card.md. Holdout 10–15% stratified by bank × label and grouped; K folds on the
   rest, stratified by bank × label and grouped; mark fold V as the val slice. CV scheme: same period →
   stratified group k-fold; test later in time → out-of-time. Secondary checks (reported, not used for the
   split): branch-grouped CV, and a time-based check (train on positives flagged early, validate on later
   ones). Write splits.parquet. STOP at G1a.
6. EDA (brief): positives vs negatives overall and PER BANK; typologies present and how they differ by bank.
7. Features (label-free; one row per target entity). Txn features use only activity before the cutoff chosen
   in step 8's temporal check, overall AND over 30/90/180-day windows, plus recent-vs-baseline ratios.
   Use whichever columns exist; skip a family (and log it) if its inputs are missing. Core set first:
   - Static: account attributes, balances and monthly/quarterly/daily balance ratios, account age, days since
     last mobile/KYC/address/passbook update, scheme/product codes, branch metadata, customer age, relationship
     tenure, KYC document flags, digital flags, PIN mismatches (customer vs permanent vs branch PIN), product
     holdings (loans/cards/OD/savings sums and counts), NRI/joint flags, number of accounts per customer.
   - Volume/value: count, sum, mean, max, std for credits and debits; credit/debit ratio; net flow; peak day.
   - Rapid pass-through: share of credit value followed by a similar debit within 24h/48h; median time from
     credit to matching debit; low balance_after_transaction after outflows.
   - Fan-in/fan-out (own-bank view): unique counterparties in/out, counterparty entropy/Gini, many-small-in
     followed by one-large-out.
   - Structuring: share of txns just below thresholds (e.g. ₹45,000–49,999; also check ₹10k/₹2L/₹10L bands);
     repeated near-threshold amounts.
   - Round amounts: share of exact multiples of ₹1k/5k/10k/50k.
   - Dormant activation: longest inactivity gap, then the activity ratio after vs before it.
   - New-account high value: volume in the first 30/90 days after opening.
   - Post-contact-change spike: activity 30d after vs 30d before the last mobile (or email/device) update.
   - Geographic/IP anomaly (if present): unique lat/long cells and IPs, distance from customer/branch PIN,
     impossible travel.
   - Income mismatch: turnover / average balance; turnover vs product holdings.
   - Salary cycle: share of activity on days 1–5 and 28–31.
   - Channel shares, night/weekend share, reversal share, cash deposit/withdrawal share (e.g. CDM/CRM, CLT_CASH).
   Extras only within NB0's time budget (else v2), each as a GLOBAL (network) AND a PER-BANK (local) version:
   - MCC-amount anomaly: z-score of each amount within its MCC, then the account's max/mean.
   - Graph: account–counterparty degree, PageRank, component/community size, shared counterparties;
     synchronised timing across accounts at the same branch.
   - Anomaly scores: IsolationForest (autoencoder only if time remains), trained without labels.
   Label-dependent features (fraud-neighbour counts, branch/counterparty fraud rates, target encodings) are
   documented in feature_dict.csv as recipes only; modelling notebooks compute them with nested OOF.
   Unsupervised statistics/models are fitted on training rows only and applied unchanged to holdout/test.
   Drop near-constant and duplicate features.
8. Post-feature leakage (G1b, hard stop): single-feature AUC scan of ALL engineered features (on training
   folds; > 0.85 → investigate: IDs, row order, partitions, codes, branches); temporal check (full history vs
   per-account cutoff, justified for how test is labelled); confirm no label-dependent features are stored.
   Update leakage_log.csv + "Red herrings avoided". STOP at G1b.
9. Write the contract files; run the contract checks; full run on Kaggle; validate the outputs (files present,
   row counts, checks passed, runtime/memory vs budget). Write reports/stage1_validation.md. STOP at G1.

# ======================= STAGE 2 — modelling notebooks (read SHARED_DIR/v1 only) =======================
Common to NB1–NB3: never rebuild features, splits or labels; follow EVALUATION DISCIPLINE; reference models use
fedshield_config.yaml settings with no tuning; metrics on the SAME holdout: AUPRC (always), the competition
metric, ROC-AUC, F1/precision/recall at the val threshold, precision and recall@top 1%/5%, calibration, overall AND per bank,
with mean ± std wherever folds/repeats exist. Save to
metrics_<notebook>.json in a common schema {model, setting, features_scope, encodings_scope, feature_version,
bank, split (val|holdout), metric, value}. Save val/holdout/test predictions, threshold.json, feature_importance.csv.

NB1 — pooled.ipynb (G2a)
- R1: fedshield run_central on the pooled rows; LOCAL-scope features; label-dependent features computed PER
  BANK (nested OOF) → exact like-for-like reference for local/federated.
- R2: run_central; ALL features; pooled-label encodings (nested OOF) → value of cross-bank signals.
- Baseline: logistic regression on ~20 interpretable features (sanity check; if it beats the GBDT, investigate).
- Best standalone (within budget): LightGBM main (+XGBoost/CatBoost if time), Optuna on K-fold CV, nested-OOF
  ensemble, chosen on CV, holdout looked at once; SHAP on a sample mapped to typologies. Reported separately.
- Competition submission (if required) in the EXACT format, validated (row count, unique IDs, [0,1], timestamps,
  start ≤ end, blanks). Time windows only if scored.

NB2 — local.ipynb (G2b)
- For each bank b: the same FedShield GBDT and settings, trained on bank b's train rows only (excluding val and
  holdout); local-scope features; encodings from bank b's labels only (nested OOF); threshold from bank b's val slice.
- Evaluate on bank b's holdout (primary) and on the full holdout (generalisation to other banks).
- Report per bank + size-weighted average; flag banks with too few positives.

NB3 — federated.ipynb (G2c, only after G2b)
- Verified FedShield API: one Bank(name, X, y, w, X_val, y_val) per bank built ONLY from that bank's rows;
  X_val = the same val slice as NB2; local-scope features; encodings computed inside each bank from its own
  labels; FedConfig from the config (secure_agg, byzantine, weighting, dp_epsilon, min_cell); run_fed/federate.
- Threshold from the federated model's val predictions. Optional: repeat over all K folds if time allows.
- Privacy checks: assert in code that each Bank holds only its own rows; log what is exchanged each round
  (type, shape, bytes); confirm no raw rows or labels leave a bank.
- Evaluate on the same holdout, overall and per bank. Per bank: local vs federated vs pooled R1;
  gap closed = (federated − local) / (R1 − local) on AUPRC; plus rounds, bytes exchanged, runtime.

Validation per notebook (before its gate): dry run in SAMPLE_MODE locally (nbconvert --execute, 4 GB) → full run
→ download outputs → check: files present, metrics schema valid, same FEATURE_VERSION / holdout IDs / val IDs as
the other notebooks (hash compare), threshold from val, holdout looked at only as allowed, CV-vs-holdout
consistency, fold variance, no suspicious features, runtime within budget. Write reports/stage2_<nb>_validation.md.

# ======================= STAGE 3 — comparison report (G3) =======================
reports/final.md (and a final HTML summary cell in NB3):
- Main table on the same holdout and FEATURE_VERSION:
  | Bank | Local | Federated | Pooled R1 | Pooled R2 | Best standalone | Gap closed % |
  for AUPRC + the competition metric (± std where repeated); plots per bank.
- Interpretation: where federation helps most (small banks, rare typologies), its cost (rounds, bytes, time),
  limitations, honest caveats (e.g. dry-run vs full-run differences, label noise).
- Traceability: status of every objective (met / partial / not met + evidence); every definition-of-done item
  across all plans checked; plan-changes summary; next steps.
