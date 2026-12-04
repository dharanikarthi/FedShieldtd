"""FIH26 data for the shared pages (fraud map, live transactions, scam simulator, feature store, network
health, supervisory view). Same response shapes as the NFPC endpoints, so the pages render either network.
Artefacts come from `python -m fedshield.fih26.extras`; nothing here touches account-level raw data."""
import json
import threading

import numpy as np
import pandas as pd
from fastapi import HTTPException

from fedshield.config import FIH26_SERVE
from fedshield.fih26 import BANKS

BANK_IDS = list(BANKS)
# the NFPC scenario routes name Bank-A/B/C: on FIH26 they run through these member banks
ROUTE = {"Bank-A": "BNK_1HVW7FN4W8", "Bank-B": "BNK_39NSYXAQ6V", "Bank-C": "BNK_3KC40AK69X"}
_C, _L = {}, threading.Lock()


def _json(name):
    if name not in _C:
        p = FIH26_SERVE / name
        if not p.exists():
            raise HTTPException(503, f"FIH26 {name} not built yet: run `python -m fedshield.fih26.extras`")
        with _L:
            _C[name] = json.loads(p.read_text(encoding="utf-8"))
    return _C[name]


def _pq(name):
    if name not in _C:
        p = FIH26_SERVE / name
        if not p.exists():
            raise HTTPException(503, f"FIH26 {name} not built yet: run `python -m fedshield.fih26.extras`")
        with _L:
            _C[name] = pd.read_parquet(p)
    return _C[name]


def _summary():
    return _json("summary.json")


# ------------------------------------------------------------------ fraud map
def fraud_map(sess):
    d = _json("fraud_map.json")
    if sess and sess.get("role") == "bank":          # a bank sees its own accounts as pins; the density grid stays network-wide
        d = {**d, "pins": [p for p in d["pins"] if p.get("bank") == sess["bank"]]}
        d["counts"] = {k: sum(1 for p in d["pins"] if p["kind"] == k) for k in ("legit", "mule", "flagged")}
    return d


# ------------------------------------------------------------------ live stream
def stream_events():
    if "ev" not in _C:
        _C["ev"] = _pq("stream.parquet").to_dict("records")
    return _C["ev"]


def decide(e):
    """Per-bank alert line (each bank's own validation threshold). Money out of an account far above
    the line is blocked for review; above the line, out = step-up, in = flag."""
    out = not e["is_credit"]
    s, t = float(e["score"]), float(e["thr"])
    if out and s >= t + 0.6 * (1 - t):
        return "BLOCK"
    if s >= t:
        return "STEP-UP" if out else "FLAG"
    return "ALLOW"


# ------------------------------------------------------------------ scam simulator
def simulator(scenarios, scenario, seed):
    t = _pq("sim_pool.parquet")
    rng = np.random.default_rng(seed)
    if scenario == "shuffle":
        n = int(rng.integers(2, 5))
        sc = {"key": "shuffle", "name": "Random chain", "victim": "A victim somewhere in India", "amount": int(rng.integers(5, 120)) * 10000,
              "story": "A new chain each time, drawn at random from real holdout mule accounts at the five FIH26 banks: sometimes the network wins, sometimes nobody does.",
              "route": [str(x) for x in rng.choice(BANK_IDS, n)],
              "minutes": sorted(int(x) for x in rng.choice(range(3, 45), n, replace=False))}
        sc["cashout"] = sc["minutes"][-1] + int(rng.integers(6, 15))
    else:
        sc = dict(next((x for x in scenarios if x["key"] == scenario), scenarios[0]))
        # spread the five banks across scenarios: the 4th/5th member stands in for a hop in some stories
        i = next((k for k, x in enumerate(scenarios) if x["key"] == sc["key"]), 0)
        route = [ROUTE.get(b, b) for b in sc["route"]]
        if len(route) >= 2:
            route[-1] = BANK_IDS[3 + (i % 2)] if i % 3 == 0 else route[-1]
        sc["route"] = route
    n = len(sc["route"])
    k = int(rng.integers(0, min(2, n)))
    kinds = ["neither"] * k + ["rescued"] + [str(x) for x in rng.choice(["neither", "both", "local_only", "neither"], n - k - 1)]
    hops = []
    for b, kd in zip(sc["route"], kinds):
        pool = t[(t.bank == b) & (t.kind == kd)]
        if pool.empty:
            pool = t[t.kind == kd]
        if pool.empty:
            pool = t
        r = pool.iloc[int(rng.integers(len(pool)))]
        hops.append({"bank": r["bank"], "account": r["account"], "kind": r["kind"],
                     "local_score": round(float(r["score_L"]), 3), "local_threshold": round(float(r["thr_L"]), 3),
                     "fed_score": round(float(r["score_F"]), 3), "fed_threshold": round(float(r["thr_F"]), 3),
                     "typology": None, "why": json.loads(r["why"])})
    counts = t["kind"].value_counts().to_dict()
    return {"scenario": {k: v for k, v in sc.items() if k not in ("kinds", "route")}, "hops": hops, "dataset": "fih26",
            "scenarios": [{"key": x["key"], "name": x["name"]} for x in scenarios] + [{"key": "shuffle", "name": "Shuffle: random chain"}],
            "summary": {"test_mules": int(len(t)), "rescued": int(counts.get("rescued", 0)), "both": int(counts.get("both", 0)),
                        "neither": int(counts.get("neither", 0)), "local_only": int(counts.get("local_only", 0))}}


