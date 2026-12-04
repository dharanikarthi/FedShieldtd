"""FIH26 robustness suite: the security / responsible-data checks the full run did not cover.

    python -m fedshield.experiments.fih26_robust [--neg 0.15] [--trees 120] [--sections base,byz,dp,gender,latency]

Training frame = FIH26 contract T1+T2, all positives + a seeded share of negatives (speed); evaluation = the
full T3 holdout (all banks, no sampling). Validation for gates/threshold = 10% of training accounts (grouped
by account so the same account's T1 and T2 rows never straddle train/val).

Sections
  base     FedShield reference (secure agg + gates + weighting) on this frame
  byz      poisoned bank (label flip / gradient scaling) with gates off vs on
  dp       differential-privacy epsilon sweep
  gender   FedShield with vs without `gender`, plus wrongful-flag (FPR) parity by gender
  latency  scoring time per transaction (single row and batch)
Output: results/fih26_robust.json
"""
import argparse
import json
import time

import numpy as np
import pandas as pd

from fedshield.adapters import load
from fedshield.config import RESULTS, SEED
from fedshield.eval.metrics import fairness, pick_threshold, scores
from fedshield.experiments.common import class_weights, run_fed
from fedshield.fl.federation import Bank
from fedshield.fl.gbdt import GBDTParams

NICK = {"BNK_1HVW7FN4W8": "Sahyadri", "BNK_39NSYXAQ6V": "Meridian", "BNK_3KC40AK69X": "Unnati",
        "BNK_0D317PCJEW": "Deccan", "BNK_1DKTCR5W5B": "Swift"}
ATTACKER = "BNK_39NSYXAQ6V"     # Meridian: a large bank, so a poisoned update actually matters


def frame(neg):
    p = load("fih26")
    f = p.frame
    rng = np.random.RandomState(SEED)
    tr = f[f.split == "train"]
    tr = tr[(tr.y == 1) | (rng.rand(len(tr)) < neg)].copy()
    acct = tr["entity"].str.split("@").str[0]
    h = pd.util.hash_pandas_object(acct, index=False).to_numpy() % 10
    tr["val"] = h == 0
    te = f[f.split == "test"]
    return p, tr, te


def make_banks(p, tr, feats, attack=None):
    banks = []
    for n in p.banks():
        d = tr[tr.bank == n]
        a, v = d[~d.val], d[d.val]
        y = a.y.to_numpy().astype(int)
        banks.append(Bank(n, a[feats].to_numpy("float32"), y, class_weights(y, cap=200),
                          v[feats].to_numpy("float32"), v.y.to_numpy().astype(int),
                          attack=attack if n == ATTACKER else None))
    return banks


def evaluate(model, tr, te, feats):
    v = tr[tr.val]
    thr = pick_threshold(model.predict_proba(v[feats].to_numpy("float32")), v.y.to_numpy())
    pt = model.predict_proba(te[feats].to_numpy("float32"))
    yt = te.y.to_numpy()
    out = {"threshold": float(thr), "overall": scores(pt, yt, thr), "per_bank": {}}
    for n in te.bank.unique():
        m = (te.bank == n).to_numpy()
        out["per_bank"][NICK.get(n, n)] = scores(pt[m], yt[m], thr)
    return out, pt, thr


