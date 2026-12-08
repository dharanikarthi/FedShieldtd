<div align="center">

<img src="docs/assets/header.svg" alt="FedShield: banks learn together, customer data stays home" width="100%">

<p>
  <img alt="AUC-PR" src="https://img.shields.io/badge/AUC--PR-0.779-2ea44f?style=flat-square">
  <img alt="Pooled" src="https://img.shields.io/badge/pooled%20data-0.778-1f6feb?style=flat-square">
  <img alt="Rows shared" src="https://img.shields.io/badge/customer%20rows%20shared-0-8250df?style=flat-square">
  <img alt="Datasets" src="https://img.shields.io/badge/datasets-NFPC%20·%20AMLworld%20·%20BAF-orange?style=flat-square">
  <img alt="Tests" src="https://img.shields.io/badge/tests-13%20passing-2ea44f?style=flat-square">
</p>

<b><a href="https://fedshield-demo.indiasouthcentral.cloudapp.azure.com">▶ Live demo</a></b> · <b><a href="video/FedShield_explainer.mp4">🎬 3-min explainer video</a></b> · <a href="docs/guide.html">Page guide</a> · <a href="#-results">Results</a> · <a href="#-fih-2026-five-bank-network-and-competition-results">FIH 2026</a> · <a href="#-how-it-works">How it works</a> · <a href="#-the-product">Product</a> · <a href="#-run-it">Run it</a> · <a href="#%EF%B8%8F-deployment">Deploy</a> · <a href="#-limits">Limits</a>

</div>

## The problem

Mule accounts move fraud money **across** banks, but each bank sees **only its own** accounts. Pooling customer data to catch them is ruled out by privacy law and bank secrecy, so every bank fights the same network alone.

**FedShield** lets banks train one mule-detection model together. Raw data never leaves a bank. Only **masked gradient histograms** travel, and a neutral aggregator can decode their **sum**, never one bank's contribution.

## 📊 Results

> NFPC Phase-2 · 96,091 labelled accounts · 3 member banks formed by splitting accounts by customer state · leak-free features · held-out test accounts

| | AUC-PR | Customer data shared |
|---|:---:|:---:|
| Each bank alone (mean) | 0.755 | none |
| **FedShield** | **0.779** | **none** |
| All data pooled (not legally possible) | 0.778 | everything |

**Final model:** AUC 0.947 · precision 0.84 · recall 0.81 · F1 0.82. Of the top 1% of accounts by score, **88%** are mules.

<table>
<tr><td width="50%" valign="top">

**Every bank gains, the smallest most**

| Member bank | Accounts | Gain from joining |
|---|---:|:---:|
| Aster Bank (large private) | 38,205 | +0.018 |
| Banyan Bank (public sector) | 33,399 | +0.020 |
| Cedar Co-operative Bank | 24,487 | **+0.034** |

A co-op bank with only 25 labelled mules: **0.53 alone → 0.76** in the network.

</td><td width="50%" valign="top">

**It survives a malicious member**

| Attack by one bank | Gates off | Gates on |
|---|:---:|:---:|
| Label flipping | 0.698 | **0.776** |
| Gradient scaling | 0.028 | **0.776** |

The attacker's update scores 0.016 on its peers' data (15 robust deviations below the honest banks) and is dropped in the same round.

</td></tr>
</table>

**Stable across resplits:** FedShield beats each bank alone in **5 of 5** resplits (mean +0.019) when every model stops at its best validation round.

### Beyond one dataset

The same code runs on any dataset that has an adapter (`fedshield/adapters.py`):

```mermaid
flowchart LR
    N["NFPC Phase-2<br/>accounts"] --> AD
    A["IBM AMLworld<br/>transaction graph"] --> AD
    B["BAF<br/>account applications"] --> AD
    AD["Adapter → one contract<br/>features · y · bank · split"] --> F["Federation, gates,<br/>registry, calibration, UI"]
```

| Dataset | Banks | Each bank alone | FedShield | Pooled |
|---|:---:|:---:|:---:|:---:|
| NFPC Phase-2 (AUC-PR) | 3 | 0.755 | **0.779** | 0.778 |
| IBM AMLworld HI-Small (AUC-PR, with registry) | 5 | 0.537 | **0.589** | 0.588 |
| AMLworld: laundering chains across ≥3 banks interrupted | 5 | 60% | **81%** | |
| BAF Base, account opening (fraud caught at 5% false positives, mean per bank) | 3 | 49.3% | **49.3%** | 54.0% |
| BAF + one simulated outside intelligence feed | 3 | | **50.7%** | |

