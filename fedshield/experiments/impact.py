"""Impact experiments: the numbers a fraud team and a jury ask for.

  scarcity   one bank keeps only k confirmed mules (k = 25 ... all). Its own model vs FedShield on its own
             held-out accounts: where does federation pay off?
  splits     three bank splits: by state (headline), size-skewed (60/30/10 with a small co-op), and by
             typology (banks see different scam types).
  early      how many days BEFORE the bank's own flag date each setup first catches a mule, and how much
             money left the account after that first catch (preventable outflow). Features are recomputed
             point-in-time from the feature store at cutoffs before each flag date.

    python -m fedshield.experiments.impact [scarcity] [splits] [early]
"""
import json
import sys
import time

import duckdb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from fedshield.config import RESULTS, SEED, WORK
from fedshield.eval.metrics import pick_threshold
from fedshield.experiments.common import class_weights, run_fed, run_local, save
from fedshield.fl.federation import Bank
from fedshield.fl.gbdt import GBDTParams

P = GBDTParams(n_trees=120, max_depth=6, learning_rate=0.1, subsample=0.8, colsample=0.7, n_bins=64,
               min_child_weight=3.0, seed=SEED)
FED = {"secure_agg": True, "byzantine": True, "weighting": True}
NAMES = ["Bank-A", "Bank-B", "Bank-C"]


def load():
    F = pd.read_parquet(WORK / "models" / "nfpc_full_features.parquet")
    S = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet",
                        columns=["acct", "account_id", "bank", "split", "is_mule", "label_conf", "branch_state", "alert_reason", "mule_flag_date"])
    m = F.merge(S, on="acct")
    feats = [c for c in F.columns if c != "acct" and not c.startswith("reg_")]   # registry excluded: it depends on labels
    return m, feats


def recall_at(p, y, rate=0.02):
    k = max(1, int(rate * len(p)))
    top = np.argsort(-p)[:k]
    return float(y[top].sum() / max(y.sum(), 1))


def make_banks(m, feats, bank, keep=None, seed=SEED):
    X = m[feats].astype("float32").to_numpy()
    y = m.is_mule.to_numpy().astype(int)
    sp = m.split.to_numpy()
    tr = sp == "train"
    if keep:                                    # {bank_index: k mules kept in training}
        rng = np.random.RandomState(seed)
        for b, k in keep.items():
            pos = np.flatnonzero(tr & (bank == b) & (y == 1))
            if k < len(pos):
                tr[rng.choice(pos, len(pos) - k, replace=False)] = False
    w = np.zeros(len(m))
    w[tr] = class_weights(y[tr], m.label_conf.to_numpy()[tr])
    out, test = [], {}
    for b, n in enumerate(NAMES):
        mb = bank == b
        va = mb & (sp == "val")
        out.append(Bank(n, X[mb & tr], y[mb & tr], w[mb & tr], X[va], y[va]))
        test[n] = (X[mb & (sp == "test")], y[mb & (sp == "test")])
    return out, test


def ev(model, X, y):
    p = model.predict_proba(X)
    return {"auprc": float(average_precision_score(y, p)), "recall_top2": recall_at(p, y)}


# ----------------------------------------------------------------------------- scarcity
def scarcity(m, feats):
    bank = m.bank.to_numpy()
    tgt = 2                                    # Cedar Co-op, the smallest bank
    full = int(((bank == tgt) & (m.split == "train") & (m.is_mule == 1)).sum())
    rows = []
    for k in [25, 50, 100, 200, 400, full]:
        for seed in (SEED, SEED + 1):
            banks, test = make_banks(m, feats, bank, keep={tgt: k}, seed=seed)
            loc = run_local(banks[tgt], P, feats)
            fed, _ = run_fed(banks, P, feats, **FED)
            X, y = test[NAMES[tgt]]
            rows.append({"k": k, "seed": seed, "local": ev(loc, X, y), "fed": ev(fed, X, y)})
            print(f"  k={k} seed={seed}: local {rows[-1]['local']['auprc']:.3f} fed {rows[-1]['fed']['auprc']:.3f}", flush=True)
    agg = []
    for k in sorted({r["k"] for r in rows}):
        rs = [r for r in rows if r["k"] == k]
        agg.append({"k": k, **{f"{s}_{m_}": float(np.mean([r[s][m_] for r in rs])) for s in ("local", "fed") for m_ in ("auprc", "recall_top2")}})
    return {"bank": NAMES[tgt], "full_mules": full, "rows": rows, "curve": agg,
            "test_mules": int(((bank == tgt) & (m.split == "test") & (m.is_mule == 1)).sum())}


