# Stage 3: robustness, privacy, fairness and speed (FIH26, Kaggle data v1)

Script: `FedShield/fedshield/experiments/fih26_robust.py` · results: `FedShield/results/fih26_robust.json` · run time 30 min.

**Setup:** training uses the T1+T2 contract with all 3,386 positives and a seeded 15% of the negatives (306,505 rows). Every number is scored on the **full T3 holdout** (1,064,250 rows, 2,114 mules). The model has 120 trees of depth 5 and 139 local headline features. These are separate checks; the headline results stay in `stage2_results.md`.

## 1. Can one bad bank break the network?
Meridian, the second-largest bank, is made to attack.

| Run | ROC-AUC | AUC-PR | Banks accepted |
|---|---|---|---|
| No attack (reference) | 0.922 | 0.118 | Sahyadri, Meridian, Unnati, Swift |
| Label flip, gates **off** | 0.734 | 0.054 | all 5 |
| Label flip, gates **on** | **0.907** | **0.102** | Sahyadri, Unnati, Swift |
| Huge updates, gates **off** | 0.623 | 0.003 (model destroyed) | all 5 |
| Huge updates, gates **on** | **0.907** | **0.102** | Sahyadri, Unnati, Swift |

- Without the gates, one poisoned bank halves AUC-PR (label flip) or wipes out the model (scaled updates).
- With the gates on, Gate 2 drops the attacker in both cases. The network keeps **86% of its clean AUC-PR**, and the remaining drop is the attacker's lost data, not damage.
- Deccan is also excluded, as in the main run, because of its weak peer score.

## 2. Differential privacy: does extra noise cost accuracy?
This uses a smaller model (60 trees, depth 4) with no gates and no weighting.

| ε | no noise | 64 | 16 | 8 | 4 | 1 |
|---|---|---|---|---|---|---|
| AUC-PR | 0.097 | 0.010 | 0.006 | 0.003 | 0.002 | 0.003 |
| ROC-AUC | 0.917 | 0.782 | 0.692 | 0.592 | 0.521 | 0.665 |

**Plain finding:** at this mule rate (about 0.2%), differential-privacy noise on the gradient sums destroys the signal even at a loose ε = 64. Mules are too rare for the shared sums to absorb the noise. FedShield therefore runs **without DP noise**, with secure aggregation, so no party ever sees one bank's sums. For production, DP would need to be applied differently (larger cohorts per round, or DP only on released aggregates). That is an open item, and we say so openly.

## 3. Gender removed from the model
| | AUC-PR | ROC-AUC | False alerts, F | False alerts, M | Gap (M ÷ F) |
|---|---|---|---|---|---|
| With gender | 0.118 | 0.922 | 0.38% | 1.01% | **2.7×** |
| **Without gender** | 0.113 | 0.921 | 0.57% | 0.83% | **1.4×** |

Group sizes: M 688,546 · F 353,337 · T 855 · missing 21,512.

Dropping gender costs 0.005 AUC-PR (about 4%), and it halves the gap in false alerts between men and women. **Recommendation: drop gender from the production model.**

## 4. Scoring speed
One CPU core, pure-Python GBDT (120 trees), features precomputed:
- **12 ms per transaction** when scored one at a time;
- **35,000 rows/s** in batch.

That is fine for real time, and a compiled scorer would be about 10× faster.

## For the pitch
- **Security:** "One bank poisoning the network halves accuracy without our gates; with them we keep 86%, because the attacker is automatically dropped."
- **Privacy:** "Secure aggregation, not DP noise, because DP noise kills a 0.2%-prevalence signal. We measured that."
- **Responsible data use:** "Removing gender cost 4% of accuracy and halved the false-alert gap between men and women, so we removed it."
