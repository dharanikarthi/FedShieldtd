"""FedShield API — serves one bank's fraud-officer console, the aggregator's
federation dashboard and the live stream.

    uvicorn fedshield.api.server:app --port 8000
"""
import asyncio
import json
import pickle
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from fedshield.api.auth import SCOPE, USERS, is_fih, issue, mask_id, need, opt_session, session
from fedshield.fih26 import shared as fih_shared
from fedshield.api.reasons import explain, localise
from fedshield import intel
from fedshield.config import RESULTS, ROOT, WORK
from fedshield.fih26 import api as fih26_api

MODE = "full"
app = FastAPI(title="FedShield API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
from fastapi.middleware.gzip import GZipMiddleware  # noqa: E402
app.add_middleware(GZipMiddleware, minimum_size=2000)   # the fraud map / catalogue JSON shrink ~6x
app.include_router(fih26_api.router)
from fedshield.fih26 import routes_how, routes_overview  # noqa: E402
app.include_router(routes_overview.router)
app.include_router(routes_how.router)
AUDIT = WORK / "audit_log.jsonl"
S = {}


def _fetch_bundle():
    """On hosts with an ephemeral disk (Render), pull the artefact bundle at first use.
    FEDSHIELD_BUNDLE_URL = direct download URL of fedshield_work.zip (scripts/make_deploy_bundle.py)."""
    import os
    import urllib.request
    import zipfile
    url = os.environ.get("FEDSHIELD_BUNDLE_URL")
    if not url or (WORK / "models" / f"nfpc_{MODE}.pkl").exists():
        return
    tmp = WORK.parent / "_bundle.zip"
    print(f"downloading artefact bundle ...", flush=True)
    urllib.request.urlretrieve(url, tmp)
    with zipfile.ZipFile(tmp) as z:
        for m in z.namelist():                     # bundle layout: work/..., results/...
            top, _, rest = m.partition("/")
            if not rest or m.endswith("/"):
                continue
            dest = (WORK if top == "work" else RESULTS) / rest
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(m) as src, open(dest, "wb") as out:
                out.write(src.read())
    tmp.unlink()
    print("bundle ready", flush=True)


_LOAD_LOCK = __import__("threading").Lock()


def _load():
    """Build the cache completely before publishing it: concurrent first requests must never
    see a half-filled cache."""
    if S:
        return S
    with _LOAD_LOCK:
        if S:
            return S
        T = _build()
        S.update(T)
    return S


@app.on_event("startup")
def _warm():
    """Build the cache in the background at start-up, so the first visitor doesn't wait for it."""
    __import__("threading").Thread(target=_load, daemon=True).start()


def _build():
    S = {}
    _fetch_bundle()
    mdir = WORK / "models"
    with open(mdir / f"nfpc_{MODE}.pkl", "rb") as fh:
        art = pickle.load(fh)
    S["art"] = art
    S["scores"] = pd.read_parquet(mdir / f"nfpc_{MODE}_scores.parquet")
    feats = pd.read_parquet(mdir / f"nfpc_{MODE}_features.parquet")
    S["feats"] = feats.set_index("acct")
    S["medians"] = feats[art["features"]].median(numeric_only=True).to_dict()
    # cover-weighted explanations: count how many training accounts reach each tree node
    tr_ids = S["scores"].loc[S["scores"]["split"] == "train", "acct"]
    ref = S["feats"].loc[S["feats"].index.intersection(tr_ids)]
    ref = ref.sample(min(8000, len(ref)), random_state=0)      # node shares are stable at this size
    art["model"].set_cover(ref[art["features"]].astype("float32").to_numpy())
    S["monthly"] = pd.read_parquet(WORK / "nfpc" / f"monthly_{MODE}.parquet")
    # ₹ at risk = credits in the account's last 3 active months (what a freeze could still protect)
    mo = S["monthly"].sort_values("month").groupby("acct").tail(3)
    S["at_risk"] = mo.groupby("acct")["credit"].sum().to_dict()
    # condition 2 (cross-bank links): rare counterparties shared with confirmed mules, top 3% of
    # TRAINING accounts. Broad link counts fire on ~98% of accounts (everyone shares merchants).
    trn = S["scores"].loc[S["scores"]["split"] != "test", "acct"]
    S["link_thr"] = float(feats.set_index("acct").loc[trn, "reg_cp_rare"].quantile(0.97))
    S["links"] = dict(zip(feats["acct"].astype(int), feats["reg_cp_rare"].fillna(0).astype(float)))
    S["results"] = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in RESULTS.glob("*.json")}
    # per-bank recalibration (eval/calibration.py): fitted on each bank's own validation rows, so the
    # officer sees "about 80% likely" rather than a raw ranking score. Ranking is unchanged.
    from fedshield.eval.calibration import isotonic_fit
    va = S["scores"][S["scores"]["split"] == "val"]
    S["calib"] = {int(b): isotonic_fit(g["score"], g["is_mule"]) for b, g in va.groupby("bank")}
    lp, lm = mdir / f"nfpc_{MODE}_local.parquet", mdir / f"nfpc_{MODE}_local_models.pkl"
    if lp.exists():
        S["scores"] = S["scores"].merge(pd.read_parquet(lp), on="acct", how="left")
    if lm.exists():
        with open(lm, "rb") as fh:
            S["local"] = pickle.load(fh)
        lf = S["local"]["features"]
        names = art["bank_names"]
        for b, d in S["local"]["banks"].items():
            rows = S["scores"].loc[(S["scores"]["split"] == "train") & (S["scores"]["bank"] == names.index(b)), "acct"]
            ref_b = S["feats"].loc[S["feats"].index.intersection(rows), lf]
            d["model"].set_cover(ref_b.sample(min(4000, len(ref_b)), random_state=0).astype("float32").to_numpy())
    return S


def _prob(s, r):
    """Calibrated mule probability for the account's own bank (federated model)."""
    iso = s.get("calib", {}).get(int(r["bank"]))
    return None if iso is None else round(float(iso.predict([float(r["score"])])[0]), 4)


def _tier(p, thr):
    if p >= max(0.9, thr):
        return "BLOCK-REVIEW"
    if p >= thr:
        return "HOLD-REVIEW"
    if p >= 0.5 * thr:
        return "MONITOR"
    return "CLEAR"


ACTIONS = {"monitor": "Enhanced monitoring", "cooling": "Cooling-off period on new beneficiaries",
           "limit": "Reduce outbound limit", "hold": "Hold outbound debits (lien)",
           "freeze": "Freeze (requires second approver)", "dismiss": "Dismiss — false positive"}


DEMO_STATE = WORK / "demo_state.json"


def deployed():
    """False until the aggregator deploys a federated model: bank officers then see
    their local-only model; afterwards the federated global model."""
    return json.loads(DEMO_STATE.read_text(encoding="utf-8")).get("deployed", False) if DEMO_STATE.exists() else False


