# FedShield: presenter script (5–7 minutes)

Open the platform, go to **Pitch story** in the sidebar, and switch **Notes** on (top right) to get talking points for every page. Move through the story with ↑ / ↓. Each step has a **Show it live** button.

| Time | Step | Screen |
|---|---|---|
| 0:00 | 1. Problem | Pitch story → 1 |
| 0:45 | 2. What exists today | Pitch story → 2 |
| 1:15 | 3. What FedShield does | Pitch story → 3 |
| 2:00 | 4. Local training | Pitch story → 4, then Data processing / Feature store |
| 3:15 | 5. Federated training | Pitch story → 5, then Training together (animation) |
| 4:30 | 6. Results and decisions | Pitch story → 6, then Results, then Supervisory view |
| 6:00 | Close and questions | Overview |

---

## 1. Problem (45 s)

> "A scam victim pays into a mule account at one bank. Within hours that money hops through mules at two or three other banks and is cashed out. Each hop looks ordinary inside one bank, because each bank sees only its own accounts.
> Three things make this hard: confirmed mule labels are **scarce**, especially at small banks; they arrive **late**, often months after the money has gone; and the data **cannot be pooled**, because of privacy law, bank secrecy and competition."

## 2. What exists today (30 s)

> "Today banks use rule engines, which mules evade by staying under thresholds; their own ML models, which only learn from their own few labels; and reporting to registries, which happens after a complaint. What is missing is a way for a bank to learn from *other* banks' mule patterns without seeing their customers. That is what FedShield adds. It sits beside these systems; it does not replace them."

## 3. What FedShield does (45 s)

> "Banks train one shared mule model together. No customer row ever leaves a bank. Only masked statistics move, and nobody, including the operator, can read any single bank's numbers. Each bank then gets a better risk score with reasons, and the supervisor gets a view of mule rings that cross banks."

Analogy: *"Everyone puts their numbers in a locked box. Only the total comes out."*

## 4. How a bank trains locally (75 s)

Everything here runs inside the bank.

1. **Ingest.** Transactions, accounts and KYC are mapped from the bank's own format to one common schema.
2. **Clean the labels (Label Shield).** Mule flags are noisy. We drop or down-weight flags that cannot be right: flagged before the account opened, flagged outside any activity, or routine investigations. A cross-validated check then catches flags the data strongly contradicts. *"Bad labels teach a model the wrong thing, so we fix them first."*
3. **Build features: one row per account, about 180 features.** Families:
   - money in vs money out, and the balance between them;
   - **pass-through speed**: how fast a credit leaves again (mules hold money for minutes or hours, not days);
   - counterparties: how many, how new, how many shared;
   - channels: UPI, IMPS, NEFT, ATM;
   - timing: night activity, bursts, dormancy then a sudden spike;
   - account profile.
   Every feature has a formula and a separation score in the **Feature store**.
4. **Train.** Gradient-boosted trees, with a time-based split so we always test on the future.

> "The data processing is the biggest part of the work. Label cleaning plus the pass-through-speed features lifted precision by about two points on their own."

**Explaining a single alert:** each score comes with its top reasons, for example *"credits leave within 1 hour"*, *"60 counterparties in 7 days"*, *"activity at night"*. Those reasons are what an investigator reads on the triage desk.

## 5. Local → federated: every step (75–90 s)

The animated scene has 18 steps. Press ▶ / → to advance, or let it auto-play. Say the bold part of each step.

1. **Three separate local models.** Each bank has trained alone; the data stays where it is.
2. **Join check.** Same 181 features, same units and ranges, labels coded the right way round.
3. **Shared buckets.** Each bank sends only its 63 cut points per feature. The aggregator averages them by bank size, so everyone uses the same 64 buckets.
4. **Peer check.** Each bank's labels are scored by a model trained on the others. A bank with reversed labels (stress test: 0.02) is excluded.
5. **Starting point.** Only mule and account counts are sent, masked. The network rate of 2.8% is the starting score.
6. **Key exchange.** Every pair of banks shares a secret. One adds the mask, the other subtracts it.
7. **New tree.** 70% of the features are sampled; only those tables leave the banks.
8. **Local errors.** Each bank computes its gradient and hessian per account. These are never sent.
9. **Direction gate.** A bank pulling against the consensus is dropped for this tree.
10. **Bucket tables.** Errors are summed per feature bucket for the current node.
11. **Mask.** The tables now look like noise.
12. **Send.** About 180 KB per bank per node: no rows, labels or IDs.
13. **Sum.** The masks cancel and only the network total remains. Buckets with fewer than 10 accounts are merged.
14. **Best split.** The aggregator scans the buckets and picks the largest gain.
15. **Rule back.** Only "feature, bucket" is returned. Each bank routes its own accounts.
16. **Repeat per level to depth 5.** Leaf value = −0.1 × G ÷ (H + λ).
17. **Repeat for 60 trees.** Banks update their own predictions between trees.
18. **Personalise and deploy.** Each bank keeps the shared or tuned version, whichever is better. The result is 0.764 → 0.787, matching pooled data (0.780).

> "A tree only needs sums to choose a split, never rows. So banks send masked sums, the masks cancel, and the aggregator grows the tree from the network total. Repeat 60 times."

## 6. Results and decisions (90 s)

Results are on held-out accounts the model never saw.

| | Average precision (AUC-PR) |
|---|---|
| Each bank alone | 0.764 |
| **FedShield (federated)** | **0.787** |
| Pooled data (not allowed in reality) | 0.780 |

- Federated training matches pooling everything, **without pooling**.
- The smallest bank gains most, because it borrows patterns it has too few labels to learn.
- At the operating point the model has **84% precision and 81% recall** while flagging 2.7% of accounts.
- **316 of 536** test mules are caught **before** the bank flagged them, with a median head start of **about 6 months**.

**Who decides what:**

| Role | Decision | Where |
|---|---|---|
| Bank fraud officer | Freeze, monitor or clear an account, using the score and its reasons | Triage desk |
| Network operator | Run a training round; which members pass the gates | Run federation, Network health |
| Supervisor | Which cross-bank ring gets an advisory, and how urgent | Supervisory view |

**Supervisory view (show live):**

> "These are 40 rings, 853 accounts, and every one spans more than one bank. No single bank can see any of them. The supervisor picks a ring and issues an advisory: review and freeze, monitor, or for information. Each bank learns only how many of its *own* accounts are in it, never the other banks' customers. Confirmed mules anchor the ring; the other members are the next hops still moving money. One advisory reaches every bank at once, instead of each bank finding its piece months later."

## Close (15 s)

> "FedShield turns isolated bank models into a network defence. It is better for every bank, catches mules months earlier, gives the supervisor a view nobody has today, and no customer data ever leaves a bank."

---

## Likely questions

- **Can the aggregator reconstruct a bank's data?** No. It sees only the masked sum across banks, and small buckets are suppressed.
- **What if a bank sends bad labels?** The quality gates detect reversed or random labels and broken feeds, and exclude that bank from the round. This is shown on Network health.
- **Why not just pool the data?** It is not legally possible, and the results show it is not needed: federated is as good as pooled.
- **How is an alert explained?** By the top contributing features for that account, each with a plain-language name and formula in the feature store.
- **How long does a round take, and what moves?** About 180 KB of masked histograms per bank per tree node. No rows and no labels move.
- **What does a new bank need?** To map its data to the common schema and pass the data-quality report. The Onboarding / Data sources pages show this.
