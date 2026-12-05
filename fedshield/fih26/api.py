"""FIH26 endpoints (/api/fih26/*). Scope is enforced on the server:
- a FIH26 bank login sees only its own bank's accounts, scores and results (another bank's account -> 403);
- admin (network operator) and RBI see per-bank aggregates, PSI coverage and the evaluation, never an account.
"""
import json
import pickle
import threading

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from fedshield.api.auth import mask_id, need, session
from fedshield.api.reasons import LOW_IS_RISKY, TEMPLATES, explain, indicator_for
from fedshield.config import FIH26_SERVE
from fedshield.fih26 import BANKS, METRIC_BANK, MODELS, SNAPS

router = APIRouter(prefix="/api/fih26")
_C, _LOCK = {}, threading.Lock()

PCT = lambda v: f"{v * 100:.0f}%"
NUM = lambda v: f"{v:,.0f}"
INR = lambda v: f"₹{v:,.0f}"
DAYS = lambda v: f"{v:,.0f} days"
# officer-facing sentences for the main FIH26 features (others fall back to a readable label)
TEMPLATES.update({
    "passthrough_48h_share": ("Money passed on within 48h", PCT, "{v} of incoming money left again within 48 hours (typical {m}): rapid pass-through."),
    "passthrough_24h_share": ("Same-day pass-through", PCT, "{v} of credits were matched by debits the same day (typical {m})."),
    "peak_day_share": ("Single-day concentration", PCT, "{v} of all money moved on one single day (typical {m}): burst activity."),
    "ncp_in_90": ("Distinct senders (90 days)", NUM, "Received money from {v} distinct senders in 90 days (typical {m}): fan-in."),
    "ncp_out_90": ("Distinct beneficiaries (90 days)", NUM, "Paid {v} distinct beneficiaries in 90 days (typical {m}): fan-out."),
    "sum_cr_30": ("Credits, last 30 days", INR, "{v} credited in the last 30 days (typical {m})."),
    "sum_cr_90": ("Credits, last 90 days", INR, "{v} credited in the last 90 days (typical {m})."),
    "recent_vs_base_amt": ("Recent spike in value", lambda v: f"{v:.1f}×", "Last-30-day value is {v} the 6-month monthly average (typical {m})."),
    "near_threshold_share": ("Just-below-limit amounts", PCT, "{v} of amounts sit just below ₹10k / ₹50k / ₹2L reporting limits (typical {m})."),
    "n_near_50k": ("Just-below-₹50k count", NUM, "{v} transactions between ₹45,000 and ₹50,000 (typical {m})."),
    "night_share": ("Night-time activity", PCT, "{v} of transactions between midnight and 6 am (typical {m})."),
    "acct_age_days": ("Account age", DAYS, "Account is only {v} old (typical {m})."),
    "new_acct_cr_90": ("New-account inflow", INR, "{v} received while the account was under 90 days old (typical {m})."),
    "n_devices_180": ("Devices used", NUM, "Logged in from {v} devices in 180 days (typical {m})."),
    "max_customers_per_device": ("Customers per device", NUM, "A device used by this account is bound to {v} customers (typical {m})."),
    "n_mobile_changes": ("Mobile number changes", NUM, "Mobile number changed {v} times in 180 days (typical {m})."),
    "n_new_payee_sessions": ("New payees added", NUM, "{v} sessions added a new payee (typical {m})."),
    "n_payees_shared_with_prior_mules": ("Payees shared with past mules", NUM, "Pays {v} payees that earlier mules at your bank also paid (typical {m})."),
    "n_alerts_before_T": ("Earlier alerts", NUM, "{v} transaction-monitoring alerts in the last 180 days (typical {m})."),
    "net_n_other_banks_pan": ("Same PAN at other banks", NUM, "The customer's PAN is also held at {v} other member banks (typical {m}), found via private set intersection."),
    "net_n_other_banks_mobile": ("Same mobile at other banks", NUM, "The mobile number is also registered at {v} other member banks (typical {m}), via PSI."),
    "net_max_payee_n_banks": ("Payee reach across banks", NUM, "One of its payees receives money from customers of {v} banks (typical {m})."),
    "cr_dr_ratio_30": ("Credit/debit balance", lambda v: f"{v:.2f}", "Credits / debits ratio {v} (typical {m})."),
    "sum_dr_30": ("Debits, last 30 days", INR, "{v} debited in the last 30 days (typical {m})."),
    "sum_cr_180": ("Credits, last 180 days", INR, "{v} credited in the last 180 days (typical {m})."),
    "sum_dr_180": ("Debits, last 180 days", INR, "{v} debited in the last 180 days (typical {m})."),
    "n_cr_30": ("Credit transactions, 30 days", NUM, "{v} credit transactions in 30 days (typical {m})."),
    "n_dr_30": ("Debit transactions, 30 days", NUM, "{v} debit transactions in 30 days (typical {m})."),
    "n_sessions_30": ("App sessions, 30 days", NUM, "{v} app / net-banking sessions in 30 days (typical {m})."),
    "n_sessions_180": ("App sessions, 180 days", NUM, "{v} app / net-banking sessions in 180 days (typical {m})."),
    "round_1k_share": ("Round amounts", PCT, "{v} of amounts were exact multiples of ₹1,000 (typical {m})."),
    "cust_age_years": ("Customer age", lambda v: f"{v:.0f} years", "Customer is {v} old (typical {m})."),
    "low_bal_after_dr_share": ("Near-zero balance after debits", PCT, "Balance fell under ₹100 after {v} of debits (typical {m}): account is emptied."),
    "cash_share": ("Cash / ATM share", PCT, "{v} of transactions in cash, ATM or AEPS (typical {m})."),
})
LOW_IS_RISKY.update({"acct_age_days"})


