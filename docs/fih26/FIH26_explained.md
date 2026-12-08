# FIH 2026: what we built, explained from zero

> Written for a beginner. Every number has a reason next to it. Where a result is still being computed tonight,
> it says **⏳ running** and will be filled in when the run finishes (around midnight, 4–5 Dec 2026).

---

## 0. The one-paragraph version

This is the **FIH 2026 (Finance Innovation Hackathon) dataset**, which asks us to build models for **fraud detection**.
The competition has several tracks, and each track has its own problem statements. This set of data focuses on
fraud: catching **money mules** (bank accounts used to move stolen money), spotting **fraud payments**, scoring
**risky loans**, and working with **scam messages, calls and complaints**.

We use the core datasets **D1, D3, D4 and D5**, plus the supplementary scam dataset **S5**. We do **not build
anything from D2's raw files**, but we **do submit D2's tasks** (section 2.2 explains why both are true).
For each dataset the organisers gave specific **tasks**. We answer every task, and where tasks ask the same question
(mule detection appears in D1, D2 and D5), one strong model answers all of them.

---

## 1. A few words you will see everywhere

| Word | Plain meaning |
|---|---|
| **Money mule** | A bank account that receives stolen money and quickly passes it on or withdraws it, so the criminal is hard to trace. Sometimes the owner is paid to do this; sometimes the account is rented or hijacked. |
| **Label** | The "answer" for a row: 1 = mule / fraud / default, 0 = not. Models learn from rows whose answer is known. |
| **Feature** | A fact we compute about an account or payment that might help guess the label, e.g. "number of different people who sent money in the last 30 days". |
| **Training** | Showing the model many rows with known labels so it learns patterns. |
| **Validation / holdout** | Rows whose labels we know but **hide from the model** so we can measure honestly how well it works. |
| **Leakage** | When a feature secretly contains the answer (e.g. "account frozen by police"). The model looks brilliant in testing and fails in reality. Most of our effort went into hunting these. |
| **Snapshot** | A "photo" of every account on a chosen date, using only information known on that date. |
| **Score** | A number per row; higher = more suspicious. The organisers sort by it. |

---

## 2. The datasets one by one

All data is **synthetic** (computer-simulated). The organisers simulated **5 banks, about 1 million customers, and 24 months**
(1 April 2024 to 31 March 2026). Fraud and mule activity is mixed into normal activity, as in real life.

**The five banks** (the files use codes; here are the names):

| Code | Bank | Type | What is special |
|---|---|---|---|
| BNK_1HVW7FN4W8 | Sahyadri National Bank | Public sector | Largest; rural and semi-urban customers |
| BNK_39NSYXAQ6V | Meridian Bank | Private | Records **only the date** of payments, not the time, and **no balances** |
| BNK_1DKTCR5W5B | Swift Payments Bank | Payments bank | Young, migrant and QR-merchant customers; no loans |
| BNK_3KC40AK69X | Unnati Small Finance Bank | Small finance | Microfinance borrowers, small traders |
| BNK_0D317PCJEW | Deccan Urban Co-op Bank | Co-operative | Smallest bank, fewest mules, records time to the minute |

**The time split the organisers fixed:**

| Period | Dates | Labels |
|---|---|---|
| Training | 1 Apr 2024 – 30 Sep 2025 | Given to us |
| Evaluation | 1 Oct 2025 – 31 Mar 2026 | **Hidden**: this is what we are scored on |
| Public leaderboard | Oct – Dec 2025 | Visible score during the competition |
| Private leaderboard | Jan – Mar 2026 | Final ranking |

Transactions exist for **all 24 months**, including the hidden period, and the rules say we **may use them**.
Only the *answers* for that period are hidden.

### 2.1 D1: Core banking and labels (the heart of everything)

**What it is:** every transaction of all five banks in one common format, plus customers, accounts and the labels the
banks produced.

| File | Rows | What it holds |
|---|---|---|
| `transactions_<bank>/` (5 folders) | 445,902,945 | Every payment, withdrawal, deposit, charge, interest… One row per entry. |
| `customers/customers.parquet` | 1,020,596 | Customer details: age, gender, occupation, income band, KYC risk… |
| `customers/accounts_snapshot.parquet` | 1,114,935 | Account details **as of 30 Sep 2025** (product, open date, status…) |
| `customers/accounts_opened_after_snapshot.parquet` | 62,125 | Accounts opened after 30 Sep 2025 |
| `customers/customer_account_linkage.parquet` | 1,293,312 | Who owns which account (primary, joint, nominee…) |
| `labels_train/mule_flags_<bank>` | 7,015 | Accounts the banks flagged as mules, with the flag date |
| `labels_train/fraud_transactions_reported` | 41,638 | Payments that victims reported as fraud |
| `labels_train/alerts_<bank>` | 294,853 | Alerts raised by the banks' monitoring systems |
| `labels_train/liens.parquet` | 348,699 | Money frozen on accounts (often at police request) |
| `labels_train/complaints.parquet` | 12,361 | Customer complaints |
| `reference/…` | small | Branches, agents, product codes, status codes, bank list |

Each transaction row carries: transaction id, account, timestamp, amount, debit/credit, channel (UPI, IMPS, ATM, cash…),
status (success / failed / reversed), the other party (masked), their type (person, merchant, bank…), and the balance after.

### 2.2 D2-A to D2-E: Raw bank exports (one per bank)

**What it is:** the **same transactions as D1**, but exactly as each bank's own system exports them: different column
names, date formats (`dd/mm/yy`, Oracle-style dates), amounts in paise or as text, double-entry ledgers,
duplicates, and reversal conventions.

**Why we don't build from it:** D1 already contains the cleaned, harmonised version of these same transactions. D2 is
designed to test "can you clean a messy bank export?". Rebuilding D1 from D2 would give us nothing new for the model.