# ------------------------------------------------------------------ feature store
def has_catalogue():
    return (FIH26_SERVE / "catalogue.json").exists()


def fstore(sess, datasets, nfpc_families):
    d = _json("catalogue.json")
    feats = d["features"]
    if sess and sess.get("role") == "bank":
        feats = [{**f, "stats": {**f["stats"], "per_bank": {k: v for k, v in f["stats"]["per_bank"].items() if k == sess["bank"]}}} for f in feats]
    return {"version": "fih26-v1", "families": {**d["families"], **nfpc_families}, "datasets": datasets, "dataset": "fih26",
            "unit": d["unit"], "features": feats, "materialised": d.get("materialised"), "source": d.get("source")}


def fstore_overview():
    if not has_catalogue():
        return None
    d = _json("catalogue.json")
    fs = d["features"]
    fam = {}
    for f in fs:
        fam[f["family"]] = fam.get(f["family"], 0) + 1
    key = lambda f: (f.get("importance") if f.get("importance") is not None else -1, (f.get("stats") or {}).get("separation") or 0)
    top = sorted(fs, key=key, reverse=True)[:5]
    s = _summary()
    rows = sum(v.get("accounts_T3", 0) + v.get("accounts_T4", 0) for v in s["banks"].values())
    return {"families": d["families"], "entry": {
        "key": "fih26", "name": "FIH26 (RBIH FinTech Hackathon 2026)", "row": "one account on one snapshot date",
        "label": "mule flagged within 6 months after the date", "kind": "Synthetic, 5 member banks",
        "used_by": "FIH26 bank logins: Triage desk, Live transactions, Fraud map, Scam simulator, Network health, Supervisory view",
        "model": "Federated GBDT (account mule score, 6-month horizon)", "unit": d["unit"], "n_features": len(fs), "rows": rows,
        "banks": len(BANKS), "with_formula": len(fs), "defined": 0, "online": 0, "families": fam,
        "top": [{"name": f["name"], "title": f["title"], "importance": f.get("importance"),
                 "separation": (f.get("stats") or {}).get("separation")} for f in top],
        "names": [f["name"] for f in fs]}}


# ------------------------------------------------------------------ network health
def federation():
    d = dict(_json("federation.json"))
    d["patterns"] = patterns()
    try:   # robustness suite (experiments/fih26_robust.py): attack test, DP sweep, gender ablation, latency
        import json as _j
        from fedshield.config import RESULTS
        r = _j.loads((RESULTS / "fih26_robust.json").read_text())
        d["byzantine"] = r.get("byzantine") or {}
        d["dp"] = [x for x in (r.get("dp") or []) if x.get("auprc") is not None]
        d["robust"] = {k: r.get(k) for k in ("config", "gender", "latency")}
        d["robust"]["base"] = (r.get("base") or {}).get("overall")
    except Exception:
        pass
    return d


# ------------------------------------------------------------------ supervisory
def clusters():
    return _json("clusters.json")


def patterns():
    try:
        return _json("patterns.json")
    except HTTPException:
        return []


def rbi_overview():
    s = _summary()
    per_bank = {b: {"accounts": v["accounts_T4"], "alerts": v["alerts_T4"]["F"]} for b, v in s["banks"].items()}
    t = _pq("sim_pool.parquet")
    c = t["kind"].value_counts().to_dict()
    fed = _json("federation.json")
    return {"dataset": "fih26", "per_bank": per_bank, "clusters": clusters(), "patterns": patterns(),
            "fairness": fed.get("fairness"), "deployed": True, "model": s["metrics"].get("ALL", {}).get("R1"),
            "federation_effect": {"test_mules": int(len(t)), "rescued": int(c.get("rescued", 0)), "both": int(c.get("both", 0)),
                                  "neither": int(c.get("neither", 0)), "local_only": int(c.get("local_only", 0))}}
