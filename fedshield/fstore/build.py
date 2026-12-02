"""Build the feature store: materialise per bank, check parity and the contract, write the catalogue
and the dataset lineage the UI shows.

    python -m fedshield.fstore.build                 # NFPC sample shards + AMLworld, catalogue, lineage
    python -m fedshield.fstore.build --shards 0-20   # every NFPC shard

Outputs
  work/fstore/<dataset>/<bank>/v<ver>.parquet|json   offline store + manifest (stays on the bank side)
  results/feature_catalogue.json                     definitions + aggregate statistics only (no rows)
  results/lineage.json                               how each dataset was processed, with real counts
"""
import glob
import json
import re
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from fedshield.config import RESULTS, ROOT, WORK
from fedshield.fstore import compiler, events, specs
from fedshield.fstore.store import OnlineStore, contract_checks, parity, version, write_offline

NAMES = {0: "Bank-A", 1: "Bank-B", 2: "Bank-C"}
CODE = ["fedshield/features/nfpc.py", "fedshield/features/nfpc_v2.py", "fedshield/features/nfpc_master.py",
        "fedshield/features/graph.py", "fedshield/ingest/aml.py", "fedshield/ingest/baf.py"]


def family_of(name):
    if name in specs.BY_NAME:
        return specs.BY_NAME[name].family
    n = name
    rules = [("network", r"^reg_"), ("channel", r"^ch_|_upi|_imps|_neft|_atm|n_channels|^fmt_|fx_|currenc|payment_type"),
             ("velocity", r"mh_conc|mh_max_txn|mh_max_credit|mh_max_debit|burst|velocity|max_txn_day|median_txn_active|max_daily_fan"),
             ("flow", r"passthrough|drain|bidir|credit_debit|fan_in|top_beneficiary|ia_dwell|volume_to_balance|out_in|within_24h|in_out_gap|self_share|cross_inst"),
             ("counterparty", r"n_cp|txn_per_cp|unique_party|^deg_"),
             ("balance", r"bal|balance|intended_balcon|proposed_credit"),
             ("timing", r"night|weekend|month_edge|_gap_|ia_credit|ia_debit|session_length|keep_alive"),
             ("amount", r"round|struct|digit|mcc_amount|usd_m"),
             ("device", r"_ip|ip_|location|lat_|lon_|geo|device|n_mcc|email|phone|foreign|source_|device_os"),
             ("lifecycle", r"age|relationship|days_since|span|active_|dormancy|max_gap|mobile|months_count|address|since_request"),
             ("volume", r"^n_txn|^n_credit|^n_debit|^sum_|mean_amt|median_amt|std_amt|max_amt|n_reversal|^n_out|^n_in|^usd_|velocity_|zip_count|branch_count|income|credit_risk")]
    for fam, rx in rules:
        if re.search(rx, n):
            return fam
    return "kyc"


def code_line(name):
    """The line of production code that defines a feature not yet written as a definition."""
    pats = [rf"\bAS {re.escape(name)}\b", rf"\[\"{re.escape(name)}\"\]\s*=", rf"\b{re.escape(name)}=\("]
    for f in CODE:
        p = ROOT / f
        if not p.exists():
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if any(re.search(x, line) for x in pats):
                return {"file": f, "line": i, "code": line.strip()[:220]}
    return None


def auc(x, y):
    m = ~np.isnan(x)
    x, y = x[m], y[m]
    if y.min() == y.max() or len(np.unique(x)) < 2:
        return None
    r = pd.Series(x).rank().to_numpy()
    p = y.sum()
    a = (r[y == 1].sum() - p * (p + 1) / 2) / (p * (len(y) - p))
    return float(a)


