"""NB2 local + NB3 federated / federated+PSI on the frozen contract (Dharani).
Local: each bank trains alone on its own rows with its own bin edges. Fed: FedShield federate() with FedConfig from the
approved yaml (secure_agg, byzantine, weighting, min_cell 5), shared edges E (V16). Fed+PSI: Fed + the cross-bank (network)
features, which are a PSI output simulation; a real fedshield.psi.intersect run on a sample verifies they are identical.
Thresholds per bank from its own val slice. Holdout looked at once per model.
python -I nb23_local_fed.py [shared_dir] [--min_cell0]   (FedShield venv)"""
import sys, os, json, time, glob, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from fs_common import *
from fedshield.fl.federation import federate, FedConfig
from fedshield.fl.gbdt import GBDTParams

args = [a for a in sys.argv[1:] if not a.startswith("--")]
SHARED = args[0] if args else "D:/datasets/work/dev/shared/v1"
OUTD = SHARED.replace("shared/v1", "nb23"); os.makedirs(OUTD, exist_ok=True)
SAMPLE = "dev" if "/dev/" in SHARED else "final"
cfg, P = load_config()
FC = dict(cfg["fed_config"])
if "--min_cell0" in sys.argv: FC["min_cell"] = 0
df, fd, man = load_contract(SHARED, sample=SAMPLE)
VER = man["feature_version"]; BANKS = sorted(df.bank.unique())
va, ho = df[df.is_val], df[df.is_holdout]
rows, preds = [], []
log = {"holdout_hash": man["holdout_hash"], "val_hash": man["val_hash"], "sample": SAMPLE, "fed_config": FC, "holdout_looks": []}

def score(name, setting, scope, predict_bank):
    """predict_bank(b, X) -> scores; per-bank threshold from own val slice."""
    for b in BANKS:
        v, h = va[va.bank == b], ho[ho.bank == b]
        pv, ph = predict_bank(b, v), predict_bank(b, h)
        thr = pick_threshold(pv, v.y.to_numpy(int))
        rows.extend(metric_rows(name, setting, scope, VER, "holdout", BANK_NAME[b], h.y.to_numpy(int), ph, thr))
        nc = h.new_cust_after_T2.to_numpy()
        if h.y.to_numpy(int)[nc].sum() > 0:
            rows.extend(metric_rows(name, setting, scope, VER, "holdout_new_cust_after_T2", BANK_NAME[b], h.y.to_numpy(int)[nc], ph[nc], thr, ci=False))
        preds.append(pd.DataFrame({"account_id": h.account_id, "snap": h.snap, "bank": b, "y": h.y, "p": ph, "model": name}))
    log["holdout_looks"].append(name)

def fed_cfg(): return FedConfig(params=GBDTParams(**P.__dict__), **FC)

def save_model(name, obj):
    """Trained models are kept for serving (FedShield FIH26 bank consoles score T4 accounts with them)."""
    import pickle
    os.makedirs(f"{OUTD}/models", exist_ok=True)
    with open(f"{OUTD}/models/{name}.pkl", "wb") as fh:
        pickle.dump({**obj, "feature_version": VER, "holdout_hash": man["holdout_hash"]}, fh)

def run_local(name, feats):
    t0 = time.time(); banks = make_banks(df, feats); models = {}
    for bk in banks:   # each bank alone: own edges, no secure agg / byzantine / weighting (single party)
        c = FedConfig(params=GBDTParams(**P.__dict__), secure_agg=False, byzantine=False, weighting=False)
        models[bk.name] = federate([bk], c, feats, edges=shared_edges([bk], P.n_bins))[0]
    save_model(name, {"kind": "local", "features": feats, "banks": models})
    log[name] = {"fit_s": round(time.time() - t0, 1), "n_features": len(feats)}
    score(name, "local", "local", lambda b, d: models[b].predict_proba(d[feats].to_numpy(np.float32)))

def run_fed(name, feats, setting, scope):
    t0 = time.time(); banks = make_banks(df, feats); E = shared_edges(banks, P.n_bins)
    model, flog = federate(banks, fed_cfg(), feats, edges=E)
    save_model(name, {"kind": "federated", "features": feats, "model": model})
    log[name] = {"fit_s": round(time.time() - t0, 1), "n_features": len(feats),
                 **{k: (v if isinstance(v, (int, float, str, bool)) else str(v)[:300]) for k, v in flog.items() if k != "edges"}}
    score(name, setting, scope, lambda b, d: model.predict_proba(d[feats].to_numpy(np.float32)))

