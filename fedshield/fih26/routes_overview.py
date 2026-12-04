"""FIH26 endpoints for shared pages (registered in fedshield/api/server.py).

/api/fih26/overview: network-level evaluation aggregates for the Overview and Pitch story pages. Visible to every
FIH26 role. Only holdout metrics per bank (no accounts); today's alert counts are shown per bank to the operator
and RBI, and only the caller's own count to a bank login."""
import json

from fastapi import APIRouter, Depends, HTTPException

from fedshield.api.auth import session
from fedshield.config import FIH26_SERVE
from fedshield.fih26 import BANKS, METRIC_BANK, SNAPS

router = APIRouter(prefix="/api/fih26")
_C = {}


def _j(name):
    if name not in _C:
        p = FIH26_SERVE / name
        if not p.exists():
            raise HTTPException(503, f"FIH26 {name} not built yet")
        _C[name] = json.loads(p.read_text(encoding="utf-8"))
    return _C[name]


@router.get("/overview")
def overview(sess=Depends(session)):
    if sess.get("dataset") != "fih26":
        raise HTTPException(403, "FIH26 logins only")
    s = _j("summary.json")
    keep = ("auprc", "auprc_ci_lo", "auprc_ci_hi", "auc", "recall_at_5pct")
    banks = []
    for b in BANKS:
        info = s["banks"][b]
        mk = METRIC_BANK[b]
        m = s["metrics"].get(mk, {})
        comp = next((r for r in s.get("comparison", []) if r.get("bank") == mk), {})
        cov = next((r for r in s.get("psi_coverage", []) if r.get("bank") == mk), {})
        own = sess["role"] != "bank" or sess.get("bank") == b
        banks.append({
            "id": b, "name": info["name"], "short": info["short"], "kind": info["kind"], "mono": info["mono"],
            "accounts_T3": info["accounts_T3"], "mules_T3": info["mules_T3"], "accounts_T4": info["accounts_T4"],
            "metrics": {k: {x: m[k].get(x) for x in keep} for k in ("L", "F", "FP", "R1") if k in m},
            "lift": {"F-L": comp.get("F-L"), "F-L_ci": comp.get("F-L_ci"), "FP-L": comp.get("FP-L"), "FP-L_ci": comp.get("FP-L_ci"),
                     "gap_closed": comp.get("gap_closed_F_vs_R1")},
            "psi_any": cov.get("any_network"),
            "alerts_T4_F": info["alerts_T4"]["F"] if own else None,
        })
    demo = s.get("psi_demo") or []
    fed = {}
    try:
        f = _j("federation.json")
        fed = {"gate2": f.get("gate2"), "weights": f.get("weights"), "trees": (f.get("rounds") or [{}])[-1].get("round")}
    except HTTPException:
        pass
    try:
        cl = _j("clusters.json")
        rings = {"n": len(cl), "largest": max((c["size"] for c in cl), default=0), "accounts": sum(c["size"] for c in cl)}
    except HTTPException:
        rings = None
    allm = s["metrics"].get("ALL", {})
    n_ids = sum(r["n_a"] + r["n_b"] for r in demo)
    return {
        "snapshots": SNAPS, "role": sess["role"], "banks": banks,
        "pooled_all": {k: {x: allm[k].get(x) for x in keep} for k in ("R1", "R2", "LR") if k in allm},
        "psi_check": {"pairs": len(demo), "identical": all(r.get("identical") for r in demo) if demo else None,
                      "bytes_per_id": round(sum(r["bytes"] for r in demo) / n_ids) if n_ids else None,
                      "seconds_per_id": round(sum(r["seconds"] for r in demo) / n_ids, 3) if n_ids else None},
        "federation": fed, "rings": rings, "manifest": s.get("manifest"),
    }