def stats(x, y, banks):
    x = x.astype("float64")
    lo, hi = np.nanpercentile(x, [1, 99]) if np.isfinite(x).any() else (0, 1)
    if hi <= lo:
        hi = lo + 1
    bins = np.linspace(lo, hi, 21)
    h = lambda v: (np.histogram(np.clip(v[~np.isnan(v)], lo, hi), bins)[0] / max((~np.isnan(v)).sum(), 1)).round(4).tolist()
    per = {}
    for b in np.unique(banks):
        v = x[banks == b]
        per[b] = {"mean": _f(np.nanmean(v)), "p50": _f(np.nanmedian(v)), "p95": _f(np.nanpercentile(v, 95)),
                  "missing": round(float(np.isnan(v).mean()), 4), "n": int(len(v))}
    a = auc(x, y)
    return {"per_bank": per, "median_pos": _f(np.nanmedian(x[y == 1])), "median_neg": _f(np.nanmedian(x[y == 0])),
            "auc": None if a is None else round(a, 4), "separation": None if a is None else round(abs(a - 0.5) * 2, 4),
            "hist": {"edges": [_f(e) for e in bins], "pos": h(x[y == 1]), "neg": h(x[y == 0])}}


def _f(v):
    v = float(v)
    return None if not np.isfinite(v) else round(v, 4)


# ----------------------------------------------------------------------------- NFPC
def nfpc(shards):
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    sc = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet", columns=["acct", "bank", "is_mule"])
    feats = specs.for_dataset("nfpc")
    contract = json.loads((ROOT / "contracts" / "nfpc_v1.json").read_text(encoding="utf-8"))
    mans, parts = [], []
    t0 = time.time()
    for s in shards:
        accs = con.execute(f"SELECT DISTINCT acct FROM read_parquet('{(WORK / 'nfpc' / 'shards' / f'shard={s}' / '*.parquet').as_posix()}')").df().acct
        accs = accs[accs.isin(sc.acct)].tolist()
        if accs:
            parts.append(con.execute(compiler.compile_sql(feats, events.nfpc_sql([s], accs))).df())
        print(f"  shard {s}: {len(accs)} labelled accounts ({time.time() - t0:.0f}s)", flush=True)
    off = pd.concat(parts, ignore_index=True).merge(sc.rename(columns={"acct": "account"}), on="account")
    for b, name in NAMES.items():
        d = off[off.bank == b].drop(columns=["bank", "is_mule"])
        mans.append(write_offline("nfpc", name, d, feats, None, time.time() - t0, contract_checks(d, feats, contract)))
    # parity 1: definitions vs the production feature table
    leg = pd.read_parquet(WORK / "models" / "nfpc_full_features.parquet").set_index("acct").loc[off.account]
    prod = {}
    for f in feats:
        a, b = off[f.name].astype(float).to_numpy(), leg[f.legacy].astype(float).to_numpy()
        ok = (np.abs(a - b) <= 1e-3 * np.maximum(1, np.abs(b))) | (np.isnan(a) & np.isnan(b)) | (np.isnan(a) & (b == 0))
        prod[f.name] = round(float(ok.mean()), 4)
    # parity 2: online (event-by-event) vs offline, on a sample of accounts
    sample = off.account.sample(min(120, len(off)), random_state=3).tolist()
    ev = con.execute(events.nfpc_sql([shards[0]], [a for a in sample if a in set(off.account)]) + " ORDER BY account, ts").df()
    sample = ev.account.unique().tolist()
    ons = OnlineStore(feats)
    for e in ev.to_dict("records"):
        e["balance"] = None if pd.isna(e["balance"]) else float(e["balance"])
        ons.update(e)
    online = {a: ons.get(a) for a in sample}
    offd = {f.name: dict(zip(off.account, off[f.name])) for f in feats}
    onp = parity(offd, online, ons.fs)
    return {"manifests": mans, "accounts": int(len(off)), "shards": shards, "production_parity": prod,
            "online_parity": onp, "online_sample": len(sample), "online_events": int(len(ev)),
            "seconds": round(time.time() - t0, 1)}