def _load():
    if _C:
        return _C
    with _LOCK:
        if _C:
            return _C
        p = FIH26_SERVE / "summary.json"
        if not p.exists():
            raise HTTPException(503, "FIH26 artefacts not built yet: run `python -m fedshield.fih26.prepare`")
        c = {"summary": json.loads(p.read_text(encoding="utf-8"))}
        c["scores"] = pd.read_parquet(FIH26_SERVE / "scores.parquet")
        c["feats"] = pd.read_parquet(FIH26_SERVE / "features_top.parquet").set_index(["account_id", "snap"])
        c["models"] = {}
        for k in c["summary"]["models"]:
            mp = FIH26_SERVE / "models" / f"{k}.pkl"
            if mp.exists():
                c["models"][k] = pickle.load(open(mp, "rb"))
        _C.update(c)
    return _C


def _fih_bank(sess):
    """The caller's FIH26 bank, or 403."""
    if sess.get("role") != "bank" or sess.get("dataset") != "fih26":
        raise HTTPException(403, "only FIH26 member-bank officers can open account-level data")
    return sess["bank"]


def _tier(score, thr):
    if score >= max(0.9, 2 * thr):
        return "BLOCK-REVIEW"
    if score >= thr:
        return "HOLD-REVIEW"
    if score >= 0.5 * thr:
        return "MONITOR"
    return "CLEAR"


def _clean(v):
    return None if v is None or pd.isna(v) else v


def _f(v):
    """float or None (handles NaN and pandas NA)."""
    return None if v is None or pd.isna(v) else float(v)


@router.get("/meta")
def meta(sess=Depends(session)):
    s = _load()["summary"]
    return {"snapshots": SNAPS, "models": {k: MODELS[k] for k in s["models"]}, "banks": {b: {k: v[k] for k in ("name", "short", "kind", "mono")}
            for b, v in s["banks"].items()}, "manifest": s["manifest"]}


@router.get("/bank")
def bank_home(sess=Depends(session)):
    """The signed-in bank's own dashboard: counts, today's alerts per model, its holdout results."""
    b = _fih_bank(sess)
    s = _load()["summary"]
    info = s["banks"][b]
    met = s["metrics"].get(info["metric_key"], {})
    comp = next((r for r in s.get("comparison", []) if r.get("bank") == info["metric_key"]), None)
    cov = next((r for r in s.get("psi_coverage", []) if r.get("bank") == info["metric_key"]), None)
    return {"bank": b, "profile": {k: info[k] for k in ("name", "short", "kind", "mono")}, "counts": info,
            "thresholds": s["thresholds"][b], "results": met, "comparison": comp, "psi_coverage": cov,
            "models": {k: MODELS[k] for k in s["models"]}, "snapshots": SNAPS}


