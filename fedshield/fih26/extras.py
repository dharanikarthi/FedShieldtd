"""FIH26 artefacts for the shared FedShield pages (fraud map, live transactions, scam simulator,
feature store, network health, supervisory view). Built once from the frozen contract, the raw
FIH26 tables and the serving scores made by `fedshield.fih26.prepare`.

    python -m fedshield.fih26.extras [--raw DIR]

Writes into work/fih26/: fraud_map.json, stream.parquet, sim_pool.parquet, clusters.json, patterns.json,
federation.json, catalogue.json. Every account leaves this module as a keyed-hash pseudonym only.
"""
import argparse
import ast
import hashlib
import json
import pickle
import re
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from fedshield.api.auth import mask_id
from fedshield.config import FIH26_CONTRACT, FIH26_MODELS, FIH26_SERVE
from fedshield.fih26 import BANKS, SNAPS

RAW = Path("D:/datasets/archive (8)")
RNG = np.random.default_rng(7)
T3_DATE = SNAPS["T3"]                        # holdout date (v2 contract: 31 May 2025)
WIN_PRE = ("2024-12-01", T3_DATE)            # about 180 days before the holdout date T3 (features window)
WIN_POST = ("2025-06-01", "2025-09-30")     # after T3, up to the end of the labels: replayed as "live" payments


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def h(x, p="H-"):
    return p + hashlib.sha1(f"fih26|{x}".encode()).hexdigest()[:10]


def tx(raw, months, cols="*"):
    globs = [f"'{raw.as_posix()}/transactions_{b}/month={m}/*.parquet'" for b in BANKS for m in months
             if (raw / f"transactions_{b}" / f"month={m}").exists()]
    return f"read_parquet([{', '.join(globs)}], union_by_name=true)"


def months(a, b):
    return [str(p) for p in pd.period_range(a[:7], b[:7], freq="M")]


def thresholds(serve):
    s = json.loads((serve / "summary.json").read_text(encoding="utf-8"))
    return s, s["thresholds"]


def base(serve, raw):
    """T3 holdout rows (labels known) with scores, per-bank thresholds and the account's branch location."""
    s, thr = thresholds(serve)
    sc = pd.read_parquet(serve / "scores.parquet")
    t3 = sc[sc.snap == "T3"].copy()
    t3["thr_F"] = t3.bank.map(lambda b: thr[b]["F"])
    t3["thr_L"] = t3.bank.map(lambda b: thr[b]["L"])
    t3["alert_F"] = t3.score_F >= t3.thr_F
    t3["alert_L"] = t3.score_L >= t3.thr_L
    br = duckdb.sql(f"""
        with a as (select account_id, branch_id, row_number() over (partition by account_id order by snapshot_date desc) r
                   from read_parquet('{raw.as_posix()}/customers/accounts_snapshot.parquet'))
        select a.account_id, b.lat, b.lon, b.district, b.state, b.rural_urban
        from a join read_parquet('{raw.as_posix()}/reference/branches.parquet') b using(branch_id) where r = 1""").df()
    t3 = t3.merge(br, on="account_id", how="left")
    return s, thr, sc, t3


# ------------------------------------------------------------------ fraud map
_ST = {"ANDAMAN AND NICOBAR ISLANDS": "Andaman and Nicobar", "THE DADRA AND NAGAR HAVELI AND DAMAN AND DIU": "Dadra and Nagar Haveli and Daman and Diu"}


def state_name(s):
    """Branch-file state (upper case) → the map's state name."""
    if not isinstance(s, str):
        return None
    if s in _ST:
        return _ST[s]
    return " ".join(w if w in ("and",) else w.capitalize() for w in s.lower().split())