On application data the shared model matches each bank alone rather than beating it (Aster +0.3, Banyan +0.7, Cedar −1.1 points). Its value at account opening is reach: a small bank gets this level without building its own model. Older applicants receive 2.6–3.6× more false flags than younger ones in every model, the bias BAF was designed to expose. A separate threshold per age group brings this from 3.16× to 1.10×, at a cost of 1.8 points of recall (`experiments/baf_fair.py`).

### Where it pays off

| Test (NFPC, held-out accounts) | Bank alone | FedShield |
|---|:---:|:---:|
| A bank with only **25** confirmed mules (AUC-PR) | 0.42 | **0.80** |
| … with 50 / 100 / 200+ confirmed mules | 0.59 / 0.69 / 0.78 | **0.78 / 0.80 / 0.80** |
| Mules flagged earlier than the other setup (536 mules, features recomputed as of each date) | 21 | **35** |
| Outflow a hold at the first alert could stop (upper bound) | ₹148 cr | **₹154 cr** |
| Banks better off across three network splits (state, 60/30/10 size, scam type) | | **8 of 9** |

**Cross-bank links without a registry.** Banks run private set intersection (`fedshield/psi.py`) to find counterparties they share with mules confirmed elsewhere. With two or more such links, 83–92% of link alerts are real mules (base rate about 3%); they find 5–7% of a bank's mules, a precise signal beside the model.

Large banks gain little in accuracy (+0.02). The case for FedShield is small banks, the cross-bank chain and time saved. All of it is on the **Impact** page.

## 🏁 FIH 2026: five-bank network and competition results

The RBIH FinTech Hackathon 2026 data has five fictional banks: Sahyadri (public sector), Meridian (private), Unnati
(small finance), Deccan (urban co-op) and Swift (payments bank). We entered the official leaderboards with our own
engines, then ran FedShield on the same full data. The code is in [`fih26_pipeline/`](fih26_pipeline/) and the aggregate numbers in
[`results/fih26_final.json`](results/fih26_final.json). No competition data, submission files or trained models are in this repo: the dataset is licensed "do not redistribute".

**Final leaderboard** (revealed 5 Dec 2026). Each board ranks teams on the private window (Jan–Mar 2026) score of their best public (Oct–Dec 2025) file.

| Board | Metric | Public | Private (final) | Final rank |
|---|---|---:|---:|---|
| Fraud transactions | AP | 0.745 | **0.763** | **1st** of 4 (next 0.580) |
| Loan default | ROC AUC | 0.773 | **0.779** | **1st** of 2 (next 0.754) |
| Payment sessions | AP | 0.957 | 0.959 | 2nd of 3 (leader 0.962) |
| Mule accounts | AP | 0.731 | 0.140 | 4th of 6 (leader 0.551) |

The mule file ranked accounts with the 31 Dec 2025 snapshot and moved accounts with no money in or out during
Oct–Dec to the bottom. That rule lifted the public score but failed on Jan–Mar, where many mules were exactly those
quiet or new accounts. One file is scored on both windows, so it must not carry rules that only hold for one of them.

**FedShield on the full data.** Holdout T3 = 31 May 2025: 1,058,097 accounts and 2,892 mules (first flagged from 90 days before to 120 days after). Training snapshots: 30 Sep and 30 Nov 2024.

| Model | AP | ROC AUC | Top 1% catches | Customer data shared |
|---|---:|---:|---:|---|
| Each bank alone | 0.192 | 0.830 | 39.1% | none |
| **FedShield federated** | **0.206** | **0.862** | **40.9%** | **none** |
| FedShield + PSI cross-bank features | 0.204 | 0.862 | 40.6% | none |
| Pooled ensemble (not legally possible) | 0.212 | 0.865 | 40.9% | everything |

FedShield closes **70% of the gap** between working alone and pooling, and matches pooling on the top 1% that
investigators review. It is ahead of working alone at **all five banks**; the gain is statistically clear (95%
bootstrap interval above 0) at Meridian (+0.013) and Swift (+0.018), while the Sahyadri and Unnati intervals just touch 0:

