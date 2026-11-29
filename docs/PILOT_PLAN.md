# Shadow-mode pilot: 90 days, 2–3 co-operative banks

## Why co-operative banks first
- They have the fewest confirmed mules, so they gain the most: in our label-scarcity test a bank with 25 confirmed mules goes from AUC-PR 0.40–0.43 alone to 0.80 with the network.
- Mule accounts are often opened where onboarding checks are weakest.
- A co-op federation (state or district level) gives one contracting counterparty for several banks.

## Set-up (weeks 0–3)
| Step | Who | Output |
|---|---|---|
| Data-sharing and processing agreement (no customer data leaves any bank; only masked summaries and verdicts) | Operator + each bank's legal and compliance | Signed agreement, DPDP Act purpose statement |
| Install the bank node on bank infrastructure (one VM, 4 vCPU, 16 GB) | Bank IT + FedShield | Node running, mTLS to the aggregator |
| Map the nightly extract (`mapping.json`) | Bank IT | Contract checks pass |
| Onboarding checks: contract, quality gate, label check | Node | Verdicts on the Onboarding page |

## Shadow run (weeks 4–12)
- Nightly scoring; alerts go to a separate queue. **No customer action is taken on FedShield alerts alone.**
- Analysts review a fixed sample (e.g. top 50 alerts a week) and record confirm / clear after enhanced due diligence.
- Weekly federation round; link alerts by private set intersection between the pilot banks.

## Success metrics (decided before the pilot starts)
| Metric | Target |
|---|---|
| Extra confirmed mules found that the bank's existing system did not alert on | ≥ 10% more than baseline |
| Precision of the top-50 weekly alerts | ≥ 40% |
| Days earlier than the existing system, on mules both find | median ≥ 7 days |
| Wrongful-hold rate gap between customer groups (rural, PMJDY, age) | ≤ 1.25× |
| Data incidents | zero |

## Exit criteria
- **Go:** targets met; move to live alerts with graduated responses (monitor → cooling-off → limit → hold).
- **Extend:** metrics trending but under-powered; extend 60 days with one more bank.
- **Stop:** precision under 20% or any data incident.

## Ask
Introductions to 2–3 co-operative banks through RBIH, a neutral operator for the aggregator, and review of the DPDP and RBI outsourcing position.
