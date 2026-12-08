# Plan NB2 → NB3: local.ipynb, federated.ipynb (owner: Dharani)

Serves: O2, O3, O4, O7, O8. Reads `SHARED_DIR/v1` only. Same features, training sample, val slice, holdout, edges E and params as NB1-R1.

## NB2: local (G2b)
- **Per bank b:**
  - `Bank(b, X_b_train, y_b, w_b (fixed weights, G0 item 2), X_b_val, y_b_val)` → `run_local(bank, params, feats_local)`.
  - Note: `run_local` calls `federate` without an `edges` argument; to keep edges identical we call `federate([bank], FedConfig(params, secure_agg=False, byzantine=False, weighting=False), feats, edges=E)` directly. This is the same code path as `run_local`, logged as a plan change.
- No target encodings (G0 item 1). Threshold from bank b's val.
- **Evaluation:** bank b's holdout (primary) and the full holdout (generalisation); per bank + size-weighted mean; bootstrap CI.
- Deccan (36 holdout positives) gets a "low-n" flag.
- Runtime: 5 small fits ≈ ≤ 15 min.

## NB3: federated (G2c), two arms
**Arm F (federated):** banks built from their own rows only; local-scope features incl. own-bank flag history before T; no target encodings.
- Call: `federate(banks, FedConfig(params, secure_agg=True, byzantine=True, weighting=True, dp_epsilon=None, min_cell=5), feats, edges=E)`. Optional ablation: min_cell = 0.

**Arm F+PSI:** same as Arm F, plus cross-bank features computed via PSI, time-gated to before T:
- `n_other_banks_same_identity`: does my customer's PAN/Aadhaar/mobile hash exist at bank j?
- `identity_flagged_elsewhere_before_T`: holder = bank j's identifiers of mules with flag_date < T; querier = bank b's identifiers.
- `payee_paid_by_other_banks` and `payee_paid_by_mule_elsewhere_before_T`.

Released counts < 5 are suppressed (min_cell). Real `fedshield.psi.intersect` runs on a sample (≥ 2k items per pair; time and bytes measured). The full feature is a **PSI output simulation, verified identical on the sample**; production would use an optimised PSI. Measured time and bytes are projected to full scale (G0 item 6). Only aggregated per-account counts enter the model.

**Optional:** DP stretch with `dp_epsilon` ∈ {1, 5}; Byzantine and weighting log from `log["gate2"]`, `log["weights"]`.

**Privacy checks (in code):**
- Assert each Bank's rows ⊂ that bank's account_ids.
- Assert no label or ID columns in X.
- Log per round: participants, weights, histogram tensor shapes and bytes, ε spent; PSI bytes per pair.
- State what crosses: quantile sketches, Gate-2 probe models scored on peers' val rows (scores only), masked histograms, splits.

**Threshold:** per bank, from each bank's own val slice; val scores and labels are never pooled (O4).

**Metrics** (same schema; `setting` ∈ {local, federated, federated_psi}), per bank:

| Bank | Local | Fed | Fed+PSI | R1 | R2 | gap closed F = (F − L)/(R1 − L) | gap closed F+PSI = (FP − L)/(R2 − L) |
|---|---|---|---|---|---|---|---|

On PR-AUC: absolute lift with bootstrap CI always; % gap closed only where the denominator's CI excludes 0, otherwise "n/a (no gap)". Fed+PSI against both R1 and R2. Plus rounds, bytes and runtime.

**Runtime:** federated ≈ 2× central (V9) → ~50 min at 1:10 (final), ~10 min at 1:50 (dev). PSI demo ~10 min. DP runs +20 min.

## Definitions of done
- **NB2:** [ ] 5 local models, per-bank metrics, low-n flags, validation report, G2b
- **NB3:** [ ] both arms + privacy log + gap-closed table + reason codes via `contributions()`, validation report, G2c

## Plan changes
| Date | Change | Reason | Objectives |
|---|---|---|---|
| 2026-12-03 | Added the federated + PSI arm | User decision | O3, O4 |
| 2026-12-03 | `federate(..., edges=E)` used directly for local | V16, identical edges | O2 |
| 2026-12-03 | PSI demo + equivalent hashed join | V10 | O4 |
| 2026-12-03 | G0 edits 1–8 applied (flag features as time-gated history, 1:10 sampling with fixed weights, gap-closed rule, per-bank thresholds, proxy check, PSI disclosure, wording) | User review at G0 | O2–O6 |
