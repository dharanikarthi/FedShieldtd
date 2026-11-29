"""External intelligence feeds: outside lists a member bank can plug into FedShield.

Every feed is reduced to the same record before it touches the network:
    (identifier kind, keyed digest, source, confidence, observed date)
Raw values never leave the bank that holds them: identifiers are canonicalised and HMAC-hashed with
the consortium key (fedshield.registry), exactly like registry entries.

The demo feeds below are SIMULATED. Real counterparts (I4C cyber-crime complaints, an NPCI-style
mule list, telecom SIM-swap signals, device-fingerprint reuse, a bank's own deny-list) need data
agreements this project does not have. Coverage and false-hit rate are stated parameters and the
UI labels every number from them "simulated feed".

Trust weights are learned, not asserted: each feed starts at its prior and moves toward the share of
its hits that analysts confirmed (Beta-style update), so a noisy feed loses influence on its own.
"""
import hashlib
import hmac
import io
from functools import lru_cache
import os

FEEDS = [
    {"id": "cyber-complaints", "name": "Cyber-crime complaint feed", "kind": "mobile", "provider": "Government complaint portal",
     "cadence": "daily", "coverage": 0.22, "false_hit": 0.004, "prior": 0.70, "max_age_days": 45},
    {"id": "mule-list", "name": "Payments-network mule list", "kind": "vpa", "provider": "Payments network operator",
     "cadence": "hourly", "coverage": 0.18, "false_hit": 0.002, "prior": 0.80, "max_age_days": 30},
    {"id": "sim-swap", "name": "Telecom SIM-swap / burner signal", "kind": "mobile", "provider": "Telecom operator",
     "cadence": "real time", "coverage": 0.15, "false_hit": 0.010, "prior": 0.45, "max_age_days": 7},
    {"id": "device-reuse", "name": "Device-fingerprint reuse", "kind": "device", "provider": "Device-intelligence vendor",
     "cadence": "real time", "coverage": 0.20, "false_hit": 0.012, "prior": 0.50, "max_age_days": 20},
    {"id": "own-denylist", "name": "Bank's own deny-list", "kind": "account", "provider": "Your bank (uploaded)",
     "cadence": "on upload", "coverage": 0.10, "false_hit": 0.001, "prior": 0.85, "max_age_days": 365},
]
BY_ID = {f["id"]: f for f in FEEDS}
_KEY = os.environ.get("FEDSHIELD_CONSORTIUM_KEY", "fedshield-consortium-demo-key").encode()
PRIOR_STRENGTH = 10.0


def _u(*parts):
    """Deterministic uniform in [0, 1) from parts (the simulation's random source)."""
    h = hmac.new(_KEY, "|".join(map(str, parts)).encode(), hashlib.sha256).digest()
    return int.from_bytes(h[:8], "little") / 2 ** 64


def hits_for(account_id, is_mule):
    return [dict(h) for h in _hits(str(account_id), bool(is_mule))]


@lru_cache(maxsize=None)
def _hits(account_id, is_mule):
    """Simulated feed hits for one account. Depends only on (account, feed), so it is stable."""
    out = []
    for f in FEEDS:
        p = f["coverage"] if is_mule else f["false_hit"]
        if _u(account_id, f["id"]) < p:
            out.append({"feed": f["id"], "name": f["name"], "kind": f["kind"],
                        "age_days": 1 + int(_u(account_id, f["id"], "age") * f["max_age_days"]),
                        "simulated": True})
    return tuple(out)


def trust(feed_id, confirmed, dismissed):
    f = BY_ID[feed_id]
    a = f["prior"] * PRIOR_STRENGTH + confirmed
    return round(a / (PRIOR_STRENGTH + confirmed + dismissed), 3)


def summary(scores, decisions, bank=None):
    """scores: DataFrame with account_id, is_mule, bank_name; decisions: {account_id: 'confirm'|'dismiss'}."""
    rows = scores if bank is None else scores[scores["bank_name"] == bank]
    stats = {f["id"]: {"hits": 0, "hits_mule": 0, "confirmed": 0, "dismissed": 0} for f in FEEDS}
    for acc, mule in rows[["account_id", "is_mule"]].itertuples(index=False):
        for h in hits_for(acc, bool(mule)):
            s = stats[h["feed"]]
            s["hits"] += 1
            s["hits_mule"] += int(bool(mule))
            d = decisions.get(acc)
            if d == "confirm":
                s["confirmed"] += 1
            elif d == "dismiss":
                s["dismissed"] += 1
    out = []
    for f in FEEDS:
        s = stats[f["id"]]
        out.append({**{k: f[k] for k in ("id", "name", "kind", "provider", "cadence", "prior")}, **s,
                    "precision": round(s["hits_mule"] / s["hits"], 3) if s["hits"] else None,
                    "weight": trust(f["id"], s["confirmed"], s["dismissed"]), "simulated": True})
    return out


def ingest_upload(text, kind="account", bank_code=None):
    """A bank uploads its own list (one identifier per line or first CSV column). Returns only counts and
    digests: the raw values are canonicalised + hashed in memory and dropped."""
    from fedshield.registry import CANON, is_placeholder
    digests, rejected = set(), 0
    for line in io.StringIO(text):
        v = line.split(",")[0].strip()
        if not v or v.lower() in ("account", "mobile", "vpa", "id", "identifier"):
            continue
        if is_placeholder(v, kind):
            rejected += 1
            continue
        c = CANON[kind](v, bank_code=bank_code) if kind == "account" else CANON.get(kind, CANON["raw"])(v)
        digests.add(hmac.new(_KEY, str(c).encode(), hashlib.sha256).hexdigest()[:32])
    return {"accepted": len(digests), "rejected_placeholders": rejected,
            "sample_digests": sorted(digests)[:3], "raw_values_stored": 0}
