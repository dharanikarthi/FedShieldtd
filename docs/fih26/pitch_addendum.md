# FedShield: pitch additions for the boot camp (Dec 4–6)

## 1. Business model and pilot path

**Who runs it:** a neutral network operator (NPCI-like utility, an RBIH-incubated entity, or a fraud-data provider). Banks never send raw data; the operator only coordinates masked aggregation, runs the gates and hosts the regulator view.

**Who pays:**
| Tier | Customer | Price basis | Why they buy |
|---|---|---|---|
| Member bank | Scheduled commercial, SFB, payments bank | Annual licence by accounts screened | Better mule catch than training alone; STR drafts save analyst time |
| Small member | UCB / RRB / co-operative | Subsidised flat fee (consortium cross-subsidy) | Biggest gain: they have too few mules to learn alone |
| Supervisor | RBI / FIU-IND | No charge (public-good layer) | Network-level ring view without collecting raw data |

**Unit economics (to validate in pilot):** Scoring runs on one CPU core per bank (see latency below), training is a few hours a month on a single VM per bank. The operator cost is mostly the coordinator and its audit.

**Pilot path (6 months):**
1. Months 0–1: sandbox with 3 banks on historical data, the same protocol as this run (train on past snapshots, freeze, score a later one).
2. Months 2–4: shadow mode: score live but don't act; compare alerts with the bank's existing rules.
3. Months 5–6: act on the top 5% with a human in the loop and measure confirmed mules per analyst hour.
Natural route: the RBIH regulatory sandbox, or RBIH pre-incubation after the hackathon.

## 2. FedShield vs MuleHunter.AI (RBIH)
MuleHunter.AI is RBIH's mule-account model, which banks run on their own data. FedShield is **complementary, not a replacement**:

| | MuleHunter.AI (as publicly described) | FedShield |
|---|---|---|
| Learning scope | Within one bank | Across banks; raw data never leaves any bank |
| Small banks | Limited by their own few mules | Learn from the network: Deccan (UCB) ROC-AUC .699 → .772 |
| Cross-bank rings | Not visible from one bank | PSI finds shared counterparties; RBI sees ring clusters |
| Poisoned partner | n/a | Gate 2 drops a bad update (Deccan excluded in this run) |
| Regulator view | n/a | Supervisory dashboard + advisories, aggregates only |

Pitch line: *"MuleHunter makes each bank smarter. FedShield makes the network smarter, so a mule that moves between banks doesn't start from zero at each one."*

## 3. Five-minute demo script
| Time | Screen | Say |
|---|---|---|
| 0:00 | Login (FIH26) | "5 banks, 454M real transactions, train on T1/T2, judged on T3." |
| 0:30 | Pitch story | The problem: a mule moves money across banks, and each bank sees only a slice. |
| 1:15 | How it works → Training together | Steps 1–5: compute locally, mask, add up, Gate 2 drops Deccan, one shared tree goes back to all. |
| 2:15 | Results | Every bank's ROC-AUC goes up; Sahyadri catches 87% of mules in its top 5%. |
| 3:00 | Bank login → Triage desk | Open the top case, show *Why*, press **Draft STR**. |
| 4:00 | RBI login → Supervision | Ring clusters across banks, raise an advisory. |
| 4:40 | Close | Security results (attack and DP) plus the ask: sandbox pilot. |

## 4. Prepared answers
- **"PR-AUC 0.21 is low."** Mules are about 0.1% of accounts, so a random model scores about 0.001; ours is about 200× random. Operationally, the top 5% of accounts holds 68% of all mules (pooled) and 87% at Sahyadri.
- **"Swift got worse."** −0.009 PR-AUC, and the CI includes zero. Swift shares no app-session data, the strongest signal family, so the shared trees help it least. Fix: per-bank fine-tuning on the shared model.
- **"Is secure aggregation real?"** Pairwise masks that cancel in the sum are implemented and run; in this demo every party runs in one process. In production each bank runs its own node.
- **"Fairness?"** See the gender ablation in `stage3_robustness.md`.
- **"Real time?"** See the latency numbers in `stage3_robustness.md`; features are precomputed per account and refreshed daily.
