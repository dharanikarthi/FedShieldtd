"""Feature definitions: every feature is written ONCE, as data.

A definition carries its family, a plain-language meaning, the formula in maths, and a machine spec
that the compiler (fstore/compiler.py) turns into SQL for the offline store and into an incremental
update for the online store. The shared feature contract is generated from these definitions, so a
bank joining the network receives formulas, never anyone's data.

Spec kinds (all over the canonical event table, see fstore/events.py):
  aggregate   one value per account over all its events up to the as-of time
              agg in {count, sum, mean, median, std, max, min, count_distinct, share}
  peak        for every event, aggregate the account's events in the trailing `window`
              (including the current one), then keep the account's maximum: the busiest burst
  daily       aggregate per (account, day), then reduce over days
  derived     arithmetic over other features of the same account
Canonical columns usable in `value` / `where`: amount (signed), amt (absolute), is_credit,
channel (raw code), channel_group, counterparty, mcc, balance, device, ts, day, month.
"""
from dataclasses import asdict, dataclass, field

FAMILIES = {
    "volume": ("Volume and value", "How much money moves through the account, and how many payments"),
    "velocity": ("Velocity and bursts", "The busiest short windows: mules receive and send in bursts"),
    "counterparty": ("Counterparties", "Who the account deals with: many one-off parties is typical of collection accounts"),
    "flow": ("Money flow", "Whether money passes straight through instead of staying"),
    "channel": ("Payment channels", "Which rails the account uses: UPI, IMPS, NEFT, ATM, cash"),
    "timing": ("Timing and calendar", "When the account is active: nights, weekends, month edges"),
    "amount": ("Amount patterns", "Round amounts and amounts just under reporting limits"),
    "balance": ("Balance behaviour", "How low the balance runs: drained accounts are a mule signature"),
    "device": ("Device and location", "How many devices and places the account is used from"),
    "kyc": ("Account and KYC", "Static facts from onboarding: age of account, KYC, products, branch"),
    "network": ("Shared signals", "Hashed cross-bank registry and outside intelligence"),
}


@dataclass
class Feature:
    name: str
    family: str
    title: str
    meaning: str
    formula: str
    kind: str
    agg: str = ""
    value: str = ""
    where: str = ""
    window: str = ""
    expr: str = ""
    unit: str = ""
    requires: list = field(default_factory=list)
    datasets: list = field(default_factory=lambda: ["nfpc", "aml"])
    legacy: str = ""          # column in the production NFPC feature table this must reproduce

    def to_dict(self):
        return asdict(self)


def A(name, fam, title, meaning, formula, agg, value="", where="", unit="", req=(), ds=("nfpc", "aml"), legacy=None):
    return Feature(name, fam, title, meaning, formula, "aggregate", agg=agg, value=value, where=where, unit=unit,
                   requires=list(req), datasets=list(ds), legacy=name if legacy is None else legacy)


def P(name, fam, title, meaning, formula, agg, window, value="", where="", unit="", req=(), ds=("nfpc", "aml")):
    return Feature(name, fam, title, meaning, formula, "peak", agg=agg, value=value, where=where, window=window,
                   unit=unit, requires=list(req), datasets=list(ds), legacy=name)


def D(name, fam, title, meaning, formula, expr, unit="ratio", ds=("nfpc", "aml")):
    return Feature(name, fam, title, meaning, formula, "derived", expr=expr, unit=unit, datasets=list(ds), legacy=name)