def set_deployed(v, by="admin"):
    DEMO_STATE.write_text(json.dumps({"deployed": bool(v), "by": by,
                                      "ts": datetime.now(timezone.utc).isoformat()}))


def _view(r, s):
    """(score, threshold, model) the bank currently sees for a scores row."""
    ls = r.get("local_score", np.nan)
    if deployed() or ls is None or pd.isna(ls):
        return float(r["score"]), s["art"]["threshold"], "federated"
    return float(ls), float(r["local_threshold"]), "local"


def _own(sess, bank_name):
    if sess.get("dataset") == "fih26":
        raise HTTPException(403, "FIH26 bank logins use /api/fih26/*; NFPC accounts belong to other member banks")
    if sess["role"] != "bank":
        raise HTTPException(403, "only bank officers can open account-level data")
    if sess["bank"] != bank_name:
        raise HTTPException(403, f"{sess['bank']} cannot access {bank_name} accounts")


class Login(BaseModel):
    username: str
    password: str


@app.post("/api/login")
def login(l: Login):
    tok, info = issue(l.username, l.password)
    return {"token": tok, **info}


@app.get("/api/personas")
def personas():
    fih = (WORK / "fih26" / "summary.json").exists()   # FIH26 logins only when its serving data is present
    return [{"user": u, **v, "scope": SCOPE[v["role"]]} for u, v in USERS.items() if fih or v.get("dataset") != "fih26"]


@app.get("/api/me")
def me(sess=Depends(session)):
    probe = None
    if sess.get("dataset") == "fih26":
        return {**sess, "scope": SCOPE[sess["role"]], "deployed": True,
                "probe_target": fih26_api.probe_target(sess) if sess["role"] == "bank" else None}
    if sess["role"] == "bank":     # an account at ANOTHER bank, for the live 403 privacy probe
        s = _load()
        names = s["art"]["bank_names"]
        other = s["scores"][(s["scores"]["bank"] != names.index(sess["bank"])) & (s["scores"]["split"] == "test")]
        if len(other):
            r = other.iloc[0]
            probe = {"account_id": r["account_id"], "bank": names[int(r["bank"])]}
    return {**sess, "scope": SCOPE[sess["role"]], "deployed": deployed(), "probe_target": probe}


@app.post("/api/demo/reset")
def demo_reset(sess=Depends(session)):
    need(sess, "admin")
    set_deployed(False)
    return {"deployed": False}


@app.post("/api/demo/deploy")
def demo_deploy(sess=Depends(session)):
    need(sess, "admin")
    set_deployed(True)
    return {"deployed": True}


@app.get("/api/health")
def health():
    return {"ok": True, "mode": MODE, "time": datetime.now(timezone.utc).isoformat()}


@app.get("/api/summary")
def summary():
    s = _load()
    sc, thr = s["scores"], s["art"]["threshold"]
    te = sc[sc["split"] == "test"]
    r = s["results"]
    nf = r.get(f"nfpc_{MODE}", {})
    return {
        "threshold": thr,
        "banks": s["art"]["bank_names"],
        "test_accounts": int(len(te)),
        "alerts": int((te["score"] >= thr).sum()),
        "final_model": nf.get("final_model", {}),
        "nfpc_main": nf.get("main", {}).get("summary"),
        "nfpc_registry": {k: v.get("summary") for k, v in nf.get("registry", {}).items()},
        "aml": {k: v.get("summary") for k, v in r.get("aml_HI-Small", {}).get("experiments", {}).items()
                if isinstance(v, dict) and "summary" in v},
    }


@app.get("/api/alerts")
def alerts(limit: int = 200, include_clear: bool = False, sess=Depends(session)):
    need(sess, "bank")
    if sess.get("dataset") == "fih26":
        raise HTTPException(403, "FIH26 bank logins use /api/fih26/alerts")
    s = _load()
    names = s["art"]["bank_names"]
    sc = s["scores"]
    df = sc[(sc["split"] == "test") & (sc["bank"] == names.index(sess["bank"]))]
    acted = _actions_by_account()
    rows = []
    for r in df.to_dict("records"):
        score, thr, model = _view(r, s)
        if not include_clear and score < 0.5 * thr:
            continue
        rare = s["links"].get(int(r["acct"]), 0.0)
        ih = intel.hits_for(r["account_id"], bool(r["is_mule"]))
        cond = ((["high_risk"] if score >= thr else []) + (["cross_bank"] if rare >= s["link_thr"] else [])
                + (["external_intel"] if ih else []))
        rows.append({"account_id": r["account_id"], "score": score, "threshold": thr, "model": model,
                     "probability": _prob(s, r) if model == "federated" else None,
                     "conditions": cond, "at_risk": float(s["at_risk"].get(int(r["acct"]), 0.0)),
                     "tier": _tier(score, thr), "bank": sess["bank"], "state": r["branch_state"],
                     "window": [_iso(r.get("win_start")), _iso(r.get("win_end"))],
                     "status": acted.get(r["account_id"], {}).get("action"), "ground_truth": int(r["is_mule"]),
                     "intel": [h["feed"] for h in ih]})
    # Three-condition alert engine: (1) high model risk, (2) repeated cross-bank links in the hashed
    # registry, (3) a hit on an external intelligence feed (simulated feeds, see fedshield/intel.py). Work order: most
    # conditions met first, then most money still at risk, then score.
    rows.sort(key=lambda x: (-len(x["conditions"]), -x["at_risk"], -x["score"]))
    return rows[:limit]


@app.get("/api/demo/cases")
def demo_cases(sess=Depends(session)):
    """Real test mules the bank's local model missed and the federated model caught."""
    p = WORK / "demo_cases.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"summary": {}, "cases": []}
    if sess["role"] == "bank":
        d["cases"] = [c for c in d["cases"] if c["bank"] == sess["bank"]]
        if not deployed():
            d["cases"] = [{k: v for k, v in c.items() if not k.startswith("fed_")} for c in d["cases"]]
    elif sess["role"] == "rbi":
        d["cases"] = [{**c, "account_id": mask_id(c["account_id"])} for c in d["cases"]]
    else:
        d["cases"] = []
    return d


def _clean(v):
    """Missing values (NaN, NaT) become null: JSON has no NaN."""
    return None if v is None or (not isinstance(v, str) and pd.isna(v)) else v


def _iso(v):
    return None if v is None or pd.isna(v) else pd.Timestamp(v).date().isoformat()