def fraud_map(t3, raw, out):
    say("fraud map")
    t3 = t3[t3.lat.notna()].copy()
    t3["st"] = t3.state.map(state_name)
    mule = t3[t3.y == 1]
    # flagged / legit: spread across states (proportional to accounts, with a floor so small states still show)
    def strat(d, total, floor, seed):
        w = d.st.value_counts()
        k = (w / w.sum() * total).round().clip(lower=floor).astype(int)
        return pd.concat([g.sample(min(len(g), k.get(st, floor)), random_state=seed) for st, g in d.groupby("st")])
    flagged = strat(t3[(t3.y != 1) & t3.alert_F], 600, 3, 1)
    legit = strat(t3[(t3.y != 1) & ~t3.alert_F], 4000, 12, 1)
    pins = pd.concat([mule.assign(kind="mule"), flagged.assign(kind="flagged"), legit.assign(kind="legit")])
    pins = pins[pins.lat.notna()].copy()
    con = duckdb.connect()
    con.execute("SET threads=6; SET memory_limit='6GB'")
    con.register("p", pins[["account_id"]])
    agg = con.sql(f"""select account_id, count(*) n, sum(amount) amt, mode(channel_std) ch,
                         min(txn_ts)::date::varchar first, max(txn_ts)::date::varchar last
                      from {tx(raw, months(*WIN_PRE))} t semi join p using(account_id)
                      where txn_ts between '{WIN_PRE[0]}' and '{WIN_PRE[1]} 23:59:59' group by 1""").df()
    flags = con.sql(f"select account_id, min(flag_date)::date::varchar flag from read_parquet('{raw.as_posix()}/labels_train/mule_flags_*.parquet') group by 1").df()
    pins = pins.merge(agg, on="account_id", how="left").merge(flags, on="account_id", how="left")
    pins.loc[pins.kind != "mule", "flag"] = None
    # pins sit at the account's home branch; the state comes from the branch record (no browser-side point-in-polygon)
    P = [{"id": mask_id(r.account_id), "bank": r.bank, "kind": r.kind, "lat": round(r.lat, 3), "lon": round(r.lon, 3), "state": r.st,
          "city": str(r.district).title(), "btype": r.rural_urban, "n": int(r.n) if pd.notna(r.n) else 0,
          "amt": round(float(r.amt)) if pd.notna(r.amt) else 0, "ch": r.ch if isinstance(r.ch, str) else None,
          "score": round(float(r.score_F), 3), "flag": r.flag if isinstance(r.flag, str) else None,
          "first": r.first if isinstance(r.first, str) else None, "last": r.last if isinstance(r.last, str) else None}
         for r in pins.itertuples()]
    g = t3[t3.lat.notna()].assign(glat=lambda d: (d.lat / 0.5).round() * 0.5, glon=lambda d: (d.lon / 0.5).round() * 0.5)
    cells = g.groupby(["glat", "glon"]).agg(mule=("y", lambda v: int((v == 1).sum())), all=("y", "size"),
                                            state=("st", lambda v: v.mode().iat[0])).reset_index()
    cells["other"] = cells["all"] - cells["mule"]
    ci = t3[t3.lat.notna()].groupby(t3.district.str.title()).agg(
        accounts=("y", "size"), mules=("y", lambda v: int((v == 1).sum())), flagged=("alert_F", "sum"), lat=("lat", "mean"), lon=("lon", "mean")).reset_index()
    ci = ci[ci.accounts >= 500].assign(rate=lambda d: (d.mules / d.accounts).round(5), mules_all=lambda d: d.mules, labelled=lambda d: d.accounts)
    ch = con.sql(f"""select channel_std channel, count(*) n, sum(amount) amt from {tx(raw, months(*WIN_PRE))}
                     where txn_ts between '{WIN_PRE[0]}' and '{WIN_PRE[1]} 23:59:59' group by 1 order by 2 desc""").df()
    mo = con.sql(f"select month m, count(*) n from {tx(raw, months('2024-04-01', '2026-03-31'), 'month')} group by 1 order by 1").df()
    d = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "dataset": "fih26",
         "source": "FIH26 (synthetic): each account placed at its home branch (reference/branches lat/lon); normal accounts sampled across states; holdout date 30-Jun-2025",
         "flag_threshold": round(float(t3.thr_F.median()), 4), "geo_coverage": round(float(t3.lat.notna().mean()), 4),
         "counts": {k: int((pins.kind == k).sum()) for k in ("legit", "mule", "flagged")}, "pins": P,
         "grid": {"size": 0.5, "cells": cells[["glat", "glon", "mule", "other", "state"]].to_dict("records")},
         "cities": ci.rename(columns={"district": "city"}).round({"lat": 5, "lon": 5}).to_dict("records"),
         "channels": ch.round({"amt": 2}).to_dict("records"), "months": mo.to_dict("records")}
    (out / "fraud_map.json").write_text(json.dumps(d, default=lambda o: o.item() if hasattr(o, "item") else str(o)), encoding="utf-8")
    say(f"  pins {len(P)} cells {len(cells)} cities {len(ci)}")