| Bank | Holdout mules | Alone | FedShield | + PSI | Best gain | New customers: alone → FedShield |
|---|---:|---:|---:|---:|---:|---|
| Sahyadri | 1,120 | 0.257 | 0.267 | 0.267 | +4% | 0.487 → 0.525 |
| Meridian | 953 | 0.150 | 0.163 | 0.160 | +9% | 0.317 → 0.334 |
| Unnati | 254 | 0.057 | 0.079 | 0.071 | **+38%** | 0.140 → **0.212** |
| Deccan | 49 | 0.034 | 0.037 | 0.042 | **+22%** (PSI) | 3 mules, too few |
| Swift | 516 | 0.230 | 0.248 | 0.245 | +8% | 0.364 → 0.400 |

Deccan has only 49 holdout mules, so its numbers are noisy: its AP rises, but its ROC AUC falls (0.772 → 0.737).
Gate 2 again kept Deccan's updates out of training (peer AP 0.053, 4 robust deviations below the others); Deccan still receives and uses the shared model.

**Sharing finished models instead** (federated bagging: each bank trains alone, the banks share trained models): weighted by mule count it reaches AP 0.189 against 0.174 alone. It lifts Deccan from 0.006 to 0.034 but costs the largest banks (Sahyadri 0.256 → 0.246). Training one model together helps every bank.

In the app, log in as a FIH26 bank officer (`sahyadri`, `meridian`, `unnati`, `deccan`, `swift`), the network operator (`fih_admin`) or the RBI desk (`fih_rbi`). **Results** shows the leaderboard, the full-data comparison and federated bagging. Every FIH26 page (triage desk, fraud map, live stream, simulator, rings, network health, feature store) is built from this run.

## ⚙️ How it works

```mermaid
flowchart LR
    subgraph BANK["🏦 Inside each bank (data never leaves)"]
        direction TB
        T["Transactions + KYC"] --> FE["176 behavioural features"] --> LS["Label shield<br/>(down-weights doubtful labels)"] --> H["Gradient histograms"] --> M["Pairwise masks"]
    end
    subgraph AGG["⚖️ Neutral aggregator"]
        direction TB
        G["Gate 2: peer probe<br/>Gate 1: direction consensus"] --> S["Unmask the SUM only<br/>→ best split"]
    end
    M -- "masked vectors" --> G
    S -- "shared model" --> BANK
    FE -. "HMAC digests of rare counterparties" .-> R[("🧩 Hashed<br/>suspect registry")]
```

The sum of the banks' histograms equals the pooled histogram, so federated boosting is **lossless** against centralised training on the same bins. A test checks this (`tests/test_core.py`).

**Before and during operation**
- **Onboarding checks:** label polarity (catches Y/N coded backwards: AUC 0.058 → flagged), a feature-contract gate on every run, and an automatic leakage screen.
- **Identifiers that match across banks:** canonical account, mobile and UPI formats before hashing (cross-bank matches rise from 20% to 100%), and a placeholder guard (false links on innocent accounts fall from 3,000 to 0).
- **Calibrated probabilities:** per-bank isotonic recalibration (calibration error 0.03 → 0.004). A new bank can use the network's curve, built from masked per-bin counts.
- **Drift ladder:** PSI and an unlabelled estimate of the mule rate. In a simulated scam wave the true rate is 7.9%; the estimate reads 8.6% before any confirmation arrives. Response: recalibrate first, then run a gated federated round with rollback.
- **Explainable alerts:** every reason is mapped to one of 11 mule indicators, with value against the typical account, in English, Hindi or Kannada. One click drafts a suspicious transaction report (STR).

## 🏦 Adoption

| | |
|---|---|
| **Bank node** | One container inside the bank (`docker/bank-node.Dockerfile`, `python -m fedshield.node`): reads the nightly extract in the bank's own column names, computes the shared features, scores, writes alerts with reasons. Nothing it reads leaves the bank. [docs/INTEGRATION.md](docs/INTEGRATION.md) |
| **Onboarding** | Contract check → data-quality gate (catches a feed in paise) → label check (catches labels coded backwards) → shadow mode (85% of day-one alerts are mules) → live. The **Onboarding** page replays a real run. |
| **Pilot** | 90-day shadow pilot with 2–3 co-operative banks, targets set in advance. [docs/PILOT_PLAN.md](docs/PILOT_PLAN.md) |
| **Business** | Neutral operator, tiered membership (₹2 L co-op → ₹40 L large, proposed), contribution credits from a leave-one-bank-out test; **ROI calculator** page. [docs/BUSINESS.md](docs/BUSINESS.md) |
| **Security** | Production design: threshold secure aggregation, key rotation, mTLS. [docs/SECURITY_DESIGN.md](docs/SECURITY_DESIGN.md) |
| **Jury prep** | [docs/QA.md](docs/QA.md) (15 hard questions) · [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) (3-minute demo) |