# ----------------------------------------------------------------------------- splits
def split_size(m, seed=SEED):
    """60/30/10 by state, the 10% bank is a small co-op."""
    sizes = m.groupby("branch_state").size().sample(frac=1, random_state=seed)
    target, load_, assign = np.array([0.60, 0.30, 0.10]) * len(m), np.zeros(3), {}
    for s, n in sizes.sort_values(ascending=False).items():
        b = int(np.argmax(target - load_)); assign[s] = b; load_[b] += n
    return m.branch_state.map(assign).fillna(0).astype(int).to_numpy()


def split_typology(m, seed=SEED):
    from fedshield.features.nfpc_master import partition
    return partition(m.assign(is_mule=m.is_mule), "pattern", seed=seed)


def splits(m, feats):
    out = {}
    for name, bank in [("state", m.bank.to_numpy()), ("size_skew", split_size(m)), ("typology", split_typology(m))]:
        banks, test = make_banks(m, feats, bank)
        fed, _ = run_fed(banks, P, feats, **FED)
        per = {}
        for i, b in enumerate(banks):
            loc = run_local(b, P, feats)
            X, y = test[b.name]
            per[b.name] = {"accounts": int((bank == i).sum()), "mules": int(m.is_mule[bank == i].sum()),
                           "local": ev(loc, X, y), "fed": ev(fed, X, y)}
            print(f"  [{name}] {b.name}: local {per[b.name]['local']['auprc']:.3f} fed {per[b.name]['fed']['auprc']:.3f}", flush=True)
        out[name] = per
    return out


# ----------------------------------------------------------------------------- early detection
CUTS = [180, 120, 90, 60, 30, 14, 0]


