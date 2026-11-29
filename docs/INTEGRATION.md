# Integrating the FedShield bank node

The bank node runs inside the bank, next to its existing fraud stack. Nothing it reads leaves the bank.

```
 core banking / switch ──nightly extract──▶ ┌─────────────── bank node ───────────────┐
 (CBS, UPI switch, EFRM)                      │ map columns → canonical events          │
                                              │ feature store (shared definitions)      │──alerts.csv / API──▶ case management / EFRM
                                              │ contract + quality checks               │
 analyst decisions ◀─────────────────────────│ score with the network model             │
                                              │ local training round (masked summaries) │──masked histograms──▶ neutral aggregator
                                              └─────────────────────────────────────────┘
```

## 1. Install

```bash
docker build -f docker/bank-node.Dockerfile -t fedshield-node .
docker run --rm -v /secure/extracts:/data fedshield-node run \
    --transactions /data/transactions.csv --mapping /data/mapping.json --out /data/alerts.csv
```
Without Docker: `pip install -r requirements.txt`, then `python -m fedshield.node …`.

## 2. Map your columns once

The node accepts the bank's own extract layout. `mapping.json` names which column is which; a value can
be a SQL expression.

```json
{ "account": "ACCT_NO", "ts": "TXN_DATETIME", "amount": "TXN_AMT", "is_credit": "DR_CR = 'C'",
  "channel": "CHANNEL_CD", "counterparty": "BENEF_ID", "mcc": "MCC", "balance": "CLOSING_BAL", "device": "IP_HASH" }
```
Only `account`, `ts`, `amount`, `is_credit` are required. Features whose inputs are missing are left empty,
and the contract report says which.

## 3. Nightly run

`run` computes the shared feature definitions (`fedshield/fstore/specs.py`), checks them against the
feature contract, scores every account and writes:

| File | Contents |
|---|---|
| `alerts.csv` | account, score, alert flag, the top three reasons in plain language |
| `alerts.report.json` | counts only: accounts scored, alerts, contract checks, model version |

Try it on a realistic sample:
```bash
python -m fedshield.node sample --bank Bank-C --n 300 --out work/node_sample
python -m fedshield.node run --transactions work/node_sample/transactions.csv \
    --mapping work/node_sample/mapping.json --out work/node_sample/alerts.csv
```

## 4. Connect to existing systems

| System | How |
|---|---|
| EFRM / transaction monitoring | Import `alerts.csv` as an external risk score, or call the node's scoring function from the rule engine |
| AML / case management | Alerts become cases; analyst outcomes (confirmed / cleared after enhanced due diligence) are written back to the node as labels |
| Consortium registry / outside feeds | Identifiers are canonicalised and HMAC-hashed inside the node before matching |
| FIU-IND | The triage desk drafts the STR from the alert's grounds |

## 5. What crosses the bank boundary

Masked gradient histograms during training rounds, one validation number per round, the contract report
(pass/fail per check) and keyed digests for registry matching. Never rows, balances, identities or labels.

## 6. Onboarding sequence

Feature contract → data-quality gate → label check (catches backwards-coded labels) → shadow mode
(scores, no actions) → go live. The **Onboarding** page in the app walks through a real run.