def psi_demo(n=2000, seed=42):
    """Real DH-PSI on a sample of PAN / Aadhaar / mobile hashes per bank pair vs the plain hashed join used for the features."""
    from fedshield.psi import intersect
    p = os.environ.get("FIH_CUSTOMERS") or (glob.glob("D:/datasets/archive (5)/**/customers.parquet", recursive=True)
                                            or glob.glob("/kaggle/input/**/customers/customers.parquet", recursive=True))[0]
    cu = pd.read_parquet(p, columns=["bank_id", "pan_hash", "aadhaar_hash", "mobile_hash"])
    rng = random.Random(seed); out = []
    for k in ["pan_hash", "aadhaar_hash", "mobile_hash"]:
        for i, a in enumerate(BANKS):
            for b in BANKS[i + 1:]:
                A = cu.loc[cu.bank_id == a, k].dropna().unique().tolist(); B = cu.loc[cu.bank_id == b, k].dropna().unique().tolist()
                inter = list(set(A) & set(B))
                # sample keeps every true overlap that fits, so the check is not trivially empty
                sa = rng.sample(inter, min(len(inter), n // 4)); sa += rng.sample(A, min(len(A), n - len(sa)))
                sb = rng.sample(inter, min(len(inter), n // 4)); sb += rng.sample(B, min(len(B), n - len(sb)))
                t0 = time.time(); found, sent = intersect(list(dict.fromkeys(sa)), list(dict.fromkeys(sb)))
                dt = time.time() - t0; join = set(sa) & set(sb)
                out.append({"id": k, "pair": f"{BANK_NAME[a]}|{BANK_NAME[b]}", "n_a": len(set(sa)), "n_b": len(set(sb)),
                            "psi_found": len(found), "hashed_join": len(join), "identical": set(found) == join,
                            "seconds": round(dt, 2), "bytes": sent})
        print("psi", k, "done", flush=True)
    return pd.DataFrame(out)

local_f = feature_list(fd, df, "local", headline=True)
net_f = feature_list(fd, df, "network", headline=True)
print("features local", len(local_f), "with network", len(net_f), flush=True)
# --part=NAME runs one model (so several can run in parallel processes); --merge combines the parts and builds the report.
PART = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--part=")), None)
MERGE = "--merge" in sys.argv
JOBS = {"L": lambda: run_local("L", local_f),
        "F": lambda: run_fed("F", local_f, "federated", "local"),
        "FP": lambda: run_fed("FP", net_f, "federated_psi", "network"),
        "L_with_liens": lambda: run_local("L_with_liens", feature_list(fd, df, "local", headline=False)),
        "F_with_liens": lambda: run_fed("F_with_liens", feature_list(fd, df, "local", headline=False), "federated", "local")}
if PART == "PSI":
    pd_ = psi_demo(); pd_.to_csv(f"{OUTD}/psi_demo.csv", index=False); print("part done PSI", flush=True); sys.exit(0)
if PART:
    JOBS[PART]()
    pd.DataFrame(rows).to_json(f"{OUTD}/part_{PART}_metrics.json", orient="records")
    pd.concat(preds).to_parquet(f"{OUTD}/part_{PART}_preds.parquet", index=False)
    json.dump({PART: log[PART], "holdout_looks": log["holdout_looks"]}, open(f"{OUTD}/part_{PART}_log.json", "w"), indent=1, default=str)
    print("part done", PART, log[PART]["fit_s"], flush=True); sys.exit(0)
if MERGE:
    for k in [k for k in JOBS if os.path.exists(f"{OUTD}/part_{k}_metrics.json")]:   # parts that were run
        rows.extend(pd.read_json(f"{OUTD}/part_{k}_metrics.json").to_dict("records"))
        preds.append(pd.read_parquet(f"{OUTD}/part_{k}_preds.parquet"))
        pl = json.load(open(f"{OUTD}/part_{k}_log.json")); log[k] = pl[k]; log["holdout_looks"] += pl["holdout_looks"]
else:
    for k, fn in JOBS.items():
        fn(); print(k, "done", log[k]["fit_s"], flush=True)

# PSI coverage: share of each bank's holdout accounts with any cross-bank match
netc = [c for c in net_f if c not in local_f]
cov = ho.groupby("bank").apply(lambda g: pd.Series({c: float((g[c].fillna(0) > 0).mean()) for c in netc} |
                                                  {"any_network": float((g[netc].fillna(0) > 0).any(axis=1).mean())}))
cov.index = cov.index.map(BANK_NAME); cov.to_csv(f"{OUTD}/psi_coverage.csv")
if os.path.exists(f"{OUTD}/psi_demo.csv") and "--redo_psi" not in sys.argv and MERGE:
    pd_ = pd.read_csv(f"{OUTD}/psi_demo.csv")
else:
    pd_ = psi_demo(); pd_.to_csv(f"{OUTD}/psi_demo.csv", index=False)
log["psi_demo"] = {"all_identical": bool(pd_.identical.all()), "pairs": len(pd_), "sec_per_item": float(pd_.seconds.sum() / (pd_.n_a + pd_.n_b).sum()),
                   "bytes_per_item": float(pd_.bytes.sum() / (pd_.n_a + pd_.n_b).sum())}

met = pd.DataFrame(rows); met.to_json(f"{OUTD}/metrics_nb23.json", orient="records", indent=1)
pd.concat(preds).to_parquet(f"{OUTD}/predictions_nb23.parquet", index=False)
json.dump(log, open(f"{OUTD}/run_log_nb23.json", "w"), indent=1, default=str)

# comparison table vs R1 (R2 added when NB1 R2 exists), absolute lift with bootstrap CI, % gap closed only if denominator CI excludes 0
piv = met[(met.split == "holdout") & met.metric.isin(["auprc", "auprc_ci_lo", "auprc_ci_hi"])].pivot_table(index=["bank", "model"], columns="metric", values="value")
r1p = f"{SHARED.replace('shared/v1', 'nb1')}/predictions_R1.parquet"
P_all = pd.concat(preds)
if os.path.exists(r1p):
    r1 = pd.read_parquet(r1p); r1 = r1[(r1.model == "R1") & (r1.split == "holdout")][["account_id", "snap", "p"]].rename(columns={"p": "p_R1"})
    P_all = P_all.merge(r1, on=["account_id", "snap"], how="left")
def lift_ci(y, a, b, n=1000, seed=42):
    from sklearn.metrics import average_precision_score as ap
    rng = np.random.RandomState(seed); pos, neg = np.where(y == 1)[0], np.where(y == 0)[0]; d = []
    for _ in range(n):
        i = np.r_[rng.choice(pos, len(pos)), rng.choice(neg, len(neg))]; d.append(ap(y[i], b[i]) - ap(y[i], a[i]))
    return float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))
from sklearn.metrics import average_precision_score as AP
comp = []
for b in BANKS:
    g = {m: P_all[(P_all.bank == b) & (P_all.model == m)].sort_values(["account_id", "snap"]) for m in ["L", "F", "FP"]}
    y = g["L"].y.to_numpy(int)
    if y.sum() == 0: continue
    s = {m: g[m].p.to_numpy() for m in g}; r = {"bank": BANK_NAME[b], "pos": int(y.sum())}
    for m in s: r[m] = AP(y, s[m])
    for a_, b_ in [("L", "F"), ("L", "FP"), ("F", "FP")]:
        lo, hi = lift_ci(y, s[a_], s[b_]); r[f"{b_}-{a_}"] = r[b_] - r[a_]; r[f"{b_}-{a_}_ci"] = f"[{lo:.4f}, {hi:.4f}]"
    if "p_R1" in g["L"]:
        s["R1"] = g["L"].p_R1.to_numpy(); r["R1"] = AP(y, s["R1"]); lo, hi = lift_ci(y, s["L"], s["R1"])
        r["R1-L_ci"] = f"[{lo:.4f}, {hi:.4f}]"
        ok = lo > 0 or hi < 0
        r["gap_closed_F_vs_R1"] = f"{100 * (r['F'] - r['L']) / (r['R1'] - r['L']):.0f}%" if ok else "n/a (no gap)"
        r["gap_closed_FP_vs_R1"] = f"{100 * (r['FP'] - r['L']) / (r['R1'] - r['L']):.0f}%" if ok else "n/a (no gap)"
    comp.append(r)
comp = pd.DataFrame(comp); comp.to_csv(f"{OUTD}/comparison_nb23.csv", index=False)
pd.set_option("display.width", 250)
print(comp.round(4).to_string(index=False)); print(cov.round(3).to_string()); print(json.dumps(log["psi_demo"]))
print("fit seconds:", {k: log[k]["fit_s"] for k in ["L", "F", "FP", "L_with_liens", "F_with_liens"] if k in log})