# ------------------------------------------------------------------ reasons (real tree attributions)
def _reasons(serve, contract, rows, model="F", k=3):
    """Top-k features pushing each account's score up, as officer-readable labels."""
    from fedshield.api.reasons import TEMPLATES, _humanize
    from fedshield.fih26 import api as fapi      # noqa: F401  (adds the FIH26 feature labels to TEMPLATES)
    from fedshield.fih26.prepare import load
    keep = rows[["account_id", "snap"]].drop_duplicates()
    ids = set(keep.account_id)
    f = load(contract, "snap == 'T3'")
    f = f[f.account_id.isin(ids)].reset_index(drop=True)
    m = pickle.load(open(serve / "models" / f"{model}.pkl", "rb"))
    X = f[m["features"]].to_numpy(np.float32)
    if m["kind"] == "local":
        C = np.zeros_like(X)
        for b, mb in m["banks"].items():
            i = (f.bank == b).to_numpy()
            if i.any():
                C[i] = mb.contributions(X[i])
    else:
        C = m["model"].contributions(X)
    lab = lambda c: TEMPLATES.get(c, (_humanize(c),))[0]
    up, down = {}, {}
    for i, a in enumerate(f.account_id):
        o = np.argsort(C[i])
        up[a] = [lab(m["features"][j]) for j in o[::-1][:k] if C[i, j] > 0]
        down[a] = [lab(m["features"][j]) for j in o[:k] if C[i, j] < 0]
    return up, down


# ------------------------------------------------------------------ live stream
def stream(t3, raw, serve, contract, out):
    say("stream")
    mules = t3[t3.y == 1].sample(min(900, int((t3.y == 1).sum())), random_state=2)
    fa = t3[(t3.y != 1) & t3.alert_F].sample(500, random_state=2)
    rest = t3[(t3.y != 1) & ~t3.alert_F].sample(3500, random_state=2)
    acc = pd.concat([mules, fa, rest])
    con = duckdb.connect()
    con.execute("SET threads=6; SET memory_limit='6GB'")
    con.register("a", acc[["account_id"]])
    ev = con.sql(f"""select * from (
          select account_id, txn_ts, amount, dc, channel_std, cp_identifier,
                 row_number() over (partition by account_id order by hash(txn_id)) r
          from {tx(raw, months(*WIN_POST))} t semi join a using(account_id)
          where txn_ts between '{WIN_POST[0]}' and '{WIN_POST[1]} 23:59:59' and not coalesce(is_system_entry, false))
        where r <= 25""").df()
    ev = ev.merge(acc[["account_id", "bank", "score_F", "thr_F", "y"]], on="account_id")
    up, _ = _reasons(serve, contract, acc.assign(snap="T3"))
    ev = ev.sort_values("txn_ts").reset_index(drop=True)
    t0 = ev.txn_ts.min()
    outd = pd.DataFrame({
        "t": (ev.txn_ts - t0).dt.total_seconds().astype(float), "bank": ev.bank,
        "account_id": ev.account_id.map(mask_id), "cp": ev.cp_identifier.map(lambda c: h(c, "CP-")[:9] if isinstance(c, str) else "CP-cash"),
        "is_credit": ev.dc == "C", "amount": ev.amount.astype(float), "channel": ev.channel_std.fillna("OTHER"),
        "score": ev.score_F.astype(float), "thr": ev.thr_F.astype(float), "is_mule": (ev.y == 1).astype(int),
        "reasons": ev.account_id.map(lambda a: " · ".join(up.get(a, [])))})
    outd.to_parquet(out / "stream.parquet", index=False)
    say(f"  events {len(outd)} accounts {acc.shape[0]}")