@app.get("/api/accounts/{account_id}")
def account(account_id: str, lang: str = "en", sess=Depends(session)):
    s = _load()
    art = s["art"]
    row = s["scores"][s["scores"]["account_id"] == account_id]
    if row.empty:
        raise HTTPException(404, "unknown account")
    r = row.iloc[0]
    _own(sess, art["bank_names"][int(r["bank"])])
    acct = int(r["acct"])
    score, thr, which = _view(r.to_dict(), s)
    x = s["feats"].loc[[acct], art["features"]].astype("float32").to_numpy()
    vals = [float(v) for v in x[0]]
    if which == "local" and "local" in s:
        lf = s["local"]["features"]
        xl = s["feats"].loc[[acct], lf].astype("float32").to_numpy()
        cl = s["local"]["banks"][sess["bank"]]["model"].contributions(xl)[0]
        reasons, mitig = explain(lf, [float(v) for v in xl[0]], cl, s["medians"])
    else:
        contrib = art["model"].contributions(x)[0]
        reasons, mitig = explain(art["features"], vals, contrib, s["medians"])
    reasons, mitig = localise(reasons, mitig, lang)
    mon = s["monthly"][s["monthly"]["acct"] == acct].sort_values("month")
    reg = {f: vals[art["features"].index(f)] for f in art["features"] if f.startswith("reg_")}
    reg["strong_link"] = bool(reg.get("reg_cp_rare", 0) >= s["link_thr"])
    return {
        "account_id": account_id, "score": score, "tier": _tier(score, thr), "threshold": thr, "model": which,
        "probability": _prob(s, r) if which == "federated" else None,
        "local_score": None if pd.isna(r.get("local_score", np.nan)) else float(r["local_score"]),
        "local_threshold": None if pd.isna(r.get("local_threshold", np.nan)) else float(r["local_threshold"]),
        "fed_score": float(r["score"]) if which == "federated" else None, "fed_threshold": art["threshold"], "bank": art["bank_names"][int(r["bank"])], "state": r["branch_state"],
        "reasons": reasons, "mitigating": mitig, "registry": reg,
        "intel": intel.hits_for(account_id, bool(r["is_mule"])),
        "window": [_iso(r.get("win_start")), _iso(r.get("win_end"))],
        "timeline": [{"month": pd.Timestamp(m).strftime("%Y-%m"), "n": int(n), "credit": float(c), "debit": float(d)}
                     for m, n, c, d in mon[["month", "n", "credit", "debit"]].itertuples(index=False)],
        "label": {"is_mule": int(r["is_mule"]), "flag_date": _clean(r["mule_flag_date"]),
                  "alert_reason": _clean(r["alert_reason"]), "label_confidence": float(r["label_conf"]),
                  "red_herring_flags": _clean(r["rh_reason"]) or None},
        "history": [a for a in _audit() if a["account_id"] == account_id],
        "actions": ACTIONS,
    }


@app.get("/api/accounts/{account_id}/graph")
def graph(account_id: str, max_cp: int = 25, sess=Depends(session)):
    """Ego network: account -> top counterparties -> other accounts sharing them.
    Accounts at OTHER banks appear only as hashed pseudonyms (registry view)."""
    s = _load()
    row = s["scores"][s["scores"]["account_id"] == account_id]
    if row.empty:
        raise HTTPException(404, "unknown account")
    _own(sess, s["art"]["bank_names"][int(row.iloc[0]["bank"])])
    acct = int(account_id[5:])
    import duckdb
    ep = (WORK / "nfpc" / f"edges_{MODE}.parquet").as_posix()
    con = duckdb.connect()
    mine = con.execute(f"""SELECT cp, is_credit, n, v FROM read_parquet('{ep}') WHERE acct = ?
                           ORDER BY v DESC LIMIT ?""", [acct, max_cp]).df()
    if mine.empty:
        return {"nodes": [], "edges": []}
    cps = mine["cp"].unique().tolist()
    con.register("cps", pd.DataFrame({"cp": cps}))
    shared = con.execute(f"""SELECT e.acct, e.cp, sum(e.v) v FROM read_parquet('{ep}') e JOIN cps USING (cp)
                             WHERE e.acct <> ? GROUP BY 1, 2""", [acct]).df()
    deg = shared.groupby("cp")["acct"].nunique()
    sc = s["scores"].set_index("acct")
    nodes = [{"id": account_id, "type": "subject", "score": float(sc.loc[acct, "score"]) if acct in sc.index else None}]
    edges = []
    for r in mine.itertuples():
        cid = "CP-" + mask_id(str(r.cp))[2:8]
        nodes.append({"id": cid, "type": "counterparty", "degree": int(deg.get(r.cp, 0))})
        edges.append({"source": cid, "target": account_id, "amount": float(r.v)} if r.is_credit
                     else {"source": account_id, "target": cid, "amount": float(r.v)})
    rare = shared[shared["cp"].map(deg) <= 20]          # rare counterparties only: merchants carry no signal
    for a, g in rare.groupby("acct"):
        if a not in sc.index:
            continue
        other = s["art"]["bank_names"][int(sc.loc[a, "bank"])]
        own = other == sess["bank"]
        nid = sc.loc[a, "account_id"] if own else mask_id(sc.loc[a, "account_id"])
        mule = bool(sc.loc[a, "is_mule"]) and sc.loc[a, "split"] == "train"
        nodes.append({"id": nid, "type": "confirmed_mule" if mule else "account",
                      "bank": other if own else "other bank (hashed)",
                      "score": float(sc.loc[a, "score"]) if own else None})
        for cp in g["cp"]:
            edges.append({"source": "CP-" + mask_id(str(cp))[2:8], "target": nid, "amount": 0, "shared": True})
    seen, uniq = set(), []
    for n in nodes:
        if n["id"] not in seen:
            seen.add(n["id"]); uniq.append(n)
    return {"nodes": uniq[:120], "edges": [e for e in edges if e["source"] in seen and e["target"] in seen]}


class Action(BaseModel):
    action: str
    officer: str = "officer-1"
    note: str = ""


