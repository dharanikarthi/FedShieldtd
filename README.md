<div align="center">

# 🛡️ FedShield

### Federated mule-account intelligence for Indian banks

**Banks train one mule-detection model together, without sharing a single customer record.**

<p>
  <img alt="AUPRC" src="https://img.shields.io/badge/AUPRC-0.779-2ea44f?style=for-the-badge">
  <img alt="vs pooled" src="https://img.shields.io/badge/vs%20pooled-0.778-1f6feb?style=for-the-badge">
  <img alt="Data shared" src="https://img.shields.io/badge/customer%20data%20shared-0%20rows-8250df?style=for-the-badge">
  <img alt="Accounts" src="https://img.shields.io/badge/accounts-96%2C091-orange?style=for-the-badge">
</p>

<p>
  <a href="#-results">Results</a> •
  <a href="#%EF%B8%8F-how-it-works">How it works</a> •
  <a href="#-tech-stack">Tech stack</a> •
  <a href="#-quick-start">Quick start</a> •
  <a href="#-demo-personas">Demo</a> •
  <a href="#%EF%B8%8F-deployment">Deployment</a> •
  <a href="#-documentation">Docs</a>
</p>

</div>

---

## 💡 The problem

Mule accounts move fraud money **across** banks, but each bank can only see **its own** accounts. Pooling data
to catch them is ruled out by privacy law and bank secrecy, so every bank fights the same network alone.

**FedShield closes that gap:**

| | |
|---|---|
| 🏦 **Data stays home** | Each bank keeps its raw data. It sends only **masked gradient histograms**. |
| 🔒 **Blind aggregator** | A neutral aggregator can decode only the **sum** across banks, never any one bank's histogram. |
| 🧩 **Hashed registry** | A shared suspect registry links accounts across banks using **HMAC digests**, without revealing identities. |
| 🚧 **Malicious-bank gates** | Two gates detect and exclude a bank that poisons the model. |
| 👁️ **Role-scoped views** | Bank officers, the aggregator and the RBI desk each see only what their role allows. The server enforces it. |

Built on the **RBIH NFPC Phase-2** data (96,091 labelled accounts, 398M transactions). **IBM AMLworld** and **BAF**
plug into the same core through one adapter contract.

---

## 📊 Results

> NFPC Phase-2 · 96,091 labelled accounts · 3 banks simulated by splitting accounts by state · leak-free features

### FedShield matches pooled training without pooling the data

```mermaid
xychart-beta
    title "AUPRC on each bank's held-out test accounts"
    x-axis ["Each bank alone", "FedShield (federated)", "Pooled (not allowed)"]
    y-axis "AUPRC" 0.70 --> 0.80
    bar [0.755, 0.779, 0.778]
```

| Model | AUPRC | Data shared |
|---|:---:|:---:|
| Each bank alone (mean, own test accounts) | 0.755 | none |
| **FedShield** (secure aggregation + gates + registry) | **0.779** | **none** |
| Centralised: all data pooled | 0.778 | everything (not legally possible) |

**Final model, held-out test:** AUC **0.947** · AUPRC **0.779** · precision **0.84** · recall **0.81** · F1 **0.82**.
Of the top 1% of accounts by score, **88% are mules**.

### The smallest bank gains the most

```mermaid
xychart-beta
    title "AUPRC gain from joining the federation"
    x-axis ["Bank A (38,205 accts)", "Bank B (33,399 accts)", "Bank C (24,487 accts)"]
    y-axis "Change in AUPRC" -0.01 --> 0.04
    bar [0.018, 0.020, 0.034]
```

- **19 more mules caught** on held-out accounts that the banks' own models missed, against 13 that local models caught and federation missed (**net +6**), with every bank gaining AUPRC.
- **Over seeds:** with every model (local and federated) stopped at its best validation round, FedShield beats local-only in **5 of 5** resplits (+0.009 to +0.036, mean +0.019; `experiments/stability.py`). Using the last tree it wins 4 of 5.
- **Banks with different fraud patterns:** FedShield 0.782 vs centralised 0.785.

### A malicious bank can't break it

```mermaid
xychart-beta
    title "AUPRC with one malicious bank: gates off vs on"
    x-axis ["Grad. scaling, off", "Grad. scaling, on", "Label flip, off", "Label flip, on"]
    y-axis "AUPRC" 0 --> 0.8
    bar [0.028, 0.776, 0.698, 0.776]
```