# ------------------------------------------------------------------ scam simulator pool
def sim_pool(t3, serve, contract, out):
    say("simulator pool")
    p = t3[t3.y == 1].copy()
    fed, loc = p.alert_F, p.alert_L
    p["kind"] = np.select([fed & ~loc, fed & loc, ~fed & ~loc], ["rescued", "both", "neither"], "local_only")
    upF, downF = _reasons(serve, contract, p.assign(snap="T3"), "F")
    upL, _ = _reasons(serve, contract, p.assign(snap="T3"), "L")
    p["why"] = p.account_id.map(lambda a: json.dumps({"fed_down": downF.get(a, []), "fed_up": upF.get(a, [])[:2], "local_up": upL.get(a, [])}))
    p["account"] = p.account_id.map(mask_id)
    p[["account", "bank", "kind", "score_L", "thr_L", "score_F", "thr_F", "why"]].to_parquet(out / "sim_pool.parquet", index=False)
    say("  " + str(p.kind.value_counts().to_dict()))


# ------------------------------------------------------------------ supervisory: cross-bank rings + patterns
def rings(t3, raw, contract, out, limit=40):
    say("rings")
    sp = pd.read_parquet(contract / "splits.parquet", columns=["account_id", "snap", "group_id"])
    g = t3.merge(sp[sp.snap == "T3"][["account_id", "group_id"]], on="account_id", how="left")
    pos = g[g.y == 1]
    st = pos.groupby("group_id").agg(n=("y", "size"), nb=("bank", "nunique"))
    keep = st[(st.n >= 3) & (st.nb >= 2)].sort_values("n", ascending=False).head(limit).index
    mem = g[g.group_id.isin(keep) & ((g.y == 1) | g.alert_F)].copy()
    con = duckdb.connect()
    con.execute("SET threads=6; SET memory_limit='6GB'")
    con.register("m", mem[["account_id"]])
    cp = con.sql(f"""select distinct account_id, cp_identifier from {tx(raw, months(*WIN_PRE))} t semi join m using(account_id)
                     where cp_identifier is not null and txn_ts between '{WIN_PRE[0]}' and '{WIN_PRE[1]} 23:59:59'""").df()
    cp = cp.merge(mem[["account_id", "group_id"]], on="account_id")
    deg = cp.groupby("cp_identifier").account_id.nunique()
    cp = cp[cp.cp_identifier.isin(deg[(deg >= 2) & (deg <= 20)].index)]
    src = con.sql(f"""select account_id, list(distinct src) s from (
            select account_id, 'Bank alert' src from read_parquet('{raw.as_posix()}/labels_train/alerts_*.parquet') where alert_date <= '{T3_DATE}'
            union all select account_id, 'Complaint' from read_parquet('{raw.as_posix()}/labels_train/complaints.parquet') where complaint_ts <= '{T3_DATE}'
            union all select account_id, 'Lien' from read_parquet('{raw.as_posix()}/labels_train/liens.parquet')) group by 1""").df()
    src = dict(zip(src.account_id, src.s))
    out_cl = []
    for gid, gm in mem.groupby("group_id"):
        ids = {a: h(a) for a in gm.account_id}
        links, seen = [], set()
        for c, cg in cp[cp.group_id == gid].groupby("cp_identifier"):
            a = list(cg.account_id)
            for x, y in zip(a, a[1:]):
                k = tuple(sorted((x, y)))
                if k not in seen:
                    seen.add(k)
                    links.append({"a": ids[x], "b": ids[y], "via": h(c, "CP-")[:9]})
        members = [{"id": ids[r.account_id], "bank": r.bank, "score": round(float(r.score_F), 3),
                    "status": "confirmed" if r.y == 1 else "flagged", "sources": [str(x) for x in src.get(r.account_id, [])]}
                   for r in gm.sort_values("score_F", ascending=False).itertuples()]
        out_cl.append({"cluster": h(gid, "")[:10], "size": len(members), "banks": sorted(gm.bank.unique()), "members": members,
                       "links": links[:400], "shared_counterparties": int(cp[cp.group_id == gid].cp_identifier.nunique()),
                       "confirmed": int((gm.y == 1).sum()), "evidence": "shared counterparties within the ring (Jan–Jun 2025)",
                       "max_score": round(float(gm.score_F.max()), 3)})
    out_cl.sort(key=lambda c: -c["size"])
    (out / "clusters.json").write_text(json.dumps(out_cl), encoding="utf-8")
    say(f"  rings {len(out_cl)} (largest {out_cl[0]['size'] if out_cl else 0})")
    # pattern library: the rule that raised each mule's last alert before T3, and how many FedShield catches
    al = con.sql(f"""select account_id, arg_max(reason, alert_date) reason, max(alert_date)::date::varchar last
                     from read_parquet('{raw.as_posix()}/labels_train/alerts_*.parquet') where alert_date <= '{T3_DATE}' group by 1""").df()
    pm = t3[t3.y == 1].merge(al, on="account_id", how="left")
    pm["reason"] = pm.reason.fillna("No prior alert")
    pats = []
    for r, gm in pm.groupby("reason"):
        if len(gm) < 10:
            continue
        pats.append({"pattern": r.replace("_", " ").title(), "state": "confirmed", "banks": int(gm.bank.nunique()), "cases": int(len(gm)),
                     "test_cases": int(len(gm)), "recall": round(float(gm.alert_F.mean()), 4), "last_case": gm["last"].dropna().max() if gm["last"].notna().any() else None,
                     "sources": {"Bank alert": int(gm["last"].notna().sum())}, "mean_fused_confidence": round(float(gm.score_F.mean()), 4), "signature": []})
    pats.sort(key=lambda p: -p["cases"])
    (out / "patterns.json").write_text(json.dumps(pats), encoding="utf-8")
    say(f"  patterns {len(pats)}")