def early(m):
    from fedshield.fstore import compiler, events, specs
    fs = [f for f in specs.for_dataset("nfpc")]
    feats = [f.name for f in fs]
    bank = m.bank.to_numpy()
    banks, test = make_banks(m, feats, bank)
    fed, _ = run_fed(banks, P, feats, **FED)
    loc = {b.name: run_local(b, P, feats) for b in banks}
    va = (m.split == "val").to_numpy()
    Xv, yv = m.loc[va, feats].astype("float32").to_numpy(), m.is_mule[va].to_numpy()
    thr_f = pick_threshold(fed.predict_proba(Xv), yv)
    thr_l = {b.name: pick_threshold(loc[b.name].predict_proba(b.X_val), b.y_val) for b in banks}
    te = m[(m.split == "test") & (m.is_mule == 1)].copy()
    te["flag"] = pd.to_datetime(te.mule_flag_date, errors="coerce")
    te = te[te.flag.notna()]
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    shards = list(range(21))
    ev_sql = events.nfpc_sql(shards, te.acct.tolist())
    sc = {}
    for d in CUTS:
        cut = pd.DataFrame({"account": te.acct.to_numpy(), "cutoff": te.flag - pd.Timedelta(days=d)})
        con.register("cuts", cut)
        f = con.execute(compiler.compile_sql(fs, ev_sql, as_of_table="cuts")).df().set_index("account")
        f = f.reindex(te.acct)
        X = f[feats].astype("float32").to_numpy()
        pf = fed.predict_proba(X)
        pl = np.array([loc[NAMES[b]].predict_proba(X[i:i + 1])[0] for i, b in enumerate(te.bank.to_numpy())])
        sc[d] = (pf >= thr_f, np.array([pl[i] >= thr_l[NAMES[b]] for i, b in enumerate(te.bank.to_numpy())]))
        print(f"  cutoff -{d}d: fed {sc[d][0].mean():.2f} local {sc[d][1].mean():.2f}", flush=True)
    # first catch = earliest cutoff at which the model flags the account
    lead_f = np.full(len(te), np.nan); lead_l = np.full(len(te), np.nan)
    for d in sorted(CUTS):            # ascending: later cutoffs overwrite with larger leads
        lead_f[sc[d][0]] = d; lead_l[sc[d][1]] = d
    # preventable outflow: money debited between first catch and the bank's own flag date
    out = {}
    con.register("acc", pd.DataFrame({"account": te.acct.to_numpy(), "flag": te.flag.to_numpy(),
                                      "lf": lead_f, "ll": lead_l}))
    q = f"""SELECT a.account,
              coalesce(sum(e.amt) FILTER (WHERE NOT e.is_credit AND a.lf IS NOT NULL AND e.ts >= a.flag - to_days(CAST(a.lf AS INT)) AND e.ts < a.flag), 0) AS out_f,
              coalesce(sum(e.amt) FILTER (WHERE NOT e.is_credit AND a.ll IS NOT NULL AND e.ts >= a.flag - to_days(CAST(a.ll AS INT)) AND e.ts < a.flag), 0) AS out_l
            FROM acc a LEFT JOIN ({ev_sql}) e ON e.account = a.account GROUP BY a.account"""
    o = con.execute(q).df().set_index("account").reindex(te.acct)
    for name, lead, col in (("fed", lead_f, "out_f"), ("local", lead_l, "out_l")):
        caught = ~np.isnan(lead)
        out[name] = {"caught_before_flag": int((lead > 0).sum()), "caught_at_all": int(caught.sum()),
                     "median_days_early": float(np.nanmedian(lead[caught])) if caught.any() else 0.0,
                     "mean_days_early": float(np.nanmean(lead[caught])) if caught.any() else 0.0,
                     "preventable_outflow_inr": float(o[col].sum())}
    both = ~np.isnan(lead_f) & ~np.isnan(lead_l)
    return {"test_mules": int(len(te)), "cutoffs_days_before_flag": CUTS, "results": out,
            "share_flagged_by_cutoff": {str(d): {"fed": float(sc[d][0].mean()), "local": float(sc[d][1].mean())} for d in CUTS},
            "caught_earlier_by_fed": int((np.nan_to_num(lead_f, nan=-1) > np.nan_to_num(lead_l, nan=-1)).sum()),
            "caught_earlier_by_local": int((np.nan_to_num(lead_l, nan=-1) > np.nan_to_num(lead_f, nan=-1)).sum()),
            "features": "51 feature-store definitions, recomputed point-in-time at each cutoff",
            "note": "Models trained on full-window features; scored on as-of features. Both setups face the same shift."}


# ----------------------------------------------------------------------------- contribution
def contribution(m, feats):
    """Leave-one-bank-out: how much worse do the OTHER banks score when bank b sits the federation out?"""
    bank = m.bank.to_numpy()
    banks, test = make_banks(m, feats, bank)
    full, _ = run_fed(banks, P, feats, **FED)
    base = {b.name: ev(full, *test[b.name])["auprc"] for b in banks}
    out = {}
    for i, b in enumerate(banks):
        rest = [x for j, x in enumerate(banks) if j != i]
        mdl, _ = run_fed(rest, P, feats, **FED)
        drop = {x.name: base[x.name] - ev(mdl, *test[x.name])["auprc"] for x in rest}
        out[b.name] = {"lift_to_others": float(np.mean(list(drop.values()))), "per_bank": drop,
                       "accounts": int((bank == i).sum()), "mules": int(m.is_mule[bank == i].sum())}
        print(f"  {b.name} gives the others {out[b.name]['lift_to_others']:+.4f}", flush=True)
    tot = sum(max(v["lift_to_others"], 0) for v in out.values()) or 1
    for v in out.values():
        v["credit_share"] = max(v["lift_to_others"], 0) / tot
    return {"full_auprc": base, "banks": out}


def main(argv):
    t0 = time.time()
    p = RESULTS / "impact.json"
    R = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    m, feats = load()
    todo = argv or ["scarcity", "splits", "early"]
    for s in todo:
        print(f"== {s}", flush=True)
        R[s] = {"scarcity": lambda: scarcity(m, feats), "splits": lambda: splits(m, feats), "early": lambda: early(m),
                "contribution": lambda: contribution(m, feats)}[s]()
        R["seconds"] = time.time() - t0
        save("impact", R)
    print(f"done ({(time.time() - t0) / 60:.1f} min)")


if __name__ == "__main__":
    main(sys.argv[1:])