### Trustworthy labels and features

**Label shield.** 1,614 of 2,683 mule labels carry at least one doubt flag (2,148 flags) and are down-weighted, not deleted. Besides fixed rules, a cross-validated audit on the training split (`experiments/label_audit.py`) down-weights mules whose behaviour looks legitimate:

```mermaid
pie showData
    title Doubt flags on mule labels (2,148)
    "Flagged outside the transaction window" : 800
    "'Routine Investigation' reason" : 705
    "No alert reason" : 245
    "Flagged before any activity" : 157
    "Flagged before account opened" : 154
    "Looks legitimate (OOF audit)" : 87
```

**Leakage check** (`experiments/leakage.py`):
- `days_since_kyc` turned out to be a label proxy: re-KYC after an account was flagged lifted static-only AUPRC from 0.38 to 0.68. It is now blocked.
- With transaction features recomputed from only the data before each cutoff date: **0.896** against 0.920 full-window (sample with an 18% mule rate).

**Fairness:** the highest false-positive rate is at most **1.53×** the lowest across rural, semi-urban and urban branches, and **1.01×** by gender.

### Honest limitation: differential privacy is expensive at this scale

On a smaller sweep model, AUPRC is 0.693 without DP and 0.08–0.23 at ε 16–64. We report this rather than hide it.

```mermaid
xychart-beta
    title "DP sweep model: AUPRC vs privacy budget"
    x-axis ["No DP", "eps 64", "eps 16", "eps 8", "eps 4", "eps 1"]
    y-axis "AUPRC" 0 --> 0.7
    bar [0.693, 0.227, 0.080, 0.155, 0.064, 0.048]
```

**Competition submission:** `results/submission/submission.csv` covers 64,062 test accounts. 1,776 are predicted mules, each with a suspicious window taken from its peak 7-day burst (median 10 days).

---

## 🧪 Stress tests and deployment evidence

> `python -m fedshield.experiments.gaps` · real NFPC features · compact model (60 trees, depth 5) · results in `results/gaps.json`

**Real cross-bank laundering chains** (IBM AMLworld HI-Small, `experiments/aml_chains.py`): 5 institutions, each seeing only transfers that touch its own accounts. Of 202 laundering chains spanning 3+ banks, judged only on held-out accounts:

| | Each bank alone | FedShield + registry |
|---|:---:|:---:|
| Chains interrupted (≥ 1 account flagged) | 60% | **81%** |
| Chain accounts flagged | 36% | **54%** |
| False alarms on clean accounts | 0.47% | **0.31%** |

45 chains are interrupted only by FedShield; 4 only by the banks alone. Account-level AUC-PR: banks alone 0.50–0.56, FedShield + registry **0.589**, pooled data 0.588.

**Banks are not identical.** Federation helps most where a bank's own data is worst:

| Scenario | Affected bank alone | With FedShield |
|---|:---:|:---:|
| Bank B lacks 41 of 174 features (different core-banking system) | 0.765 | **0.794** |
| Bank C measures every value with ±25% error | 0.732 | **0.784** |

**A small bank joins with almost no history** (`experiments/theatre.py`): with 25 labelled mules, Bank C alone reaches AUC-PR 0.526; in the network, **0.760** (with the min-cell privacy rule on).

**Min-cell privacy rule.** No released histogram cell may describe fewer than *k* accounts (`FedConfig.min_cell`). At k = 10 every bank is equal or better (it also regularises); at k = 50 the cost is at most 0.009.

**Three-condition alert engine** (canonical model, held-out, base rate 2.8%):

| Condition | Alerts | Precision | Recall |
|---|:---:|:---:|:---:|
| 1 · High model risk | 521 | 83% | 81% |
| 2 · Strong cross-bank link (rare counterparties shared with confirmed mules, top 3% of training accounts) | 603 | 24% | 27% |
| 1 and 2 (priority tier) | 165 | **84%** | 26% |
| 3 · Active I4C case | interface only (no public feed) | | |

A broad "2+ links to confirmed mules" rule was tested and **rejected**: it fires on 97% of accounts.

