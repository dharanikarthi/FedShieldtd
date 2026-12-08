P = "D:/datasets/reports/plans/"

def ed(f, pairs, append=""):
    s = open(f, encoding="utf-8").read()
    for a, b in pairs:
        assert a in s, (f, a[:60])
        s = s.replace(a, b)
    open(f, "w", encoding="utf-8").write(s + append)

G0 = """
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
"""
LOG = ("| 2026-12-03 | G0 edits 1–8 applied (flag features as time-gated history, 1:10 sampling with fixed weights, "
       "gap-closed rule, per-bank thresholds, proxy check, PSI disclosure, wording) | User review at G0 | O2–O6 |\n")

ed(P + "plan_master.md", [
    ("(Stage 0, awaiting G0)", "(G0 approved 2026-12-03)"),
    ("Objectives served: O1–O8 (`project/objectives.md`, DRAFT). Config: `project/fedshield_config.yaml` (DRAFT).",
     "Objectives served: O1–O8 (`project/objectives.md`). Config: `project/fedshield_config.yaml`."),
    ("Plan: negative down-sampling 1:50 within training only, with weights so the scale is preserved; re-checked on the dry run",
     "Negative down-sampling 1:10 (final) / 1:50 (dev), training rows only, fixed weights (G0 item 2)"),
    ("and compute the full feature with an equivalent hashed join, *verified identical on the sample*.",
     "and compute the full feature as a *PSI output simulation, verified identical on the sample* (G0 item 6)."),
    ("Entity-disjoint subset reported as robustness", "Subset \"new customers after T2\" reported (G0 item 7)"),
    ("Nested OOF for label-dependent features;", "Flag-based features are time-gated history (G0 item 1);"),
    ("| 2026-12-03 | PSI demo + equivalent hashed join | V10 runtime | O4 |\n",
     "| 2026-12-03 | PSI demo + equivalent hashed join | V10 runtime | O4 |\n" + LOG),
], G0)

ed(P + "plan_features.md", [
    ("   - **Label-dependent (recipes only, not stored):**",
     "   - **Flag history (time-gated, stored as local features; G0 item 1):** own-bank mules flagged before T among counterparties, devices and branch. Cross-bank versions are computed in NB3 via PSI.\n   - **Superseded (G0 item 1):**"),
    ("   - **Entity-disjoint holdout subset:** T3 accounts whose customer is absent from T1/T2 (new customers).",
     "   - **\"New customers after T2\" subset:** T3 accounts whose customer is absent from T1/T2. It overlaps with the new-account typology, so it is not a pure robustness check.\n   - data_card states that ring grouping is an evaluation-design step, not a model input (O4 unaffected)."),
    ("9. **Post-feature leakage (G1b):**",
     "9. **Post-feature leakage (G1b):** lien/alert lead time to the flag + single-feature AUC; with/without variants if they act as proxies (G0 item 5)."),
], G0 + "\n" + LOG)

ed(P + "plan_pooled.md", [
    ("  - Negative down-sampling 1:50 in training rows only, if approved (open question 2). Kept negatives get weight × 50, and the identical sample is used by NB2/NB3 (seeded, stored as `train_sample.parquet` in `SHARED_DIR/v1`).",
     "  - Negative down-sampling 1:10 final / 1:50 dev, training rows only, using the shared `train_sample.parquet`. Fixed weights: positive 100, kept negative 10 (or 50). Val, holdout and test are not sampled."),
    ("threshold = F1-optimal on val (`fedshield.eval.metrics.pick_threshold`)",
     "threshold = F1-optimal on val per bank (primary) and global (comparison, R1/R2 only)"),
    ("| R1 | `run_central(banks, GBDTParams(config), feats, edges=E)` | local scope | per bank, nested OOF (own labels) |",
     "| R1 | `run_central(banks, GBDTParams(config), feats, edges=E)` | local scope (incl. own-bank flag history < T) | none |"),
    ("| all (local + network + pooled-label encodings) | pooled, nested OOF |",
     "| all (local + network + cross-bank flag history < T) | none |"),
    ("| all | pooled nested OOF |", "| all | none |"),
], "\n" + LOG)

ed(P + "plan_local_federated.md", [
    ("- Encodings: bank b's labels only (nested OOF). Threshold from bank b's val.",
     "- No target encodings (G0 item 1). Threshold from bank b's val."),
    ("- Call: `federate(banks, FedConfig(params, secure_agg=True, byzantine=True, weighting=True, dp_epsilon=None, min_cell=5), feats, edges=E)`.",
     "- Call: `federate(banks, FedConfig(params, secure_agg=True, byzantine=True, weighting=True, dp_epsilon=None, min_cell=5), feats, edges=E)`. Optional ablation: min_cell = 0."),
    ("The full feature uses an equivalent salted-hash join, asserted identical to the PSI output on the sample (V10).",
     "The full feature is a **PSI output simulation, verified identical on the sample**; production would use an optimised PSI. Measured time and bytes are projected to full scale (G0 item 6)."),
    ("**Threshold:** from the federated model's val predictions (pooled val of all banks), plus a per-bank threshold variant.",
     "**Threshold:** per bank, from each bank's own val slice; val scores and labels are never pooled (O4)."),
    ("On PR-AUC with bootstrap CI; plus rounds, bytes and runtime.",
     "On PR-AUC: absolute lift with bootstrap CI always; % gap closed only where the denominator's CI excludes 0, otherwise \"n/a (no gap)\". Fed+PSI against both R1 and R2. Plus rounds, bytes and runtime."),
    ("**Runtime:** federated ≈ 2× central (V9) → ~10 min with 1:50 sampling; ~2 h without.",
     "**Runtime:** federated ≈ 2× central (V9) → ~50 min at 1:10 (final), ~10 min at 1:50 (dev)."),
], "\n" + LOG)

for f, a, b in [("D:/datasets/project/objectives.md", " (DRAFT, 2026-12-03, for review at G0)", " (approved at G0, 2026-12-03)"),
                ("D:/datasets/project/fedshield_config.yaml", "# DRAFT 2026-12-03 -", "# Approved at G0 2026-12-03 -")]:
    s = open(f, encoding="utf-8").read(); assert a in s, f
    open(f, "w", encoding="utf-8").write(s.replace(a, b))
print("ok")