@router.get("/alerts")
def alerts(snap: str = "T4", model: str = "F", limit: int = 200, include_clear: bool = False, sess=Depends(session)):
    b = _fih_bank(sess)
    c = _load()
    if snap not in ("T3", "T4") or model not in c["summary"]["models"] or model == "R1":
        raise HTTPException(400, "snap must be T3 or T4; model one of L, F, FP")
    thr = c["summary"]["thresholds"][b]
    sc = c["scores"]
    d = sc[(sc.bank == b) & (sc.snap == snap)].sort_values(f"score_{model}", ascending=False)
    if not include_clear:
        d = d[d[f"score_{model}"] >= 0.5 * thr[model]]
    rows = []
    for r in d.head(limit).to_dict("records"):
        v = float(r[f"score_{model}"])
        rows.append({"account_id": r["account_id"], "snap": snap, "score": v, "threshold": thr[model], "tier": _tier(v, thr[model]),
                     "percentile": float(r[f"pct_{model}"]),
                     "scores": {k: _f(r[f"score_{k}"]) for k in c["summary"]["models"] if k != "R1"},
                     "local_alert": bool(r["score_L"] >= thr["L"]) if "score_L" in r else None,
                     "outcome": None if snap == "T4" or pd.isna(r["y"]) else int(r["y"])})
    n_alert = int((sc[(sc.bank == b) & (sc.snap == snap)][f"score_{model}"] >= thr[model]).sum())
    return {"bank": b, "snap": snap, "model": model, "threshold": thr[model], "n_alerts": n_alert, "rows": rows}


@router.get("/accounts/{account_id}")
def account(account_id: str, snap: str = "T4", model: str = "F", sess=Depends(session)):
    b = _fih_bank(sess)
    c = _load()
    sc = c["scores"]
    r = sc[(sc.account_id == account_id) & (sc.snap == snap)]
    if r.empty:
        raise HTTPException(404, "unknown account or date")
    r = r.iloc[0]
    if r["bank"] != b:   # server-side scope: never another bank's account
        raise HTTPException(403, f"{BANKS[b]['short']} cannot access accounts of another member bank")
    s = c["summary"]
    thr = s["thresholds"][b]
    out = {"account_id": account_id, "snap": snap, "as_of": SNAPS[snap], "bank": b,
           "scores": {k: {"score": _f(r[f"score_{k}"]), "threshold": thr[k], "tier": _tier(_f(r[f"score_{k}"]) or 0.0, thr[k]),
                          "percentile": _f(r[f"pct_{k}"]), "label": MODELS[k]} for k in s["models"]},
           "outcome": None if snap == "T4" or pd.isna(r["y"]) else int(r["y"]), "reasons": [], "mitigating": None, "behaviour": []}
    key = (account_id, snap)
    if key in c["feats"].index and model in c["models"]:
        m = c["models"][model]
        x = c["feats"].loc[[key], m["features"]].astype("float32").to_numpy()
        mdl = m["banks"][b] if m["kind"] == "local" else m["model"]
        if not getattr(mdl, "_cover_ready", False) and hasattr(mdl, "set_cover"):
            ref = c["feats"][c["feats"].bank == b][m["features"]].sample(min(3000, (c["feats"].bank == b).sum()), random_state=0)
            mdl.set_cover(ref.astype("float32").to_numpy()); mdl._cover_ready = True
        contrib = mdl.contributions(x)[0]
        vals = [_f(v) for v in x[0]]
        out["reasons"], out["mitigating"] = explain(m["features"], vals, contrib, s["medians"][b])
        out["explained_by"] = MODELS[model]
        row = c["feats"].loc[key]
        for f in s["show"]:
            v = row.get(f)
            lab = TEMPLATES.get(f, (f,))[0]
            out["behaviour"].append({"feature": f, "label": lab, "value": _f(v),
                                     "typical": s["medians"][b].get(f), "cross_bank": f.startswith("net_"),
                                     "indicator": indicator_for(f)[1]})
    else:
        out["note"] = "Reason codes are pre-computed for each bank's riskiest accounts; this account is outside that list."
    return out


@router.get("/results")
def results(sess=Depends(session)):
    """Holdout results. A bank sees its own row; admin and RBI see every bank (aggregates only, no accounts)."""
    s = _load()["summary"]
    rows = s.get("comparison", [])
    met = s["metrics"]
    if sess.get("role") == "bank":
        b = _fih_bank(sess)
        k = s["banks"][b]["metric_key"]
        rows = [r for r in rows if r.get("bank") == k]
        met = {k: met.get(k, {})}
    else:
        need(sess, "admin", "rbi")
    return {"comparison": rows, "metrics": met, "banks": {b: {"name": v["name"], "metric_key": v["metric_key"], "accounts_T3": v["accounts_T3"],
            "mules_T3": v["mules_T3"], "accounts_T4": v["accounts_T4"], "alerts_T4": v["alerts_T4"]} for b, v in s["banks"].items()
            if sess.get("role") != "bank" or b == sess.get("bank")}, "models": {k: MODELS[k] for k in s["models"]}}