# ------------------------------------------------------------------ network health
def _lit(s):
    if not isinstance(s, str):
        return s
    try:
        return ast.literal_eval(s)
    except Exception:
        return None


def federation(t3, summary, serve, contract, models_dir, out):
    say("federation")
    log = json.loads((models_dir / "nb23" / "part_F_log.json").read_text(encoding="utf-8"))["F"]
    gate2, weights, cfg = _lit(log.get("gate2")), _lit(log.get("weights")), _lit(log.get("config"))
    # the run log stores these as (sometimes truncated) reprs: recover what is there, and who was accepted
    acc = re.findall(r"BNK_\w+", (re.search(r"'accepted': \[([^\]]*)\]", str(log.get("config"))) or [None, ""])[1]) if not cfg else cfg.get("accepted", [])
    if not gate2:
        gate2 = {b: {"peer_auprc": float(pa), "robust_z": float(z), "rejected": rj == "True"} for b, pa, z, rj in
                 re.findall(r"'(BNK_\w+)': \{'peer_auprc': ([\d.e-]+), 'robust_z': ([-\d.e]+), 'rejected': (True|False)\}", str(log.get("gate2")))}
        for b in BANKS:
            gate2.setdefault(b, {"peer_auprc": None, "robust_z": None, "rejected": bool(acc) and b not in acc})
    if not weights:
        weights = {b: float(v) for b, v in re.findall(r"'(BNK_\w+)': ([\d.]+)", str(log.get("weights")))}
    m = pickle.load(open(serve / "models" / "F.pkl", "rb"))
    from fedshield.fih26.prepare import load
    va = load(contract, "is_val")
    X = va[m["features"]].to_numpy(np.float32)
    n = len(m["model"].trees)
    rounds = []
    for k in sorted(set([1, 2, 3, 5] + list(range(10, n + 1, 10)) + [n])):
        p = m["model"].predict_proba(X, n_trees=k)
        r = {"round": k}
        for b in BANKS:
            i = (va.bank == b).to_numpy() & va.y.notna().to_numpy()
            if i.any() and va.y[i].sum() > 0:
                r[f"val_auprc_{b}"] = round(float(average_precision_score(va.y[i], p[i])), 4)
        rounds.append(r)
    say(f"  learning curve: {len(rounds)} points over {n} trees")
    states = t3.groupby("bank").state.agg(lambda s: sorted(s.dropna().str.title().value_counts().head(4).index))
    banks = {b: {"accounts": int((t3.bank == b).sum()), "mules": int(((t3.bank == b) & (t3.y == 1)).sum()), "states": states.get(b, [])} for b in BANKS}
    fair = {}
    for k, g in t3.groupby(t3.rural_urban.fillna("unknown")):
        pos, neg = g[g.y == 1], g[g.y != 1]
        if len(pos) >= 5:
            fair[k] = {"tpr": round(float(pos.alert_F.mean()), 4), "fpr": round(float(neg.alert_F.mean()), 5), "n": int(len(g))}
    sus = pd.read_csv(contract / "suspect_labels.csv")
    ls = {"clean": int((t3.y == 1).sum())}
    for r, c in sus.reason.value_counts().items():
        ls[str(r)] = int(c)
    d = {"dataset": "fih26", "banks": banks, "gate2": gate2, "weights": weights, "config": cfg, "rounds": rounds,
         "fit_minutes": round(log.get("fit_s", 0) / 60, 1), "byzantine": {}, "dp": [], "fairness": {"branch_type": fair},
         "label_shield": ls, "note_gate2": "Gate 2 (peer check) excluded Deccan from training rounds: its update scored too low on the other banks' data. Deccan still receives and uses the shared model."}
    (out / "federation.json").write_text(json.dumps(d, default=float), encoding="utf-8")


