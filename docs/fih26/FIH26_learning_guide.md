# FIH 2026: the complete learning guide

> **Who this is for:** someone new to machine learning who wants to understand *everything* we did, *why* we did
> it, and *what we found*, well enough to explain it to a jury.
>
> **How to read it:** Parts 1–3 are the basics, 4–9 are the work, 10–12 are results and lessons, 13–15 are for
> presenting. Every number has its reason next to it. Results still being computed tonight are marked **⏳ running**.
>
> Last updated: 4 Dec 2026, evening. Final numbers arrive around midnight.

---

## Contents

1. [The big picture in 2 minutes](#1-the-big-picture-in-2-minutes)
2. [Words you need (mini dictionary)](#2-words-you-need-mini-dictionary)
3. [How the competition works](#3-how-the-competition-works)
4. [The datasets, one by one](#4-the-datasets-one-by-one)
5. [The tasks, and how 4 engines fill 12 files](#5-the-tasks-and-how-4-engines-fill-12-files)
6. [What we found in the data (EDA)](#6-what-we-found-in-the-data-eda)
7. [How we handled and prepared the data](#7-how-we-handled-and-prepared-the-data)
8. [Leakage: every trap we found](#8-leakage-every-trap-we-found)
9. [Time, snapshots and splits](#9-time-snapshots-and-splits)
10. [The models](#10-the-models)
11. [Metrics, explained with examples](#11-metrics-explained-with-examples)
12. [Results](#12-results)
13. [What we tried that did not work](#13-what-we-tried-that-did-not-work)
14. [What is innovative](#14-what-is-innovative)
15. [Tools, computer and files](#15-tools-computer-and-files)
16. [Presenting tomorrow: story and likely questions](#16-presenting-tomorrow-story-and-likely-questions)
17. [Quick-revision sheet](#17-quick-revision-sheet)

---

## 1. The big picture in 2 minutes

- **The event:** FIH 2026 (Finance Innovation Hackathon) finale. There are several tracks, each with its own problem
  statements. Our area is **fraud detection**.
- **The data:** the organisers simulated **5 Indian banks, about 1 million customers, over 24 months** (1 April 2024
  to 31 March 2026). Fraud and money-mule activity is hidden inside normal banking activity, like in real life. All of it
  is synthetic (computer-generated), so there is no real customer data.
- **The tasks:** for each dataset the organisers defined **tasks** with hidden answers: "score these accounts / payments /
  loans / messages". You upload a CSV of scores; the organisers compare it with the hidden answers and put you on a
  **leaderboard**.
- **What matters tomorrow:** the **leaderboard score** and **how we handled the data**. The problem statement (our idea,
  FedShield) comes later.
- **What we did:** we attempted **every task**. Not by building 12 separate things, but by building **one careful data
  pipeline and 4 model "engines"**, then reusing each engine for every task that asks the same question.
- **What we are proudest of:** **finding and removing 15 traps ("leaks")** that would have made our testing look great
  and the real score bad. Our test numbers are honest.

---

## 2. Words you need (mini dictionary)

| Word | Plain meaning | Everyday example |
|---|---|---|
| **Money mule** | A bank account used to receive stolen money and quickly pass it on or withdraw it | A student paid ₹5,000 to "lend" their account to a stranger |
| **Fraud payment** | A payment a victim was tricked into making, or that a thief made from the victim's account | Someone on the phone pretends to be the bank and makes you send money |
| **Loan default** | A borrower stops paying; here, more than 90 days late on an instalment within 12 months | |
| **Label** | The "answer" for one row: 1 = yes (mule / fraud / default), 0 = no | The answer key of an exam |
| **Feature** | A fact we calculate that may help guess the label | "How many different people sent money to this account last month?" |
| **Model** | A program that learns patterns from labelled rows and then scores new rows | A student who studied past papers |
| **Training** | Showing the model many rows with known labels | Studying past papers |
| **Validation** | Rows with known labels that we *hide* from the model to tune settings | A practice test |
| **Holdout** | Rows hidden until the very end, checked only once, for an honest final grade | The mock exam you take once |
| **Test / scored set** | Rows whose labels only the organisers know | The real exam |
| **Leakage (leak)** | A feature that secretly contains the answer | Getting the answer sheet with the practice test: great practice score, fails the real exam |
| **Snapshot** | A "photo" of every account on one date, built only from what had happened up to that date | A doctor's check-up record on a given day |
| **Score** | A number per row; higher = more suspicious | |
| **Ranking** | Sorting rows by score, most suspicious first | |
| **Ensemble** | Several models whose answers are combined | Asking three doctors instead of one |
| **Base rate** | How common the "yes" answer is overall | 0.25% of accounts are mules |
| **Out-of-time** | Testing on a later period than the training period | Training on 2024, testing on 2025 |
| **Seed** | A number that fixes the "random" choices so a run can be repeated | |

---

## 3. How the competition works

### 3.1 The dates (given by the organisers)

| What | Dates | What it means |
|---|---|---|
| All data covers | 1 Apr 2024 – 31 Mar 2026 | 24 months of transactions |
| **Training labels** | up to **30 Sep 2025** | We know which accounts the banks flagged up to this day |
| **Evaluation period** | 1 Oct 2025 – 31 Mar 2026 | Answers **hidden**: this is what we are scored on |
| **Public leaderboard** | Oct – Dec 2025 | The score you see during the event |
| **Private leaderboard** | Jan – Mar 2026 | The final ranking (hidden until the end) |

- **One submission is scored twice**: once on the public window and once on the private window.
- The rules say transactions from the evaluation period **may be used**. Only the answers are hidden. This matters: we
  can look at what each account actually did in Oct 2025 – Mar 2026.
- **D4 (loans)** is different: its leaderboard is a random 30% public / 70% private split of the scored loans.
- **S5 (scam data)** is different too: training before 1 Apr 2025, test 1 Apr – 30 Sep 2025.

### 3.2 What the organisers did **not** give

- No train/test split file.
- No snapshot dates, no validation scheme.

Everything about *how to test honestly inside these dates* is **our design** (Part 9).

### 3.3 Why there are tasks at all

Every team brings a different idea. To compare them fairly, the organisers built **one shared world with hidden
answers** and **standard tasks with fixed metrics**. A team cannot claim "95% accuracy" on its own made-up test; the
leaderboard checks everyone the same way. The organisers also said **doing all tasks isn't expected**: teams usually pick
some. We did all of them, which was possible only because of reuse (Part 5).

---

## 4. The datasets, one by one

### 4.0 The five banks

| Code in files | Bank | Type | What is special about it |
|---|---|---|---|
| BNK_1HVW7FN4W8 | **Sahyadri** National Bank | Public sector | Largest (~474k accounts); rural/semi-urban; pensioners, farmers |
| BNK_39NSYXAQ6V | **Meridian** Bank | Private | Records **only the date** (no time) and **no balances** |
| BNK_1DKTCR5W5B | **Swift** Payments Bank | Payments bank | Young, migrant, QR-merchant customers; **no loans**; **no app sessions** |
| BNK_3KC40AK69X | **Unnati** Small Finance Bank | Small finance | Microfinance borrowers, small traders |
| BNK_0D317PCJEW | **Deccan** Urban Co-op Bank | Co-operative | Smallest (~58k accounts); fewest mules; records time **to the minute**; **no app sessions** |

### 4.1 D1: Core banking and labels (the heart)

**In one line:** every transaction of all 5 banks in one clean, common format, plus customers, accounts and the banks'
own labels.

| File | Rows | What it holds |
|---|---|---|
| `transactions_<bank>/` (5 folders) | **445,902,945** | Every payment, withdrawal, deposit, charge and interest posting, including failed and reversed ones |
| `customers/customers.parquet` | 1,020,596 | Age, gender, occupation, income band, KYC info |
| `customers/accounts_snapshot.parquet` | 1,114,935 | Account details **as of 30 Sep 2025** |
| `customers/accounts_opened_after_snapshot` | 62,125 | Accounts opened after 30 Sep 2025 |
| `customers/customer_account_linkage` | 1,293,312 | Who owns which account (primary, joint, nominee…) |
| `labels_train/mule_flags_<bank>` | **7,015** | Accounts the banks flagged as mules, with dates |
| `labels_train/fraud_transactions_reported` | **41,638** | Payments victims reported as fraud |
| `labels_train/alerts_<bank>` | 294,853 | Bank monitoring alerts |
| `labels_train/liens.parquet` | 348,699 | Money frozen on accounts (often on police request) |
| `labels_train/complaints.parquet` | 12,361 | Customer complaints |
| `reference/…` | small | Branches, agents, product codes, status codes, bank list |

**Each transaction row has:** id, account, time, amount, debit or credit, channel (UPI, IMPS, NEFT, ATM, cash, NACH…),
status (success / failed / reversed), the other party (masked), its type (person, merchant, bank…), balance after.

### 4.2 D2-A to D2-E: Raw exports (one per bank)

**In one line:** the **same transactions as D1**, but exactly as each bank's own computer system exports them: messy.

Examples of mess: different column names; dates like `dd/mm/yy` or Oracle `DD-MON-YY HH.MI.SS AM`; amounts in paise or
stored as text; double-entry ledgers (two rows per payment); deleted and unposted rows; duplicates.

- **We do not build models from D2.** D1 already has these same transactions cleaned; rebuilding them gives nothing new.
- **We do submit D2's tasks.** Each D2 asks "find the mules at *this* bank, using *this bank's own* account numbers".
  It is the same question and the same answer as D1 Task 1, so we translate our D1 scores into each bank's account numbers
  (D1's account table holds both numbers).

### 4.3 D3: Digital channel context (the bank-app world)

| File | Rows | What it holds |
|---|---|---|
| `devices/sessions/` | 64,599,509 | App sessions: login method, **phone call active during the session**, **screen sharing**, new payee added, duration |
| `devices/session_txn/` | 12,744,760 | Which payment happened in which session |
| `devices/bindings/` | 482,243 | Device registered to account, and when |
| `devices/mobile_number_changes` | 118,847 | When a customer changed their registered mobile |
| `network/` | 170,443,331 | Monthly links "account paid this payee" |
| `payees/payee_registry`, `payee_daily_payers` | 9.5M / 110.6M | Every payee, and how many different people paid them each day |
| `payees/negative_registry` | 6,876 | Accounts/UPI ids reported as bad |
| `interaction_logs/…` | ~24M | Screen taps (sample), location pings |

**Gap:** Deccan and Swift have **no app sessions at all**.

### 4.4 D4: Lending and deposits

| File | Rows | What it holds |
|---|---|---|
| `loans.parquet` | 94,393 | Product, amount, rate, tenure, EMI, collateral, status |
| `loan_applications.parquet` | 226,938 | Requested amount, declared income, **credit score**, decision |
| `loan_schedule.parquet` | 832,313 | When each instalment is due |
| `loan_repayments.parquet` | 462,234 | Each instalment paid, and whether it **bounced** |
| `loan_monthly_perf.parquet` | 506,082 | Days late at each month end |
| `fixed_deposits`, `mandates`, `od_cc_*` | 77k / 172k / 140k | Savings, autopays, overdraft use |
| `labels_train/credit_targets` | 11,105 | Answers for training loans |

### 4.5 D5: Lite sample

**In one line:** a random **15% of customers** from D1 + D3 + D4, with all their rows. Same columns. Built for small laptops.

- We checked: **100%** of D5 customers, accounts and mules are inside D1, with the same ids.
- **Our use:** practice/dev dataset (test code quickly).
- **For submission:** D5 has two tasks (mules, fraud payments). Its ids are D1 ids, so we **filter our D1 answers** to D5's
  list. A model trained on 100% of customers beats one trained on 15%.

### 4.6 S5: Scam artefacts (supplementary)

**In one line:** the "front end" of fraud: scam messages, calls, links, complaints, and the payment trail. Same
customers and accounts as D1. Covers 1 Apr 2024 – 30 Sep 2025.

| File | Rows | What it holds |
|---|---|---|
| `messages` | 9,236,007 | SMS/WhatsApp/Telegram/email in **8 languages** (English, Hindi, Hinglish, Kannada, Tamil, Telugu, Marathi, Bengali) |
| `call_records` | 29,881,504 | Calls with unknown or flagged numbers |
| `phone_numbers` | 990,568 | Operator data: activation date, VoIP, complaints count, risk tier |
| `urls` | 1,881,147 | Link data: domain, domain age, certificate, hosting, redirects |
| `scam_reports` | 96,095 | Complaints (1930 helpline, portal, branch): amount, cited transaction references, suspect phone/UPI/link, free text |
| `payments_extract` | 3,196,295 | Bank statement rows around each complaint |
| `vpa_directory`, profiles | | Lookups (UPI id → account etc.) |
| `suspect_registry`, `false_positive_list`, `verified_senders` | 16,491 / 2,578 / 367 | External lists |
| `train_labels_*`, `test_ids_*` | | Answers for training items; ids to score |

---

## 5. The tasks, and how 4 engines fill 12 files

### 5.1 Every task

| Dataset | Task | Unit scored | How many | Metric |
|---|---|---|---|---|
| D1 | Task 1: mule accounts | account | 1,151,692 | Average precision (AP) |
| D1 | Task 2: fraud payments | payment | 81,563,588 | AP |
| D2-A…E | Task 1: mules at one bank | bank's own account number | 471,949 / 336,406 / 136,418 / 57,800 / 149,119 | AP |
| D3 | Task 1: payment sessions | app session | 3,612,582 | AP |
| D4 | Task 1: loan default | loan | 11,710 | ROC AUC |
| D5 | Tasks 1 & 2 (sample) | account / payment | 172,260 / 12,079,884 | AP |
| S5 | message_scam | message | 872,038 | ROC AUC (+ macro F1 of scam type) |
| S5 | campaign_cluster | message | 872,038 | Pairwise F1 |
| S5 | phone_risk / url_risk | number / link | 162,957 / 702,893 | ROC AUC |
| S5 | report_linking | complaint | 11,496 | Mean F1 (accounts) + pairwise F1 (incidents) |

### 5.2 Engines and outputs

**The CSV is what gets graded. A model ("engine") produces the scores.** If several CSVs ask the same question,
one engine fills all of them; we only reformat or filter.

```
ENGINE 1: Mule model (ensemble of 9)        "Is this account a mule?"
   ├─▶ D1_task1_mule_accounts.csv            1,151,692 accounts            (direct)
   ├─▶ D2 Sahyadri/Meridian/Unnati/          same scores, each bank's own
   │   Deccan/Swift (5 CSVs)                 account numbers               (reformat)
   └─▶ D5_task1_mule_accounts.csv            the 172,260 sampled accounts  (filter)

ENGINE 2: Payment model (LightGBM)          "Was this payment made by a fraud victim?"
   ├─▶ D1_task2_fraud_transactions.csv       candidate debits              (direct)
   ├─▶ D3_task1_payment_sessions.csv         session = its riskiest payment (combine)
   └─▶ D5_task2_fraud_transactions.csv       payments of sampled accounts  (filter)

ENGINE 3: Loan model (LightGBM + CatBoost)  "Will this loan default?"
   └─▶ D4_task1_loan_default.csv

ENGINE 4: S5 models + rules                 "Scam message? Risky number/link? Who got the money?"
   └─▶ S5_submission.csv                     one file, all 5 S5 tasks
```

**4 engines → 12 CSV files → about 23 trained models + 2 rule systems** (details in Part 10).

### 5.3 Is it one global model or one per task?

- **Not required either way.** The TASKS files only define what to score, the format and the metric.
- **Same question → one engine.** D1 T1, D2 ×5 and D5 T1 share the mule engine; D1 T2, D3 and D5 T2 share the payment engine.
- **Different question → its own engine.** Loans and scam data are different problems.
- **The mule engine is the "global" one:** it reads D1, D3, D4 and S5 as inputs.

---

## 6. What we found in the data (EDA)

EDA = **exploratory data analysis** = studying the data before modelling. These findings changed our decisions.

### 6.1 Mules are very rare → accuracy is useless

- **7,015** flagged mule accounts among about 1.1 million accounts.
- In any one snapshot, only **about 0.25%** of accounts are mules (2,435 of 1,006,587 at our first snapshot).
- Per bank: Sahyadri 2,850 · Meridian 2,253 · Swift 1,233 · Unnati 557 · **Deccan 122**.
- **Why it matters:** guessing "nobody is a mule" is 99.75% accurate and catches nobody. That's why the organisers use
  **average precision**, which only rewards putting real mules at the top.

### 6.2 Who flags mules

- Half by **bank investigation** (3,526), half by **police (LEA) freeze** (3,489).
- Flags per month grow from **95 in Apr 2024** (simulation warming up) to **400–550 per month** in 2025.

### 6.3 Mules have a life cycle (this shaped everything)

- Mule-like behaviour starts **about 6 months before** the bank flags the account and continues **about 5 months
  after**. Flagging is slow and the money keeps moving.
- **Strongest signal:** a mule receives money from **5–9× more different senders** than a normal account in its active
  months, falling back to about 2× six months later.
- **Flagged mules keep transacting** after being flagged. An account flagged in Aug 2025 is very likely still active
  in Oct 2025, inside the scored period.
- **Decisions this drove:** look back **180 days** before each date; rank **already-flagged accounts on top**; label
  window covering before and after the date (Part 9).

### 6.4 Gangs across banks

- Customers sharing a **PAN, Aadhaar, mobile number or device** link into **"rings"**: 729,709 rings, the largest with
  110 customers.
- **53% of training mules sit in rings that span 2 or more banks.** No single bank sees the whole gang.

### 6.5 Banks record things differently

| Difference | Detail | Danger |
|---|---|---|
| Time precision | Meridian: date only; Deccan: minutes; others: seconds | Model learns "which bank", not "which mule" |
| Balances | Meridian has none | Balance features empty for one bank |
| App data | None for Deccan and Swift | "Has app" becomes a bank marker |
| Flagging habits | Investigation-to-police ratio: Deccan 0.30, Unnati 0.40, Meridian 1.27 | Labels partly reflect **how each bank works** |

→ Anything that just identifies *which bank* was removed from the mule model.

### 6.6 Fraud payments (D1 Task 2)

- 41,638 reported fraud payments. **Every one** is a successful debit **sent to a person** (never to a merchant or bank).
  So we only score person-to-person debits: about **3.7 million per month** instead of all 81.5 million.
- **Reports arrive late:** half within 3–5 days, but **10% take 45–66 days**. The last training months (Aug–Sep 2025)
  are missing many reports and look falsely "clean".
- The other party's id is masked **separately at each bank**, so the same person cannot be followed across banks.

### 6.7 Data quality issues (planted on purpose)

- 2–3% "orphan" ids (in a side table, missing from the master).
- Placeholder birth dates (1900-01-01), records edited after the period, product codes renamed mid-way, IFSC changes.
- D2 raw-export mess (duplicates, unposted legs, paise).
- **Our checks:** no duplicate transaction ids; all 24 months present for every bank.

### 6.8 Loans (D4)

- 11,105 training loans (disbursed Apr–Sep 2024); **6.4% default**.
- Default by product: **microfinance 31%**, two-wheeler 7%, personal 5%, Mudra 2.5–3%.
- Product alone gives ROC AUC **0.615**: the "dumb baseline" to beat.
- **30% of loan accounts have no transactions in D1**, so cash-flow features are empty for them.

### 6.9 Scam data (S5)

- **32%** of labelled messages are scams, across 15 types (task scam 245k, investment 214k, OLX/marketplace 198k…).
- Scam campaigns **open with innocent text** ("Hello, who is this?") from numbers that later send the link. Text alone
  can't catch those; **who sent it** can.
- **87% of complaints describe no money lost.** If a complaint cites a transaction reference or UPI id, there was a
  loss **100%** of the time; without either, **0.2%**.
- Operator "risk tier" runs **backwards**: "very high" numbers had a *lower* scam rate (3.5%) than "not rated" (5.8%).
  We didn't trust it blindly; the model learned its real weight.

---

## 7. How we handled and prepared the data

### 7.1 General handling

- **Source of truth:** D1's harmonised transactions (not D2 raw).
- **Tool:** DuckDB, a database engine that reads Parquet files straight from disk. It processed **446 million
  transactions on a 15 GB laptop** by working in pieces and spilling to disk.
- **Joins:** left joins everywhere so orphan ids don't silently drop rows.
- **Messy fields:** dates stored as text converted safely (bad values → empty, not crash); categories mapped consistently.

### 7.2 Mule model: 138 features per account per snapshot

All computed from **the 180 days before the snapshot date** (Part 9.4):

| Group | Examples | Why it can reveal a mule |
|---|---|---|
| Volume | money in/out, counts over 30/90/180 days | Unusual amounts |
| Fan-in / fan-out | distinct senders and receivers | Many senders = classic mule |
| Pass-through | how fast money leaves after arriving | Mules forward within hours |
| Structuring / round amounts | just-below-limit, round transfers | Avoiding rules |
| Dormancy | sleeping then suddenly active | Rented or hijacked accounts |
| Behaviour mix | channels, cash share, night activity | Unusual patterns |
| Static | account age, product, occupation, income band, KYC | Context (a student moving lakhs) |
| Digital (D3) | devices, new bindings, sessions, mobile changes | Account takeover |
| Payee graph (D3) | how many banks a payee is paid from | Mule hubs |
| Cross-bank network | same PAN / Aadhaar / mobile at other banks | Rings |
| Lending (D4) | loans, deposits | Thin-file vs established |
| New account | recently opened, fast activity | Fresh mule accounts |
| **S5 scam trail** | money received from payments cited in scam complaints | Direct evidence |

**The S5 scam trail:** victim complains → complaint quotes a 12-digit transaction reference → we find that payment in
the statement extract → we see **which account received it**. **Time-checked:** a snapshot only uses complaints filed
at least 92 days before its date (or up to 30 Sep 2025 for the scored snapshots, when S5 ends).

### 7.3 Payment model: features per payment

- **Payer:** new payee? new payees in 24h / 7 days; amount vs own 90-day average and maximum; share of balance drained;
  bursts.
- **Receiver:** how many different people paid them in the past 30 days **and the next 7 days** (allowed, because
  evaluation-period data may be used); earlier fraud reports against this receiver (only reports filed *before* this
  payment).
- **App session:** phone call active, screen sharing, new payee added, session length, login method ("someone on the
  phone is guiding the victim").
- **Device / customer:** device age, new device bindings, **days since mobile number changed** (SIM-swap), account age,
  customer age, occupation, income.
- **Training sample:** all fraud payments + 1 in 50 normal payments, each counting as 50 ("weight"), so the model
  sees the true balance while using less memory.

### 7.4 Loan model: only what was known on the disbursal day

Application (requested vs sanctioned, declared income, **credit score**, channel, purpose), loan terms (product,
amount, rate, tenure, EMI, collateral, loan-to-value), affordability (EMI ÷ income, all EMIs ÷ income), history (earlier
applications, rejections, earlier loans and their bounces **before** this day), savings (FDs held that day), autopays,
overdraft use, and **90 days of cash flow before disbursal** (money in/out, failed debits, bank charges, balances,
EMI ÷ monthly inflow).

### 7.5 S5 handling

- **Text model:** reads messages as character pieces (works across 8 languages, native and Roman script), digits → 0,
  links → domain. Trained in **two halves by customer**, so each training message is scored by the half that never saw it.
- **Sender/link history:** for each phone number and link, the average scam score of *its other messages*, how many
  people it contacted, days active, operator data, call behaviour (missed calls, short calls, spoofed numbers).
- **Complaint linking:** cited references → payment trail → receiving account; suspect UPI id → account directory.
  Incidents grouped when complaints share a payment reference or the same reporter.
- **Campaigns:** scam messages linked when they share a sender number, link, landing page or domain within a week.

---

## 8. Leakage: every trap we found

### 8.1 Why leaks are the biggest danger

A leak makes **your own testing look excellent while the real score is poor**, because the hidden period doesn't have
the leak. A team with a leak gets a shock on the leaderboard. A team without leaks sees the leaderboard match its tests.

### 8.2 How we hunted them (4 checks)

1. **Single-feature test:** score with each feature alone. A nearly perfect feature is probably the answer in disguise.
2. **"When was it known?" test:** every feature may only use information dated **before** the snapshot.
3. **Train-vs-test availability:** a feature filled for training rows but empty for scored rows misleads the model.
4. **Duplicate-label test:** is a "helpful" table just a copy of the labels?

### 8.3 The traps (16 checks, 15 traps removed)

| # | Trap | Evidence | Why it leaks | What we did |
|---|---|---|---|---|
| 1 | Account **status** (debit_freeze, closed) | 59.9% of frozen accounts were mules vs 0.08% of active | Recorded **after** the bank froze the mule | Never used |
| 2 | **Lien amount** | Accounts with a lien: 21–37% mules | Liens are placed **because** it is a mule | Removed |
| 3 | **Alert outcome** | Alerts closed "Confirmed / Y / 1" = 100% mules | Outcome = label | Removed (all alert, lien and complaint history) |
| 4 | **Days since KYC update** | KYC updated after the date: 24% for later-flagged vs 6% others | Banks redo KYC **while investigating** | Removed |
| 5 | **Bank code / time precision** | Flagging habits differ 4× between banks | Learns "which bank", not "which mule" | Removed |
| 6 | **Branch prior mule rate**, **days since alert** | 8.3% of an earlier model's decisions relied on branch rate | Built from labels | Removed |
| 7 | **Negative registry (D3)** | Investigation + police rows are **100% copies** of the flags; only 245 shared-list accounts are new | It is the label | Not a feature; separate ranking tier only |
| 8 | **Old flags in training** | Accounts flagged long ago still "look" flagged | Teaches "find flags", not behaviour | Accounts flagged >90 days before a snapshot excluded from it |
| 9 | **D4 repayment schedule** | Defaulters: 0.87 instalments per tenure month vs 0.57; EMI mismatch 12% vs 2% | **Rewritten after default** | Not used |
| 10 | **D4 loan status** | npa 62%, written_off 95% default; active/closed 0% | It is the outcome | Removed |
| 11 | **D4 mandate bounces, FD closures** | Counted up to 30 Sep 2025 | Include events after disbursal | Only events dated before disbursal |
| 12 | **D4 disbursal month** | Training Apr–Sep, scored Oct–Mar | Season shift, not risk | Removed |
| 13 | **Task 2 recent months** | 10% of reports take 45–66 days | "Not reported yet" looks like "not fraud" | Train ≤ Jun 2025, validate Jul, skip Aug–Sep |
| 14 | **S5 suspect registry** | No dates | Cannot prove known before the date | Not used as a mule feature |
| 15 | **S5 link encoding (our own bug)** | Link model scored a "perfect" 1.000 | Leave-one-out averaging lets a link's own label shift its group's average, so the label leaks back | Rebuilt with 5-fold out-of-fold; honest 0.921 |
| 16 | Loan EMI field (**checked, clean**) | Equals the exact loan formula for every loan | Not rewritten | Kept |

**After clean-up:** no single feature is suspiciously strong (best single D4 feature: AUC 0.66).

---

## 9. Time, snapshots and splits

### 9.1 Why snapshots

The scored question is time-bound: *"Was this account acting as a mule during Oct–Dec 2025 (and Jan–Mar 2026)?"*
An account isn't a mule forever: normal → rented out → moves stolen money → frozen → quiet. So the unit is
**"an account at a moment in time"**. A snapshot is that moment.

1. **Practise the same question where answers exist.** We can't learn from Oct 2025 onwards, so we re-ask at past
   dates.
2. **No peeking at the future.** One row per account using all 24 months would include "frozen by police" for mules.
   Snapshots only use the past.
3. **The same account can be innocent at one date and guilty at another.** The model learns what *changes*.
4. **It copies real use:** a bank would score everyone monthly with what it knows that day.
5. **Honest testing:** train on earlier dates, test on a later one.

**Analogy:** a doctor learning to spot an illness studies check-up notes *before* diagnosis, at many check-ups, from many
patients. Not the whole life including the autopsy.

### 9.2 The snapshot dates and why

| Snapshot | Date | Role | Why |
|---|---|---|---|
| **T1** | 30 Sep 2024 | Train | Data starts 1 Apr 2024; each snapshot needs **180 days** of history → earliest full date ≈ 28 Sep → 30 Sep 2024 |
| **T2** | 30 Nov 2024 | Train | A second photo two months later: more mule examples, different season; more would mostly repeat the same accounts and cost hours on a laptop |
| **T3** | 31 May 2025 | **Holdout** | Labels need **120 days after** the date; labels end 30 Sep 2025 → latest possible ≈ 2 Jun → 31 May 2025. Most recent = closest to the real test |
| **T5** | 31 Dec 2025 | Scored | End of the public window (Oct–Dec 2025) |
| **T6** | 31 Mar 2026 | Scored | End of the private window (Jan–Mar 2026) |

(There's no T4: an older design used one, and names were kept so files stay comparable.)

### 9.3 Which dates were given and which we chose

| Given by organisers | Chosen by us (derived from theirs) |
|---|---|
| Data 1 Apr 2024 – 31 Mar 2026 | T1 = 30 Sep 2024 (start + 180 days) |
| Labels up to 30 Sep 2025 | T3 = 31 May 2025 (label end − 120 days) |
| Public Oct–Dec 2025, private Jan–Mar 2026 | T5 = 31 Dec 2025, T6 = 31 Mar 2026 (window ends) |
| Evaluation transactions allowed | Label window −90 / +120 days; 180-day history |
| D4 / S5 periods | Task 2 train ≤ Jun / validate Jul; D4 Apr–Jul → Aug–Sep check; ring folds |

### 9.4 What "as of T" means exactly

- **Behaviour features:** from **T − 180 days** up to **just before midnight starting day T** (the last day counted is the
  day *before* T). For T1 = 30 Sep 2024 that is 3 Apr – 29 Sep 2024. Shorter 30- and 90-day versions are also computed.
- **Who is included:** accounts open on T and not closed before T.
- **Static facts:** value on day T (e.g. account age = days from opening to T).
- **S5 trail:** complaints filed up to 92 days before T.
- **Label (the answer):** flagged between **90 days before T and 120 days after T**. The *only* part allowed to look after T,
  because it's the answer we teach with, never an input.
- **Scored snapshot T5 (31 Dec 2025):** uses 4 Jul – 30 Dec 2025, so it sees each account's actual Oct–Dec behaviour (allowed).

### 9.5 The label window, explained

- **Why 90 days before T:** the real task counts an account if it was a mule on *at least one day* in a 3-month window;
  an account flagged up to 3 months before T was very likely still active around T.
- **Why 120 days after T:** flags arrive late. A mule active around T is often flagged months later; 120 days catches
  most of them and still fits inside the labelled period.
- **Left out:** accounts flagged **more than 90 days before T** (old, already-known mules; trap #8).

| Snapshot | Accounts | Mules | Share |
|---|---|---|---|
| T1 | 1,006,587 | 2,435 | 0.24% |
| T2 | 1,018,939 | 2,571 | 0.25% |
| T3 | 1,058,097 | 2,892 | 0.27% |
| T5 | 1,115,293 | hidden | |
| T6 | 1,147,589 | hidden | |

**Honest caveat:** T2's label window ends 30 Mar 2025 and T3's starts 2 Mar 2025, so they overlap by 28 days. About 13%
of T3's mules (≈390 of 2,892, those flagged 2–30 Mar 2025) are also mules in T2's training data, so the T3 score is
**slightly optimistic**. The final model has **no** overlap with the scored period: its newest label is 28 Sep 2025,
and scoring starts 1 Oct 2025.

### 9.6 Validation inside training: folds and rings

- T1 + T2 rows are split into **5 folds** (groups). **Fold 4 = validation**: never trained on, used to tune settings and
  choose ensemble weights.
- **Rings stay together:** customers linked by PAN, Aadhaar, mobile or device are one ring, and a ring is always in one
  fold. Otherwise the model sees one gang member in training and "recognises" the partner in validation: cheating.
- Folds are balanced by bank and by "contains a mule".

### 9.7 The full order of steps (mule engine)

```
T1 + T2 (minus fold 4) ──train──▶ models ──tune on──▶ fold 4 (validation)
                                     │
                                     └──one honest check──▶ T3 (holdout, May 2025)
T1 + T2 + T3 ──refit with same settings──▶ final models ──score──▶ T5, T6 ──▶ submission
```

### 9.8 Building the final mule score (tiers)

1. **Already bank-flagged** (on or before 30 Sep 2025) → top, most recent first (scores 0.95–1.00).
2. **Shared external list only** (245 extra accounts) → next (0.90–0.95).
3. **Everyone else** → model ranking (0–0.90).

About **7,180** in-scope accounts are in tiers 1–2 (6,938 bank-flagged + about 245 shared-list).
Model score per account = **average of its rank at T5 and T6**, because one submission is graded on both windows.

### 9.9 Splits for the other engines

| Engine | Train | Tune / validate | Honest check |
|---|---|---|---|
| Payments | Jul 2024 – Jun 2025 (all frauds + 1 in 50 normal, weight 50) | Jul 2025 (all frauds + 1 in 10 normal, weight 10) | Jul 2025 is out of time; Aug–Sep skipped |
| Loans | Training cohort | 5-fold cross-validation × 2 repeats | Train Apr–Jul 2024 → test Aug–Sep 2024 |
| S5 messages | Training customers | 20% of customers held out | Test customers are new people → hold out *people* |
| S5 phones/links | Labelled items | 20% held out | Links also checked on the newest (Jan–Mar 2025) |
| S5 complaints | Rules tuned on 40,325 training complaints | | |

---

## 10. The models

### 10.1 Decision trees and boosting

- **Decision tree:** a flowchart of yes/no questions the computer finds itself. "More than 20 senders last month? → yes →
  money leaves within 2 hours? → yes → high risk".
- **Boosting:** build hundreds of small trees **one after another**, each fixing the previous ones' mistakes; add them
  up. The strongest standard method for table-like data.

| Library | Strength |
|---|---|
| **LightGBM** | Very fast on millions of rows; grows trees leaf by leaf |
| **CatBoost** | Best with categories (occupation, product, purpose); robust |
| **XGBoost** | Grows trees level by level; a different "view" |

### 10.2 Why an ensemble

Different models make **different mistakes**. Averaging cancels some out, like asking three doctors.

### 10.3 The mule ensemble, step by step

1. **Negative bagging (the rare-event trick):** each model copy gets **all mules** plus a **different random 120 normal
   accounts per mule**. Each copy sees mules clearly; together they cover all normal behaviour.
2. **9 copies:** LightGBM ×5, CatBoost ×2, XGBoost ×2.
3. **Early stopping:** each copy adds trees only while its validation score improves, stopping before memorising noise.
4. **Rank averaging:** scores → ranks, because different libraries' numbers aren't on the same scale.
5. **Blend weights:** every combination tried in steps of 0.1; best on **validation** kept (never on holdout).
6. **S5 must earn its place:** tried with and without S5 features; kept only if validation AP improves by ≥ 0.002.
   (The organisers asked to use S5, so we test it fairly; on the dev sample it gave no gain.)
7. **One look at T3** for the honest number.
8. **Refit on T1 + T2 + T3**, score T5 and T6, apply the tiers.

**Dropped from the mule model on purpose:** account id, snapshot name, **bank** (flagging habit), `sourced_by_type`
(a 14,000-value agent id that would overfit).

### 10.4 Other engines

| Engine | Models | Notes |
|---|---|---|
| Payments | LightGBM ×3 (bag; the single model is kept for comparison) | Early stopping on weighted AP; bag picked because it beat the single model by 0.17 AP (0.658 vs 0.485) |
| Loans | LightGBM ×3 + CatBoost ×3 (XGBoost tested → weight 0) | Weights 50/50 chosen on cross-validation |
| S5 | Text model (2 halves) + scam-type model (2 halves) + message LightGBM + phone LightGBM + link LightGBM | + 2 rule systems (complaint linking, campaigns) |

### 10.5 How many models, how many saved files

| Engine | Trained models (final) | Saved files |
|---|---|---|
| Mule | 9 | 9 `.pkl` + 1 meta `.pkl` (in `win/full/models/`) ✅ — blend uses the 5 LightGBM |
| Payments | 3 (+1 single, not used) | `t2_lgb_bag1-3.txt` + `t2_lgb.txt` (LightGBM text format) ✅ |
| Loans | 6 | not saved (can be re-run with saving in ~10 min) |
| S5 | 7 (+2 rule systems) | not saved (re-run ~45 min) |

**Total ≈ 23 trained models + 2 rule systems → 12 CSV files.** The `.pkl` files aren't needed for submission, only to
show or re-run a model.

---

## 11. Metrics, explained with examples

### 11.1 Precision, recall, F1

Say there are **300 real mules**, and we flag **100** accounts, of which **30** are real mules.

- **Precision** = 30 / 100 = **30%**. "When we raise an alarm, how often is it real?"
- **Recall** = 30 / 300 = **10%**. "How many bad guys did we find?"
- **F1** = 2 × 0.30 × 0.10 / (0.30 + 0.10) = **0.15**. High only if *both* are decent.

These depend on a **cut-off** (flag top 100? top 1,000?). We report two:
- the **best-F1 cut-off** (the cut-off where F1 is highest), and
- the **top 1% / top 5%** of the list (what investigators could realistically review).

### 11.2 Average precision (AP), the main metric

Judges the **whole ranked list**, no cut-off. Example with 10 accounts, 2 mules:

| Rank | 1 | 2 | 3 | 4 | 5–10 |
|---|---|---|---|---|---|
| Mule? | **yes** | no | no | **yes** | no |

- 1st mule at rank 1 → precision so far 1/1 = 1.00
- 2nd mule at rank 4 → precision so far 2/4 = 0.50
- **AP = (1.00 + 0.50) / 2 = 0.75**

Perfect list = 1.0. **Random list ≈ the base rate** (0.25% for mules), so **0.0025 is "random"**, and **AP 0.19 is about
75× better than random**.

### 11.3 ROC AUC

Pick one random positive and one random negative: **AUC = chance the model scores the positive higher.**
0.5 = coin flip, 1.0 = perfect. AUC 0.78 → in 78 of 100 pairs the risky loan scores higher.
For rare events AUC can look high (0.90+) while AP is modest. That's normal and why AP is the headline for mules.

### 11.4 Other metrics

- **Macro F1 (S5 scam type):** F1 per type, then averaged, so rare types count equally.
- **Pairwise F1 (campaigns, incidents):** over **every pair** of items: same group or not, ours vs truth.
- **Mean per-complaint F1 (report linking):** F1 between our account list and the true list, averaged; an empty
  prediction for a no-loss complaint scores 1.
- **Weighted metrics (Task 2 validation):** normal payments sampled 1 in 10 count 10× each, as if the full month was used.

### 11.5 Which metric each task uses

AP: D1 T1, D1 T2, D2 ×5, D3, D5 ×2 · ROC AUC: D4, S5 messages/phones/links · F1 variants: S5 campaigns, report linking.

---

## 12. Results

All numbers below come from data the model **did not train on**. The leaderboard uses hidden answers, so these are
**projections**.

### 12.1 Mule engine (D1 Task 1 → D2 ×5, D5 Task 1)

| Measure | Dev sample (15%, done) | Full data |
|---|---|---|
| T3 holdout AP (model only) | **0.190** (FedShield federated: 0.177) | **0.219** (≈80× random 0.0027; 1.06M accounts, 2,892 mules) — first full run 0.212, tuned by a 6-setting validation search (120 normals per mule won) |
| ROC AUC | 0.905 | 0.865 |
| Best-F1 cut-off: precision / recall / F1 | 0.307 / 0.284 / **0.296** | 0.437 / 0.306 / **0.360** |
| Top 1% of list: share of all mules caught | **52%** | **41%** |
| Top 5%: share caught | 65% | 55% |
| Per-bank AP: Deccan / Swift / Sahyadri / Meridian / Unnati | 0.237 / 0.183 / 0.312 / 0.089 / 0.310 | 0.041 / 0.262 / 0.284 / 0.165 / 0.090 |

- On the leaderboard, the **known-mule tier** (about 7,180 accounts on top) should lift AP well above the model-only number.
- **Deccan is hardest on full data** (0.041): smallest bank, only 73 training mules. Meridian (0.165) still lacks times and balances.
- Validation gave LightGBM the full blend weight; CatBoost (T3 0.203) and XGBoost (0.210) added nothing.

### 12.2 Payment engine (D1 Task 2 → D3, D5 Task 2)

| Measure | Dev sample (done) | Full data |
|---|---|---|
| Jul-2025 validation AP (weighted) | **0.59** | **0.658** — 3-model LightGBM bag (single 0.485) |
| ROC AUC | 0.994 | 0.999 |
| Best-F1 cut-off: precision / recall / F1 | — | 0.541 / 0.699 / **0.610** |
| Top 1% of scored payments: share of frauds caught | — | **98%** |
| Strongest signals | session length, days since mobile change, account age, new payees in 24h, device age | |

### 12.3 Loan engine (D4): done

| Measure | Single LightGBM | **Ensemble (submitted)** |
|---|---|---|
| Cross-validated ROC AUC | 0.784 | **0.789** |
| Cross-validated AP (base rate 6.4%) | 0.245 | **0.255** |
| Out-of-time AUC (Aug–Sep 2024) | 0.755 | **0.765** (product-only: 0.615) |
| Out-of-time AP | 0.235 | **0.255** |
| Best-F1 cut-off: precision / recall / F1 | 0.279 / 0.357 / 0.313 | 0.305 / 0.346 / **0.324** |
| Top 1%: precision / recall | 0.525 / 0.079 | **0.550** / 0.083 |
| Top 5%: precision / recall | 0.311 / 0.229 | **0.332** / 0.244 |

Strongest signals: interest rate, credit score, stated purpose, occupation, largest recent credit, EMI ÷ inflow, bank charges.

### 12.4 S5 engine: done

| Task | Result |
|---|---|
| message_scam | ROC AUC **0.929** (text alone 0.822); 34% of test messages called scam vs 32% in training |
| phone_risk | ROC AUC **0.971**, AP 0.81 (missed-call share and call length strongest) |
| url_risk | ROC AUC **0.921**, AP 0.79; newest links 0.920 → stable over time |
| report_linking: accounts | mean F1 **0.980** (0.85 on complaints with a real loss) |
| report_linking: incidents | pairwise F1 **0.951** |
| campaign_cluster | pairwise F1 **0.47** (hardest: campaigns rotate senders and links) |

### 12.5 Files (in `D:\datasets\work\FINAL\`)

Each is checked: exact row count of its scope, no duplicates, no blanks.

| File | Status |
|---|---|
| D1_task1_mule_accounts.csv | ✅ 1,151,692 rows, all in scope, 7,181 known mules on top |
| D2_*.csv (5 banks) | ✅ 5 files, every account matched |
| D5_task1_mule_accounts.csv | ✅ 172,260 rows, all in scope |
| D1_task2_fraud_transactions.csv | ✅ 22,727,668 candidate debits (unlisted in-scope debits get the lowest score, as TASKS.md allows) |
| D3_task1_payment_sessions.csv | ✅ 3,612,582 sessions, all in scope (2,017,347 have a scored payment) |
| D5_task2_fraud_transactions.csv | ✅ 3,354,457 debits from D5 accounts |
| D4_task1_loan_default.csv | ✅ ensemble, 11,710 rows |
| S5_submission.csv | ✅ 2,621,422 rows, all 5 tasks, every id present |
| final_metrics.json (precision / recall / F1 / AP / AUC for all) | ✅ `FINAL/final_metrics.json` |
| fed_vs_pooled.json (FedShield vs pooled, for the problem-statement day) | ⏳ overnight |

---

## 13. What we tried that did not work

| Tried | What happened | Decision |
|---|---|---|
| **FedShield federated model** for the submission | Dev holdout AP 0.177 vs pooled ensemble 0.190; ensemble better at **all 5 banks** | Submission uses the ensemble; FedShield kept for the problem-statement presentation |
| **Option A**: label = "flagged in the 6 months *after* T" | Predicts future flags, not active mules; treats already-flagged (still active) mules as unknown | Replaced by window design |
| **Option B**: retrain of that design | Holdout AP ≈ 0.08 overall; contained leaky features (trap #6) | Fallback only, not submitted |
| **S5 features in the mule model** | Dev: validation AP 0.1409 with and without, no gain | Auto-decided on full data (kept only if it helps) |
| **30-days-late target as extra loan positives** | CV AUC 0.7834 vs 0.7836, no gain | Not used |
| **XGBoost in the loan blend** | CV AUC 0.781; added nothing | Weight 0 |
| **SMS header for campaigns** | Campaign F1 fell 0.47 → **0.09** (bank headers shared by many campaigns) | Not used |
| **Leave-one-out link encoding** | Fake 1.000 (trap #15) | Replaced |
| **Text-only message model** | AUC 0.822 | Improved to 0.929 with sender/link history |
| **First S5 run** | Ran out of memory on the message step | Rewritten to sample first; finished in ~3 minutes |
| **Azure VM, Spark cluster, second PC** | Account/quota blocks; slower than fixing memory use | Everything on this laptop, lid-closed safe |

---

## 14. What is innovative

1. **Window labels matched to the real question:** "acting as a mule *around now*", not "will be flagged later".
2. **Known-mule tier:** we measured that flagged accounts keep transacting, so we rank them on top. A free, large gain.
3. **Time-gated scam trail:** S5 complaints → victim payments → receiving accounts, using only complaints known at each date.
4. **Ring-aware validation:** related customers never split between training and validation.
5. **Rare-event ensemble:** negative bagging + three tree libraries + rank blending with validation-only weights.
6. **Systematic leak hunting:** 16 checks, 15 traps removed (including our own), all documented with numbers.
7. **Look-ahead receiver signal:** for each payment, how many people pay the receiver in the following week. Allowed,
   and it exposes mules collecting from many victims.
8. **One pipeline, four engines, twelve files:** id mapping makes all mule and payment submissions consistent.
9. **Federated option (FedShield):** the same features can be trained without banks sharing data (problem-statement day).

---

## 15. Tools, computer and files

### 15.1 Libraries

| Tool | Job |
|---|---|
| **DuckDB** | SQL engine over Parquet files; processes 446M rows in pieces, spilling to disk |
| **pandas, NumPy, PyArrow** | Tables, arrays, Parquet reading |
| **scikit-learn** | Metrics (AP, AUC), fold splitting, text hashing, the text classifier |
| **LightGBM, CatBoost, XGBoost** | Boosted-tree models |
| **FedShield** (our own) | Federated training engine (problem-statement day) |

### 15.2 Computer

- One laptop, **15 GB RAM**. Memory caps per job (2–4 GB) and disk spill so jobs run side by side.
- Windows power settings changed so it **keeps running with the lid closed**.
- Disk: C: ~34–36 GB free, D: ~26 GB free during the run.

### 15.3 Where things are

| What | Path |
|---|---|
| All submissions | `D:\datasets\work\FINAL\` |
| Mule feature store | `D:\datasets\work\win\full\shared\v1\` |
| Mule ensemble code | `D:\datasets\work\ens\ens_train.py` |
| Payment code | `D:\datasets\work\t2\` |
| Loan code | `D:\datasets\work\d4\` |
| S5 code | `D:\datasets\work\s5\` |
| Final metrics script | `D:\datasets\work\FINAL_metrics.py` |
| Progress logs | `D:\datasets\analysis\win\logs\progress.txt`, `D:\datasets\work\t2\logs\progress.txt` |
| Earlier explainer | `D:\datasets\reports\FIH26_explained.md` |

---

## 16. Presenting tomorrow: story and likely questions

### 16.1 Tomorrow's focus

**Leaderboard score + how we handled the data.** The problem statement comes later.

### 16.2 The story in 8 steps (~8–10 min)

1. **Understand first:** read every README/TASKS; mapped the tasks to 4 questions → 4 engines → 12 files.
2. **EDA findings:** 0.25% mules → AP not accuracy; 6-month build-up → 180-day history; flagged mules keep transacting →
   known tier; late reports → skip last months; all frauds go to persons → score only those; banks record differently →
   remove bank identity; 53% of mules in cross-bank rings.
3. **Data quality:** orphans, placeholder dates, renamed codes, raw-export mess → D1 harmonised as source of truth;
   446M rows on a laptop with DuckDB.
4. **Leakage (spend time here):** 4 hunting methods; show 4–5 traps with numbers; "our test numbers are honest".
5. **Splits:** no split was given → we designed snapshots inside the organisers' dates; ring-aware folds; out-of-time tests everywhere.
6. **Models:** ensembles where they helped (mule, loans), single models where data was huge (payments), text + history for scams.
7. **Results:** per task AP / AUC, precision, recall, F1, top-1% numbers, then the leaderboard.
8. **Libraries + what didn't work.**

### 16.3 Likely questions and answers

| Question | Answer |
|---|---|
| "Doing all tasks isn't possible: how did you?" | One leak-free pipeline, 4 engines; D2 and D5 are the same accounts as D1, so their files are id-mapped or filtered, not rebuilt |
| "Why is mule AP only 0.19?" | Random is 0.0025, so about 75× better; on the leaderboard the known-mule tier adds a lot on top |
| "AUC is 0.9, isn't that enough?" | With 0.25% mules AUC hides false alarms; AP and precision at the review budget matter |
| "How do you know there's no leakage?" | Single-feature scan, before-the-date rule, out-of-time tests; name traps #1, #4, #9, #15 |
| "Why not train on D2 raw data?" | Same transactions as D1, just messier; verified the id mapping, all 5 files pass scope checks |
| "Did you use evaluation-period transactions?" | Yes; the rules allow it; used as inputs only, never as answers |
| "Why snapshots?" | The question is time-bound; snapshots prevent future-peeking and mimic real monthly scoring |
| "How did you choose the dates?" | T1 = data start + 180 days; T3 = label end − 120 days; T5/T6 = the scored windows' end dates |
| "Why an ensemble?" | Different libraries make different mistakes; on the dev holdout it beat a single federated model at all 5 banks; for loans it beat the single model (0.789 vs 0.784) |
| "What didn't work?" | S5 features (no gain on dev), XGBoost in loans (weight 0), SMS headers for campaigns (0.09), leave-one-out encoding (leak) |
| "Why is Meridian worst?" | No timestamps, no balances: two strong signal groups missing |
| "What would you do with more time?" | Ensemble the payment model, per-account reason codes, investigator feedback loop |

### 16.4 Leaderboard tips

- Submit each file **as soon as it's ready** to catch format errors.
- Priority: **D1 Task 1** (feeds 7 files) → **D1 Task 2** (feeds 3) → D4 → S5.
- **Don't over-tune to the public leaderboard:** it's only Oct–Dec (30% for D4). Final ranking uses the private part.

---

## 17. Quick-revision sheet

- 5 banks · ~1M customers · 24 months · **446M transactions** · synthetic.
- Labels up to **30 Sep 2025**; scored **Oct 2025 – Mar 2026**; public Oct–Dec, private Jan–Mar.
- **7,015** mule flags · **0.25%** per snapshot · **41,638** fraud payments · **6.4%** loan default.
- Mules: activity **6 months before → 5 months after** the flag; **5–9×** more senders; **53%** in cross-bank rings.
- Snapshots: **T1 30 Sep 2024, T2 30 Nov 2024 (train) · T3 31 May 2025 (holdout) · T5 31 Dec 2025, T6 31 Mar 2026 (scored)**.
- History **180 days**; label window **−90 / +120 days**.
- **16 leak checks, 15 traps removed.**
- **4 engines → 12 files → 25 models** (payments became a 3-model bag).
- Mule: 9-model ensemble, dev AP **0.190** (random 0.0025). Loans: AUC **0.789**. Messages **0.929**, phones **0.971**,
  links **0.921**, complaint linking **0.98 / 0.95**, campaigns **0.47**. Payments full-data AP **0.658** (bag of 3; single model 0.485).
- Tools: DuckDB, pandas, NumPy, PyArrow, scikit-learn, LightGBM, CatBoost, XGBoost.

---

*Numbers marked ⏳ are filled in when tonight's run finishes.*