**As an add-on to a bank's existing model** (its own cross-fitted score as an input): +0.028 for the bank with the weakest own model, roughly neutral (−0.004, −0.008) where the own model is already strong. The network's larger value is the cross-bank signal and the cold start.

**Cost.** Full model ≈ 74 s for 3 banks on a laptop. Measured upload ≈ 631 MB per bank per model as raw float64 arrays (including zeroed cells for unsampled features; float32 + sparse sending would cut ~65%). Upload per bank does not grow with network size.

## 🛡️ Before a bank's data is used, and while the model runs

> `python -m fedshield.experiments.trust` (results/trust.json) · `python -m fedshield.experiments.bankops` (results/bankops.json) · shown on the *Deployment & trust* page

**Same customer, different spelling.** Banks write one account number in different ways (`000123456789`, `0001-2345-6789`, `bank 000123 456789`). The registry now standardises every identifier before hashing: bank code + digits for accounts, E.164 for mobiles, trimmed lower case for UPI handles. Simulated cross-bank lookups: **20% → 100%** of accounts matched, **19% → 100%** of mobiles.

**Placeholder guard.** A core system that writes one catch-all value for every unresolved counterparty would tie unrelated customers to a confirmed mule. Zero-filled and blank values are refused when a bank publishes, and a hash that one bank publishes for more than 50 different records is quarantined. Simulation: **3,000 → 0** innocent accounts falsely linked, with all 400 true links kept.

**Labels coded the wrong way round** (`fl/onboarding.py`). Before it joins, a bank's own labels are scored by the network model:

| Bank C's label file | AUC (95% CI) | Verdict |
|---|:---:|:---:|
| honest | 0.942 (0.926–0.959) | consistent |
| miscoded (Y/N read the other way) | 0.058 (0.042–0.078) | inverted |
| random labels | 0.520 (0.494–0.551) | uninformative |

