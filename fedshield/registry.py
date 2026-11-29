"""Cross-bank suspect registry (privacy-preserving intelligence sharing).

Banks publish keyed hashes (HMAC-SHA256 with a consortium key held by the
banks, not the registry operator) of accounts they have confirmed or flagged.
The registry stores only digests + the publishing bank + evidence source, so
the operator (RBI/NPCI/DPIP role) cannot enumerate or reverse account numbers.
A bank looks up the digests of its customers' counterparties — it learns only
"this counterparty was flagged by N other banks", never who they are elsewhere.

Two safeguards make the cross-bank match trustworthy:

  canonical form   every identifier is standardised BEFORE hashing (account =
                   BANKCODE4_DIGITS, mobile = E.164, UPI handle = trimmed lower
                   case). Two banks that write the same account differently
                   ("0012-3456 7890" vs "BNKA_001234567890") otherwise produce
                   different hashes and the match is silently lost.
  placeholder      a value that stands for "unknown" ("0000000000", "NA", one
  guard            catch-all hash used for thousands of rows) is not an
                   identity. Linking on it would tie thousands of unrelated
                   accounts together, so such values are refused at publish
                   time (bank side) and quarantined at lookup time (registry
                   side) when one digest is published for too many records.
"""
import hashlib
import hmac
import os
import re
from collections import defaultdict

PLACEHOLDERS = {"", "NA", "N/A", "NULL", "NONE", "NIL", "UNKNOWN", "XNA", "-", "0", "NAN"}
MAX_RECORDS_PER_DIGEST = 50      # one bank publishing one digest for more distinct records than this = placeholder


def _digits(s):
    return re.sub(r"\D", "", s)


def canonical_account(raw, bank_code=None):
    """BANKCODE4_DIGITS. Accepts '0012-3456 7890' + bank_code 'BNKA0001234' or 'bnka_001234567890'."""
    s = str(raw).strip().upper()
    m = re.match(r"^([A-Z]{4})[\s_\-]*([\d\s\-]+)$", s)
    if m:
        return f"{m.group(1)}_{_digits(m.group(2))}"
    d = _digits(s)
    if d and len(d) == len(re.sub(r"[\s\-]", "", s)) and bank_code:   # purely numeric: prepend the bank code
        return f"{str(bank_code).strip().upper()[:4]}_{d}"
    return re.sub(r"\s+", "", s)


def canonical_mobile(raw):
    """E.164. 10-digit Indian numbers starting 6-9 get +91; leading 0 / 91 / +91 normalised."""
    d = _digits(str(raw))
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 10 and d[0] in "6789":
        return "+91" + d
    return "+" + d if 8 <= len(d) <= 15 else str(raw).strip()


def canonical_vpa(raw):
    return str(raw).strip().lower()


CANON = {"account": canonical_account, "mobile": canonical_mobile, "vpa": canonical_vpa, "raw": lambda x, **_: str(x)}


def is_placeholder(raw, kind="account"):
    if kind == "raw":                             # internal ids: no identity semantics to check
        return False
    s = str(raw).strip().upper()
    if s in PLACEHOLDERS:
        return True
    d = _digits(s)
    if d and set(d) <= {"0"}:                     # 0000000000, BNKA_000000
        return True
    if d and len(set(d)) == 1 and len(d) >= 6:    # 9999999999
        return True
    return False


class SuspectRegistry:
    def __init__(self, consortium_key: bytes = None, canonical=True):
        key = consortium_key or os.environ.get("FEDSHIELD_CONSORTIUM_KEY")
        if not key:
            if os.environ.get("FEDSHIELD_ENV") == "production":
                raise RuntimeError("FEDSHIELD_CONSORTIUM_KEY must be set in production (banks hold this key)")
            key = "fedshield-consortium-demo-key"   # research/demo runs only
        self._key = key.encode() if isinstance(key, str) else key
        self.canonical = canonical
        self.entries = defaultdict(dict)     # digest -> {bank: source}
        self.records = defaultdict(lambda: defaultdict(int))   # digest -> {bank: distinct records published}
        self.rejected = defaultdict(int)     # reason -> count (bank-side refusals)
        self._recs = {}

    def digest(self, account_key, kind="account", bank_code=None) -> str:
        k = account_key
        if self.canonical and kind in CANON:
            k = CANON[kind](account_key, bank_code=bank_code) if kind == "account" else CANON[kind](account_key)
        return hmac.new(self._key, str(k).encode(), hashlib.sha256).hexdigest()[:32]

    def publish(self, bank, account_keys, source="EFRM", kind="account", bank_code=None, record_ids=None):
        """Bank-side: refuses placeholder values. record_ids (optional, one per key: the bank's own row
        id for the entity the key describes) lets the registry spot one digest standing in for many
        different entities; repeats of the same entity are fine."""
        seen = defaultdict(set)
        for i, k in enumerate(account_keys):
            if self.canonical and is_placeholder(k, kind):
                self.rejected["placeholder_value"] += 1
                continue
            seen[self.digest(k, kind, bank_code)].add(record_ids[i] if record_ids is not None else None)
        for d, recs in seen.items():
            self.entries[d][bank] = source
            if record_ids is not None:
                self.records[d][bank] = len(set(recs) | self._recs.get((d, bank), set()))
                self._recs[(d, bank)] = set(recs) | self._recs.get((d, bank), set())

    def quarantined(self):
        """Registry-side: digests some bank published for implausibly many distinct records."""
        if not self.canonical:
            return set()
        return {d for d, by in self.records.items() if by and max(by.values()) > MAX_RECORDS_PER_DIGEST}

    def lookup(self, account_keys, exclude_bank=None, kind="account", bank_code=None):
        """Number of distinct OTHER banks (or any, if exclude_bank None) flagging each key."""
        q = self.quarantined()
        out = []
        for k in account_keys:
            d = self.digest(k, kind, bank_code)
            e = None if d in q else self.entries.get(d)
            out.append(0 if not e else sum(1 for b in e if b != exclude_bank))
        return out

    def stats(self):
        by_src = defaultdict(int)
        for e in self.entries.values():
            for s in e.values():
                by_src[s] += 1
        return {"digests": len(self.entries), "by_source": dict(by_src),
                "quarantined": len(self.quarantined()), "rejected": dict(self.rejected)}