def aml():
    p = WORK / "aml" / "HI-Small" / "txns.parquet"
    if not p.exists():
        return None
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    t0 = time.time()
    feats = specs.for_dataset("aml")
    df = con.execute(compiler.compile_sql(feats, events.aml_sql())).df()
    acc = pd.read_parquet(WORK / "aml" / "HI-Small" / "accounts.parquet", columns=["acct_id", "inst", "y"])
    df = df.merge(acc.rename(columns={"acct_id": "account"}), on="account", how="left")
    mans = []
    for b in sorted(df.inst.dropna().unique()):
        d = df[df.inst == b].drop(columns=["inst", "y"])
        mans.append(write_offline("aml", f"Bank-{chr(65 + int(b))}", d, feats, None, time.time() - t0, {}))
    return {"manifests": mans, "frame": df, "seconds": round(time.time() - t0, 1)}


# ----------------------------------------------------------------------------- catalogue
def catalogue(nf, am):
    out = {"version": version(specs.FEATURES), "families": {k: {"title": t, "about": a} for k, (t, a) in specs.FAMILIES.items()},
           "datasets": {}}
    out["families"]["lifecycle"] = {"title": "Account lifecycle", "about": "Age, dormancy, gaps and changes to the account over time"}
    # NFPC: every model feature
    art = pd.read_pickle(WORK / "models" / "nfpc_full.pkl")
    F = pd.read_parquet(WORK / "models" / "nfpc_full_features.parquet")
    sc = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet", columns=["acct", "bank", "is_mule", "split"])
    F = F.merge(sc, on="acct")
    banks = F.bank.map(NAMES).to_numpy()
    y = F.is_mule.to_numpy()
    samp = F.sample(4000, random_state=1)
    con = np.abs(art["model"].contributions(samp[art["features"]].astype("float32").to_numpy())).mean(0)
    imp = dict(zip(art["features"], con / con.sum()))
    contract = {c["name"]: c for c in json.loads((ROOT / "contracts" / "nfpc_v1.json").read_text(encoding="utf-8"))["features"]}
    rows = []
    for n in art["features"]:
        s = specs.BY_NAME.get(n)
        c = contract.get(n, {})
        rows.append({
            "name": n, "family": family_of(n), "title": s.title if s else n.replace("_", " "),
            "meaning": s.meaning if s else c.get("definition", ""), "formula": s.formula if s else None,
            "spec": ({k: v for k, v in s.to_dict().items() if k in ("kind", "agg", "value", "where", "window", "expr") and v} if s else None),
            "sql": compiler.fragment(s) if s else None, "code": None if s else code_line(n),
            "unit": (s.unit if s else c.get("unit")), "valid_range": c.get("valid_range"), "expected_missing": c.get("expected_missing"),
            "defined": bool(s), "in_model": True, "importance": round(float(imp.get(n, 0)), 5),
            "production_parity": nf["production_parity"].get(n) if nf else None,
            "online_parity": nf["online_parity"].get(n) if nf else None,
            "stats": stats(F[n].to_numpy(), y, banks)})
    out["datasets"]["nfpc"] = {"unit": "account", "features": rows, "materialised": nf and {k: v for k, v in nf.items() if k not in ("production_parity", "online_parity")}}
    # AMLworld: definitions computed on its events + its adapter features
    if am is not None:
        f = am["frame"]
        f = f[f.y.notna()]
        y2, b2 = f.y.astype(int).to_numpy(), f.inst.map(lambda i: f"Bank-{chr(65 + int(i))}").to_numpy()
        rows = []
        for s in specs.for_dataset("aml"):
            rows.append({"name": s.name, "family": s.family, "title": s.title, "meaning": s.meaning, "formula": s.formula,
                         "spec": {k: v for k, v in s.to_dict().items() if k in ("kind", "agg", "value", "where", "window", "expr") and v},
                         "sql": compiler.fragment(s), "unit": s.unit, "defined": True, "in_model": False,
                         "stats": stats(f[s.name].to_numpy(dtype="float64"), y2, b2)})
        ad = pd.read_parquet(WORK / "aml" / "HI-Small" / "features.parquet")
        yb, bb = ad.y.astype(int).to_numpy(), ad.inst.map(lambda i: f"Bank-{chr(65 + int(i))}").to_numpy()
        for n in [c for c in ad.columns if c not in ("acct_id", "inst", "y", "pattern", "entity_id")]:
            rows.append({"name": f"adapter:{n}", "family": family_of(n), "title": n.replace("_", " "), "meaning": "AMLworld adapter feature (fedshield/ingest/aml.py)",
                         "formula": None, "code": code_line(n), "defined": False, "in_model": True,
                         "stats": stats(ad[n].to_numpy(dtype="float64"), yb, bb)})
        out["datasets"]["aml"] = {"unit": "account", "features": rows,
                                  "materialised": {"manifests": am["manifests"], "seconds": am["seconds"]}}
    # BAF: application fields, catalogued as-is
    bp = WORK / "baf" / "Base.parquet"
    if bp.exists():
        bf = pd.read_parquet(bp)
        yb, bb = bf.y.to_numpy(), bf.bank.map(NAMES).to_numpy()
        rows = []
        for n in [c for c in bf.columns if c not in ("y", "bank", "split", "month", "age_50plus")]:
            rows.append({"name": n, "family": family_of(n), "title": n.replace("_", " "),
                         "meaning": "BAF application field" + (" (missing-value flag)" if n.endswith("_missing") else " (one-hot)" if "_" in n and n.split("_")[-1].isupper() else ""),
                         "formula": None, "code": code_line(n), "defined": False, "in_model": True,
                         "stats": stats(bf[n].to_numpy(dtype="float64"), yb, bb)})
        out["datasets"]["baf"] = {"unit": "application", "features": rows, "materialised": None}
    from fedshield.fstore.describe import enrich
    for k, d in out["datasets"].items():
        enrich(d["features"], k)
    return out


