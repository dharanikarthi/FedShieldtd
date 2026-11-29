<div align="center">

<img src="docs/assets/header.svg" alt="FedShield: banks learn together, customer data stays home" width="100%">

<p>
  <img alt="AUC-PR" src="https://img.shields.io/badge/AUC--PR-0.779-2ea44f?style=flat-square">
  <img alt="Pooled" src="https://img.shields.io/badge/pooled%20data-0.778-1f6feb?style=flat-square">
  <img alt="Rows shared" src="https://img.shields.io/badge/customer%20rows%20shared-0-8250df?style=flat-square">
  <img alt="Datasets" src="https://img.shields.io/badge/datasets-NFPC%20·%20AMLworld%20·%20BAF-orange?style=flat-square">
  <img alt="Tests" src="https://img.shields.io/badge/tests-11%20passing-2ea44f?style=flat-square">
</p>

<b><a href="https://fedshield-demo.indiasouthcentral.cloudapp.azure.com">▶ Live demo</a></b> · <b><a href="video/FedShield_explainer.mp4">🎬 3-min explainer video</a></b> · <a href="docs/guide.html">Page guide</a> · <a href="#-results">Results</a> · <a href="#-how-it-works">How it works</a> · <a href="#-the-product">Product</a> · <a href="#-run-it">Run it</a> · <a href="#%EF%B8%8F-deployment">Deploy</a> · <a href="#-limits">Limits</a>

</div>

> [!NOTE]
> **About our Stage-1 numbers.** Our Stage-1 write-up and its prototype repo ([dharanikarthi/fedshield](https://github.com/dharanikarthi/fedshield)) reported AUPRC 0.527 federated vs 0.542 pooled. Those numbers did not reproduce: re-running that notebook gave 0.282. We rebuilt FedShield from scratch here, ran a leakage audit, and now report only numbers that regenerate from code: **0.779 federated vs 0.778 pooled vs 0.755 per bank**. This repository supersedes the Stage-1 one; the old notebook is kept unchanged in [`notebooks/archive/stage1_poc.ipynb`](notebooks/archive/stage1_poc.ipynb), and the rebuild is logged in [docs/SESSION_LOG.md](docs/SESSION_LOG.md).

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
| **Aster Bank** · **Banyan Bank** · **Cedar Co-operative Bank** (fraud risk officers) | One-screen triage desk (queue, evidence tabs, decision rail), calibrated probability, *why flagged* breakdown, money-flow graph, outside-intelligence hits, live scoring, STR draft | Any other bank's accounts. The **Privacy probe** asks for one and gets a 403 |
| **Network operator** | Live federated training, gates, privacy ledger, network health | Any account or label |
| **RBI supervisory desk** | Pseudonymised cross-bank clusters, pattern library, audit trail | Raw customer data or identities |

Why three banks? Three is the smallest network where secure aggregation protects each member: with two, either bank could subtract its own update from the sum and recover the other's.

**Interactive pages:**

| Page | What you can do |
|---|---|
| **Scam simulator** | Follow one scam across three banks: cashed out at minute 47 alone, frozen at minute 6 with FedShield |
| **Simulation lab** | Step through three real experiment replays: a bank turns malicious, a scam wave hits, a bank joins with mis-coded labels |
| **How it works** | Animated federated training, replayed from a real run |
| **Data sources** | Follow each dataset through its adapter into the federation, with its results |
| **Intelligence sources** | See connected outside feeds, their learned trust, what leaves the bank each round; banks hash and add their own deny-list |
| **Evidence · Deployment & trust** | Every metric, stress test, threat model and limit |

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

**Windows, one click:** double-click **`run.bat`**. It creates the Python environment, downloads the 147 MB model bundle from the [v1.0.0 release](https://github.com/dharanikarthi/FedShieldtd/releases/tag/v1.0.0) if it is missing, builds the UI and opens http://127.0.0.1:8000. Requires Python 3.10+ and Node 18+.

**Any OS:**

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip
curl -LO https://github.com/dharanikarthi/FedShieldtd/releases/download/v1.0.0/fedshield_work.zip
unzip -o fedshield_work.zip                                              # creates work/ and results/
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
- The Stage-1 prototype's figures (AUPRC 0.527 / 0.542) did not reproduce; FedShield was rebuilt and every number here regenerates from code ([docs/SESSION_LOG.md](docs/SESSION_LOG.md)).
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
