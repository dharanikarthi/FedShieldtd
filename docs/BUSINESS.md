# Business model and go-to-market

## Who pays, who runs it
| Role | Who | Why they take part |
|---|---|---|
| Operator (aggregator, registry, release process) | A neutral body: RBIH or the national fraud-intelligence platform | Public good, systemic view of mule networks |
| Members | Banks, small finance banks, co-operative banks, RRBs, payment banks | Network-level detection without sharing data |
| Integration partners | Fraud-platform vendors (EFRM, AML, case management) | The bank node plugs into what banks already run |
| Supervisor | RBI | Pseudonymised view of cross-bank mule clusters |

## Proposed pricing (annual membership, to be validated in the pilot)
| Tier | Fee | Rationale |
|---|---|---|
| Co-operative bank / RRB | ₹2 lakh | Subsidised: they gain the most and their data adds new patterns |
| Small finance / mid-size bank | ₹15 lakh | |
| Large public or private bank | ₹40 lakh | |

**Contribution credits.** Each quarter the operator re-runs a leave-one-bank-out test: how much worse would
the others score without this bank's data? Fees fall in proportion to each bank's share of that lift
(Impact page → "Who contributes what"). Banks whose data teaches the network most pay least.

## Value to a bank
The **ROI calculator** page turns measured results into an estimate for a bank's size: extra mules caught
(from the label-scarcity curve) and outflow that a hold at the first alert could stop (from the
early-detection test). These are estimates from one dataset; the pilot measures them on the bank's own data.

## Go-to-market
1. **Pilot** with 2–3 co-operative banks under RBIH (docs/PILOT_PLAN.md).
2. **Co-op federations** as the first membership channel: one agreement, many banks.
3. **Vendor integrations** so larger banks adopt through their existing fraud platform.
4. **National platform**: the operator role moves to the national fraud-intelligence infrastructure.

## Costs to run (measured)
Training upload per bank does not grow with network size (masked histograms); a full model trains in
minutes on a laptop-class machine; the live demo runs on one 2 vCPU / 4 GB VM.
