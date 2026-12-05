"""Demo role-based access. Five personas, HMAC-signed session tokens, and scope
enforced on the SERVER (a Bank-A token asking for a Bank-B account gets 403).

Not production auth: passwords are demo values from FEDSHIELD_DEMO_PASSWORD
(default "fedshield"), the signing key is per-process unless FEDSHIELD_SECRET is set.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from fastapi import Header, HTTPException, Query

SECRET = os.environ.get("FEDSHIELD_SECRET", "").encode() or secrets.token_bytes(32)
PASSWORD = os.environ.get("FEDSHIELD_DEMO_PASSWORD", "fedshield")
TTL = 8 * 3600

USERS = {
    "bank_a": {"role": "bank", "bank": "Bank-A", "dataset": "nfpc", "name": "Aster Bank · Fraud risk officer"},
    "bank_b": {"role": "bank", "bank": "Bank-B", "dataset": "nfpc", "name": "Banyan Bank · Fraud risk officer"},
    "bank_c": {"role": "bank", "bank": "Bank-C", "dataset": "nfpc", "name": "Cedar Co-operative Bank · Fraud risk officer"},
    # FIH26 member network: 5 synthetic banks (RBIH FinTech Hackathon 2026); each login sees only its own bank
    "sahyadri": {"role": "bank", "bank": "BNK_1HVW7FN4W8", "dataset": "fih26", "name": "Sahyadri Bank · Fraud risk officer"},
    "meridian": {"role": "bank", "bank": "BNK_39NSYXAQ6V", "dataset": "fih26", "name": "Meridian Bank · Fraud risk officer"},
    "unnati": {"role": "bank", "bank": "BNK_3KC40AK69X", "dataset": "fih26", "name": "Unnati Small Finance Bank · Fraud risk officer"},
    "deccan": {"role": "bank", "bank": "BNK_0D317PCJEW", "dataset": "fih26", "name": "Deccan Urban Co-op Bank · Fraud risk officer"},
    "swift": {"role": "bank", "bank": "BNK_1DKTCR5W5B", "dataset": "fih26", "name": "Swift Payments Bank · Fraud risk officer"},
    "admin": {"role": "admin", "bank": None, "dataset": "nfpc", "name": "Consortium network operator"},
    "rbi": {"role": "rbi", "bank": None, "dataset": "nfpc", "name": "RBI supervisory desk"},
    "fih_admin": {"role": "admin", "bank": None, "dataset": "fih26", "name": "FIH26 consortium network operator"},
    "fih_rbi": {"role": "rbi", "bank": None, "dataset": "fih26", "name": "RBI supervisory desk · FIH26 network"},
}

# what each role can and cannot see — shown verbatim in the UI
SCOPE = {
    "bank": {"can": ["Your bank's accounts, scores and transactions", "Explanations for your alerts",
                     "Hashed consortium registry hits (count only, never who)", "Your own audit trail"],
             "cannot": ["Any other bank's accounts or transactions", "Other banks' labels or alerts",
                        "Individual banks' model updates"]},
    "admin": {"can": ["Which banks are connected and their row counts", "Masked histogram sums per round",
                      "Gate decisions, privacy budget, global model quality"],
              "cannot": ["Any account, transaction or label", "Any single bank's unmasked histogram"]},
    "rbi": {"can": ["Cross-bank clusters via hashed identifiers", "Alert counts, evidence sources, audit trail",
                    "Pattern library and fairness metrics"],
            "cannot": ["Raw customer data, balances or transactions", "Account identities (hashed only)"]},
}


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def issue(username, password):
    u = USERS.get(username)
    if not u or not hmac.compare_digest(password, PASSWORD):
        raise HTTPException(401, "invalid username or password")
    body = _b64(json.dumps({"sub": username, **u, "exp": int(time.time()) + TTL}).encode())
    sig = _b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}", {"user": username, **u, "scope": SCOPE[u["role"]]}


def verify(token):
    try:
        body, sig = token.split(".")
        good = _b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            raise ValueError
        s = json.loads(_unb64(body))
        if s["exp"] < time.time():
            raise ValueError
        return s
    except Exception:
        raise HTTPException(401, "invalid or expired session")


def session(authorization: str = Header(None), token: str = Query(None)):
    raw = (authorization or "").removeprefix("Bearer ").strip() or token
    if not raw:
        raise HTTPException(401, "login required")
    return verify(raw)


def opt_session(authorization: str = Header(None), token: str = Query(None)):
    """The caller's session if one is sent, else None (for pages every visitor may open)."""
    try:
        return session(authorization, token)
    except HTTPException:
        return None


def is_fih(s):
    return bool(s) and s.get("dataset") == "fih26"


def need(s, *roles):
    if s["role"] not in roles:
        raise HTTPException(403, f"role '{s['role']}' cannot access this resource")


def mask_id(account_id):
    """Stable pseudonym for the supervisory view: RBI sees links, never identities."""
    return "H-" + hmac.new(SECRET, account_id.encode(), hashlib.sha256).hexdigest()[:10]
