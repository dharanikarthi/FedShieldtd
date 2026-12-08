# Stage 2 results: full data, holdout T3 = 30-Jun-2025 (G2a/G2b/G2c)

The user pre-approved these gates on 2026-12-03. This report records the results; every model was looked at on the holdout exactly once, and each look is logged.

- **Contract:** v1. Holdout hash `ff205af7f40826ed`, val hash `8e93acee6e55a549`.
- **Training sample:** 164,796 rows (1:10, fixed weights).
- **Holdout labels:** mules flagged in Jul–Dec 2025.
- **PR-AUC:** shown with 95% stratified bootstrap CIs (1,000 resamples).
- **Base rate:** about 0.20%.

## G2a: pooled reference (NB1), all banks together

| Model | PR-AUC [95% CI] | ROC-AUC | Mules caught in top 5% |
|---|---|---|---|
| LR baseline (local features) | 0.086 [0.076, 0.098] | 0.902 | 61.7% |
| **R1 (pooled GBDT, local features)** | **0.130 [0.118, 0.145]** | 0.923 | 68.3% |
| R2 (R1 + 5 cross-bank features) | 0.130 [0.119, 0.145] | 0.924 | 67.9% |
| R1 with liens (secondary) | 0.135 [0.123, 0.150] | 0.925 | 68.4% |

What the pooled models show:
- **GBDT vs LR:** the GBDT beats the logistic baseline by 1.5×.
- **Cross-bank features:** they add nothing to the pooled model. R2 equals R1, because the pooled model already sees every bank's rows.
- **Liens:** they add only +0.006. The headline excludes them, as decided.
- **New customers after T2:** R1 scores 0.202 on these accounts.

## G2b/G2c: local vs federated vs federated + PSI, per bank (holdout PR-AUC)

| Bank | Mules | Alone (L) | FedShield (F) | F − L [95% CI] | F + PSI (FP) | FP − L [95% CI] | Pooled R1 | % gap closed F / FP |
|---|---|---|---|---|---|---|---|---|
| Sahyadri (PSB) | 798 | 0.189 | **0.211** | +0.022 [0.007, 0.035] | 0.209 | +0.019 [0.006, 0.032] | 0.210 | 105% / 94% |
| Meridian (private) | 717 | 0.075 | **0.092** | +0.017 [0.008, 0.028] | **0.094** | +0.019 [0.009, 0.029] | 0.092 | 101% / 109% |
| Unnati (SFB) | 127 | 0.070 | **0.113** | +0.043 [0.021, 0.077] | 0.106 | +0.036 [0.014, 0.061] | 0.100 | 142% / 119% |
| Deccan (UCB) | 36 | 0.002 | 0.010 | +0.008 [−0.001, 0.062] | 0.009 | +0.006 [−0.001, 0.054] | 0.011 | n/a (no gap) |
| Swift (payments) | 436 | **0.083** | 0.074 | −0.009 [−0.023, 0.006] | 0.079 | −0.004 [−0.017, 0.011] | 0.087 | n/a (no gap) |

"% gap closed" = (F − L) / (R1 − L). It is shown only where R1 − L has a CI that excludes 0.

### Ranking quality: holdout ROC-AUC and top-5% catch

PR-AUC is small because mules are rare (random guessing scores the mule rate, about 0.2%). ROC-AUC does not depend on how rare mules are. It is the chance that a real mule ranks above a normal account: 1.0 is perfect, 0.5 is random.

| Bank | Alone (L) | FedShield (F) | F + PSI (FP) | Pooled R1 | Mules in top 5%: L → F |
|---|---|---|---|---|---|
| Sahyadri | 0.942 | **0.950** | 0.946 | 0.946 | 85% → **87%** |
| Meridian | 0.876 | **0.891** | 0.890 | 0.891 | 52% → **54%** |
| Unnati | 0.960 | 0.960 | **0.965** | 0.962 | 88% → **89%** |
| Deccan | 0.699 | **0.772** | 0.777 | 0.792 | 14% → **28%** |
| Swift | 0.811 | **0.831** | 0.830 | 0.831 | 32% → **37%** |
| All banks (pooled) | | | | **0.923** | 68% (R1) |

- **Sahyadri and Unnati (about 0.95–0.96):** reviewing a bank's riskiest 5% of accounts finds about 9 in 10 of its mules.
- **FedShield's ROC-AUC matches or beats working alone at every bank, and matches pooled everywhere except Deccan.**
- **Swift:** its ROC-AUC improves with FedShield (0.811 → 0.831) even though its PR-AUC drops slightly. FedShield ranks Swift's accounts better overall but a little worse at the very top of the list.
- **No confidence intervals:** ROC-AUC intervals were not computed, so the claims about which gains are statistically clear still rest on the PR-AUC intervals above.
- **Pooled LR baseline:** all banks 0.901; by bank: Sahyadri 0.933, Meridian 0.850, Unnati 0.954, Deccan 0.801, Swift 0.814.

### Network health note

FedShield's Gate 2 (peer check, Byzantine defence) **excluded Deccan's updates from the training rounds**:
- Deccan's update scored a peer AUC-PR of 0.004 on the other banks' data (robust z −0.87).
- Deccan still receives and uses the shared model.
- Its large relative gain therefore comes from learning from the other four banks.

## What it means

1. **FedShield clearly beats working alone at 3 of 5 banks.** At Sahyadri, Meridian and Unnati the CI excludes 0. The smallest of the three gains the most: Unnati +61% relative (0.070 → 0.113).
2. **FedShield reaches the pooled reference without pooling data.** At Sahyadri, Meridian and Unnati the gap closed is about 100% or more. Values above 100% are within noise: F and R1 overlap.
3. **Deccan** has only 36 mules. Its score rises from 0.002 to 0.010 (5×), but the CI includes 0, so the change is not statistically clear. The same holds for pooled.
4. **Swift is the honest exception.** Alone it scores 0.083 and with FedShield 0.074. The difference is not significant (CI −0.023 to +0.006), and pooled is no better than alone either (n/a). Two plausible reasons:
   - Swift has no session data (a missing block).
   - As a payments bank, its behaviour differs from the others'.

   With PSI the gap narrows to −0.004.
5. **PSI cross-bank features add nothing measurable on top of federated.** Every FP − F interval contains 0; the largest gains are Meridian +0.001 and Swift +0.005. Coverage is high (any cross-bank signal for 79–94% of accounts), but the model already learns most of this from local behaviour.
6. **The PSI check passed.** Real DH-PSI on samples for all 30 bank-pair × identifier combinations matched the plain hashed join exactly. Cost: about 384 bytes and 0.046 s per identifier, in pure Python. This qualifies the label "PSI output simulation, verified identical on the sample".

## Runtime on this PC

| Setting | Fit time |
|---|---|
| Local (5 banks) | 12 min |
| Federated | 24 min |
| Federated + PSI | 26 min |
| Pooled R1 | 7 min |
| PSI check (pure Python) | 91 min |

## Deviations and incidents

- **Pooled R1 did not run in the parallel launcher,** because of a quoting bug (`bash -c bash -c …`). It was re-run alone at 03:39–04:19. Same code and sample; the result above is from that run.
- **Thresholds:** the reported metrics are threshold-free (PR-AUC) or top-k. The per-bank F1 thresholds come from each bank's own validation slice.

## Files

- `work/full/nb1/`: pooled models
- `work/full/nb23/`:
  - `comparison_nb23.csv`
  - `metrics_nb23.json`
  - `psi_coverage.csv`
  - `psi_demo.csv`
  - models