## 🖥️ The product

Five server-enforced roles. The member banks are **fictional**; their data is the NFPC dataset split by state.

| Sign in as | Sees | Cannot see |
|---|---|---|
| **Aster Bank** · **Banyan Bank** · **Cedar Co-operative Bank** (fraud risk officers) | One-screen triage desk (queue, evidence tabs, decision rail), calibrated probability, *why flagged* breakdown, money-flow graph, live transactions, RBI advisories, STR draft | Any other bank's accounts. The **Privacy probe** asks for one and gets a 403 |
| **Network operator** | Run federation (live, explained step by step), gates, network health | Any account or label |
| **RBI supervisory desk** | Pseudonymised cross-bank rings, advisories to the banks involved, aggregate live counts | Raw customer data or identities |

Why three banks? Three is the smallest network where secure aggregation protects each member: with two, either bank could subtract its own update from the sum and recover the other's.

**Menus:** Overview · Operate (by role) · How it works.

| Page | What you can do |
|---|---|
| **Overview → How banks combine** | An animated round, one animation per step, with small numbers you can check by hand: local sums → quality gate → Byzantine gates → X25519 pairwise keys → masking → secure aggregation (masks cancel) → Shamir recovery of a dropped bank → one shared tree. Local models are never averaged: each round's masked gradient histograms become the next tree, and 250 trees are the federated model |
| **Run federation** (operator) | The same 8 steps beside a real training run whose live values fill each step; pick an attacking bank and watch the gates exclude it |
| **Live transactions** | Real NFPC transactions of held-out accounts replayed: money out / in, bank, counterparty, action and why. Each bank sees only its own (enforced on the websocket) |
| **Fraud map** | NFPC accounts by Indian state from transaction GPS |
| **Scam simulator** | 24 scam chains from real held-out mule accounts, picked to show how FedShield catches them; guess the mule, scrub the timeline |
| **Supervisory view** (RBI) | Cross-bank rings as pseudonyms; send an advisory that reaches only the banks involved, shown on their triage desk |
| **How it works** | Training together, Data sources, Data processing, What it achieves (incl. the pooled-model comparison) |

Every page fits one screen: long pages are split into chapters (↑ ↓ to move), and the officer works the queue with `j` / `k`.

### 🧮 Feature store

Every feature is written once as a definition: family, plain meaning, formula and a machine spec (aggregate, rolling-window peak, daily, derived) over one canonical event table that both NFPC and AMLworld map onto. A compiler turns the definitions into DuckDB SQL for each bank's **offline store** (point-in-time, versioned, with a manifest and contract checks) and into per-event updates for the **online store** used in live scoring.

- 51 NFPC features are written as definitions; on 14,443 accounts **all 51 reproduce the production feature table exactly**, and the online store equals the offline store on every one.
- The **Feature store** page lists all 181 model features (plus AMLworld and BAF fields) by family, with formula, compiled SQL or the production code line, per-bank statistics, how well each separates mules, and its share of the model's attributions.
- The **Data processing** page plays each dataset's pipeline step by step with real counts: raw tables → joins → events → one row per account → leakage guard → banks → splits → training.

`fedshield/fstore/` · build with `python -m fedshield.fstore.build`.

### 🛰️ Outside intelligence

FedShield accepts outside lists a bank already has or can subscribe to: cyber-crime complaints, a payments-network mule list, telecom SIM-swap signals, device-fingerprint reuse and the bank's own deny-list. Each becomes one record (identifier kind, keyed HMAC digest, source, confidence, date) before it is matched, so raw identifiers never leave their owner. Each feed's weight is learned from how often analysts confirm its hits. The demo feeds are **simulated** (`fedshield/intel.py`); real ones need data agreements.

## 🧰 Tech stack