An inverted file is **not flipped automatically**, because a deliberate label-flipping attacker looks the same. The bank confirms its coding, and the flipped labels still pass the robustness gates. For a mis-coded Bank C, the gates exclude it (network 0.777, Bank C's own AUC-PR 0.787). After a confirmed flip it rejoins: network **0.783**, Bank C **0.817**.

**Data-quality gate every run.** Each bank's training table is checked against the feature contract before its histograms are used. Bank C sending balances in paise and one corrupted column is held out: 0.774 with the broken bank included, 0.776 with the gate on.

**Automatic leakage screen.** Fields produced by a bank's own response to suspicion (freezes, liens, status changes, re-KYC after a flag) give the label away. The screen flags any feature that separates mules on its own (AUC ≥ 0.85) or whose removal costs ≥ 0.05 AUC-PR. Result: **nothing flagged**. The strongest single feature is two-way counterparty share (AUC 0.84), a behavioural signal; `days_since_kyc` stays blocked.

**What a review team gets** (held-out, all three banks, precision / recall):

| Review the top | 0.5% | 1% | 2% | 5% |
|---|:---:|:---:|:---:|:---:|
| FedShield | 87% / 16% | 88% / 32% | 87% / 62% | 49% / 89% |

A rule step that suppresses clearly legitimate profiles before alerting (salary-style credits, money kept for days) was tested on validation and **left off**: it removed more mules than false alarms at the same budget.

**Probabilities a bank can quote.** Raw scores rank well but are not probabilities. Per-bank isotonic recalibration on each bank's own validation accounts cuts calibration error from 0.029–0.032 to **0.003–0.004**, with ranking and AUC-PR unchanged. The console shows "≈ N% likely a mule". **Network calibration:** banks send only per-score-bin counts (accounts, mules), masked and summed. A new bank with 25 labelled mules gets error 0.0019 from the network curve vs 0.0065 from its own (uncalibrated 0.032).

**Drift and the response ladder.**
- **Prior shift without labels:** an EM estimate of each bank's current mule rate from unlabelled scores. In a simulated scam wave that triples Bank C's mule rate (7.9% true), it estimates 8.6% before any confirmation arrives.
- **Activity drift:** quarter-by-quarter PSI against the previous four quarters. The 2023 growth in activity peaks just under the watch line.
- **Ladder:** stable → watch → act. "Act" recalibrates first (minutes, no retraining), then runs a federated round that is released only if no bank's validation AUC-PR drops (the existing rollback rule).

**Alert funnel and early warning.** A monthly run log records alerts, confirmed and dismissed. For caught mules the detected suspicious window opens before the bank's own flag date in **78%** of cases, a median **324 days** earlier. "Flag date inside the window" (7%) undersells the window, because banks flag long after the activity starts.

**Alert reasons in the validation team's own terms.** Every reason is tagged with one of the 11 behavioural indicators bank teams check mule alerts against, such as dormant-then-active, credits then an immediate debit, washout, round figures, night activity and new account with high turnover. A cross-bank registry link gets its own tag.

**Analyst feedback loop.** Officer decisions are recorded per account (hold or freeze = mule, dismiss = false positive) and queued for the next round (`/api/feedback`). In simulation, retraining on each bank's reviewed top-2% alerts did **not** raise AUC-PR (-0.009; -0.011 with dismissed alerts weighted ×2), so the loop records and queues outcomes, but retraining on them stays opt-in until it shows a gain.

**Tried and left off** (`experiments/ablate.py`, 3 resplits): unsupervised graph features (PageRank, rare-counterparty rings) +0.0035 AUC-PR, inside the 0.0047 seed spread; training against only confidently-clean accounts −0.006.

**Deployment modes.** Banks usually start with a **T+1 batch**: score yesterday's transactions together with a 3–6 month history, overnight. They move to **hourly or near-real-time** scoring once the feature table is refreshed that often. The scoring model and features are the same in both modes (`fedshield/stream/` is the online path). Alerts feed the bank's existing fraud and AML front end. Officer actions come back as feedback for the next round.

### Architecture vs the Stage-1 poster

The Stage-1 poster described 8 layers. The built system has **7 layers, each mapped to code** (see the *Deployment & trust* page). The poster's **cluster-distribution encoder (μ, Σ, w, t, v) was replaced** by lossless federated histogram boosting, and its 0.527 / 0.542 figures were not reproduced; the numbers above supersede them. Updated one-pager: [`docs/FedShield_onepager_v2.pdf`](docs/FedShield_onepager_v2.pdf).

---

## ⚙️ How it works

### System architecture

```mermaid
flowchart TB
    subgraph BANKS["🏦 Each bank: raw data never leaves"]
        direction LR
        A1["Raw transactions"] --> A2["DuckDB ingest"] --> A3["Feature library<br/>(169 features)"] --> A4["Label shield"]
        A4 --> A5["Gradients →<br/>per-node histograms"]
        A5 --> A6["Mask with pairwise<br/>secure-aggregation seeds"]
    end

    subgraph AGG["⚖️ Neutral aggregator"]
        direction TB
        G2["Gate 2: peer AUC-PR probe"] --> G1["Gate 1: gradient-direction consensus"]
        G1 --> U["Unmask the SUM only →<br/>best split → broadcast"]
        U --> DP["zCDP accountant<br/>(optional Gaussian noise)"]
    end

    REG[("🧩 Suspect registry<br/>HMAC digests of rare<br/>counterparties & devices")]
    API["🖥️ FastAPI: role-scoped consoles"]
    RBI["🏛️ RBI supervisory view<br/>pseudonymised clusters · audit"]

    A6 -- "masked uint64 vectors" --> G2
    DP -- "global model" --> API
    A3 -. "hashed digests" .-> REG
    API --> RBI
```

### One federated training round

The sum of the banks' histograms equals the pooled histogram. So the federated model is **lossless** against
centralised training on the same bins, and this is tested (`tests/test_core.py::test_federated_equals_pooled_with_same_bins`).

```mermaid
sequenceDiagram
    autonumber
    participant A as Bank A
    participant B as Bank B
    participant C as Bank C
    participant S as Aggregator
    Note over A,C: Pairwise mask seeds agreed once. Masks cancel in the sum.
    S->>A: current model
    S->>B: current model
    S->>C: current model
    A->>S: masked gradient histogram
    B->>S: masked gradient histogram
    C->>S: masked gradient histogram
    S->>S: Gate 1: drop banks whose gradient direction disagrees
    S->>S: Unmask SUM only, pick best split
    S-->>A: split broadcast
    S-->>B: split broadcast
    S-->>C: split broadcast
    Note over S: Repeated per tree node. The aggregator never sees one bank's data.
```

### Who sees what

```mermaid
flowchart LR
    O["👮 Bank officer"] -->|"own accounts, scores,<br/>reasons, money-flow graph"| V1["✅ Allowed"]
    O -->|"another bank's account"| X1["⛔ 403 from server"]
    AD["⚙️ Aggregator admin"] -->|"masked sums, gates,<br/>privacy ledger"| V2["✅ Allowed"]
    AD -->|"any account or label"| X2["⛔ Blocked"]
    R["🏛️ RBI desk"] -->|"pseudonymised clusters,<br/>alert counts, audit trail"| V3["✅ Allowed"]
    R -->|"raw customer data"| X3["⛔ Blocked"]
```

---

## 🧰 Tech stack

<div align="center">

**Data & ML**

<img alt="Python" src="https://img.shields.io/badge/Python_3.11-3776AB?style=for-the-badge&logo=python&logoColor=white">
<img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-FFF000?style=for-the-badge&logo=duckdb&logoColor=black">
<img alt="Apache Parquet" src="https://img.shields.io/badge/Parquet-50ABF1?style=for-the-badge&logo=apacheparquet&logoColor=white">
<img alt="pandas" src="https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white">
<img alt="NumPy" src="https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white">
<img alt="Numba" src="https://img.shields.io/badge/Numba-00A3E0?style=for-the-badge&logo=numba&logoColor=white">
<img alt="scikit-learn" src="https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white">
<img alt="XGBoost" src="https://img.shields.io/badge/XGBoost-189FDD?style=for-the-badge">

**Backend & streaming**

<img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white">
<img alt="Uvicorn" src="https://img.shields.io/badge/Uvicorn-499848?style=for-the-badge&logo=gunicorn&logoColor=white">
<img alt="Pydantic" src="https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white">
<img alt="Redis" src="https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white">
<img alt="Redpanda" src="https://img.shields.io/badge/Redpanda_(Kafka_API)-231F20?style=for-the-badge&logo=apachekafka&logoColor=white">
<img alt="WebSockets" src="https://img.shields.io/badge/WebSockets-010101?style=for-the-badge&logo=socketdotio&logoColor=white">

**Frontend**

<img alt="React" src="https://img.shields.io/badge/React_18-20232A?style=for-the-badge&logo=react&logoColor=61DAFB">
<img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white">
<img alt="Vite" src="https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white">
<img alt="Tailwind CSS" src="https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white">
<img alt="Cytoscape.js" src="https://img.shields.io/badge/Cytoscape.js-F7DF1E?style=for-the-badge&logoColor=black">
<img alt="Recharts" src="https://img.shields.io/badge/Recharts-22B5BF?style=for-the-badge">

**Infrastructure**

<img alt="Docker" src="https://img.shields.io/badge/Docker_Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white">
<img alt="Vercel" src="https://img.shields.io/badge/Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white">
<img alt="Render" src="https://img.shields.io/badge/Render-46E3B7?style=for-the-badge&logo=render&logoColor=black">
<img alt="Kaggle" src="https://img.shields.io/badge/Kaggle-20BEFF?style=for-the-badge&logo=kaggle&logoColor=white">

</div>

### What's in the box

| Layer | Where | What it does |
|---|---|---|
| 📥 **Ingest** | `fedshield/ingest/` | DuckDB out-of-core ingest. NFPC: 398M transactions joined with `transactions_additional`, sharded by account |
| 🧪 **Features** | `fedshield/features/nfpc_v2.py` | Behavioural feature families: rolling 1h/12h/1d/7d peaks, channel counts, burst ratios, concurrency, digit patterns, MCC outliers, unique counterparties. Batched, memory-capped, resumable |
| 🏷️ **Label shield** | `fedshield/features/nfpc_master.py` | Down-weights doubtful mule labels |
| 🚫 **Leakage guards** | `fedshield/adapters.py`, `experiments/leakage.py` | Freeze/flag/alert fields and `days_since_kyc` blocked; point-in-time re-extraction to verify |
| 🤝 **Federation** | `fedshield/fl/` | Histogram GBDT (numba), lossless against pooled training. Pairwise-masked secure aggregation, zCDP accountant, two Byzantine gates |
| 🧩 **Registry** | `fedshield/registry.py` | HMAC-hashed suspect registry of rare shared counterparties and devices; canonical identifiers and a placeholder guard; never the account's own label |
| 📚 **Patterns** | `fedshield/patterns/library.py` | Typology states (emerging / confirmed / dormant / retired) and versioned model snapshots |
| 🛡️ **Onboarding** | `fedshield/fl/onboarding.py`, `contract.py` | Label-polarity check and per-run feature-contract gate before a bank's histograms are used |
| 📈 **Operations** | `fedshield/eval/calibration.py`, `experiments/bankops.py`, `experiments/monitor.py` | Per-bank and federated recalibration, prior-shift estimate, drift ladder, alert funnel, release rule with rollback |
| 🖥️ **API** | `fedshield/api/` | FastAPI with 5 role personas and **server-enforced scope**, explanations, ego graphs, audit log, live federation stream |
| 🌊 **Stream** | `fedshield/stream/` | Online scorer with a Redis feature store and a Redpanda producer/consumer (in-process fallback) |
| 🎨 **UI** | `ui/` | React + TypeScript + Tailwind + Cytoscape + Recharts |

---

## 🚀 Quick start

### Data pipeline

```mermaid
flowchart LR
    D["NFPC raw data"] --> I["1 · Ingest<br/>DuckDB"] --> F["2 · Features<br/>~70 min, ~2 GB RAM"]
    F --> E["3 · Experiments<br/>federation, leakage"] --> P["4 · Patterns &<br/>demo cases"] --> APP["5 · API + UI<br/>:8000"]
```

**Quick start on Windows:** double-click `run.bat`. It creates `.venv`, unpacks `deploy/fedshield_work.zip` into `work/` if needed, builds the UI and opens http://127.0.0.1:8000 (logins `bank_a`, `bank_b`, `bank_c`, `admin`, `rbi`; password `fedshield`). The model bundle is not in git (see Deployment).

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt     # Windows; use .venv/bin on Linux/Mac

# 1–2. data → features (≈ 70 min for NFPC on 8 threads, ~2 GB RAM)
python -m fedshield.ingest.nfpc
python -m fedshield.features.nfpc_v2 && python -m fedshield.features.nfpc_v2 --merge

# 3–4. experiments and artefacts
python -m fedshield.experiments.nfpc full
python -m fedshield.experiments.leakage
python -m fedshield.patterns.library full
python -m fedshield.experiments.demo_prep
python -m fedshield.experiments.trust      # identifiers, label polarity, quality gate, leakage screen
python -m fedshield.experiments.bankops    # review budget, calibration, drift, funnel
python -m fedshield.experiments.submission

# 5. app
cd ui && npm ci && npm run build && cd ..
uvicorn fedshield.api.server:app --port 8000        # http://localhost:8000
```

> **Memory:** every heavy step goes through DuckDB with a cap (`FEDSHIELD_DUCKDB_MEM`, default 2–3 GB) and spills to `work/duckdb_tmp`.

### 🐳 Docker: the full consortium topology

```bash
python scripts/export_partitions.py     # each bank's private partition
docker compose up --build               # 3 bank nodes, aggregator, Redis, Redpanda, replayer, API/UI on :8000
```

```mermaid
flowchart LR
    subgraph compose["docker compose"]
        BA["bank-a<br/>(own partition only)"]
        BB["bank-b<br/>(own partition only)"]
        BC["bank-c<br/>(own partition only)"]
        AG["aggregator"]
        RP[("Redpanda")]
        RD[("Redis")]
        RE["replayer"]
        AP["api + ui :8000"]
    end
    BA & BB & BC -- "masked vectors over HTTP" --> AG
    AG -- "global model" --> AP
    RE -- "payment events" --> RP --> AP
    AP <--> RD
```

Each bank container mounts **only its own** partition. The aggregator talks to the banks over HTTP and only ever receives masked vectors.

### 📓 Kaggle

`python scripts/make_notebooks.py` writes `notebooks/01_nfpc_fedshield.ipynb`, `02_amlworld_fedshield.ipynb` and `03_baf_adapter.ipynb`.
Attach the dataset and this repo as a Kaggle dataset, then **Run All**. The notebooks call the same modules.

---

## 🎭 Demo personas

Password: the value of `FEDSHIELD_DEMO_PASSWORD` (default `fedshield` locally).

| User | Sees | Cannot see |
|---|---|---|
| `bank_a` · `bank_b` · `bank_c` | Own alerts, scores, explanations, money-flow graph (other banks' accounts hashed) | Any other bank's data. Try **Privacy probe**: the server returns 403 |
| `admin` | Live federation: packets, gates, privacy ledger, learning curve. Deploys the global model | Any account or label |
| `rbi` | Cross-bank clusters (pseudonymised), alerts by bank, pattern library, audit trail | Raw customer data or identities |

### ⏱️ Two-minute demo script

```mermaid
flowchart LR
    S1["1 · admin<br/>Reset banks to local"] --> S2["2 · bank_b<br/>Watch-list account:<br/>not flagged"]
    S2 --> S3["3 · admin<br/>Run federation<br/>(+ malicious bank)"]
    S3 --> S4["4 · bank_b<br/>Same account:<br/>now flagged, with reasons"]
    S4 --> S5["5 · rbi<br/>Cross-bank cluster<br/>+ audit trail"]
```

1. `admin` → **Reset banks to local**.
2. `bank_b` → pick an account from the **Watch list**. The local model scores it below its threshold, so it isn't flagged.
3. `admin` → **Run federation** (NFPC). Packets fly. Set a malicious bank and the gate excludes it. The model deploys when the run finishes.
4. `bank_b` → same account. The **Federation effect** panel shows local score → federated score, now flagged, with reasons.
5. `rbi` → the cross-bank cluster and the audit trail of the officer's action.

> The watch-list accounts are real held-out mules that the bank's own model missed and the federated model caught (`work/demo_cases.json`). Nothing is staged.

---

## ☁️ Deployment

```mermaid
flowchart LR
    U["👤 Jury / user"] --> V["▲ Vercel<br/>React UI (static)"]
    V -- "REST + WebSocket<br/>VITE_API_BASE" --> R["🐳 API container<br/>Render / Cloud Run<br/>≥ 2 GB RAM"]
    R -- "first boot:<br/>FEDSHIELD_BUNDLE_URL" --> B[("📦 Private bundle<br/>fedshield_work.zip<br/>143 MB")]
```

| Part | Host | Key settings |
|---|---|---|
| **UI** (`ui/`) | Vercel | Root Directory = `ui`, `VITE_API_BASE=https://<api-host>` (no trailing slash) |
| **API** | Render (`render.yaml`), Google Cloud Run, or any container host | `FEDSHIELD_BUNDLE_URL`, `FEDSHIELD_DEMO_PASSWORD`, `FEDSHIELD_SECRET`; at least 2 GB RAM, because a live federation run peaks at about 1 GB |

The API can't run on Vercel: it needs the model artefacts and long-lived WebSockets. The artefacts are **not in git**,
because they're derived from licensed competition data. Build them with `scripts/make_deploy_bundle.py` and serve them from a private direct-download link.
Full steps are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## 🔌 Add a dataset

```python
from fedshield.adapters import Prepared, adapter

@adapter("mybank")
def _mine():
    f = ...  # one row per account/application: feature columns + y, bank, split, entity
    return Prepared("mybank", "account", f, feature_names)
```

It immediately works in federation, gates, DP, evaluation, the live pipeline and the UI dataset picker.

---

## ⚠️ Honest limits

- Banks are **simulated** partitions of one dataset (by state). Real banks would differ more, which helps federation.
- EFRM, AML and I4C evidence feeds are **simulated** from labels, because no public data exists.
- Explanations are tree-path (Saabas) attributions, a fast approximation to TreeSHAP.
- Formal DP is only usable at loose budgets at this data size (see the DP sweep above).
- Demo auth is for demonstration: hardcoded personas and HMAC tokens, not an identity provider.

---

## 📚 Documentation

| Doc | What's inside |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Protocol, modules, leakage policy, memory discipline |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Vercel (UI), API hosting, Docker Compose, TLS-inspecting networks |
| [docs/SESSION_LOG.md](docs/SESSION_LOG.md) | How this was built: decisions and final numbers |
| [results/FedShield_onepager.html](results/FedShield_onepager.html) | One-page summary (open it and print to PDF) |

<div align="center">

---

**FedShield**: catching mule networks across banks, without moving the data.

</div>
