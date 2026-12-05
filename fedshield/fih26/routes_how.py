"""FIH26 endpoints for the "How it works" pages (registered in fedshield/api/server.py). Aggregates only."""
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from fedshield.api.auth import session
from fedshield.config import FIH26_CONTRACT, FIH26_SERVE

router = APIRouter(prefix="/api/fih26")
_C = {}


def _j(p: Path):
    k = str(p)
    if k not in _C:
        if not p.exists():
            raise HTTPException(503, f"{p.name} not built yet")
        _C[k] = json.loads(p.read_text(encoding="utf-8"))
    return _C[k]


def _clean(o):
    """NaN / inf are not valid JSON: send null."""
    if isinstance(o, float):
        return None if o != o or o in (float("inf"), float("-inf")) else o
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    return o


@router.get("/how")
def how(sess=Depends(session)):
    """Everything the four How-it-works pages need for the FIH26 network: results, learning curve,
    Gate 2, PSI coverage and cost, contract and build facts. No account-level data."""
    s = _j(FIH26_SERVE / "summary.json")
    fed = _j(FIH26_SERVE / "federation.json")
    out = {"metrics": s["metrics"], "comparison": s.get("comparison"), "psi_coverage": s.get("psi_coverage"),
           "banks": {b: {k: v.get(k) for k in ("name", "short", "metric_key", "accounts_T3", "mules_T3", "accounts_T4", "alerts_T4")}
                     for b, v in s["banks"].items()},
           "rounds": fed.get("rounds", []), "gate2": fed.get("gate2"), "weights": fed.get("weights"), "config": fed.get("config"),
           "fit_minutes": fed.get("fit_minutes"), "label_shield": fed.get("label_shield"), "fairness": fed.get("fairness")}
    demo = s.get("psi_demo") or []
    if demo:
        n = sum(d["n_a"] + d["n_b"] for d in demo)
        out["psi_cost"] = {"pairs": len(demo), "identical": all(d["identical"] for d in demo),
                           "bytes_per_id": round(sum(d["bytes"] for d in demo) / max(n, 1)),
                           "seconds_per_id": round(sum(d["seconds"] for d in demo) / max(n, 1), 4)}
    for name, key in (("manifest.json", "manifest"), ("_features_log.json", "build"), ("_split_stats.json", "splits")):
        p = FIH26_CONTRACT / name
        if p.exists():
            out[key] = _j(p)
    return _clean(out)