NFPC = ("nfpc",)
FEATURES = [
    # ---------------------------------------------------------------- volume
    A("n_txn", "volume", "Transactions", "Number of transactions", "N = |T_a|", "count", unit="count"),
    A("n_credit", "volume", "Credits", "Number of incoming payments", "|{t ∈ T_a : credit}|", "count", where="is_credit", unit="count"),
    A("n_debit", "volume", "Debits", "Number of outgoing payments", "|{t ∈ T_a : debit}|", "count", where="NOT is_credit", unit="count"),
    A("sum_credit", "volume", "Money in", "Total value received", "Σ_{credit} |amount|", "sum", "amt", "is_credit", "INR"),
    A("sum_debit", "volume", "Money out", "Total value sent", "Σ_{debit} |amount|", "sum", "amt", "NOT is_credit", "INR"),
    A("mean_amt", "volume", "Average payment", "Mean payment size", "mean(|amount|)", "mean", "amt", unit="INR"),
    A("median_amt", "volume", "Median payment", "Median payment size", "median(|amount|)", "median", "amt", unit="INR"),
    A("std_amt", "volume", "Payment spread", "Standard deviation of payment size", "sd(|amount|)", "std", "amt", unit="INR"),
    A("max_amt", "volume", "Largest payment", "Largest single payment", "max(|amount|)", "max", "amt", unit="INR"),
    A("n_reversal", "volume", "Reversals", "Transactions with a negative amount (reversals)", "|{t : amount < 0}|", "count", where="amount < 0", unit="count", ds=NFPC),
    A("active_days", "volume", "Active days", "Distinct days with any activity", "|{day(t)}|", "count_distinct", "day", unit="days"),
    A("active_months", "volume", "Active months", "Distinct months with any activity", "|{month(t)}|", "count_distinct", "month", unit="months"),
    # ---------------------------------------------------------------- velocity
    P("mh_max_txn_1h", "velocity", "Busiest hour", "Most transactions in any 1-hour window", "max_t |{u : t−1h ≤ u ≤ t}|", "count", "1 HOUR", unit="count"),
    P("mh_max_txn_12h", "velocity", "Busiest 12 hours", "Most transactions in any 12-hour window", "max_t |{u : t−12h ≤ u ≤ t}|", "count", "12 HOUR", unit="count"),
    P("mh_max_txn_1d", "velocity", "Busiest day (rolling)", "Most transactions in any 24-hour window", "max_t |{u : t−1d ≤ u ≤ t}|", "count", "1 DAY", unit="count"),
    P("mh_max_txn_7d", "velocity", "Busiest week (rolling)", "Most transactions in any 7-day window", "max_t |{u : t−7d ≤ u ≤ t}|", "count", "7 DAY", unit="count"),
    P("mh_max_credit_amt_1h", "velocity", "Largest inflow in an hour", "Most money received within any 1 hour", "max_t Σ_{credit, t−1h..t} |amount|", "sum", "1 HOUR", "amt", "is_credit", "INR"),
    P("mh_max_credit_amt_1d", "velocity", "Largest inflow in a day", "Most money received within any 24 hours", "max_t Σ_{credit, t−1d..t} |amount|", "sum", "1 DAY", "amt", "is_credit", "INR"),
    P("mh_max_credit_amt_7d", "velocity", "Largest inflow in a week", "Most money received within any 7 days", "max_t Σ_{credit, t−7d..t} |amount|", "sum", "7 DAY", "amt", "is_credit", "INR"),
    P("mh_max_debit_amt_1d", "velocity", "Largest outflow in a day", "Most money sent within any 24 hours", "max_t Σ_{debit, t−1d..t} |amount|", "sum", "1 DAY", "amt", "NOT is_credit", "INR"),
    P("mh_max_debit_amt_7d", "velocity", "Largest outflow in a week", "Most money sent within any 7 days", "max_t Σ_{debit, t−7d..t} |amount|", "sum", "7 DAY", "amt", "NOT is_credit", "INR"),
    Feature("max_txn_day", "velocity", "Busiest calendar day", "Most transactions on one calendar day", "max_d |{t : day(t) = d}|",
            "daily", agg="max_count", unit="count", legacy="max_txn_day"),
    # ---------------------------------------------------------------- counterparty
    A("n_cp", "counterparty", "Counterparties", "Distinct parties transacted with", "|{cp(t)}|", "count_distinct", "counterparty", unit="count"),
    A("n_cp_in", "counterparty", "Payers", "Distinct parties that sent money in", "|{cp(t) : credit}|", "count_distinct", "counterparty", "is_credit", "count"),
    A("n_cp_out", "counterparty", "Beneficiaries", "Distinct parties money was sent to", "|{cp(t) : debit}|", "count_distinct", "counterparty", "NOT is_credit", "count"),
    D("fan_in_out_ratio", "counterparty", "Fan-in vs fan-out", "Payers per beneficiary: many-to-one collection", "n_cp_in / max(n_cp_out, 1)", "n_cp_in / greatest(n_cp_out, 1)"),
    D("txn_per_cp", "counterparty", "Payments per counterparty", "Low values mean many one-off parties", "n_txn / max(n_cp, 1)", "n_txn / greatest(n_cp, 1)"),
    # ---------------------------------------------------------------- flow
    D("passthrough_ratio", "flow", "Pass-through", "How much of the money in also went out (1 = everything)", "min(in, out) / max(in, out, 1)",
      "least(sum_credit, sum_debit) / greatest(sum_credit, sum_debit, 1)"),
    D("credit_debit_ratio", "flow", "Out vs in", "Money sent per rupee received", "sum_debit / max(sum_credit, 1)", "sum_debit / greatest(sum_credit, 1)"),
    # ---------------------------------------------------------------- channel
    A("ch_upi_credit", "channel", "UPI credits share", "Share of transactions that are UPI credits", "mean[channel = UPI-credit]", "share", where="channel = 'UPC'", unit="share", ds=NFPC),
    A("ch_upi_debit", "channel", "UPI debits share", "Share of transactions that are UPI debits", "mean[channel = UPI-debit]", "share", where="channel = 'UPD'", unit="share", ds=NFPC),
    A("ch_imps", "channel", "IMPS share", "Share of transactions over IMPS", "mean[channel = IMPS]", "share", where="channel_group = 'imps'", unit="share", ds=NFPC),
    A("ch_neft", "channel", "NEFT share", "Share of transactions over NEFT", "mean[channel = NEFT]", "share", where="channel_group = 'neft'", unit="share", ds=NFPC),
    A("ch_atm_wd", "channel", "ATM withdrawals share", "Share of transactions that are ATM withdrawals", "mean[channel = ATM withdrawal]", "share", where="channel = 'ATW'", unit="share", ds=NFPC),
    A("ch_cash_dep", "channel", "Cash deposits share", "Share of transactions that are cash deposits", "mean[channel ∈ cash deposit]", "share", where="channel_group = 'cash'", unit="share", ds=NFPC),
    A("n_channels", "channel", "Channels used", "Distinct payment channels used", "|{channel(t)}|", "count_distinct", "channel", unit="count", ds=NFPC),
    P("mh_max_upi_7d", "channel", "UPI burst (7 days)", "Most UPI payments in any 7-day window", "max_t |{u ∈ UPI : t−7d ≤ u ≤ t}|", "count", "7 DAY", where="channel_group = 'upi'", unit="count", ds=NFPC),
    P("mh_max_atm_7d", "channel", "ATM burst (7 days)", "Most ATM transactions in any 7-day window", "max_t |{u ∈ ATM : t−7d ≤ u ≤ t}|", "count", "7 DAY", where="is_atm", unit="count", ds=NFPC),
    # ---------------------------------------------------------------- timing
    A("night_share", "timing", "Night activity", "Share of transactions between 23:00 and 05:00", "mean[hour ∈ [23, 5)]", "share", where="hour(ts) >= 23 OR hour(ts) < 5", unit="share"),
    A("weekend_share", "timing", "Weekend activity", "Share of transactions on Saturday or Sunday", "mean[weekday ∈ {Sat, Sun}]", "share", where="dayofweek(ts) IN (0, 6)", unit="share"),
    A("month_edge_share", "timing", "Month-edge activity", "Share of transactions on days 25–5 (around salary time)", "mean[day ≥ 25 ∨ day ≤ 5]", "share", where="day(ts) >= 25 OR day(ts) <= 5", unit="share"),
    # ---------------------------------------------------------------- amount
    A("round_1k_share", "amount", "Round thousands", "Share of payments that are exact multiples of ₹1,000", "mean[|a| ≥ 1000 ∧ |a| mod 1000 = 0]", "share", where="amt >= 1000 AND amt % 1000 = 0", unit="share"),
    A("round_5k_share", "amount", "Round five-thousands", "Share of payments that are exact multiples of ₹5,000", "mean[|a| ≥ 5000 ∧ |a| mod 5000 = 0]", "share", where="amt >= 5000 AND amt % 5000 = 0", unit="share"),
    A("n_struct_50k", "amount", "Just under ₹50k", "Payments between ₹45,000 and ₹50,000 (structuring below the PAN limit)", "|{t : 45k ≤ |a| < 50k}|", "count", where="amt >= 45000 AND amt < 50000", unit="count"),
    A("n_struct_10k", "amount", "Just under ₹10k", "Payments between ₹9,000 and ₹10,000", "|{t : 9k ≤ |a| < 10k}|", "count", where="amt >= 9000 AND amt < 10000", unit="count"),
    # ---------------------------------------------------------------- balance
    A("bal_min", "balance", "Lowest balance", "Lowest balance after any transaction", "min(balance)", "min", "balance", unit="INR", req=("balance",), ds=NFPC),
    A("bal_mean", "balance", "Average balance", "Mean balance after transactions", "mean(balance)", "mean", "balance", unit="INR", req=("balance",), ds=NFPC),
    A("bal_max", "balance", "Highest balance", "Highest balance after any transaction", "max(balance)", "max", "balance", unit="INR", req=("balance",), ds=NFPC),
    A("near_zero_bal_share", "balance", "Near-zero balance", "Share of transactions leaving the balance under ₹1,000", "mean[|balance| < 1000 | balance known]", "share_known", "balance", "abs(balance) < 1000", "share", req=("balance",), ds=NFPC),
    # ---------------------------------------------------------------- device / misc
    A("n_ip", "device", "Devices / IPs", "Distinct IP addresses the account was used from", "|{ip(t)}|", "count_distinct", "device", unit="count", req=("device",), ds=NFPC),
    A("n_mcc", "device", "Merchant categories", "Distinct merchant categories paid", "|{mcc(t)}|", "count_distinct", "mcc", unit="count", req=("mcc",), ds=NFPC),
]
BY_NAME = {f.name: f for f in FEATURES}


def for_dataset(ds):
    return [f for f in FEATURES if ds in f.datasets]