**Why we still submit D2:** each D2 dataset has **its own task**: "find the mules at *this* bank, using *this bank's own
account numbers*" (`native_acct_no`). It is the same question and the same label as D1's mule task. So we take our D1 mule
scores and translate each account to its bank account number (D1's account table contains both ids). That gives 5
extra submissions with no extra model. All 5 files pass the official scope checks: every listed account present, none extra.

### 2.3 D3: Digital channel context (the bank app world)

**What it is:** what customers do inside their bank's mobile app, their devices, and who pays whom.

| File | Rows | What it holds |
|---|---|---|
| `devices/sessions/` | 64,599,509 | App sessions: start, end, login method, **active phone call during session**, **screen sharing**, new payee added… |
| `devices/session_txn/` | 12,744,760 | Which payments happened inside which session |
| `devices/bindings/` | 482,243 | Which device was registered to which account, and when |
| `devices/mobile_number_changes` | 118,847 | When a customer changed their registered mobile number |
| `network/` | 170,443,331 | Monthly "account → payee" links per bank |
| `payees/payee_registry`, `payee_daily_payers` | 9.5M / 110M | Every payee seen and how many people paid them each day |
| `payees/negative_registry` | 6,876 | Accounts/UPI ids reported as bad |
| `interaction_logs/…` | 24M | Taps and screens inside the app (sample), location pings |

**Important gap:** two banks (Deccan and Swift) have **no app session data at all**, so the model must work without it.

### 2.4 D4: Lending and deposits

**What it is:** loans, their repayments, loan applications, fixed deposits, autopay mandates, overdrafts.

| File | Rows | What it holds |
|---|---|---|
| `loans.parquet` | 94,393 | Each loan: product, amount, rate, tenure, EMI, collateral, status |
| `loan_applications.parquet` | 226,938 | Applications: requested amount, declared income, **credit score**, decision |
| `loan_schedule.parquet` | 832,313 | When each instalment is due |
| `loan_repayments.parquet` | 462,234 | Each instalment paid, and whether it **bounced** |
| `loan_monthly_perf.parquet` | 506,082 | Days-past-due at each month end |
| `fixed_deposits`, `mandates`, `od_cc_*` | 77k / 172k / 140k | Savings, autopays, overdraft usage |
| `labels_train/credit_targets` | 11,105 | Answers for the training loans |

### 2.5 D5: Lite sample

**What it is:** a **15% random sample of customers** taken from D1 + D3 + D4, with all their rows. Same columns, made
so teams with small laptops can start quickly. We checked: 100% of D5's customers, accounts and mules are inside D1,
and every one of D5's 172,260 scored accounts exists in D1's scored list with the same id.

**Use:** we used D5 as our **practice/dev dataset** (fast to test code). For **submission**, D5 has its own two tasks
(mule accounts, fraud payments). Its ids are D1 ids, so we **filter our D1 answers to D5's list**. A model trained on
100% of customers is stronger than one trained on the 15% slice.

### 2.6 S5: Scam artefacts (supplementary)

**What it is:** the "front end" of fraud: the scam **messages** customers received, **phone calls**, scam **links**,
**complaints** to the 1930 helpline, and the **payment trail** pulled for investigations. Same customers and accounts as
D1. Covers 1 Apr 2024 – 30 Sep 2025.

| File | Rows | What it holds |
|---|---|---|
| `messages` | 9,236,007 | SMS / WhatsApp / Telegram / email texts, in 8 languages (English, Hindi, Hinglish, Kannada, Tamil, Telugu, Marathi, Bengali) |
| `call_records` | 29,881,504 | Calls between customers and unknown or flagged numbers |
| `phone_numbers` | 990,568 | Every number seen, with operator data (activation date, VoIP, complaints count…) |
| `urls` | 1,881,147 | Every link seen: domain, age, certificate, hosting, redirects |
| `scam_reports` | 96,095 | Complaints: category, amount, cited transaction references, suspect phone/UPI/link, free text |
| `payments_extract` | 3,196,295 | Bank statement rows around each complaint (copies of D1 rows) |
| `vpa_directory`, `customer_profile`, `account_profile` | | Lookups |
| `suspect_registry`, `false_positive_list`, `verified_senders` | 16k / 2.6k / 367 | External lists |
| `train_labels_*`, `test_ids_*` | | Answers for training items; ids to score |

---

## 3. The tasks, and "global model or one per task?"

### 3.1 Every task we were given

| Dataset | Task | What to score | How many | Metric (explained in §9) |
|---|---|---|---|---|
| **D1** | Task 1: mule accounts | Every account with a successful transaction from 1 Oct 2025 | 1,151,692 | Average precision |
| **D1** | Task 2: fraud payments | Every successful debit, Oct 2025 – Mar 2026 | 81,563,588 | Average precision |
| **D2-A…E** | Task 1: mule accounts, per bank | Same as D1 Task 1, in that bank's own account numbers | 471,949 / 336,406 / 136,418 / 57,800 / 149,119 | Average precision |
| **D3** | Task 1: payment sessions | App sessions from 1 Oct 2025 linked to a payment | 3,612,582 | Average precision |
| **D4** | Task 1: loan default | Instalment loans disbursed Oct 2024 – Mar 2025 | 11,710 | ROC AUC |
| **D5** | Tasks 1 & 2 | Same as D1's tasks, on the 15% sample | 172,260 / 12,079,884 | Average precision |
| **S5** | message_scam | Is this message a scam? Which kind? | 872,038 | ROC AUC (+ macro F1 of type) |
| **S5** | campaign_cluster | Group scam messages by campaign | 872,038 | Pairwise F1 |
| **S5** | phone_risk / url_risk | Risk of each new number / link | 162,957 / 702,893 | ROC AUC |
| **S5** | report_linking | For each complaint: which accounts got the money; which complaints are the same incident | 11,496 | Mean F1 / pairwise F1 |

### 3.2 Are we asked to build one global model, or one per task?

**Neither is required.** Each TASKS file only defines what to score, the file format and the metric. Nothing says
"one model per dataset" or "one model for everything". So we do **both, where it makes sense**:

- **Same question, so one model:** D1 Task 1, D2-A…E and D5 Task 1 all ask "is this account a mule?" with the same label.
  One strong mule model, trained on the full data, answers all **7** of these submissions. D1 Task 2 and D5 Task 2
  (fraud payments) also share one model, and the **D3** session task uses that payment model too: a session's
  score is the score of its riskiest payment.
- **Different question, so its own model:** D4 (loan default) and each S5 task are different problems with different
  labels, so each gets its own model.
- **Shared knowledge across models:** the mule model uses D3 (devices, sessions), D4 (loans, deposits) and S5
  (scam complaints, time-checked) as **features**. So in a sense the mule model *is* the global model: it reads all the
  datasets, while each submission only asks a narrow question.

---

## 4. EDA: what the data actually looks like

EDA (exploratory data analysis) means "look at the data before modelling". These are the findings that changed our plan.

### 4.1 Mules are rare, and that matters

- **7,015** accounts were flagged as mules (training labels), out of about 1.1 million accounts, so roughly **0.6%** of all
  accounts ever, and **about 0.25% in any single snapshot** (2,435 of 1,006,587 at our first snapshot).
- Flags per bank: Sahyadri 2,850 · Meridian 2,253 · Swift 1,233 · Unnati 557 · **Deccan only 122**.
- Why it matters: if you guessed "nobody is a mule" you would be right 99.75% of the time, so **accuracy is a useless
  measure here**. That is why the organisers use **average precision**, which only rewards putting the real mules at the
  top of the list.
- Flags per month grow from 95 (Apr 2024, the simulation warming up) to about 400–550/month later.
- Flag source is about half **bank investigation** (3,526) and half **police (LEA) freeze** (3,489).

### 4.2 Mules have a lifecycle (this shaped our whole design)

- Measured on flagged accounts: mule-like activity starts **about 6 months before** the bank flags the account and
  continues **about 5 months after**. Flagging is slow; the money keeps moving.
- The strongest behaviour signal: a mule receives money from **5–9× more different senders** than a normal account in
  its active months, dropping back to about 2× six months later.
- **Flagged accounts keep transacting** after the flag. So an account flagged in, say, August 2025 is very likely
  still acting as a mule in October 2025, which is inside the scored period.
- Because of this, we look at **180 days of history** before each snapshot: that covers the ~6-month build-up.

### 4.3 The banks record things differently (good to know, dangerous to use)

| Difference | Example | Risk |
|---|---|---|
| Time precision | Meridian: date only; Deccan: minutes; others: seconds | A model could learn "minute-precision = Deccan" |
| Missing balances | Meridian has no `balance_after` at all | Balance features are empty for one bank |
| App data | No sessions for Deccan and Swift | "Has app" acts as a bank marker |
| How readily banks flag | Investigation-to-police-freeze ratio: Deccan 0.30, Unnati 0.40, Meridian 1.27 | The label partly measures **each bank's process**, not only the mule |

**Decision:** anything that just identifies *which bank* (bank code, timestamp precision) is removed from the mule model.
The organisers' hidden label is "used as a money mule on at least one day" (true behaviour). Learning which bank is quick
to flag would not transfer.

### 4.4 Fraud payments (D1 Task 2)

- 41,638 reported fraud payments in training. Checked: **every single one** is a successful debit **sent to a person**
  (counterparty type "individual"), never to a merchant or bank. So we only need to score person-to-person debits,
  about **3.7 million per month**.
- **Reports arrive late.** Half are reported within 3–5 days, but 10% take **45–66 days**. So in the last two training
  months (Aug and Sep 2025), many fraud payments simply haven't been reported yet and look "clean". Training on them
  would teach the model wrong answers, so we train on months up to June 2025 and test on July 2025.
- Other parties' ids are masked separately per bank, so you cannot follow a person across banks. We measure "how many
  people paid this receiver" within each bank.

### 4.5 Data-quality issues (planted on purpose by the organisers)

- 2–3% of ids in side tables don't exist in the master tables ("orphans").
- Placeholder birth dates (1900-01-01), records edited after the period ends, product codes renamed mid-period.
- Raw exports (D2) with duplicate legs, unposted entries, amounts in paise.
- Our checks: **no duplicate transaction ids**, **all 24 months present for every bank**.

### 4.6 Loans (D4)

- 11,105 training loans (disbursed Apr–Sep 2024), **6.4% default** within 12 months.
- Default rate differs hugely by product: **microfinance 31%**, two-wheeler 7%, personal 5%, Mudra 2.5–3%.
  A model using product alone scores AUC 0.615, which is our "dumb baseline" to beat.
- **30% of loan accounts have no transactions at all in D1**, so cash-flow features are empty for them.

### 4.7 Scam data (S5)

- 32% of labelled messages are scams, across 15 scam types (task scam 245k, investment 214k, marketplace/OLX 198k…).
- **Scam campaigns open with innocent text** ("Hello, who is this?") from the same phone numbers that later send the
  link. Text alone cannot catch those; **who sent it** can.
- Complaints: **87% of complaints describe no money lost** (they report a suspicious call or SMS). If a complaint cites
  a transaction reference or a UPI id, there was a loss **100%** of the time; without either, only **0.2%**.

---

## 5. How we prepared the data (what we built from it)

### 5.1 Mule model: features (138 of them, grouped)

For every account, at every snapshot date, using **only the 180 days before that date**:

| Group | Examples | Why it can reveal a mule |
|---|---|---|
| Volume | money in/out, counts over 30 and 90 days | Mules move unusual amounts |
| Fan-in / fan-out | number of distinct senders and receivers | **Many senders** is the classic mule sign |
| Pass-through | how fast money leaves after it arrives | Mules forward money within hours |
| Structuring / round amounts | many just-below-limit or round transfers | Avoiding detection rules |
| Dormancy | account sleeping, then suddenly active | Rented or hijacked accounts |
| Behaviour mix | channels used, cash share, night activity | Unusual patterns |
| Static | account age, product, occupation, income band, KYC fields | Context (e.g. a student with lakhs flowing through) |
| Digital (D3) | devices, new device bindings, sessions, mobile changes | Account takeover, shared devices |
| Payee graph (D3) | how many banks a payee is paid from | Mule hubs |
| Cross-bank network | same PAN / Aadhaar / mobile at other banks | Rings of related accounts |
| Lending (D4) | loans, deposits | Thin-file vs established customers |
| New accounts | opened recently, activity soon after opening | Freshly opened mule accounts |
| **S5 scam trail** | money received from payments that a scam complaint cited | Direct evidence of receiving victims' money |

**The S5 trail, explained:** a victim complains → the complaint quotes a 12-digit transaction reference → we find that
payment in the statement extract → we see **which account received it**. That receiving account gets a feature
"received money from a reported scam". It is **time-checked**: a snapshot only counts complaints filed at least 92 days
before the snapshot date (or before 30 Sep 2025 for the scored snapshots, when S5 ends). The model only knows what a
bank would actually have known.

### 5.2 Fraud-payment model (D1 Task 2): features per payment

- **About the payer:** is this a new payee? How many new payees in 24 hours or 7 days? Amount compared with their own
  90-day average and maximum; how much of the balance this payment empties; bursts of payments.
- **About the receiver:** how many different people paid this receiver in the past 30 days **and in the next 7 days**
  (allowed, because using evaluation-period transactions is permitted). A receiver collecting from many victims is a
  mule. Also: earlier fraud reports against this receiver (only reports filed *before* this payment).
- **About the app session:** active phone call during the session, screen sharing, new payee added, session length,
  login method. These are classic signs of "someone on the phone is guiding the victim".
- **About the device and customer:** device age, new device bindings in 7 days, **days since the mobile number
  was changed** (SIM-swap fraud), account age, customer age, occupation, income.

### 5.3 Loan model (D4): only what was known on the day the loan was given

Application (requested vs sanctioned amount, declared income, **credit score**, channel, stated purpose), loan terms
(product, amount, rate, tenure, EMI, collateral, loan-to-value), affordability (EMI ÷ income, total EMIs ÷ income),
history (earlier applications and rejections, earlier loans and their bounces and late payments **before** this
disbursal), savings (fixed deposits held that day), autopays, overdraft use, and **cash flow in the 90 days before
disbursal**: money in and out, failed debits, bank charges, minimum and average balance, EMI ÷ monthly inflow.

### 5.4 S5 models

- **Text model:** reads every message as character pieces (works across 8 languages and both native and Roman script),
  numbers replaced by 0, links reduced to their domain. Trained in two halves by customer, so every training message is
  scored by the half that never saw it.
- **Sender / link history:** for each phone number and link, the average scam-score of *its other messages*, how many
  people it messaged, how many days it was active, plus operator data and call behaviour (missed calls, very short calls,
  spoofed numbers).
- **Complaint linking:** cited references → payment trail → receiving account; suspect UPI id → account directory.
  Incidents are grouped when complaints share a payment reference or come from the same reporter.

---

## 6. Leakage: the traps we found (the most important section)

A leak is a feature that contains the answer. Leaks are dangerous because they make **testing look great** while the
model is useless on the hidden period. We hunted them in four ways:

1. **Single-feature test:** score accounts by each feature *alone*. If one feature is almost perfect on its own, it is
   probably the answer in disguise.
2. **"When was it known?" test:** for every feature, check that it only uses information dated **before** the snapshot.
3. **Train vs test availability:** a feature that exists for training rows but is empty or different for the scored
   rows will mislead the model.
4. **Duplicate-label test:** check whether a "helpful" table is just a copy of the labels.

### 6.1 Leaks and traps found, and what we did

| # | Trap | The evidence (numbers) | Why it is a leak | Action |
|---|---|---|---|---|
| 1 | **Account status** (`debit_freeze`, `closed`) in the account snapshot | In the first data version, 59.9% of "debit_freeze" accounts were mules vs 0.08% of active ones | The snapshot is taken **after** banks froze the mules: it records the outcome | Never used |
| 2 | **Lien amount** on the account | Accounts with a lien were 21–37% mules | Police ask for liens **because** the account is a mule | Removed |
| 3 | **Alerts' investigation result** | Alerts closed as "Confirmed / Y / 1" were 100% mules | The investigation outcome *is* the label | Removed (the whole alert/lien/complaint history group) |
| 4 | **Days since KYC update** | KYC updated after the snapshot date: 24% for later-flagged accounts vs 6% for others | Banks re-do KYC **while investigating** a suspected mule | Removed |
| 5 | **Bank code / timestamp precision** | Flag-process ratios differ 4× between banks (Deccan 0.30 vs Meridian 1.27) | Teaches "which bank flags more", not "who is a mule" | Removed |
| 6 | **Branch prior mule rate** and **days since alert** | 8.3% of the earlier model's decisions relied on branch mule rate | Built from the labels (other flagged accounts) | Removed |
| 7 | **Negative registry (D3)** | Its "bank_investigation" and "lea_freeze" rows are **100% copies** of the mule flags; only 245 accounts from "shared_list" are new | It is the label again | Not a feature; used only as a ranking tier (§7.5) |
| 8 | **Old flags inside the training window** | An account flagged in 2024 still looks like a mule in 2025 | Training "on known mules" teaches the model to find flags, not behaviour | Accounts flagged more than 90 days before a snapshot are removed from that snapshot |
| 9 | **D4 repayment schedule** | Defaulted loans: 0.87 instalments per month of tenure vs 0.57 for good loans; schedule EMI differs from loan EMI by 12% vs 2% | Schedules are **rewritten after a default** (restructuring), i.e. after the disbursal date | Not used |
| 10 | **D4 loan status** | "npa" 62% and "written_off" 95% defaults; "active/closed" 0% | It is literally the outcome | Removed (also hidden for evaluation loans) |
| 11 | **D4 mandate bounce counts, FD closures** | Counted up to 30 Sep 2025 | Includes events after disbursal | Only dated events before disbursal used |
| 12 | **Disbursal month (D4)** | Training loans are Apr–Sep, scored loans Oct–Mar | Pure seasonal shift, not risk | Removed |
| 13 | **Task 2: recent months** | Reports for Aug–Sep 2025 are still arriving (10% take 45–66 days) | "No report yet" looks like "not fraud" | Train ≤ Jun 2025, validate Jul 2025, skip Aug–Sep |
| 14 | **S5 suspect registry** | Has no dates | Cannot prove it was known before the snapshot | Not used as a mule feature |
| 15 | **S5 URL encoding (my own bug, caught today)** | URL model scored a "perfect" 1.000 | "Leave-one-out" averaging lets a bad link's own label lower its group's average, so the model reads the label back. Classic trap. | Replaced with 5-fold out-of-fold averages; honest score 0.921 |
| 16 | **Loan EMI field** (checked, clean) | EMI equals the exact loan formula for every loan, defaulters included | Not rewritten | Kept |

### 6.2 Things we checked and found clean

- File order and ids carry no label information (the organisers state it; our single-feature scan agrees).
- No duplicate transaction ids; all 24 months present per bank.
- After the clean-up, **no single mule feature is suspiciously strong**. For D4 the best single feature reached
  only AUC 0.66, which is normal for real signals.

---

## 7. Splitting the data: how we test honestly

### 7.1 Why we need "snapshots"

The hidden question is: "was this account **acting as a mule** during Oct–Dec 2025 (public) or Jan–Mar 2026 (private)?"
We can't learn from Oct 2025 onwards (no answers there), so we **re-create the same question at earlier dates where
we do know the answers**. Each re-creation is a snapshot, a "photo" of all accounts on one date.

### 7.1b Which dates the organisers gave, and which we chose

**Given by the organisers** (README / TASKS.md):

| What | Dates |
|---|---|
| Data coverage | 1 Apr 2024 – 31 Mar 2026 |
| Training labels | recorded on or before **30 Sep 2025** |
| Evaluation (hidden answers) | 1 Oct 2025 – 31 Mar 2026 |
| Public / private leaderboard | Oct–Dec 2025 / Jan–Mar 2026 (one submission scored twice) |
| Using evaluation-period transactions | explicitly allowed |
| D4 | train loans Apr–Sep 2024; scored loans Oct 2024 – Mar 2025; leaderboard = random 30% public / 70% private |
| S5 | train before 1 Apr 2025; test 1 Apr – 30 Sep 2025 |

**Not given:** no split file, no snapshot dates, no validation scheme. Everything below (T1–T6, the −90/+120 label
window, the 180-day history, folds, Task 2 and D4 validation months) is **our design**, derived from the dates above.

### 7.2 The snapshot dates and why each was chosen

| Snapshot | Date | Role | Why this date |
|---|---|---|---|
| **T1** | 30 Sep 2024 | Training | Data starts 1 Apr 2024 and each snapshot needs **180 days of history** (the ~6-month mule build-up). 1 Apr + 180 days is about 28 Sep, so 30 Sep 2024 is the **earliest date with full history**. |
| **T2** | 30 Nov 2024 | Training | A second training photo two months later. It adds more mule examples and a different season; more snapshots would mostly repeat the same accounts and cost hours of compute on a 15 GB laptop. |
| **T3** | 31 May 2025 | **Holdout** (out-of-time test) | Each training snapshot needs answers up to **120 days after** its date. Answers stop at 30 Sep 2025, and 30 Sep 2025 − 120 days = 2 Jun 2025, so **31 May 2025 is the latest month-end whose answers are complete**. Being the most recent, it is the closest to the real test. |
| **T5** | 31 Dec 2025 | Scored (public) | End of the public window (Oct–Dec 2025). The photo describes each account as of the end of that window. |
| **T6** | 31 Mar 2026 | Scored (private) | End of the private window (Jan–Mar 2026). |

(There is no T4. An earlier design used one, and the numbering was kept so files stay comparable.)

### 7.3 The label for a training snapshot

An account in snapshot T gets **label 1 if the bank flagged it at any point from 90 days before T to 120 days after T**.

- **Why 90 days before:** in the real task, an account counts if it was active as a mule *on at least one day* in a
  3-month window. An account flagged up to 3 months before T was very likely still active around T (flagged mules keep
  transacting for about 5 months).
- **Why 120 days after:** flags arrive **late**. A mule active around T is often only flagged months later; 120 days
  catches most of them while still fitting inside the labelled period (the reason T3 is the latest possible date).
- **Who is left out:** accounts flagged **more than 90 days before T** are removed from that snapshot (trap #8: old,
  already-known mules). Accounts not open on T are also excluded.

**Label counts (full data):**

| Snapshot | Accounts | Mules (label 1) | Share |
|---|---|---|---|
| T1 | 1,006,587 | 2,435 | 0.24% |
| T2 | 1,018,939 | 2,571 | 0.25% |
| T3 | 1,058,097 | 2,892 | 0.27% |
| T5 | 1,115,293 | hidden | — |
| T6 | 1,147,589 | hidden | — |

**One honest caveat:** T2's label window ends 30 Mar 2025 and T3's starts 2 Mar 2025, so they overlap by 28 days.
About 13% of T3's mules (those flagged 2–30 Mar 2025, roughly 390 of 2,892) are also labelled mules in T2's training data.
The T3 score is therefore **slightly optimistic**. The final model (§7.6) has no such overlap with the scored period:
its newest answer is 28 Sep 2025, and the scored windows start 1 Oct 2025.

### 7.4 Validation inside training: "rings" and folds

- We split the training snapshots (T1 + T2) into **5 folds** (5 equal groups). **Fold 4 is the validation fold**: the
  model never trains on it, and we use it to tune settings and choose ensemble weights.
- **Rings:** customers linked by the same **PAN, Aadhaar, mobile number or device** are joined into a "ring" (one person
  or one gang). A whole ring always goes into **one fold**, never split. Otherwise the model would see a gang member in
  training and "recognise" their partner in validation, which is cheating.
  - 729,709 rings; the largest has 110 customers.
  - **53% of training mules sit in rings spanning 2 or more banks**, which shows how common cross-bank gangs are.
- Folds are also balanced by bank and by "contains a mule", so every fold looks like the whole.

### 7.5 How the final score is built (tiers)

The scored list is sorted in three tiers:

1. **Accounts the banks already flagged** (on or before 30 Sep 2025) go on top, most recent first.
   Reason: flagged mules keep transacting, so they are very likely active in the scored window.
2. **Accounts on the shared external list only** (the 245 extra from the negative registry) come next.
3. **Everyone else**, sorted by the model's score.

The model's score for an account is the average of its **rank** at T5 and at T6. One submission is scored on both
windows, so it should do well in both.

### 7.6 Final retraining

After testing on T3 (once), we **retrain on T1 + T2 + T3 together** with the same settings, so the final models also learn
from the most recent behaviour. Then they score T5 and T6.

### 7.7 Splits for the other tasks

| Task | Train | Tune / validate | Test-like check |
|---|---|---|---|
| D1 Task 2 (payments) | Jul 2024 – Jun 2025 (all frauds + 1 in 50 normal payments, each counting 50×) | Jul 2025 (all frauds + 1 in 10 normal, counting 10×) | Jul 2025 is out of time; Aug–Sep skipped (late reports) |
| D4 (loans) | Training cohort | 5-fold cross-validation, repeated | Train Apr–Jul 2024 loans → test Aug–Sep 2024 loans (out of time) |
| S5 messages | Training customers | 20% of customers held out | Test customers are new people, so we hold out *people*, not random messages |
| S5 phones / links | Labelled items | 20% held out; links also checked on the newest (Jan–Mar 2025) | |
| S5 complaints | Rules tuned on the 40,325 training complaints | | |

"Counting 50×" (a sample weight) means: we keep only 1 in 50 normal payments to save memory, but each one counts as 50,
so the model still sees the true balance of fraud vs normal.

---

## 8. The models

### 8.1 What a decision tree and "boosting" are (in plain words)

- A **decision tree** is a flowchart of yes/no questions: "More than 20 senders last month? → Yes → Money leaves within
  2 hours? → Yes → high risk". The computer finds the best questions itself.
- **Boosting** builds hundreds of small trees **one after another**, each fixing the mistakes of the previous ones. The
  final score adds them all up. Boosted trees are the strongest standard method for table-like bank data, which is why
  almost every winning tabular solution uses them.

We use three boosting libraries. They build trees differently, so they make **different mistakes**:

| Library | Strength |
|---|---|
| **LightGBM** | Very fast, handles millions of rows, grows trees leaf by leaf |
| **CatBoost** | Best with categories (occupation, product, channel); very robust to overfitting |
| **XGBoost** | Grows trees level by level; a different "view" of the same data |

### 8.2 Why an ensemble (and how it is built)

An **ensemble** is a team of models whose answers are averaged. If three models make different mistakes, the average
cancels some of them out, like asking three doctors instead of one.

**Our mule ensemble, step by step:**

1. **Negative bagging (the trick for rare events):** with 0.25% mules, a model trained on everything mostly learns "say
   no". So each model copy gets **all the mules** plus a **different random set of 120 normal accounts per mule** (60 in the first run; a validation search picked 120). Each copy
   sees the mules clearly, and across copies all normal behaviour is covered.
2. **9 model copies:** LightGBM ×5, CatBoost ×2, XGBoost ×2, each on a different random sample.
3. **Early stopping:** each copy keeps adding trees only while its score on the validation fold improves, so it stops
   before memorising noise.
4. **Rank averaging:** each model's scores are turned into ranks (1st, 2nd…), because the three libraries' raw numbers
   aren't on the same scale.
5. **Blend weights** (how much each library counts) are chosen by trying every combination in steps of 0.1 and keeping
   the best on the **validation fold** (never on the holdout).
6. **S5 must earn its place:** the ensemble is tried with and without the S5 scam features. They are kept only if they
   improve validation by a clear margin (≥ 0.002 average precision). The organisers asked for S5 to be used, so we test
   it fairly; on the dev sample it did not help, and the final run decides on the full data.
7. **One look at the holdout (T3)** to report an honest number.
8. **Refit on T1 + T2 + T3**, score T5 and T6, then apply the tiers.

**D4 ensemble:** LightGBM + CatBoost + XGBoost, weights chosen on 5-fold cross-validation AUC (repeated twice). It
replaced the single LightGBM because it scored higher both in cross-validation (0.789 vs 0.784) and out of time
(0.765 vs 0.755).

### 8.3 What we tried that did not work (or was replaced)

| Tried | What happened | Decision |
|---|---|---|
| **FedShield (federated) model** | Each bank trains on its own data and only model updates are shared, which is good for privacy. On the same dev holdout: AP **0.177** vs the pooled ensemble's **0.190**; the ensemble won at **all 5 banks** | Dropped for the competition submission (privacy is not scored) |
| **First design ("Option A")**: label = "flagged in the 6 months *after* T" | Predicts *future flags*, not *active mules*. Already-flagged mules (who keep transacting) were treated as unknown | Replaced by the window design |
| **"Option B"**: retrain of that design on the final data | Holdout AP about 0.08 overall; contained leaky features (#6) | Kept only as a fallback, not submitted |
| **S5 features in the mule model** | Dev sample: validation AP 0.1409 with and without, i.e. no gain | Included only if the full run shows a gain (decided automatically) |
| **Secondary loan target** (30 days late in 6 months) as extra positives | CV AUC 0.7834 vs 0.7836 without, i.e. no gain | Not used |
| **Grouping S5 campaigns by SMS header** | Campaign F1 dropped from 0.47 to **0.09**, because bank headers are shared by many campaigns | Not used |
| **Leave-one-out encodings for S5 links** | Fake perfect score (leak #15) | Replaced with out-of-fold |
| **Text-only message model** | AUC 0.822 | Improved to **0.929** by adding sender/link history |
| Running on an Azure VM / Spark cluster / second PC | Account and quota blocks; slower than fixing memory use | Everything runs on this laptop (lid-closed safe) |

---

## 9. The metrics, explained with tiny examples

### 9.1 Precision, recall, F1 (the basics)

Say there are **300 real mules**, and we flag **100 accounts** as suspicious. **30** of those 100 are real mules.

- **Precision** = of what we flagged, how much was right = 30 / 100 = **30%**.
  "When we raise an alarm, how often is it real?"
- **Recall** = of all real mules, how many we caught = 30 / 300 = **10%**.
  "How many of the bad guys did we find?"
- **F1** = one number balancing both = 2 × P × R / (P + R) = 2 × 0.30 × 0.10 / 0.40 = **0.15**.
  It is high only if *both* are decent.

These need a **cut-off** (flag the top 100? top 1,000?). We report them at two cut-offs:
the **best-F1 cut-off**, and the **top 1% / top 5%** of the list (what an investigator could realistically review).

### 9.2 Average precision (AP), the main competition metric

AP judges the **whole ranked list** without choosing a cut-off. Example: 10 accounts, 2 are mules, ranked by our score:

| Rank | 1 | 2 | 3 | 4 | 5–10 |
|---|---|---|---|---|---|
| Mule? | **yes** | no | no | **yes** | no |

- At the 1st mule (rank 1), precision so far = 1/1 = 1.00.
- At the 2nd mule (rank 4), precision so far = 2/4 = 0.50.
- **AP = average of these = (1.00 + 0.50) / 2 = 0.75.**

A perfect list (both mules at ranks 1–2) gives AP = 1.0. **A random list gives AP ≈ the share of mules**, here
0.25%, so **AP 0.0025 is "random"** for the mule task. That is why an AP of 0.19 is roughly **75× better than random**,
even though it looks small.

### 9.3 ROC AUC (used for D4 and most S5 tasks)

Pick one random positive (e.g. a defaulting loan) and one random negative. **AUC is the chance the model scores the
positive higher.** 0.5 = coin flip, 1.0 = perfect. Example: AUC 0.78 means that in 78 of 100 such pairs the risky loan
gets the higher score. AUC ignores how rare positives are, so for rare events it can look high (0.90+) while AP is still
modest. That's normal.

### 9.4 Task-specific metrics

- **Macro F1 of scam type (S5):** F1 is computed for each scam type separately, then averaged, so rare types count as
  much as common ones.
- **Pairwise F1 (S5 campaigns and incidents):** look at **every pair** of messages. Truth says "same campaign or not",
  we say "same group or not"; precision, recall and F1 are computed over pairs.
- **Mean per-complaint F1 (S5 report linking):** for each complaint, compare our list of receiving accounts with the
  true list (F1), then average over complaints. If there was no loss and we predict an empty list, that complaint scores
  a perfect 1.

### 9.5 Weighted metrics

For Task 2 validation we kept 1 in 10 normal payments, each **counting 10×** (§7.7), so the AP is computed as if we had the
full month.

---

## 10. Results

All numbers are on data the model **did not train on**. The real leaderboard uses the hidden labels, so these are
**projections**, not guarantees.

### 10.1 Mule detection (D1 Task 1 → also D2 A–E and D5 Task 1)

| Measure | Dev sample (15%, done) | Full data (final) |
|---|---|---|
| Holdout T3 average precision, model only | **0.190** (FedShield: 0.177) | **0.219** (≈80× random 0.0027; 1.06M accounts, 2,892 mules) — first full run 0.212, tuned by a 6-setting validation search (120 normals per mule won) |
| Holdout ROC AUC | 0.905 | 0.865 |
| Best-F1 cut-off: precision / recall / F1 | 0.307 / 0.284 / **0.296** | 0.437 / 0.306 / **0.360** |
| Top 1% of list: share of all mules caught | **52%** | **41%** |
| Top 5% of list: share of all mules caught | 65% | 55% |
| Per-bank AP (Deccan / Swift / Sahyadri / Meridian / Unnati) | 0.237 / 0.183 / 0.312 / 0.089 / 0.310 | 0.041 / 0.262 / 0.284 / 0.165 / 0.090 |

**What to expect on the leaderboard:** the model-only AP above is for accounts the banks had *not* flagged. On the
leaderboard, the **known-mule tier** puts about 7,200 near-certain mules at the very top, which should lift the overall AP
well above the model-only number.

On full data **Deccan is the hardest bank (0.041)**: it is the smallest bank, with only 73 mules in the training pool (Sahyadri 1,643, Meridian 1,324, Swift 675, Unnati 302), so it has too few examples of its own. Meridian (0.165) still suffers from having no times and no balances. Validation gave LightGBM the full blend weight; CatBoost (T3 0.203) and XGBoost (0.210) added nothing.

### 10.2 Fraud payments (D1 Task 2 → also D3 and D5 Task 2)

| Measure | Dev sample (done) | Full data |
|---|---|---|
| July-2025 validation AP (month-weighted) | **0.59** | **0.658** with a 3-model LightGBM bag (single model 0.485; bag picked automatically, margin rule ≥ 0.005) |
| ROC AUC | 0.994 | 0.999 |
| Best-F1 cut-off: precision / recall / F1 | — | 0.541 / 0.699 / **0.610** |
| Top 1% of scored payments: share of frauds caught | — | **98%** |
| Strongest signals | session length, days since mobile-number change, account age, new payees in 24 h, device age | |

### 10.3 Loan default (D4)

| Measure | Single LightGBM | **Ensemble (submitted)** |
|---|---|---|
| Cross-validated ROC AUC | 0.784 | **0.789** |
| Cross-validated AP (base rate 6.4%) | 0.245 | **0.255** |
| Out-of-time AUC (train Apr–Jul → test Aug–Sep 2024) | 0.755 | **0.765** (product-only baseline: 0.615) |
| Out-of-time AP | 0.235 | **0.255** |
| Best-F1 cut-off: precision / recall / F1 | 0.279 / 0.357 / 0.313 | 0.305 / 0.346 / **0.324** |
| Top 1%: precision / recall | 0.525 / 0.079 | **0.550** / 0.083 (more than half of the riskiest 1% really default) |
| Top 5%: precision / recall | 0.311 / 0.229 | **0.332** / 0.244 |

- **Ensemble weights** (chosen on cross-validation): LightGBM 50%, CatBoost 50%, XGBoost 0%. XGBoost was tested
  (CV AUC 0.781) but did not add anything on top of the other two, so the blend gave it no weight.
- **CatBoost alone** was the best single model out of time (0.766): loans have many categories (product, purpose,
  occupation), which is CatBoost's strength.
- **Strongest signals:** interest rate, credit score, stated purpose, occupation, largest recent credit, EMI ÷ inflow,
  bank charges.

### 10.4 Scam artefacts (S5): done

| Task | Result |
|---|---|
| message_scam | ROC AUC **0.929** (text alone 0.822) |
| phone_risk | ROC AUC **0.971**, AP 0.81 (missed-call share and call length are the strongest signals) |
| url_risk | ROC AUC **0.921**, AP 0.79; newest links 0.920, so stable over time |
| report_linking: accounts | mean F1 **0.980** on training complaints (0.85 on complaints with a real loss) |
| report_linking: incidents | pairwise F1 **0.951** |
| campaign_cluster | pairwise F1 **0.47** (the hardest task; campaigns rotate senders and links) |

### 10.5 Submission files

All go to `D:\datasets\work\FINAL\` and are checked for exact row count, no duplicates and no blanks.

| File | Status |
|---|---|
| D1_task1_mule_accounts.csv | ✅ 1,151,692 rows, all in scope, 7,181 known mules on top |
| D2_*.csv (5 banks) | ✅ 5 files, every account matched (Sahyadri 471,949 · Meridian 336,406 · Swift 149,119 · Unnati 136,418 · Deccan 57,800) |
| D5_task1_mule_accounts.csv | ✅ 172,260 rows, all in scope |
| D1_task2_fraud_transactions.csv | ✅ 22,727,668 candidate debits (unlisted in-scope debits get the lowest score, as TASKS.md allows) |
| D3_task1_payment_sessions.csv | ✅ 3,612,582 sessions, all in scope (2,017,347 have a scored payment) |
| D5_task2_fraud_transactions.csv | ✅ 3,354,457 debits from D5 accounts |
| D4_task1_loan_default.csv | ✅ ensemble version, 11,710 rows |
| S5_submission.csv | ✅ 2,621,422 rows, all 5 tasks |
| final_metrics.json (all precision / recall / F1 / AP / AUC) | ✅ `FINAL/final_metrics.json` |

---

## 11. What is innovative here

1. **Window labels that match the real question.** We teach the model "acting as a mule *around now*" rather than
   "will be flagged later", matching the organisers' label ("used as a mule on at least one day in the window").
2. **Known-mule tier.** We measured that flagged accounts keep transacting, so we rank them on top, a free and large
   gain that a pure model would miss.
3. **Time-gated scam trail.** We join S5 complaints to D1 payments to find the receiving accounts, but only with
   complaints a bank would have had at that date.
4. **Ring-aware validation.** Customers linked by PAN, Aadhaar, mobile or device stay in one fold, so validation can't
   cheat through gang members.
5. **Rare-event ensemble.** Negative bagging across three different tree libraries, blended by rank, with weights chosen
   only on validation.
6. **Systematic leak hunting.** 16 checks, 15 traps removed, including one of our own, documented with numbers.
7. **Look-ahead receiver signal for payments.** It counts how many people pay a receiver in the following week, which
   the rules allow, and which exposes mule accounts collecting from many victims.
8. **One model, many submissions.** The mule model answers D1, D2 A–E and D5 consistently through id mapping; the
   payment model answers D1 Task 2, D3 and D5 Task 2.

---

## 12. Tools used

| Tool | What for |
|---|---|
| **DuckDB** | SQL engine that processes the 446-million-row transaction data in pieces, spilling to disk instead of running out of memory |
| **pandas / NumPy / PyArrow** | Tables and arrays in Python; reading Parquet files |
| **scikit-learn** | Metrics (AP, AUC), text hashing, fold splitting, the text classifier |
| **LightGBM, CatBoost, XGBoost** | The boosted-tree models |
| Windows power settings | Keep the laptop running with the lid closed |

---

*This file is updated with the final numbers when tonight's run completes.*