# ------------------------------------------------------------------ feature store
FAMILY_ABOUT = {
    "volume": "How much money moves through the account, and how many payments",
    "velocity": "The busiest short windows: mules receive and send in bursts",
    "counterparty": "Who the account deals with: many one-off parties is typical of collection accounts",
    "flow": "Whether money passes straight through instead of staying",
    "channel": "Which payment rails the account uses",
    "timing": "When the account is active (night, weekends, month-end)",
    "amount": "Round amounts and amounts just under reporting limits",
    "balance": "How low the balance runs",
    "kyc": "Account and customer profile at the date",
    "digital": "Logins, devices and profile changes",
    "history": "Earlier alerts, complaints and flags known before the date",
    "network": "Cross-bank signals (PSI-matched identifiers and shared payees)",
}


def catalogue(t3, contract, serve, out):
    say("feature catalogue")
    fd = pd.read_csv(contract / "feature_dict.csv")
    sp = pd.read_parquet(contract / "splits.parquet", columns=["account_id", "snap", "is_holdout"])
    lab = pd.read_parquet(contract / "labels.parquet", columns=["account_id", "snap", "y"])
    rows = sp[sp.is_holdout].merge(lab, on=["account_id", "snap"])
    samp = pd.concat([rows[rows.y == 1], rows[rows.y != 1].sample(60000, random_state=3)])[["account_id", "snap", "y"]]
    f = duckdb.sql(f"select f.* from read_parquet('{contract.as_posix()}/features_raw.parquet') f semi join samp using(account_id, snap)").df()
    f = f.merge(samp, on=["account_id", "snap"])
    m = pickle.load(open(serve / "models" / "F.pkl", "rb"))
    imp = {c: round(float(v), 5) for c, v in zip(m["features"], m["model"].feature_gain())}
    from fedshield.api.reasons import TEMPLATES, _humanize
    from fedshield.fih26 import api as fapi      # noqa: F401
    feats = []
    for r in fd.itertuples():
        c = r.name
        if c not in f.columns:
            continue
        v = (pd.to_numeric(f[c], errors="coerce") if f[c].dtype != bool else f[c]).astype("float64")
        num = v.notna().mean() > 0
        per = {}
        for b, g in f.groupby("bank"):
            x = pd.to_numeric(g[c], errors="coerce") if g[c].dtype != bool else g[c].astype(float)
            per[b] = {"mean": None if x.isna().all() else round(float(x.mean()), 4), "p50": None if x.isna().all() else round(float(x.median()), 4),
                      "p95": None if x.isna().all() else round(float(x.quantile(0.95)), 4), "missing": round(float(x.isna().mean()), 4), "n": int(len(x))}
        st = {"per_bank": per}
        if num:
            ok = v.notna()
            yy, vv = (f.y[ok] == 1).astype(int), v[ok]
            try:
                auc = float(roc_auc_score(yy, vv)) if yy.nunique() == 2 and vv.nunique() > 1 else 0.5
            except Exception:
                auc = 0.5
            lo, hi = vv.quantile(0.01), vv.quantile(0.99)
            edges = np.linspace(lo, hi if hi > lo else lo + 1, 21)
            hp = np.histogram(vv[yy == 1].clip(lo, hi), edges)[0]
            hn = np.histogram(vv[yy == 0].clip(lo, hi), edges)[0]
            st.update({"median_pos": round(float(vv[yy == 1].median()), 4) if (yy == 1).any() else None,
                       "median_neg": round(float(vv[yy == 0].median()), 4), "auc": round(auc, 4), "separation": round(abs(auc - 0.5) * 2, 4),
                       "hist": {"edges": [round(float(e), 4) for e in edges], "pos": [round(float(x), 4) for x in hp / max(hp.sum(), 1)],
                                "neg": [round(float(x), 4) for x in hn / max(hn.sum(), 1)]}})
        w = str(r.window)
        win = f" over the last {w} days before the date" if w.isdigit() else ("" if w in ("nan", "as_of_T") else f" ({w.replace('_', ' ')})")
        fam = r.family if isinstance(r.family, str) else "other"
        feats.append({"name": c, "family": fam, "title": TEMPLATES.get(c, (_humanize(c),))[0], "meaning": TEMPLATES.get(c, (_humanize(c),))[0],
                      "formula": f"{c}: {str(r.typology).replace('_', ' ')}{win} (computed in the FIH26 NB0 feature build, as of the snapshot date)",
                      "spec": None, "sql": None, "code": None, "unit": "value / flag", "valid_range": None, "expected_missing": None,
                      "defined": False, "in_model": c in m["features"], "importance": imp.get(c), "production_parity": None, "online_parity": None,
                      "stats": st, "about": f"Scope: {r.scope}. Typology: {str(r.typology).replace('_', ' ')}.", "formula_source": "feature_dict.csv",
                      "scope": r.scope})
    from fedshield.fih26.formulas import FORMULAS      # exact definitions from the NB0 feature build
    for x in feats:
        v = FORMULAS.get(x["name"])
        if v:
            x.update({"formula": v[0], "sql": v[1], "formula_source": f"nb0_features.py · step '{v[2]}'", "meaning": v[0], "defined": True,
                      "about": f"{v[0]}. Computed as of the snapshot date T from data strictly before T. Scope: {x.get('scope')}."})
    fams = {k: {"title": k.replace("_", " ").title(), "about": FAMILY_ABOUT.get(k, "")} for k in sorted({x["family"] for x in feats})}
    d = {"unit": "account × snapshot date", "features": feats, "families": fams,
         "source": f"FIH26 frozen contract ({len(feats)} label-free features); statistics on the holdout date (all mules + 60,000 other accounts)",
         "materialised": {"rows": int(len(f)), "accounts": int(f.account_id.nunique())}}
    (out / "catalogue.json").write_text(json.dumps(d, default=float), encoding="utf-8")
    say(f"  features {len(feats)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=str(RAW))
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    raw, out, contract = Path(a.raw), FIH26_SERVE, FIH26_CONTRACT
    summary, thr, sc, t3 = base(out, raw)
    say(f"T3 rows {len(t3)}, located {t3.lat.notna().mean():.1%}")
    steps = {"map": lambda: fraud_map(t3, raw, out), "stream": lambda: stream(t3, raw, out, contract, out),
             "sim": lambda: sim_pool(t3, out, contract, out), "rings": lambda: rings(t3, raw, contract, out),
             "fed": lambda: federation(t3, summary, out, contract, FIH26_MODELS, out), "cat": lambda: catalogue(t3, contract, out, out)}
    for k, fn in steps.items():
        if a.only and k not in a.only.split(","):
            continue
        try:
            fn()
        except Exception as e:
            import traceback
            traceback.print_exc()
            say(f"STEP {k} FAILED: {e}")
    say("EXTRAS DONE")


if __name__ == "__main__":
    main()