<p align="center">
  <img src="https://cdn.simpleicons.org/python" height="36" alt="Python" title="Python">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/numpy" height="36" alt="NumPy" title="NumPy">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/pandas" height="36" alt="pandas" title="pandas">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/numba" height="36" alt="Numba" title="Numba">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/scikitlearn" height="36" alt="scikit-learn" title="scikit-learn">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/duckdb" height="36" alt="DuckDB" title="DuckDB">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/apacheparquet" height="36" alt="Apache Parquet" title="Apache Parquet">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/fastapi" height="36" alt="FastAPI" title="FastAPI">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/redis" height="36" alt="Redis" title="Redis">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/apachekafka" height="36" alt="Kafka API (Redpanda)" title="Kafka API (Redpanda)">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/react" height="36" alt="React" title="React">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/typescript" height="36" alt="TypeScript" title="TypeScript">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/tailwindcss" height="36" alt="Tailwind CSS" title="Tailwind CSS">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/vite" height="36" alt="Vite" title="Vite">&nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/docker" height="36" alt="Docker" title="Docker">&nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/azure/azure-original.svg" height="36" alt="Microsoft Azure" title="Microsoft Azure">
</p>

| Layer | Code |
|---|---|
| Ingest and features | `fedshield/ingest/`, `fedshield/features/`: DuckDB out-of-core over ~400M transactions |
| Federation | `fedshield/fl/`: Numba histogram GBDT, secure aggregation, zCDP accountant, Byzantine gates, onboarding checks |
| Registry and intelligence | `fedshield/registry.py`, `fedshield/intel.py`: keyed HMAC digests (banks hold the key; production refuses a default), canonical identifiers, placeholder guard, learned feed trust |
| Operations | `fedshield/eval/calibration.py`, `experiments/bankops.py`, `experiments/monitor.py` |
| API and stream | `fedshield/api/` (FastAPI, role scopes, WebSockets), `fedshield/stream/` (Redis, Redpanda) |
| UI | `ui/`: React, TypeScript, Tailwind, Recharts, Cytoscape.js |

## 🚀 Run it