# ----------------------------------------------------------------------------- lineage
def _rows(pattern):
    fs = glob.glob(str(pattern), recursive=True)
    return int(sum(pq.read_metadata(f).num_rows for f in fs)), len(fs)


def lineage():
    nd = ROOT / "nfpc"
    tables = {}
    for t in ["accounts", "customers", "customer_account_linkage", "demographics", "product_details", "branch",
              "accounts-additional", "train_labels", "test_accounts"]:
        p = nd / f"{t}.parquet"
        if p.exists():
            tables[t] = {"rows": pq.read_metadata(p).num_rows, "cols": len(pq.read_schema(p).names)}
    tx, ntx = _rows(nd / "transactions" / "**" / "*.parquet")
    txa, _ = _rows(nd / "transactions_additional" / "**" / "*.parquet")
    sh, nsh = _rows(WORK / "nfpc" / "shards" / "*" / "*.parquet")
    sc = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet", columns=["bank", "is_mule", "split", "branch_state"])
    feats = pq.read_schema(WORK / "models" / "nfpc_full_features.parquet").names
    fam = pd.Series([family_of(f) for f in feats if f != "acct"]).value_counts().to_dict()
    res = json.loads((RESULTS / "nfpc_full.json").read_text(encoding="utf-8"))
    nf = {
        "name": "NFPC Phase-2", "unit": "account", "licence": "CC BY-NC-SA 4.0",
        "steps": [
            {"k": "raw", "title": "Raw tables", "what": "Ten tables: accounts, customers, linkage, demographics, products, branch, extra account fields, labels, and two transaction tables in parts.",
             "counts": {"tables": tables, "transactions": tx, "transaction_files": ntx, "transactions_additional": txa}},
            {"k": "ingest", "title": "Join and shard", "what": "transactions ⨝ transactions_additional on transaction id; written as shards by account range so ~400M rows are processed out of core with DuckDB.",
             "counts": {"rows": sh, "shards": len(glob.glob(str(WORK / 'nfpc' / 'shards' / 'shard=*'))), "files": nsh}, "code": "fedshield/ingest/nfpc.py"},
            {"k": "events", "title": "Canonical events", "what": "Each transaction becomes (account, time, amount, credit/debit, channel, counterparty, merchant category, balance, device): the shape every feature definition is written against.",
             "counts": {"columns": 13}, "code": "fedshield/fstore/events.py"},
            {"k": "behaviour", "title": "Transactions → one row per account", "what": "Group each account's transactions: totals, shares, distinct counts, rolling-window peaks (busiest 1h / 1d / 7d), daily and dormancy patterns, pass-through.",
             "counts": {"families": fam}, "code": "fedshield/features/nfpc.py, nfpc_v2.py"},
            {"k": "static", "title": "Master table", "what": "accounts ⨝ linkage ⨝ customers ⨝ demographics ⨝ products ⨝ branch ⨝ extra fields. Derived: account age, days since KYC, mobile changed after opening, PIN mismatches, accounts per customer, scheme flags.",
             "counts": {"accounts": int(len(sc))}, "code": "fedshield/features/nfpc_master.py"},
            {"k": "guard", "title": "Leakage guard", "what": "Columns that exist only because an account was caught are blocked: freeze dates, account status, mule flag date, alert reason, flagging branch.",
             "counts": {"blocked": 13}, "code": "fedshield/features/nfpc_master.py BLOCKED"},
            {"k": "labels", "title": "Label confidence", "what": "Mule labels with implausible evidence are down-weighted (not dropped); frozen 'legitimate' accounts get weight 0.3.",
             "counts": {"mules": int(sc.is_mule.sum()), "accounts": int(len(sc))}},
            {"k": "banks", "title": "Split into member banks", "what": "Branch states assigned greedily so the three banks hold about 40 / 35 / 25% of accounts. Each bank computes features on its own accounts only.",
             "counts": {NAMES[b]: {"accounts": int((sc.bank == b).sum()), "mules": int(sc.is_mule[sc.bank == b].sum()),
                                   "states": int(sc.branch_state[sc.bank == b].nunique())} for b in NAMES}},
            {"k": "split", "title": "Train / validation / test", "what": "Stratified split inside every bank; thresholds picked on validation, numbers reported on test.",
             "counts": sc.split.value_counts().to_dict()},
            {"k": "train", "title": "Federated training", "what": "Histogram GBDT: banks send masked gradient histograms, the aggregator decodes only their sum, two gates exclude a poisoned bank.",
             "counts": {"features": len(feats) - 1, "result_auprc": res.get("registry", {}).get("fed", {}).get("summary", {}).get("fed_overall_auprc")}},
        ]}
    # AMLworld
    am = None
    ap = WORK / "aml" / "HI-Small"
    if ap.exists():
        acc = pd.read_parquet(ap / "accounts.parquet", columns=["bank", "inst", "y", "entity_id"])
        tx2 = pq.read_metadata(ap / "txns.parquet").num_rows
        ach = json.loads((RESULTS / "aml_chains.json").read_text(encoding="utf-8")) if (RESULTS / "aml_chains.json").exists() else {}
        am = {"name": "IBM AMLworld HI-Small", "unit": "account", "licence": "CDLA-Sharing 1.0", "steps": [
            {"k": "raw", "title": "Raw files", "what": "One transaction CSV (time, from bank/account, to bank/account, amounts, currencies, payment format, is-laundering) and an accounts file.",
             "counts": {"transactions": tx2, "accounts": int(len(acc))}},
            {"k": "normalise", "title": "Normalise", "what": "Amounts converted to USD, accounts and banks given integer ids, laundering patterns attached from the pattern file.",
             "counts": {"bank_ids": int(acc.bank.nunique()), "entities": int(acc.entity_id.nunique())}, "code": "fedshield/ingest/aml.py"},
            {"k": "banks", "title": "Group bank IDs into 5 members", "what": "≈30k AMLworld bank IDs grouped into 5 members by a stable hash. A member sees only transactions touching its own accounts.",
             "counts": {f"Bank-{chr(65 + int(i))}": {"accounts": int((acc.inst == i).sum()), "laundering": int(acc.y[acc.inst == i].sum())} for i in sorted(acc.inst.unique())}},
            {"k": "events", "title": "Two legs per transfer", "what": "Each transfer becomes a debit event for the sender and a credit event for the receiver, so the same feature definitions run here.",
             "counts": {"events": tx2 * 2}, "code": "fedshield/fstore/events.py"},
            {"k": "behaviour", "title": "One row per account", "what": "In/out volumes, fan-in / fan-out, pass-through, time to forward money, night share, payment formats, currencies.",
             "counts": {"features": len(pq.read_schema(ap / 'features.parquet').names) - 5}},
            {"k": "registry", "title": "Registry features", "what": "Hashed links to accounts confirmed at other members, and same-owner (KYC entity) links across banks.", "counts": {}},
            {"k": "chains", "title": "Chain test", "what": "Real laundering chains that cross 3 or more banks: how many does each setup interrupt?",
             "counts": {"chains_total": ach.get("laundering_chains_total"), "spanning_3plus_banks": ach.get("chains_spanning_3plus_banks"),
                        "evaluated": ach.get("chains_evaluated"), "interrupted": ach.get("chains_interrupted")}},
        ]}
    bf = None
    bp = WORK / "baf" / "Base.parquet"
    if bp.exists():
        b = pd.read_parquet(bp, columns=["y", "bank", "split", "month"])
        r = json.loads((RESULTS / "baf.json").read_text(encoding="utf-8")) if (RESULTS / "baf.json").exists() else {}
        bf = {"name": "BAF Base (NeurIPS 2022)", "unit": "application", "licence": "CC BY-NC-SA 4.0", "steps": [
            {"k": "raw", "title": "Raw file", "what": "One row per bank-account application: 31 fields (income, address history, device, session, velocity counts…) and a fraud label.",
             "counts": {"applications": int(len(b)), "fraud": int(b.y.sum())}},
            {"k": "clean", "title": "Clean", "what": "BAF codes missing values as −1; the value is kept and a *_missing flag added. Categories one-hot encoded.",
             "counts": {"columns": len(pq.read_schema(bp).names)}, "code": "fedshield/ingest/baf.py"},
            {"k": "banks", "title": "Split into 3 members", "what": "No institution field exists, so members are formed from payment_type (product mix differs by institution).",
             "counts": {NAMES[i]: {"applications": int((b.bank == i).sum()), "fraud": int(b.y[b.bank == i].sum())} for i in NAMES}},
            {"k": "time", "title": "Time split (BAF paper protocol)", "what": "Train months 0–4, validate month 5, test months 6–7.",
             "counts": {"train": int((b.month <= 4).sum()), "validate": int((b.month == 5).sum()), "test": int((b.month >= 6).sum())}},
            {"k": "train", "title": "Federated training and fairness", "what": "Recall at a 5% false-positive rate; false-positive ratio for applicants aged 50+.",
             "counts": {"fed_recall_5fpr": r.get("base", {}).get("fed", {}).get("overall", {}).get("recall_at_5fpr")}},
        ]}
    return {"nfpc": nf, "aml": am, "baf": bf}


def main(argv):
    shards = [0, 1, 2]
    if "--shards" in argv:
        a, b = map(int, argv[argv.index("--shards") + 1].split("-"))
        shards = list(range(a, b + 1))
    print("== NFPC"); nf = nfpc(shards)
    print("   production parity min", min(nf["production_parity"].values()), "online parity min", min(nf["online_parity"].values()))
    print("== AMLworld"); am = aml()
    print("== catalogue"); cat = catalogue(nf, am)
    (RESULTS / "feature_catalogue.json").write_text(json.dumps(cat, default=float))
    print("== lineage"); (RESULTS / "lineage.json").write_text(json.dumps(lineage(), indent=1, default=float))
    print("done")


if __name__ == "__main__":
    main(sys.argv[1:])
