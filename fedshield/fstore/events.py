"""Canonical event table: one row per (account, transaction leg), the same shape for every dataset.

    account, ts, amount (signed), amt (abs), is_credit, channel, channel_group, is_atm,
    counterparty, mcc, balance, device, day, month

Each dataset contributes ONE mapping from its raw columns. Feature definitions are written against
this table only, so the same formula runs on NFPC and AMLworld (BAF has no transactions; its
application fields are catalogued as-is).
"""
from fedshield.config import WORK

CHANNEL_GROUP = """CASE
  WHEN channel IN ('UPC','UPD') THEN 'upi' WHEN channel = 'IPM' THEN 'imps' WHEN channel = 'NTD' THEN 'neft'
  WHEN channel = 'ATW' THEN 'atm' WHEN channel IN ('CSD','OCD') THEN 'cash' WHEN channel = 'END' THEN 'pos'
  WHEN channel = 'CHQ' THEN 'cheque' WHEN channel IN ('FTD','FTC') THEN 'transfer' WHEN channel = 'P2A' THEN 'p2a'
  ELSE 'other' END"""

SOURCES = {
    "nfpc": {
        "raw": "NFPC transactions + transactions_additional, joined on transaction id (fedshield/ingest/nfpc.py)",
        "mapping": {"account": "acct", "ts": "ts", "amount": "amount", "is_credit": "is_credit", "channel": "channel",
                    "counterparty": "cp", "mcc": "mcc", "balance": "bal", "device": "ip"},
        "has": {"balance", "device", "mcc", "channel"},
    },
    "aml": {
        "raw": "AMLworld HI-Small transactions; each transfer becomes a debit leg (sender) and a credit leg (receiver)",
        "mapping": {"account": "src / dst", "ts": "ts", "amount": "usd (− for the sender leg)", "is_credit": "leg = receiver",
                    "channel": "payment format", "counterparty": "the other side of the transfer"},
        "has": {"channel"},
    },
}


def nfpc_sql(shards, accounts=None):
    files = ", ".join(f"'{(WORK / 'nfpc' / 'shards' / f'shard={s}' / '*.parquet').as_posix()}'" for s in shards)
    filt = f"WHERE acct IN ({', '.join(map(str, accounts))})" if accounts is not None else ""
    return f"""SELECT acct AS account, ts, amount, abs(amount) AS amt, is_credit, channel,
        {CHANNEL_GROUP} AS channel_group, (channel = 'ATW' OR atm IS NOT NULL) AS is_atm,
        cp AS counterparty, mcc, bal AS balance, ip AS device,
        CAST(ts AS DATE) AS day, date_trunc('month', ts) AS month
      FROM read_parquet([{files}]) {filt}"""


def aml_sql(variant="HI-Small"):
    p = (WORK / "aml" / variant / "txns.parquet").as_posix()
    leg = """SELECT {acct} AS account, ts, {sign} usd AS amount, usd AS amt, {credit} AS is_credit, fmt AS channel,
        lower(fmt) AS channel_group, fmt = 'Cash' AS is_atm, {cp} AS counterparty,
        NULL::SMALLINT AS mcc, NULL::FLOAT AS balance, NULL::UBIGINT AS device,
        CAST(ts AS DATE) AS day, date_trunc('month', ts) AS month FROM read_parquet('{p}')"""
    return (leg.format(acct="src", sign="-", credit="false", cp="dst", p=p) + "\nUNION ALL\n"
            + leg.format(acct="dst", sign="", credit="true", cp="src", p=p))