**Windows, one click:** double-click **`run.bat`**. It creates the Python environment, downloads the 147 MB NFPC model bundle ([v1.0.0](https://github.com/dharanikarthi/FedShieldtd/releases/tag/v1.0.0)) and the 89 MB FIH26 network data ([fih26-data-v1](https://github.com/dharanikarthi/FedShieldtd/releases/tag/fih26-data-v1)) if they are missing, builds the UI and opens http://127.0.0.1:8000. Requires Python 3.10+ and Node 18+.

**Any OS:**

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip
curl -LO https://github.com/dharanikarthi/FedShieldtd/releases/download/v1.0.0/fedshield_work.zip
unzip -o fedshield_work.zip                                              # creates work/ and results/
curl -LO https://github.com/dharanikarthi/FedShieldtd/releases/download/fih26-data-v1/fih26_serving.zip
unzip -o fih26_serving.zip                                               # FIH26 network tab: work/fih26, work/fih26_contract
cd ui && npm ci && npm run build && cd ..
.venv/bin/uvicorn fedshield.api.server:app --port 8000
```

<details>
<summary><b>Rebuild everything from the raw dataset</b> (≈ 2 h, ~3 GB RAM)</summary>

```bash
python -m fedshield.ingest.nfpc                                  # DuckDB ingest
python -m fedshield.features.nfpc_v2 && python -m fedshield.features.nfpc_v2 --merge
python -m fedshield.experiments.nfpc full                        # federation, gates, registry, seeds
python -m fedshield.experiments.leakage
python -m fedshield.experiments.trust                            # identifiers, polarity, quality gate
python -m fedshield.experiments.bankops                          # budget, calibration, drift
python -m fedshield.patterns.library full
python -m fedshield.experiments.demo_prep
python scripts/make_deploy_bundle.py                             # -> deploy/fedshield_work.zip
```

Set `FEDSHIELD_NFPC_DIR` to the raw dataset folder. `docker compose up --build` runs the full topology: three bank nodes that each mount only their own partition, the aggregator, Redis, Redpanda and the API.

</details>

### Data (not in this repo)

The competition data is licensed and is **not** in git. Download it from Kaggle (you need access to each dataset):

| Dataset | Kaggle | Used for |
|---|---|---|
| NFPC Phase-2 | `abhyudayrbih/rbih-nfpc-phase-2` | The NFPC demo (3 banks). The ready-made model bundle in the v1.0.0 release is enough to run the app |
| FIH26 D1 core banking + labels | `rupeshrbih/fih26-d1-core-banking` | FIH26 network, mule engine |
| FIH26 D3 digital context | `rupeshrbih/fih26-d3-digital-context` | Payment / session engine |
| FIH26 D4 lending and deposits | `rupeshrbih/fih26-d4-lending-deposits` | Loan engine |
| FIH26 D5 lite sample | `rupeshrbih/fih26-d5-lite-sample` | Quick test runs |

**FIH26 tab.** The ready-built FIH26 network (the five banks' scores, alert queues, models and network views from our final run)
is the [fih26-data-v1 release](https://github.com/dharanikarthi/FedShieldtd/releases/tag/fih26-data-v1); `run.bat` and the steps above fetch it, and the
login page then opens on the FIH26 tab. To rebuild it from the raw data instead, download D1, D3 and D4, run the pipeline in
[`fih26_pipeline/`](fih26_pipeline/README.md), then `python -m fedshield.fih26.prepare --contract <contract folder> --models <results folder> --today T5`
and `python -m fedshield.fih26.extras` (or set `FEDSHIELD_FIH26_CONTRACT` / `FEDSHIELD_FIH26_MODELS`). Without `work/fih26/` the login page shows the NFPC demo only.

### What else is in the repo

| Folder | Contents |
|---|---|
| [`fih26_pipeline/`](fih26_pipeline/README.md) | Code behind the FIH 2026 leaderboard files and the FedShield comparison; `dev_history/` keeps every development script, run script and run log |
| [`fih26_notebooks/`](fih26_notebooks) | The four FIH26 walkthrough notebooks (features and contract, pooled reference, local models, federated FedShield), with outputs and HTML copies |
| [`docs/fih26/`](docs/fih26) | Data analysis, learning guide, plans, figures |
| [`submission/`](submission) | Hackathon idea submission decks (contact details removed), the one-page PDF, and our NFPC Phase-2 submission file |
| [`demo_video/`](demo_video) | Backup recording of the app demo |

## ☁️ Deployment

**Live demo:** https://fedshield-demo.indiasouthcentral.cloudapp.azure.com (pick a role; demo sign-in is one click).

It runs on a single Azure VM (Standard_B2s, 2 vCPU / 4 GB) in India South Central. [`deploy_azure/cloud-init.yaml`](deploy_azure/cloud-init.yaml) does everything on first boot: it installs Docker, builds the app from this repository and the release bundle with [`hf/Dockerfile`](hf/Dockerfile), and serves it over HTTPS (Caddy with Let's Encrypt). To reproduce:

```bash
az group create -n fedshield-rg -l indiasouthcentral
az vm create -g fedshield-rg -n fedshield-vm --image Ubuntu2204 --size Standard_B2s   --custom-data deploy_azure/cloud-init.yaml --public-ip-sku Standard --public-ip-address-dns-name <your-label> --generate-ssh-keys
az vm open-port -g fedshield-rg -n fedshield-vm --port 80,443
```

Set `FQDN` in the script to your VM's DNS name. A fresh server starts with each bank's local model; sign in as the network operator and run one federation round to deploy the shared model. The same `hf/Dockerfile` also runs on any Docker host with at least 2 GB of RAM.

## ⚠️ Limits

- Member banks are partitions of one dataset; real banks differ more, which usually helps federation.
- What the aggregator does see (Gate-1 direction vectors, per-feature quantiles, Gate-2 probe models) is listed in [docs/SECURITY_DESIGN.md](docs/SECURITY_DESIGN.md). A bank that drops out mid-round is recovered from Shamir shares of its key held by the others.
- EFRM, AML, law-enforcement and the outside intelligence feeds are simulated; no public feed exists. Their coverage and false-hit rates are stated parameters.
- Explanations are path attributions (Saabas) with cover-weighted node expectations. They add up exactly to each score but are not Shapley values.
- Formal differential privacy costs a lot at this data size (AUC-PR 0.69 → 0.08–0.23 at ε 16–64). It is available but off by default.
- Tried and left off because they gave no reliable gain: graph PageRank and ring features, clean-cohort training, and retraining on analyst feedback.
- Demo sign-in uses fixed personas and HMAC tokens, not an identity provider.

## 📚 More

[Architecture](docs/ARCHITECTURE.md) · [Deployment](docs/DEPLOYMENT.md) · [Demo runbook](docs/DEMO_RUNBOOK.md) · [One-pager (PDF)](docs/FedShield_onepager_v2.pdf) · [Notebooks](notebooks/)

**Data and licence.** The model bundle is derived from the NFPC Phase-2 dataset, licensed CC BY-NC-SA 4.0, and is shared under the same licence. IBM AMLworld (CDLA-Sharing 1.0) and BAF (CC BY-NC-SA 4.0) are used through their adapters. Bank names in the demo are fictional; any resemblance to real institutions is unintended.

<img src="docs/assets/footer.svg" alt="" width="100%">
