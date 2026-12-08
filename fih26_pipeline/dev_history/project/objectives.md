# Objectives: FIH26 Track 1, FedShield validation (approved at G0, 2026-12-03)

Sources: user notes of 2026-12-03 and `reports/initial_analysis.md`. There is no organiser problem statement (initial_analysis §1).

**Task:** account-level money-mule detection, scored as of a cut-off date T.
**Data:** D1 (core + labels), plus D3 (digital context) and D4 (lending/deposits). The D2 raw exports are skipped. Dev dataset: D5 (+ full D4).

| ID | Objective | Success measure |
|---|---|---|
| O1 | Detect mule accounts before they are flagged: score each account as of T; label = flagged in (T, T+6 months] | Per-bank and overall PR-AUC (primary); ROC-AUC, recall@top 1%/5% |
| O2 | Compare four settings on the SAME features, splits, val slice and holdout: LOCAL, FEDERATED, FEDERATED + PSI, POOLED | All four in one table per bank, same FEATURE_VERSION and holdout hash |
| O3 | Show the value of collaboration | % of the local→pooled gap closed = (setting − local) / (pooled − local) on PR-AUC, for federated and for federated + PSI; reported per bank, especially Deccan and Unnati |
| O4 | Privacy: no raw rows or labels leave a bank; cross-bank intelligence only via PSI or secure aggregation | Code asserts (each Bank holds only its own rows); exchange log (type, shape, bytes); PSI-only cross-bank features; min_cell on released counts |
| O5 | No leakage: the blacklist from initial_analysis.md is respected; features use only data before T | Leakage log; single-feature AUC scan; as-of checks; zero blacklisted fields in features |
| O6 | Honest evaluation: time-based snapshot split, out-of-time holdout, PU labels acknowledged | Holdout T=2025-06-30 used once per final model; entity-disjoint robustness number |
| O7 | Explainability: SHAP and reason codes mapped to mule typologies | SHAP summary + per-account top reason codes in NB1/NB3 |
| O8 | Robustness extras (stretch) | Optional DP runs (ε = 1, 5); Byzantine gate log |

**Team split:** Thanu does NB0 features and NB1 pooled. Dharani does NB2 local, NB3 federated and federated + PSI.
