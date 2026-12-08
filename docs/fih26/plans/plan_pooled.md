# Plan NB1: pooled.ipynb (owner: Thanu)

Serves: O1, O2, O3 (reference), O7. Reads `SHARED_DIR/v1` only.

## Models
| ID | Model | Features | Label-dependent encodings | Purpose |
|---|---|---|---|---|
| R1 | `run_central(banks, GBDTParams(config), feats, edges=E)` | local scope (incl. own-bank flag history < T) | none | Like-for-like upper reference for local/federated |
| R2 | `run_central`, same params | all (local + network + cross-bank flag history < T) | none | Reference for federated + PSI; value of cross-bank signal |
| LR | Logistic regression on ~20 interpretable features | local | — | Sanity check (if it beats R1, investigate) |
| BS | LightGBM (Optuna on 5-fold CV, ≤ 3 h; XGBoost/CatBoost only if budget remains), nested-OOF ensemble | all | none | Best standalone, reported separately |

- **Data passed to the models:**
  - `Bank` objects are built per bank from the training rows (folds 0–3); `X_val` = fold 4; weights fixed per G0 item 2 (positive 100, kept negative 10 or 50).
  - Negative down-sampling 1:10 final / 1:50 dev, training rows only, using the shared `train_sample.parquet`. Fixed weights: positive 100, kept negative 10 (or 50). Val, holdout and test are not sampled.
  - E = shared edges built as in plan_master V16.
- **Final training:** R1/R2/LR fit on train (folds 0–3); threshold = F1-optimal on val per bank (primary) and global (comparison, R1/R2 only); evaluated once on the holdout (T3). For the submission: refit on folds 0–4 with the same settings, apply the val threshold, score T4.
- **BS:** chosen on CV, holdout viewed once; test = average of the fold models.
- **Metrics:**
  - On val and holdout: PR-AUC, ROC-AUC, F1/precision/recall at threshold, precision/recall@top 1%/5%, calibration (Brier, reliability bins).
  - Overall and per bank, with bootstrap 95% CI on the holdout (1,000 resamples, stratified by bank).
  - Plus the "new customers after T2" subset.
- **Schema:** `metrics_nb1.json` = {model, setting, features_scope, encodings_scope, feature_version, bank, split, metric, value}.
- **Explainability (O7):** SHAP on a ≤ 20k-row holdout sample for BS and R2; `GBDTModel.contributions()` for R1. Top-3 reason codes per flagged account, mapped to typologies via `feature_dict.typology`.
- **Submission:** `submission_T4.csv` (`account_id, bank_id, score`), validated (unique IDs, [0, 1], row count = T4 eligible).
- **Runtime:** R1 ~1 h at full size (V9) → with 1:50 sampling ≈ 5 min. R2 similar. BS ≤ 3 h.

## Definition of done (NB1)
- [ ] R1, R2, LR, BS evaluated
- [ ] Holdout hash and FEATURE_VERSION match the contract
- [ ] Holdout-use log
- [ ] SHAP and reason codes
- [ ] `reports/stage2_nb1_validation.md`
- [ ] G2a

## Plan changes
| Date | Change | Reason | Objectives |
|---|---|---|---|
| 2026-12-03 | Explicit shared bin edges | V16 | O2 |
| 2026-12-03 | G0 edits 1–8 applied (flag features as time-gated history, 1:10 sampling with fixed weights, gap-closed rule, per-bank thresholds, proxy check, PSI disclosure, wording) | User review at G0 | O2–O6 |