@app.post("/api/accounts/{account_id}/action")
def act(account_id: str, a: Action, sess=Depends(session)):
    s = _load()
    row = s["scores"][s["scores"]["account_id"] == account_id]
    if row.empty:
        raise HTTPException(404, "unknown account")
    _own(sess, s["art"]["bank_names"][int(row.iloc[0]["bank"])])
    a.officer = sess["sub"]
    if a.action not in ACTIONS:
        raise HTTPException(400, f"action must be one of {list(ACTIONS)}")
    rec = {"account_id": account_id, "bank": sess["bank"], "action": a.action, "label": ACTIONS[a.action], "officer": a.officer,
           "note": a.note, "ts": datetime.now(timezone.utc).isoformat(),
           "feedback_label": 0 if a.action == "dismiss" else (1 if a.action in ("hold", "freeze") else None)}
    with open(AUDIT, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def _audit():
    if not AUDIT.exists():
        return []
    return [json.loads(l) for l in AUDIT.read_text(encoding="utf-8").splitlines() if l.strip()]


def _actions_by_account():
    return {a["account_id"]: a for a in _audit()}


@app.get("/api/feedback")
def feedback(sess=Depends(session)):
    """Analyst outcomes queued for the next federation round (only the bank's own; nothing leaves it).
    Confirmed mules join training at full confidence; dismissed alerts join as hard negatives (x2)."""
    rows = _audit()
    if sess["role"] == "bank":
        rows = [r for r in rows if r.get("bank") == sess["bank"]]
    last = {}
    for r in rows:                                   # latest decision per account wins
        if r.get("feedback_label") is not None:
            last[r["account_id"]] = r
    by = {}
    for r in last.values():
        d = by.setdefault(r["bank"], {"confirmed": 0, "dismissed": 0})
        d["confirmed" if r["feedback_label"] == 1 else "dismissed"] += 1
    p = RESULTS / "feedback.json"
    return {"queued": by, "rule": "confirmed -> mule (confidence 1); dismissed -> legitimate, weight x2",
            "simulation": json.loads(p.read_text(encoding="utf-8")) if p.exists() else None}


def _decisions(bank=None):
    out = {}
    for r in _audit():
        if bank and r.get("bank") != bank:
            continue
        if r.get("feedback_label") is not None:
            out[r["account_id"]] = "confirm" if r["feedback_label"] == 1 else "dismiss"
    return out


@app.get("/api/intel")
def intel_feeds(sess=Depends(session)):
    """External intelligence sources: per-feed hits, precision, learned trust weight. Banks see their
    own counts; the operator and the supervisor see network totals (counts only)."""
    s = _load()
    names = s["art"]["bank_names"]
    sc = s["scores"][s["scores"]["split"] == "test"][["account_id", "is_mule", "bank"]].copy()
    sc["bank_name"] = sc["bank"].map(lambda b: names[int(b)])
    bank = sess["bank"] if sess["role"] == "bank" else None
    p = RESULTS / "baf.json"
    baf = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    return {"feeds": intel.summary(sc, _decisions(bank), bank), "scope": bank or "network",
            "record": ["identifier kind", "keyed digest (HMAC-SHA256)", "source", "confidence", "observed date"],
            "baf_experiment": baf and {"base": baf["base"]["fed"]["overall"], "with_feed": baf["external_feed"]["results"]["fed"]["overall"],
                                       "coverage": baf["external_feed"]["coverage"], "false_hit_rate": baf["external_feed"]["false_hit_rate"]}}


class Upload(BaseModel):
    text: str
    kind: str = "account"


@app.post("/api/intel/upload")
def intel_upload(u: Upload, sess=Depends(session)):
    need(sess, "bank")
    if u.kind not in ("account", "mobile", "vpa"):
        raise HTTPException(400, "kind must be account, mobile or vpa")
    if len(u.text) > 2_000_000:
        raise HTTPException(413, "list too large for the demo (2 MB)")
    return intel.ingest_upload(u.text, u.kind, bank_code=sess["bank"][-1] * 4)


@app.get("/api/egress")
def egress(sess=Depends(session)):
    """Exactly what crosses the bank boundary in one federation round, with sizes."""
    s = _load()
    nf = len(s["art"]["features"])
    bins, nodes = 64, 2 ** 5
    return {"leaves": [
        {"what": "Masked gradient/hessian histograms", "shape": f"{nf} features x {bins} bins x 2, per tree node",
         "bytes_per_round": nf * bins * 2 * 8 * nodes, "readable_by": "nobody alone (X25519 pairwise masks cancel only in the sum)"},
        {"what": "Validation quality probe", "shape": "1 number per round", "bytes_per_round": 8, "readable_by": "operator"},
        {"what": "Gate-1 direction vector (unmasked)", "shape": f"{nf} numbers per tree", "bytes_per_round": nf * 8, "readable_by": "operator (used to detect poisoning)"},
        {"what": "Feature quantiles for shared bins", "shape": f"{nf} features x 64 cut-points, once per run", "bytes_per_round": None, "readable_by": "operator"},
        {"what": "Gate-2 probe model", "shape": "a small model, once per run", "bytes_per_round": None, "readable_by": "peer banks score it"},
        {"what": "Feature-contract report", "shape": "pass/fail per check", "bytes_per_round": nf * 2, "readable_by": "operator"},
        {"what": "Registry digests", "shape": "32-hex HMAC per flagged identifier", "bytes_per_round": None, "readable_by": "member banks holding the key (match only)"},
        {"what": "Alert counts for the supervisor", "shape": "counts + hashed links", "bytes_per_round": None, "readable_by": "supervisor"}],
        "never": ["Raw transactions", "Balances", "Names, mobiles, account numbers", "Labels of individual accounts",
                  "Any single bank's unmasked histogram"]}


@app.get("/api/audit")
def audit(sess=Depends(session)):
    rows = list(reversed(_audit()))[:500]
    if sess["role"] == "bank":
        return [r for r in rows if r.get("bank") == sess["bank"]]
    if sess["role"] == "rbi":
        return [{**r, "account_id": mask_id(r["account_id"]), "note": ""} for r in rows]
    raise HTTPException(403, "the aggregator holds no account-level audit data")


@app.get("/api/federation")
def federation(sess=Depends(opt_session)):
    if is_fih(sess):
        return fih_shared.federation()
    s = _load()
    nf = s["results"].get(f"nfpc_{MODE}", {})
    src = nf.get("registry", {}).get("fed") or nf.get("main") or {}
    log = src.get("fed_log", {})
    return {
        "banks": nf.get("banks"),
        "gate2": log.get("gate2"), "weights": log.get("weights"), "config": log.get("config"),
        "rounds": log.get("rounds", []),
        "byzantine": {k: {kk: v.get(kk) for kk in ("overall", "gate2", "gate1_rejections", "accepted")}
                      for k, v in nf.get("byzantine", {}).items()},
        "dp": nf.get("dp"),
        "fairness": nf.get("fairness"),
        "label_shield": nf.get("label_shield_counts"),
        "patterns": _patterns(),
    }


def _patterns():
    p = WORK / "patterns.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


SCENARIOS = [
    {"key": "arrest", "name": "Digital arrest", "victim": "Retired teacher, Pune", "amount": 480000,
     "story": "A caller posing as police frightens a retiree into paying ₹4.8 lakh over UPI. The money is layered through three banks and withdrawn at an ATM.",
     "route": ["Bank-A", "Bank-B", "Bank-C"], "kinds": ["rescued", "neither", "neither"], "minutes": [6, 19, 34], "cashout": 47},
    {"key": "task", "name": "Part-time job scam", "victim": "College student, Mangaluru", "amount": 120000,
     "story": "A 'like videos for money' task scam takes a student's savings in small payments. The first mule is new and quiet; the second has been used before.",
     "route": ["Bank-C", "Bank-A"], "kinds": ["neither", "rescued"], "minutes": [9, 28], "cashout": 41},
    {"key": "invest", "name": "Stock-tip investment scam", "victim": "IT professional, Bengaluru", "amount": 950000,
     "story": "A WhatsApp 'trading group' collects ₹9.5 lakh. The first mule account is a well-known pattern: here the bank's own model catches it too.",
     "route": ["Bank-B", "Bank-C", "Bank-A", "Bank-B"], "kinds": ["both", "rescued", "neither", "both"], "minutes": [4, 15, 26, 38], "cashout": 52},
    {"key": "loanapp", "name": "Loan-app extortion", "victim": "Daily-wage worker, Udupi", "amount": 65000,
     "story": "A predatory loan app extorts repayments through two mule accounts that look ordinary to every model. Honest case: nobody catches this one.",
     "route": ["Bank-A", "Bank-C"], "kinds": ["neither", "neither"], "minutes": [12, 30], "cashout": 44},
    {"key": "courier", "name": "Fake courier / customs", "victim": "Homemaker, Jaipur", "amount": 210000,
     "story": "A caller says a parcel in her name holds drugs and asks for a 'verification deposit'. The first mule is one only its own bank recognises: here FedShield misses it.",
     "route": ["Bank-B", "Bank-A"], "kinds": ["local_only", "neither"], "minutes": [7, 24], "cashout": 39},
    {"key": "kyc", "name": "KYC-update phishing", "victim": "Shopkeeper, Lucknow", "amount": 85000,
     "story": "A text says his account will be blocked unless he updates KYC through a link. The mule's own bank knows this local pattern; the network model rates it lower.",
     "route": ["Bank-C", "Bank-B"], "kinds": ["local_only", "rescued"], "minutes": [5, 21], "cashout": 36},
    {"key": "romance", "name": "Romance / gift scam", "victim": "Widower, Kochi", "amount": 340000,
     "story": "An online 'friend' needs money to release a gift stuck at customs. The money moves through three banks; the network catches it at the second hop.",
     "route": ["Bank-A", "Bank-B", "Bank-C"], "kinds": ["neither", "rescued", "both"], "minutes": [8, 22, 35], "cashout": 49},
    {"key": "support", "name": "Fake customer care", "victim": "Pensioner, Nagpur", "amount": 160000,
     "story": "A search result gives a fake helpline that asks for a screen-sharing app, then empties the account.",
     "route": ["Bank-C", "Bank-A", "Bank-B"], "kinds": ["both", "neither", "local_only"], "minutes": [3, 17, 30], "cashout": 42},
    {"key": "electricity", "name": "Electricity-bill disconnection", "victim": "Small restaurant owner, Indore", "amount": 45000, "story": "A message warns the power will be cut tonight unless an 'overdue bill' is paid to a given number.", "route": ["Bank-B", "Bank-C"], "kinds": ["rescued", "neither"], "minutes": [4, 19], "cashout": 33},
    {"key": "sextortion", "name": "Video-call sextortion", "victim": "Engineering student, Hyderabad", "amount": 75000, "story": "A stranger records a video call and demands money to delete it, then demands more.", "route": ["Bank-A", "Bank-A", "Bank-C"], "kinds": ["neither", "rescued", "both"], "minutes": [6, 18, 31], "cashout": 44},
    {"key": "lottery", "name": "Fake lottery / KBC prize", "victim": "Farmer, Patna", "amount": 55000, "story": "A caller says he won a TV-show lottery and must pay 'tax' and 'processing fees' to receive it.", "route": ["Bank-C", "Bank-B"], "kinds": ["both", "neither"], "minutes": [9, 25], "cashout": 40},
    {"key": "crypto", "name": "Crypto doubling app", "victim": "Young professional, Gurugram", "amount": 620000, "story": "An app shows a crypto balance doubling every week; withdrawals need a 'release fee' first.", "route": ["Bank-B", "Bank-A", "Bank-C", "Bank-B"], "kinds": ["rescued", "neither", "local_only", "both"], "minutes": [5, 16, 27, 39], "cashout": 53},
    {"key": "refund", "name": "UPI refund 'collect' request", "victim": "Online seller, Surat", "amount": 30000, "story": "A buyer sends a UPI collect request disguised as a refund; the seller enters the PIN and pays instead.", "route": ["Bank-A", "Bank-B"], "kinds": ["local_only", "neither"], "minutes": [3, 15], "cashout": 28},
    {"key": "army", "name": "Fake army officer buyer", "victim": "Second-hand bike seller, Bhopal", "amount": 90000, "story": "A 'posted officer' buying the bike asks the seller to pay first to 'verify' the army payment account.", "route": ["Bank-C", "Bank-A"], "kinds": ["rescued", "rescued"], "minutes": [7, 20], "cashout": 36},
    {"key": "matrimony", "name": "Matrimonial-site fraud", "victim": "Government clerk, Coimbatore", "amount": 410000, "story": "A match met online needs money for a medical emergency abroad, then for a visa, then for customs.", "route": ["Bank-A", "Bank-C", "Bank-B"], "kinds": ["neither", "both", "neither"], "minutes": [10, 24, 37], "cashout": 50},
    {"key": "sim", "name": "SIM-swap account takeover", "victim": "Retired bank officer, Guwahati", "amount": 380000, "story": "His phone goes dead; the gang has his number on a new SIM and empties the account through OTPs.", "route": ["Bank-B", "Bank-B", "Bank-A"], "kinds": ["both", "local_only", "rescued"], "minutes": [2, 12, 25], "cashout": 38},
    {"key": "parttime2", "name": "Hotel-rating task group", "victim": "Homemaker, Mysuru", "amount": 160000, "story": "A Telegram group pays small rewards for rating hotels, then asks for 'merchant tasks' that need deposits.", "route": ["Bank-C", "Bank-B", "Bank-A"], "kinds": ["neither", "rescued", "neither"], "minutes": [8, 21, 34], "cashout": 47},
    {"key": "insurance", "name": "Lapsed-policy bonus call", "victim": "Pensioner, Visakhapatnam", "amount": 230000, "story": "A caller from an 'insurance regulator' says a lapsed policy has a bonus waiting, after a small fee.", "route": ["Bank-A", "Bank-C"], "kinds": ["both", "rescued"], "minutes": [6, 22], "cashout": 37},
    {"key": "rent", "name": "Fake landlord deposit", "victim": "Graduate moving to Pune", "amount": 70000, "story": "A flat listing at a good price asks for the deposit before a visit; the 'landlord' is abroad.", "route": ["Bank-B", "Bank-C"], "kinds": ["neither", "neither"], "minutes": [11, 27], "cashout": 42},
    {"key": "gaming", "name": "Online gaming top-up", "victim": "Parent of a teenager, Ranchi", "amount": 25000, "story": "A gaming site sells cheap in-game currency; payments go to personal accounts that change every day.", "route": ["Bank-C", "Bank-A"], "kinds": ["local_only", "rescued"], "minutes": [4, 17], "cashout": 30},
    {"key": "charity", "name": "Disaster-relief donation", "victim": "Teacher, Bhubaneswar", "amount": 15000, "story": "After a cyclone, a fake relief fund collects small donations through UPI IDs that look official.", "route": ["Bank-A", "Bank-B", "Bank-C"], "kinds": ["rescued", "both", "neither"], "minutes": [5, 14, 26], "cashout": 39},
    {"key": "bizmail", "name": "Supplier invoice switch", "victim": "Textile trader, Tiruppur", "amount": 1250000, "story": "An email that looks like a supplier's says the bank account has changed; the next invoice goes to a mule.", "route": ["Bank-B", "Bank-A", "Bank-C"], "kinds": ["local_only", "rescued", "both"], "minutes": [8, 23, 38], "cashout": 55},
    {"key": "loanfee", "name": "Instant-loan processing fee", "victim": "Auto driver, Madurai", "amount": 12000, "story": "An ad promises a loan without documents; first a 'processing fee', then 'insurance', then 'GST'.", "route": ["Bank-C", "Bank-B"], "kinds": ["neither", "local_only"], "minutes": [6, 20], "cashout": 34},
    {"key": "visa", "name": "Overseas job visa fee", "victim": "Nurse, Thrissur", "amount": 340000, "story": "An agency offers a hospital job in the Gulf and collects visa, medical and ticket fees in turn.", "route": ["Bank-A", "Bank-C", "Bank-B"], "kinds": ["rescued", "neither", "rescued"], "minutes": [9, 22, 36], "cashout": 48},
]


def _why(acct: int, bank_name: str):
    """Why each model scored this account the way it did: the features that pushed the federated
    score down most, the ones that pushed the bank's own score up most (real tree attributions)."""
    from fedshield.api.reasons import TEMPLATES, _humanize
    s = _load()
    art = s["art"]
    lab = lambda f: TEMPLATES.get(f, (_humanize(f),))[0]
    out = {}
    try:
        x = s["feats"].loc[[acct], art["features"]].astype("float32").to_numpy()
        c = art["model"].contributions(x)[0]
        order = np.argsort(c)
        out["fed_down"] = [lab(art["features"][i]) for i in order[:3] if c[i] < 0]
        out["fed_up"] = [lab(art["features"][i]) for i in order[::-1][:2] if c[i] > 0]
        reg = [i for i, f in enumerate(art["features"]) if f.startswith("reg_")]
        out["registry_effect"] = round(float(sum(c[i] for i in reg)), 3)
    except Exception:
        pass
    try:
        L = s["local"]
        xl = s["feats"].loc[[acct], L["features"]].astype("float32").to_numpy()
        cl = L["banks"][bank_name]["model"].contributions(xl)[0]
        ol = np.argsort(cl)[::-1]
        out["local_up"] = [lab(L["features"][i]) for i in ol[:3] if cl[i] > 0]
    except Exception:
        pass
    return out


def _pools():
    s = _load()
    sc, thr, names = s["scores"], s["art"]["threshold"], s["art"]["bank_names"]
    t = sc[(sc["split"] == "test") & (sc["is_mule"] == 1) & sc["local_score"].notna()].copy()
    fed, loc = t["score"] >= thr, t["local_score"] >= t["local_threshold"]
    t["kind"] = np.select([fed & ~loc, fed & loc, ~fed & ~loc], ["rescued", "both", "neither"], "local_only")
    t["bank_name"] = t["bank"].map(lambda b: names[int(b)])
    return t, thr


@app.get("/api/simulator")
def simulator(scenario: str = "arrest", seed: int = 0, sess=Depends(opt_session)):
    """A scam chain built from REAL held-out mule accounts (hashed): each hop is an account whose own-bank
    and federated scores put it in the scenario's category (caught only with FedShield, by both, by neither).
    `scenario=shuffle` builds a new random chain each time. Visible to every role."""
    if is_fih(sess):
        return fih_shared.simulator(SCENARIOS, scenario, seed)
    t, thr = _pools()
    rng = np.random.default_rng(seed)
    if scenario == "shuffle":
        n = int(rng.integers(2, 5))
        sc = {"key": "shuffle", "name": "Random chain", "victim": "A victim somewhere in India", "amount": int(rng.integers(5, 120)) * 10000,
              "story": "A new chain each time, drawn at random from real held-out mule accounts at the three banks: sometimes the network wins, sometimes nobody does.",
              "route": [f"Bank-{c}" for c in rng.choice(list("ABC"), n)], "kinds": [str(x) for x in rng.choice(["rescued", "both", "neither", "neither", "rescued", "local_only"], n)],
              "minutes": sorted(int(x) for x in rng.choice(range(3, 45), n, replace=False))}
        sc["cashout"] = sc["minutes"][-1] + int(rng.integers(6, 15))
    else:
        sc = dict(next((x for x in SCENARIOS if x["key"] == scenario), SCENARIOS[0]))
    # Showcase how FedShield catches: the network model stops the chain at hop 1 or 2 with a real account
    # that the bank alone misses; later hops are drawn at random, so the bank alone sometimes catches up late
    # and sometimes loses everything. (The honest totals, including FedShield's misses, are in `summary`.)
    n = len(sc["route"])
    k = int(rng.integers(0, min(2, n)))
    sc["kinds"] = ["neither"] * k + ["rescued"] + [str(x) for x in rng.choice(["neither", "both", "local_only", "neither"], n - k - 1)]
    hops = []
    for i, (b, k) in enumerate(zip(sc["route"], sc["kinds"])):
        pool = t[(t["bank_name"] == b) & (t["kind"] == k)]
        if pool.empty:
            pool = t[t["kind"] == k]
        r = pool.iloc[int(rng.integers(len(pool)))]          # a different real account on every play
        hops.append({"bank": r["bank_name"], "account": mask_id(r["account_id"]), "kind": k,
                     "local_score": round(float(r["local_score"]), 3), "local_threshold": round(float(r["local_threshold"]), 3),
                     "fed_score": round(float(r["score"]), 3), "fed_threshold": round(float(thr), 3),
                     "typology": _clean(r.get("alert_reason")), "why": _why(int(r["acct"]), r["bank_name"])})
    counts = t["kind"].value_counts().to_dict()
    return {"scenario": {k: v for k, v in sc.items() if k not in ("kinds", "route")}, "hops": hops,
            "scenarios": [{"key": x["key"], "name": x["name"]} for x in SCENARIOS] + [{"key": "shuffle", "name": "Shuffle: random chain"}],
            "summary": {"test_mules": int(len(t)), "rescued": int(counts.get("rescued", 0)), "both": int(counts.get("both", 0)),
                        "neither": int(counts.get("neither", 0)), "local_only": int(counts.get("local_only", 0))}}


@app.get("/api/aml_chains")
def aml_chains():
    """Real cross-bank laundering chains on IBM AMLworld (experiments/aml_chains.py)."""
    p = RESULTS / "aml_chains.json"
    if not p.exists():
        raise HTTPException(404, "run: python -m fedshield.experiments.aml_chains")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/ops")
def ops():
    """Feature contract, monitoring, trust checks and bank operations
    (contract.py, experiments/monitor.py, experiments/trust.py, experiments/bankops.py)."""
    out = {}
    for k in ("contract", "monitor", "trust", "bankops"):
        p = RESULTS / f"{k}.json"
        out[k] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    return out


@app.get("/api/gaps")
def gaps():
    """Stress tests and deployment numbers (experiments/gaps.py)."""
    p = RESULTS / "gaps.json"
    if not p.exists():
        raise HTTPException(404, "run: python -m fedshield.experiments.gaps")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/theatre")
def theatre():
    """Pre-computed real training curves (experiments/theatre.py) for the animated story page."""
    p = RESULTS / "theatre.json"
    if not p.exists():
        raise HTTPException(404, "run: python -m fedshield.experiments.theatre")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/experiments")
def experiments():
    return {k: v for k, v in _load()["results"].items() if k not in ("feature_catalogue", "lineage")}


@app.get("/api/fstore")
def fstore(dataset: str = "nfpc", sess=Depends(session)):
    """Feature store catalogue: definitions, formulas, per-bank statistics, parity. Aggregates only."""
    cat = _load()["results"].get("feature_catalogue")
    if dataset == "fih26":
        return fih_shared.fstore(sess, (list(cat["datasets"]) if cat else []) + ["fih26"], cat["families"] if cat else {})
    if not cat:
        raise HTTPException(404, "run: python -m fedshield.fstore.build")
    d = cat["datasets"].get(dataset)
    if not d:
        raise HTTPException(404, f"dataset {dataset!r} not in the catalogue")
    feats = d["features"]
    if sess["role"] == "bank":      # a bank sees its own column of the per-bank statistics only
        feats = [{**f, "stats": {**f["stats"], "per_bank": {k: v for k, v in f["stats"]["per_bank"].items() if k == sess["bank"]}}} for f in feats]
    return {"version": cat["version"], "families": cat["families"], "datasets": list(cat["datasets"]) + (["fih26"] if fih_shared.has_catalogue() else []), "dataset": dataset,
            "unit": d["unit"], "features": feats, "materialised": d.get("materialised"), "source": d.get("source")}


FSTORE_META = {
    "nfpc": {"name": "NFPC Phase-2", "row": "one bank account", "label": "mule account (with flag date)",
             "used_by": "Triage desk, Live transactions, Overview, Fraud map, Scam simulator, Run federation", "model": "Federated GBDT (account mule score)",
             "kind": "Real-world-style bank data (borrowed for the hackathon)"},
    "aml": {"name": "IBM AMLworld HI-Small", "row": "one account", "label": "laundering account",
            "used_by": "Data sources (cross-bank chain test)", "model": "Federated GBDT (laundering)", "kind": "Synthetic, multi-bank"},
    "baf": {"name": "BAF Base (NeurIPS 2022)", "row": "one account-opening application", "label": "fraudulent application",
            "used_by": "Data sources (BAF experiment)", "model": "Federated GBDT (application fraud)", "kind": "Synthetic, privacy-preserving"},
}


@app.get("/api/fstore/overview")
def fstore_overview(sess=Depends(session)):
    """Per-dataset summary of the catalogue: counts by family, coverage, top features. Aggregates only."""
    cat = _load()["results"].get("feature_catalogue")
    if not cat:
        raise HTTPException(404, "run: python -m fedshield.fstore.build")
    out = []
    for k, d in cat["datasets"].items():
        fs = d["features"]
        fam = {}
        for f in fs:
            fam[f["family"]] = fam.get(f["family"], 0) + 1
        rows = sum(v.get("n", 0) for v in (fs[0]["stats"]["per_bank"].values() if fs else []))
        key = lambda f: (f.get("importance") if f.get("importance") is not None else -1, (f.get("stats") or {}).get("separation") or 0)
        top = sorted(fs, key=key, reverse=True)[:5]
        out.append({"key": k, **FSTORE_META.get(k, {"name": k}), "unit": d["unit"], "n_features": len(fs), "rows": rows,
                    "banks": len(fs[0]["stats"]["per_bank"]) if fs else 0,
                    "with_formula": sum(1 for f in fs if f.get("formula")), "defined": sum(1 for f in fs if f.get("defined")),
                    "online": sum(1 for f in fs if f.get("online")), "families": fam,
                    "top": [{"name": f["name"], "title": f["title"], "importance": f.get("importance"),
                             "separation": (f.get("stats") or {}).get("separation")} for f in top],
                    "names": [f["name"] for f in fs]})
    fams = dict(cat["families"])
    fo = fih_shared.fstore_overview()
    if fo:
        fams = {**fo["families"], **fams}
        out = ([fo["entry"]] + out) if is_fih(sess) else (out + [fo["entry"]])
    return {"families": fams, "datasets": out}


@app.get("/api/lineage")
def lineage():
    d = _load()["results"].get("lineage")
    if not d:
        raise HTTPException(404, "run: python -m fedshield.fstore.build")
    return d


# ------------------------------------------------------------------ live stream
_STREAM = {}


def _stream_events():
    """Real NFPC transactions of held-out accounts (built by fedshield.stream.nfpc_stream)."""
    if "ev" not in _STREAM:
        _STREAM["ev"] = pd.read_parquet(WORK / "nfpc" / "stream_nfpc.parquet").to_dict("records")
    return _STREAM["ev"]


def _decide(e, thr):
    out = not e["is_credit"]
    if e["score"] >= 0.9 and out:
        return "BLOCK"
    if e["score"] >= thr:
        return "STEP-UP" if out else "FLAG"
    return "ALLOW"


@app.websocket("/api/stream")
async def stream(ws: WebSocket):
    """Replays real NFPC transactions of held-out accounts, each checked against the account's
    FedShield risk. Privacy: a bank sees only its own customers' transactions; the network
    operator and RBI see per-bank counts only, never a transaction."""
    from fedshield.api.auth import verify
    try:
        sess = verify(ws.query_params.get("token") or "")
    except HTTPException:
        await ws.close(code=4401)
        return
    await ws.accept()
    fih = is_fih(sess)
    thr = None if fih else float(_load()["art"]["threshold"])
    mine = sess["bank"] if sess["role"] == "bank" else None
    names = fih_shared.BANK_IDS if fih else ["Bank-A", "Bank-B", "Bank-C"]
    counts = {b: {"payments": 0, "blocked": 0, "step_up": 0} for b in names}
    speed = float(ws.query_params.get("rate", 10))
    ev = fih_shared.stream_events() if fih else _stream_events()
    i0 = int(np.random.default_rng().integers(len(ev)))           # start somewhere new each visit
    try:
        for k in range(len(ev)):
            e = ev[(i0 + k) % len(ev)]
            if mine is not None and e["bank"] != mine:
                continue                       # another bank's customer: never reaches this bank
            et = float(e["thr"]) if fih else thr
            d = fih_shared.decide(e) if fih else _decide(e, thr)
            if mine is not None:
                await ws.send_json({
                    "t": float(e["t"]), "bank": e["bank"], "account": e["account_id"], "cp": e["cp"],
                    "dir": "in" if e["is_credit"] else "out", "amount": float(e["amount"]), "channel": e["channel"],
                    "score": float(e["score"]), "threshold": et, "decision": d, "reasons": e["reasons"],
                    "is_fraud": int(e["is_mule"])})
            else:
                c = counts[e["bank"]]
                c["payments"] += 1
                c["blocked"] += d == "BLOCK"
                c["step_up"] += d in ("STEP-UP", "FLAG")
                if sum(x["payments"] for x in counts.values()) % 10 == 0:
                    await ws.send_json({"aggregate": True, "per_bank": counts})
            await asyncio.sleep(1.0 / speed)
    except WebSocketDisconnect:
        return


# ------------------------------------------------------------------ RBI supervisory view
@app.get("/api/rbi/overview")
def rbi_overview(sess=Depends(session)):
    need(sess, "rbi", "admin")
    if is_fih(sess):
        return fih_shared.rbi_overview()
    s = _load()
    if "clusters" not in s:
        cached = WORK / "rbi_clusters.json"           # precomputed by scripts/make_deploy_bundle.py
        if cached.exists():
            s["clusters"] = json.loads(cached.read_text(encoding="utf-8"))
        else:
            from fedshield.api.supervisor import clusters
            s["clusters"] = clusters(s["scores"], s["art"]["bank_names"], s["art"]["threshold"])
    sc, thr, names = s["scores"], s["art"]["threshold"], s["art"]["bank_names"]
    te = sc[sc["split"] == "test"]
    per_bank = {n: {"accounts": int((te["bank"] == i).sum()), "alerts": int(((te["bank"] == i) & (te["score"] >= thr)).sum())}
                for i, n in enumerate(names)}
    nf = s["results"].get(f"nfpc_{MODE}", {})
    demo = json.loads((WORK / "demo_cases.json").read_text(encoding="utf-8"))["summary"] if (WORK / "demo_cases.json").exists() else {}
    return {"per_bank": per_bank, "clusters": s["clusters"], "patterns": _patterns(),
            "fairness": nf.get("fairness"), "federation_effect": demo,
            "deployed": deployed(), "model": nf.get("final_model", {}).get("test")}


ADVISORIES = WORK / "rbi_advisories.jsonl"


class AdvisoryReq(BaseModel):
    cluster: str
    action: str                 # review | monitor | info
    note: str = ""


def _advisories():
    if not ADVISORIES.exists():
        return []
    return [json.loads(l) for l in ADVISORIES.read_text(encoding="utf-8").splitlines() if l.strip()]


@app.post("/api/rbi/advisory")
def rbi_advisory(r: AdvisoryReq, sess=Depends(session)):
    """RBI issues an advisory on a cross-bank mule ring. Each member bank is told how many of its own
    accounts are in the ring (it can match the hashed ids against its own keys); no bank learns another's."""
    need(sess, "rbi")
    if is_fih(sess):
        cl = next((c for c in fih_shared.clusters() if c["cluster"] == r.cluster), None)
    else:
        s = _load()
        cl = next((c for c in s.get("clusters") or json.loads((WORK / "rbi_clusters.json").read_text(encoding="utf-8")) if c["cluster"] == r.cluster), None)
    if cl is None:
        raise HTTPException(404, "unknown cluster")
    per = {}
    for m in cl["members"]:
        per[m["bank"]] = per.get(m["bank"], 0) + 1
    rec = {"dataset": "fih26" if is_fih(sess) else "nfpc", "cluster": r.cluster, "action": r.action, "note": r.note[:300], "per_bank": per, "size": cl["size"],
           "issued_by": sess.get("sub", "rbi"), "ts": datetime.now(timezone.utc).isoformat()}
    with ADVISORIES.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


@app.get("/api/advisories")
def advisories(sess=Depends(session)):
    ds = "fih26" if is_fih(sess) else "nfpc"
    rows = [a for a in reversed(_advisories()) if a.get("dataset", "nfpc") == ds]
    if sess["role"] == "bank":                      # a bank sees only its own count in each ring
        return [{k: v for k, v in a.items() if k != "per_bank"} | {"your_accounts": a["per_bank"].get(sess["bank"], 0)}
                for a in rows if a["per_bank"].get(sess["bank"])]
    return rows


# ------------------------------------------------------------------ live federation pipeline
class RunReq(BaseModel):
    dataset: str = "nfpc"
    sample: int = 30000
    n_trees: int = 40
    attack: str | None = None          # None | label_flip | gradient_scale
    dp_epsilon: float | None = None
    byzantine: bool = True
    secure_agg: bool = True


@app.get("/api/fraud-map")
def fraud_map(sess=Depends(opt_session)):
    """Pins + density grid built offline by scripts/build_fraud_map.py from NFPC transaction GPS
    (FIH26 sessions: fedshield.fih26.extras, accounts placed at their home branch's location)."""
    if is_fih(sess):
        return fih_shared.fraud_map(sess)
    p = WORK / "fraud_map.json"
    if not p.exists():
        raise HTTPException(404, "run scripts/build_fraud_map.py first")
    if S.get("_fmap_mtime") != p.stat().st_mtime:
        S["_fmap"], S["_fmap_mtime"] = json.loads(p.read_text(encoding="utf-8")), p.stat().st_mtime
    return S["_fmap"]


@app.get("/api/datasets")
def datasets():
    from fedshield.adapters import REGISTRY, available
    return {"registered": sorted(REGISTRY), "available": available()}


@app.post("/api/pipeline/run")
def pipeline_run(r: RunReq, sess=Depends(session)):
    need(sess, "admin")
    from fedshield.api.pipeline import LIVE
    LIVE.on_done = (lambda: set_deployed(True)) if r.dataset == "nfpc" else (lambda: None)   # the NFPC demo switch only
    if not LIVE.start(**r.model_dump()):
        raise HTTPException(409, "a run is already in progress")
    return {"started": True, "config": LIVE.cfg}


@app.get("/api/pipeline/state")
def pipeline_state():
    from fedshield.api.pipeline import LIVE
    return {"running": LIVE.running, "config": LIVE.cfg, "events": len(LIVE.events)}


@app.websocket("/api/pipeline")
async def pipeline_ws(ws: WebSocket):
    """Streams the live run's events (replays from the start, then follows)."""
    from fedshield.api.pipeline import LIVE
    await ws.accept()
    seq = 0
    try:
        while True:
            if len(LIVE.events) < seq:        # a new run replaced the event list: start from its beginning
                seq = 0
            new = LIVE.since(seq)
            for e in new:
                await ws.send_json(e)
            seq += len(new)
            await asyncio.sleep(0.05)
    except WebSocketDisconnect:
        return


UI_DIST = ROOT / "ui" / "dist"
if UI_DIST.exists():
    from fastapi.responses import FileResponse
    app.mount("/assets", StaticFiles(directory=UI_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = UI_DIST / path
        if path and f.is_file() and UI_DIST in f.resolve().parents:
            return FileResponse(f)
        # never cache the HTML shell: a new deploy must reach every browser at once (assets are content-hashed)
        return FileResponse(UI_DIST / "index.html", headers={"Cache-Control": "no-cache, must-revalidate"})
