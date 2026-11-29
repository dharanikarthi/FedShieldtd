# Security design: from prototype to production

## What the prototype already does
- **Secure aggregation (pairwise masks).** Each bank adds masks that cancel only in the sum; the aggregator decodes the total, never one bank's histogram.
- **Min-cell rule.** No released histogram cell may describe fewer than k accounts.
- **Byzantine gates.** A peer-quality probe and a gradient-direction check exclude a poisoned bank.
- **Keyed identifiers.** Registry and outside-feed matching use HMAC-SHA256 with a key held by the member banks; production refuses to start without one.
- **Private set intersection.** Two banks find shared counterparties without a registry and without revealing the rest of their lists (`fedshield/psi.py`).
- **Role scopes on the server.** A bank token asking for another bank's account gets 403.

## Gaps and the production design

| Gap | Production design |
|---|---|
| The aggregator holds the mask seeds; a compromised aggregator colluding with one bank could unmask another | **Threshold secure aggregation** (Bonawitz et al., 2017): each bank secret-shares its mask seed with the others (Shamir, threshold t of n). The aggregator can reconstruct a dropped bank's mask only with t banks' help and never sees a seed alone. |
| A bank dropping out mid-round stalls the round | Same protocol: surviving banks reveal shares for the dropped bank's pairwise masks, so the sum still decodes. |
| One registry key for all members | **Key rotation** every quarter: a new key is agreed by the members (threshold key generation); digests are re-published under the new key; old digests expire. Lookups are rate-limited per bank and logged. |
| The operator could probe the registry with guessed identifiers | Registry runs as **PSI between banks** for high-sensitivity lists; the central registry keeps only low-sensitivity, rate-limited lookups. |
| Model leakage (membership inference) | Min-cell rule and minimum leaf weight by default; **differential privacy** available per bank (accuracy cost reported on the Network health page). |
| Transport | mTLS between nodes and aggregator, certificates issued by the operator's CA, pinned per bank. |
| Audit | Every round, gate decision, registry lookup and officer action is logged append-only; the supervisor sees pseudonymised trails. |

## Threat model summary
Protected: the aggregator reading one bank's statistics; a poisoned bank; registry enumeration by the operator.
Mitigated: inference from small cells; registry lookups of competitors' customers.
Partial: membership inference (DP available, off by default).
Not covered in the prototype: aggregator–bank collusion (threshold secure aggregation above).
