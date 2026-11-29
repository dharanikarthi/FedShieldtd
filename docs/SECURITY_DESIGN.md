# Security design: from prototype to production

## What the prototype already does
- **Secure aggregation (pairwise masks).** Each pair of banks agrees a secret by X25519 key exchange; masks are SHAKE-256 of that secret and the query counter, over all 64 bits. The aggregator holds only public keys and decodes only the total. (Before 29 Nov 2026 the mask seeds were derived from public values, so an aggregator could have recomputed them; fixed, with a regression test.)
- **Min-cell rule.** No released histogram cell may describe fewer than k accounts.
- **Byzantine gates.** A peer-quality probe and a gradient-direction check exclude a poisoned bank.
- **Keyed identifiers.** Registry and outside-feed matching use HMAC-SHA256 with a key held by the member banks; production refuses to start without one.
- **Private set intersection.** Two banks find shared counterparties without a registry and without revealing the rest of their lists (`fedshield/psi.py`).
- **Role scopes on the server.** A bank token asking for another bank's account gets 403.

## What the aggregator does see (disclosed)
| Signal | When | What it reveals |
|---|---|---|
| Gate-1 direction vector, unmasked | every tree | which features move a bank's gradients; no accounts |
| Per-feature quantiles (64 cut-points) | once per run, for shared bins | the rough distribution of each feature at that bank |
| Gate-2 probe model | once per run, scored by peers | a small model trained on the bank's data (membership-inference risk as for any model) |
| Validation metric | every few trees | one number |

Production options: compute shared bins with a secure quantile protocol or fixed contract-defined edges; send Gate-1 directions under secure aggregation and compare them with a masked cosine test.

## Gaps and the production design

| Gap | Production design |
|---|---|
| A bank that drops out mid-round | **Implemented:** at set-up each bank Shamir-shares its X25519 key with the others (majority threshold), each share encrypted with the pairwise secret. If a bank stops responding, t survivors reveal their shares of that bank's key only; the aggregator removes its leftover masks and the sum decodes (`fl/privacy.py`, `fl/service.py`, test `test_secure_aggregation_survives_a_dropout`). Not yet: the second "self-mask" that stops a late-arriving vector from being unmasked; a dropped bank's late vector is therefore refused. |
| Pairwise masks grow as O(n²) with the number of banks | Mask only with O(log n) neighbours on a random graph (Bell et al., 2020); fine at tens of banks, needed at hundreds. |
| One registry key for all members | **Key rotation** every quarter: a new key is agreed by the members (threshold key generation); digests are re-published under the new key; old digests expire. Lookups are rate-limited per bank and logged. |
| The operator could probe the registry with guessed identifiers | Registry runs as **PSI between banks** for high-sensitivity lists; the central registry keeps only low-sensitivity, rate-limited lookups. |
| Model leakage (membership inference) | Min-cell rule and minimum leaf weight by default; **differential privacy** available per bank (accuracy cost reported on the Network health page). |
| Transport | mTLS between nodes and aggregator, certificates issued by the operator's CA, pinned per bank. |
| Audit | Every round, gate decision, registry lookup and officer action is logged append-only; the supervisor sees pseudonymised trails. |

## Threat model summary
Protected: the aggregator reading one bank's statistics; a poisoned bank; registry enumeration by the operator.
Mitigated: inference from small cells; registry lookups of competitors' customers.
Partial: membership inference (DP available, off by default).
Not covered in the prototype: collusion of a majority of banks with the aggregator (it could rebuild a key), and late-arrival protection (self-masks).
