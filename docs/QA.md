# Jury Q&A: 15 hard questions, 20-second answers

Numbers are from `results/*.json`; the app page that shows each one is in brackets.

**1. Banks already have in-house models. Why do they need FedShield?**
They keep them. FedShield sits beside them and adds what one bank cannot see: other banks' confirmed patterns and cross-bank links. Large banks gain little (+0.02 AUC-PR); a bank with few confirmed mules gains a lot: 25 mules → 0.42 alone vs 0.80 with the network. [Impact → Few confirmed mules]

**2. Federated vs centralised: which is better?**
Equal: 0.779 vs 0.778 on NFPC, 0.589 vs 0.588 on AMLworld. Centralised is not allowed across banks; federation gets its accuracy legally. [Evidence]

**3. If you hash the data, why not just pool it?**
Hashing hides identifiers, not behaviour. Amounts, times, balances and counterparties would still be pooled, and transaction patterns re-identify people. Under the DPDP Act that is still personal data.

**4. Doesn't the model itself leak data?**
It carries patterns, not rows. Secure aggregation hides each bank's summaries, the min-cell rule blocks tiny groups, and differential privacy is available but costly at this size. We report that cost openly. [Network health → Attacks & privacy]

**5. Your banks are slices of one dataset. Real banks differ.**
True. We tested three different splits (by state, size-skewed 60/30/10, by scam type): FedShield is ahead for 8 of 9 banks, by up to +0.026. The pilot measures real banks. [Impact → Banks that really differ]

**6. Isn't a central registry a honeypot?**
Cross-bank links now run by private set intersection between banks: no registry, no shared key. With 2+ shared rare counterparties, 83–92% of link alerts are real mules (base rate ~3%). [Impact → Cross-bank links]

**7. How much money does it save?**
On 536 held-out mules, money debited after FedShield's first alert was ₹154 cr vs ₹148 cr for each bank alone: about ₹1 lakh more per mule that a hold could have stopped. That's modest, and it's an upper bound. The ROI calculator scales it to a bank's size. [Impact → Money; ROI calculator]

**8. Does it catch mules earlier?**
Slightly: 180 days before the flag date, 50% vs 47% already flagged, and FedShield is first on 35 mules vs 21 the other way. [Impact → Caught earlier]

**9. Who runs the central part?**
A neutral operator such as RBIH or the national fraud platform. It sees only masked sums and verdicts, never data. Data, scoring and decisions stay at each bank. [Deployment & trust]

**10. What if a bank sends poisoned or broken data?**
Poisoning: two gates exclude it in the same round (0.698 → 0.776 with gates on). Broken feed: the quality gate stops it; a feed sent in paise instead of rupees sits the round out. Backwards labels: detected with AUC 0.03 against 0.97 as sent. [Simulation lab; Onboarding]

**11. How does a bank integrate?**
One container on its own infrastructure. It reads the bank's nightly extract in its own column names (one mapping file) and writes alerts with plain-language reasons. [docs/INTEGRATION.md]

**12. How do you use I4C complaints and enhanced due diligence (EDD)?**
I4C identifiers enter as a hashed outside feed and as candidate labels with lower confidence. EDD outcomes are the strongest labels: confirmed cases become training labels and registry entries, and cleared cases become hard negatives. [Intelligence sources]

**13. Isn't it unfair to some customers?**
We measure wrongful-hold rates by group (rural, PMJDY, gender, age) and report them. On BAF, older applicants get 2.6–3.6× more false flags in every model, ours included; we report it rather than hide it. [Network health → Fairness; Evidence → BAF]

**14. What's the business model?**
A neutral operator with tiered membership: co-ops ₹2 lakh, mid-size ₹15 lakh, large ₹40 lakh a year (proposed). Contribution credits reduce fees for banks whose data helps others most, measured by leave-one-bank-out. [ROI calculator; Impact → Who contributes]

**15. What's next?**
A 90-day shadow pilot with 2–3 co-operative banks: no customer action on our alerts alone, with targets set in advance. [docs/PILOT_PLAN.md]
