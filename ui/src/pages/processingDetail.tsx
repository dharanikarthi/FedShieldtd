// What happens inside each data-processing step: how it works, a small before → after example, and the checks.
// Examples use the real column names; values are illustrative unless the step's counts say otherwise.
export type Detail = { how: string[]; example?: { cap: string; head: string[]; rows: (string | number)[][] }; checks?: string[] };

export const DETAIL: Record<string, Record<string, Detail>> = {
  nfpc: {
    raw: {
      how: ["Accounts, customers and the linkage table describe who holds each account.", "Two transaction tables arrive in hundreds of CSV parts: the core table and transactions_additional with extra fields (GPS, IP, sub-type).", "Labels exist only for 96,091 training accounts; the 64,062 test accounts have none, so they are not used."],
      checks: ["Row counts per table recorded (right)", "Licence CC BY-NC-SA 4.0: borrowed for this hackathon only"],
    },
    ingest: {
      how: ["Each core transaction is joined to its transactions_additional row on transaction id (1:1, so both have the same row count).", "Rows are written as Parquet shards by account range, so one account's history always sits in one shard.", "DuckDB then reads shards out of core: about 400 million rows on a laptop, never all in memory."],
      example: { cap: "Join on transaction id", head: ["txn_id", "amount", "channel", "+ lat/lon", "+ ip"], rows: [["T…9a1", "1,000.00", "UPD", "15.79, 78.08", "hashed"], ["T…9a2", "62.72", "END", "—", "hashed"]] },
      checks: ["Shard done-marker written last, so a half-written run is never read"],
    },
    events: {
      how: ["Every transaction is rewritten into one canonical event with 13 columns.", "Channel codes are grouped (UPC/UPD → UPI, IPM → IMPS, NTD → NEFT, ATW → ATM…).", "Counterparty ids are hashed; the same hash is used across banks so links can be matched without revealing ids."],
      example: { cap: "Raw transaction → canonical event", head: ["account", "ts", "amount", "is_credit", "channel", "counterparty"], rows: [["acct 42", "2023-08-31 11:29", 178.49, "false", "upi", "cp-3f9a"], ["acct 42", "2023-08-31 13:31", 1000.0, "false", "card", "cp-c0d1"]] },
      checks: ["Every feature in the feature store is written against these 13 columns only", "The same code builds AMLworld events, so features port across datasets"],
    },
    behaviour: {
      how: ["Events are grouped per account into 181 features in 13 families (volume, velocity, channel, counterparty, timing…).", "Rolling windows find each account's busiest hour, day and week.", "Pass-through measures how quickly money that comes in goes out again: the core mule signal."],
      example: { cap: "One account's events → one row", head: ["feature", "mule example", "genuine example"], rows: [["credits in busiest day", 38, 2], ["share of money out within 24h of in", "0.94", "0.12"], ["distinct counterparties", 211, 17], ["night-time share", "0.41", "0.06"]] },
      checks: ["Only events inside each account's own observation window are used", "Feature definitions and formulas listed in the Feature store"],
    },
    static: {
      how: ["The seven static tables are joined into one row per account.", "Dates become ages: account age, days since KYC, days between opening and first transaction.", "Derived flags: mobile number changed after opening, PIN mismatches, accounts held by the same customer."],
      example: { cap: "Master row (static part)", head: ["account", "age (days)", "days since KYC", "mobile changed", "accounts per customer"], rows: [["ACCT_000042", 412, 390, "yes", 3], ["ACCT_000043", 2210, 640, "no", 1]] },
      checks: ["One row per account (96,091), no duplicates after the joins"],
    },
    guard: {
      how: ["Some columns are only filled because an account was caught: freeze and unfreeze dates, status, mule flag date, alert reason, flagging branch.", "Using them would make the model look perfect in testing and useless in real life.", "13 columns are blocked by name (nfpc_master.py BLOCKED) and dropped before any feature is built: the leakage columns, two update dates the benchmark found to be injected leakage, and personal fields (name, address, phone)."],
      example: { cap: "Blocked vs kept", head: ["column", "decision", "why"], rows: [["freeze_date", "blocked", "set after detection"], ["account_status", "blocked", "'frozen' reveals the label"], ["mule_flag_date", "blocked", "is the label"], ["address_last_update_date", "blocked", "found to be injected leakage"], ["phone_number", "blocked", "personal data, not needed"], ["account open date", "kept", "known at opening"]] },
      checks: ["A separate as-of test (results/nfpc_leakage.json) recomputes transaction features from data before each mule's flag date only, to check the model does not rely on post-detection activity"],
    },
    labels: {
      how: ["Not every mule label is equally trustworthy.", "Mules flagged before any activity, or with no reason given, get a lower training weight; they are not dropped.", "Frozen accounts labelled 'legitimate' get weight 0.3, since they may be undetected mules."],
      example: { cap: "Training weight per label", head: ["case", "label", "weight"], rows: [["mule with alert reason and activity", 1, "1.0"], ["mule flagged before any transaction", 1, "lower"], ["frozen but labelled legitimate", 0, "0.3"], ["ordinary legitimate", 0, "1.0"]] },
      checks: ["Weights only affect training; test scores use the labels as given"],
    },
    banks: {
      how: ["NFPC is one bank's data, so three fictional member banks are made from it.", "Whole branch states are assigned to banks so each has its own region, customer mix and fraud rate (about 40 / 35 / 25% of accounts).", "From here on each bank computes features and trains on its own accounts only."],
      checks: ["No account is in two banks", "Mule rates differ by bank, as they would in reality (counts right)"],
    },
    split: {
      how: ["Inside every bank, accounts are split 70 / 10 / 20 into train, validation and test, keeping the mule share equal in each.", "The alert line (threshold) is picked on validation; every number shown is on test accounts no model has seen.", "The 536 test mules are the ones used in the Scam simulator."],
      example: { cap: "Per bank", head: ["part", "used for"], rows: [["train (70%)", "learning the trees"], ["validation (10%)", "choosing the alert line, early stopping"], ["test (20%)", "every reported number"]] },
    },
    train: {
      how: ["250 rounds; each round adds one tree of depth 6, built from masked histograms (see Training together).", "Two gates protect each round: a member whose update points away from the consensus of the others sits the round out, and at the start each member's small probe model is checked by the other banks on their own validation rows.", "Each bank also trains a local model on its own data alone, for comparison; a pooled model on all data is the benchmark."],
      example: { cap: "Results on the test accounts", head: ["model", "AUC-PR"], rows: [["each bank alone (mean)", "0.755"], ["FedShield (federated)", "0.779"], ["pooled data (all banks in one place)", "0.778"]] },
    },
  },
  aml: {
    raw: { how: ["IBM's synthetic AMLworld: 5 million transfers between about 500,000 accounts at about 30,000 banks.", "Each row: time, sender bank and account, receiver bank and account, amount and currency, payment format, and whether it is laundering."], checks: ["Synthetic data: the ground truth is known for every transfer"] },
    normalise: { how: ["All amounts converted to US dollars so currencies compare.", "Account and bank strings mapped to integer ids.", "Known laundering patterns (fan-in, fan-out, cycles, scatter-gather…) attached from the pattern file."], example: { cap: "One transfer", head: ["from", "to", "amount", "format"], rows: [["bank 70 / 8000EBD30", "bank 70 / 8000EBD30", "$3,697", "Reinvestment"], ["bank 11 / 80022A1E0", "bank 1120 / 8002C6D90", "$1,200", "Cheque"]] } },
    banks: { how: ["The ~30,000 bank ids are grouped into 5 members by a stable hash.", "A member sees a transfer only if one of its own accounts sends or receives it.", "98% of laundering transfers cross members: a good test of cross-bank detection."] },
    events: { how: ["Each transfer becomes two events: a debit for the sender's bank and a credit for the receiver's bank.", "This is the same canonical event shape as NFPC, so the same feature code runs unchanged."], example: { cap: "One transfer → two legs", head: ["member", "account", "direction", "amount"], rows: [["Bank-A", "80022A1E0", "debit", "$1,200"], ["Bank-D", "8002C6D90", "credit", "$1,200"]] } },
    behaviour: { how: ["32 features per account: money in and out, number of distinct senders (fan-in) and receivers (fan-out), how fast money is forwarded, night share, payment formats and currencies."] },
    registry: { how: ["A shared registry holds keyed hashes of accounts confirmed at any member.", "Each account gets features like 'sends to an account confirmed elsewhere' and 'same owner as an account confirmed at another bank'.", "Banks match hashes without seeing each other's ids."], checks: ["Only confirmed cases enter the registry; scores never do"] },
    chains: { how: ["Real laundering chains are traced from the pattern file; 281 cross three or more members.", "A chain counts as interrupted if any account in it is flagged before the last hop."], example: { cap: "Chains interrupted", head: ["setup", "share"], rows: [["each bank alone", "60%"], ["FedShield with registry", "81%"]] } },
  },
  baf: {
    raw: { how: ["Bank Account Fraud (NeurIPS 2022): one million synthetic account-opening applications with 31 fields and a fraud label.", "Fields include income, address history, device and session data, and how many applications came from the same details recently."] },
    clean: { how: ["BAF writes missing values as −1; the value is kept and a *_missing flag added, because missingness itself is a signal.", "Categories (employment, housing, source…) are one-hot encoded, giving 61 columns."], example: { cap: "Missing value handling", head: ["field", "raw", "→ value", "→ _missing"], rows: [["prev_address_months", -1, -1, 1], ["prev_address_months", 24, 24, 0]] } },
    banks: { how: ["BAF has no institution field, so members are formed from payment_type, since product mix differs by institution.", "The three members end up with different sizes and fraud rates (counts right)."] },
    time: { how: ["Following the BAF paper: train on months 0–4, validate on month 5, test on months 6–7.", "Testing on later months shows how the model copes as fraud changes over time."] },
    train: { how: ["Same federated GBDT as NFPC.", "Reported as recall at a 5% false-positive rate (the paper's metric).", "Fairness: the false-positive rate for applicants aged 50+ is compared with younger applicants."] },
  },
};