@router.get("/final")
def final(sess=Depends(session)):
    """FIH 2026 outcome: final leaderboard (public + private), the four engines, the full-data FedShield comparison and
    the federated-bagging experiment (results/fih26_final.json; aggregates only). A bank sees its own rows only."""
    from fedshield.config import RESULTS
    p = RESULTS / "fih26_final.json"
    if not p.exists():
        raise HTTPException(404, "results/fih26_final.json not found: run fih26_pipeline/submissions/build_final_results.py")
    d = json.loads(p.read_text(encoding="utf-8"))
    if sess.get("role") == "bank":
        b = sess.get("bank")
        mk, nm = METRIC_BANK.get(b), BANKS.get(b, {}).get("name", "").split(" ")[0]
        fs = d.get("fedshield", {})
        fs["per_bank_ap"] = {k: {bb: v for bb, v in x.items() if bb == b} for k, x in fs.get("per_bank_ap", {}).items()}
        fs["gap_closed_pct"] = {k: {bb: v for bb, v in x.items() if bb == b} for k, x in (fs.get("gap_closed_pct") or {}).items()}
        fs["comparison"] = [r for r in fs.get("comparison", []) if r.get("bank") == mk]
        fs["new_customers"] = {k: v for k, v in fs.get("new_customers", {}).items() if k == mk}
        for view in d.get("federated_bagging", {}).get("views", {}).values():
            for sysd in view.values():
                sysd["per_bank"] = {k: v for k, v in sysd.get("per_bank", {}).items() if k == nm}
    else:
        need(sess, "admin", "rbi")
    return d


@router.get("/network")
def network(sess=Depends(session)):
    """Network operator / RBI view: per-bank aggregates, PSI coverage and cost, federation settings. No account data."""
    need(sess, "admin", "rbi")
    s = _load()["summary"]
    return {"banks": {b: {k: v[k] for k in ("name", "short", "kind", "mono", "accounts_T3", "mules_T3", "accounts_T4", "alerts_T4")}
                      for b, v in s["banks"].items()},
            "psi_coverage": s.get("psi_coverage"), "psi_demo": s.get("psi_demo"), "run_log": s.get("run_log"),
            "comparison": s.get("comparison"), "metrics": s["metrics"], "snapshots": SNAPS, "manifest": s["manifest"]}


def probe_target(sess):
    """An account at ANOTHER FIH26 bank, for the live 403 privacy probe on the bank console."""
    try:
        sc = _load()["scores"]
    except HTTPException:
        return None
    o = sc[(sc.bank != sess["bank"]) & (sc.snap == "T4")].head(1)
    return None if o.empty else {"account_id": o.iloc[0]["account_id"], "bank": o.iloc[0]["bank"], "dataset": "fih26"}


# ------------------------------------------------------------------ officer decisions (audit trail)
ACTIONS = {"monitor": "Enhanced monitoring", "cooling": "Cooling-off on new payees", "limit": "Reduce outbound limit",
           "hold": "Hold outbound debits (lien)", "freeze": "Freeze (second approver)", "dismiss": "Dismiss: false positive"}
AUDIT = FIH26_SERVE / "audit.jsonl"


@router.post("/accounts/{account_id}/action")
def action(account_id: str, body: dict, sess=Depends(session)):
    b = _fih_bank(sess)
    sc = _load()["scores"]
    r = sc[sc.account_id == account_id]
    if r.empty or r.iloc[0]["bank"] != b:
        raise HTTPException(403, "not one of your accounts")
    a = body.get("action")
    if a not in ACTIONS:
        raise HTTPException(400, "unknown action")
    from datetime import datetime, timezone
    rec = {"bank": b, "account_id": account_id, "action": a, "label": ACTIONS[a], "note": str(body.get("note", ""))[:300],
           "by": sess.get("sub"), "ts": datetime.now(timezone.utc).isoformat()}
    with AUDIT.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


@router.get("/actions")
def actions(sess=Depends(session)):
    b = _fih_bank(sess)
    rows = [json.loads(l) for l in AUDIT.read_text(encoding="utf-8").splitlines() if l.strip()] if AUDIT.exists() else []
    return {"actions": ACTIONS, "history": [r for r in rows if r["bank"] == b]}