def short(r):
    o = r["overall"]
    return {k: round(float(o[k]), 4) for k in o if k in ("auprc", "auc", "recall", "precision", "fpr", "recall_at_k")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", type=float, default=0.15)
    ap.add_argument("--trees", type=int, default=120)
    ap.add_argument("--sections", default="base,byz,dp,gender,latency")
    ap.add_argument("--out", default="fih26_robust")
    a = ap.parse_args()
    S = set(a.sections.split(","))
    t0 = time.time()
    p, tr, te = frame(a.neg)
    feats = p.features
    params = GBDTParams(n_trees=a.trees, max_depth=5, learning_rate=0.08, subsample=0.8, colsample=0.6,
                        n_bins=64, min_child_weight=5.0, seed=SEED)
    R = {"config": {"neg_share": a.neg, "trees": a.trees, "train_rows": int(len(tr)), "train_pos": int(tr.y.sum()),
                    "test_rows": int(len(te)), "test_pos": int(te.y.sum()), "features": len(feats),
                    "attacker": NICK[ATTACKER]}}
    path = RESULTS / f"{a.out}.json"

    def save():
        R["seconds"] = round(time.time() - t0, 1)
        path.write_text(json.dumps(R, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)))

    print(R["config"], flush=True)
    kw = dict(secure_agg=True, byzantine=True, weighting=True)
    base_model = None
    if "base" in S or "gender" in S or "latency" in S:
        print("== base", flush=True)
        base_model, log = run_fed(make_banks(p, tr, feats), params, feats, **kw)
        r, pt, thr = evaluate(base_model, tr, te, feats)
        R["base"] = {**r, "gate2": log["gate2"], "accepted": log["config"]["accepted"]}
        print("  ", short(r), flush=True)
        save()

    if "byz" in S:
        R["byzantine"] = {}
        for attack in ("label_flip", "gradient_scale"):
            for gates in (False, True):
                print(f"== byz {attack} gates={gates}", flush=True)
                m, log = run_fed(make_banks(p, tr, feats, attack=attack), params, feats,
                                 secure_agg=True, byzantine=gates, weighting=gates)
                r, _, _ = evaluate(m, tr, te, feats)
                r.update(gate2=log["gate2"], accepted=log["config"]["accepted"],
                         gate1_rejections=int(sum(len(x["gate1_rejected"]) for x in log["rounds"])))
                R["byzantine"][f"{attack}_gates_{'on' if gates else 'off'}"] = r
                print("  ", short(r), "accepted", [NICK.get(x, x) for x in log["config"]["accepted"]], flush=True)
                save()

    if "dp" in S:
        R["dp"] = []
        dpp = GBDTParams(n_trees=min(60, a.trees), max_depth=4, learning_rate=0.15, subsample=0.8, colsample=0.4,
                         n_bins=32, min_child_weight=10.0, seed=SEED)
        banks = make_banks(p, tr, feats)
        for eps in (None, 64.0, 16.0, 8.0, 4.0, 1.0):
            print(f"== dp eps={eps}", flush=True)
            m, log = run_fed(banks, dpp, feats, secure_agg=True, byzantine=False, weighting=False, dp_epsilon=eps)
            r, _, _ = evaluate(m, tr, te, feats)
            R["dp"].append({"epsilon_target": eps,
                            "epsilon_spent": max(log["epsilon_final"].values()) if log.get("epsilon_final") else None,
                            "sigma": log["config"].get("dp_sigma"), **r["overall"],
                            "per_bank_auprc": {k: v["auprc"] for k, v in r["per_bank"].items()}})
            print("  ", short(r), flush=True)
            save()

    if "gender" in S:
        print("== gender ablation", flush=True)
        g = te["gender"].fillna(-1).to_numpy()
        codes = {c: f"code_{int(c)}" for c in np.unique(g)}
        nf = [x for x in feats if x != "gender"]
        m2, _ = run_fed(make_banks(p, tr, nf), params, nf, **kw)
        r2, pt2, thr2 = evaluate(m2, tr, te, nf)
        r1, pt1, thr1 = evaluate(base_model, tr, te, feats)
        grp = np.array([codes[c] for c in g])
        R["gender"] = {"with": {"overall": r1["overall"], "per_bank": r1["per_bank"],
                                "fpr_parity": fairness(pt1, te.y.to_numpy(), thr1, grp)},
                       "without": {"overall": r2["overall"], "per_bank": r2["per_bank"],
                                   "fpr_parity": fairness(pt2, te.y.to_numpy(), thr2, grp)},
                       "group_sizes": pd.Series(grp).value_counts().to_dict()}
        print("   with", short(r1), "\n   without", short(r2), flush=True)
        save()

    if "latency" in S and base_model is not None:
        X = te[feats].to_numpy("float32")
        one = X[:1]
        for _ in range(20):
            base_model.predict_proba(one)
        t = time.perf_counter(); n = 500
        for i in range(n):
            base_model.predict_proba(X[i:i + 1])
        single_ms = (time.perf_counter() - t) / n * 1000
        B = X[:100000]
        t = time.perf_counter(); base_model.predict_proba(B); bt = time.perf_counter() - t
        R["latency"] = {"single_row_ms": round(single_ms, 3), "batch_rows": len(B),
                        "batch_seconds": round(bt, 3), "rows_per_second": round(len(B) / bt),
                        "trees": a.trees, "depth": 5, "note": "one CPU core, Python GBDT, features precomputed"}
        print("   latency", R["latency"], flush=True)
        save()
    print("done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
