# Getting a bank on record before 4 December

Goal: one email or signed note from a co-operative bank, an RRB, or a fraud/risk mentor saying they would
consider a shadow pilot. Even "interested, let's talk after the hackathon" is worth showing on the ask slide.

## Who to ask (in order)
1. **Mentors at the boot camp** (RBIH, Perfios, ICICI, Manipal Capital): ask in person, then confirm by email the same day.
2. **Co-operative banks in Dakshina Kannada / Udupi**: the hackathon's theme is the region's banking legacy; a local co-op is the natural first pilot.
3. **Your college's banking contacts**: alumni in fraud, risk or IT at any bank.
4. **A state or district co-operative bank federation**: one agreement covers many banks.

## Email (copy, fill the brackets, send from your own address)

**Subject:** 90-day shadow pilot: cross-bank mule detection without sharing customer data

Dear [Name],

We are [Dharani K and Thanushrie Satishkumar], finalists in the St Aloysius × RBIH FinTech Innovation
Hackathon 2026 (Track 1). We built FedShield, which lets banks detect mule accounts together without any
customer data leaving any bank.

On RBIH's NFPC dataset (96,091 accounts, 372 million transactions), a bank with only 25 confirmed mule
accounts goes from 0.42 to 0.80 detection quality by joining the network. That's the situation most
co-operative banks are in. Nothing is pooled: each bank shares only encrypted training summaries.

We'd like to propose a 90-day **shadow pilot**: FedShield scores accounts overnight next to your existing
system, no customer action is taken on our alerts, and we measure together whether it finds mules your
system doesn't. Setup is one server inside the bank and a nightly data extract.

Would you be open to a 20-minute call [date range]? Live demo: https://fedshield-demo.indiasouthcentral.cloudapp.azure.com
Plan: https://github.com/dharanikarthi/FedShieldtd/blob/main/docs/PILOT_PLAN.md

Regards,
[Name] · [College] · [Phone]

## One-page letter of intent (non-binding)

> **[Bank / organisation letterhead]**
>
> Date: [__]
>
> To: The FedShield team ([names], [college])
>
> We have reviewed FedShield, a federated system for detecting money-mule accounts across banks without
> sharing customer data. We are interested in evaluating it in a **non-binding, 90-day shadow pilot**,
> subject to:
>
> 1. our internal information-security, legal and compliance approval;
> 2. a data-processing agreement under which no customer data leaves our infrastructure;
> 3. no customer action being taken on FedShield alerts during the pilot.
>
> This letter expresses interest only and creates no financial or legal obligation.
>
> Name: [__] · Designation: [__] · Signature: [__]

## On the day
- If you get a "yes", put the organisation's name on the ask slide ("In discussion with: …") only with
  their written permission.
- Never claim a pilot partner you don't have in writing.
