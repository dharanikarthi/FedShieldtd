"""BAF (Bank Account Fraud, NeurIPS 2022) — the onboarding-stage defence.

Mules are opened before they are used. BAF scores account-opening applications, so this is the
first gate: stop the mule account before any money moves. Protocol from the BAF paper: train on
months 0-5 (month 5 = validation), test on months 6-7. Members are formed from `payment_type`
(product mix differs by institution -> non-IID). Headline metric: recall at 5% false-positive rate.
Fairness: false-positive-rate ratio for applicants aged 50+ vs under 50 at the same threshold.

Run E adds a SIMULATED external intelligence feed (telecom / cyber-complaint style) shared through
the keyed-hash registry. Its coverage and noise are stated parameters, not measured facts.

    python -m fedshield.experiments.baf
"""
import time

import numpy as np
import pandas as pd

from fedshield.config import BAF_WORK, SEED
from fedshield.experiments.common import class_weights, run_central, run_fed, run_local, save
from fedshield.fl.federation import Bank
from fedshield.fl.gbdt import GBDTParams
from fedshield.registry import SuspectRegistry

PARAMS = GBDTParams(n_trees=150, max_depth=5, learning_rate=0.1, subsample=0.8, colsample=0.8,
                    n_bins=64, min_child_weight=20.0, seed=SEED)
DROP = {"y", "bank", "split", "month", "age_50plus", "entity"}
NAMES = {0: "Bank-A", 1: "Bank-B", 2: "Bank-C"}
FEED = {"coverage": 0.25, "false_hit_rate": 0.005}   # simulated feed: lists 25% of fraud, 0.5% of legit


def recall_at_fpr(p, y, fpr=0.05):
    thr = np.quantile(p[y == 0], 1 - fpr)
    return float((p[y == 1] >= thr).mean()), float(thr)


def auprc(p, y):
    from sklearn.metrics import average_precision_score
    return float(average_precision_score(y, p))


def score(model, X, y, age, thr=None):
    p = model.predict_proba(X)
    r, t = recall_at_fpr(p, y)
    thr = t if thr is None else thr
    fp = (p >= thr) & (y == 0)
    fpr_old = fp[age == 1].sum() / max((y[age == 1] == 0).sum(), 1)
    fpr_young = fp[age == 0].sum() / max((y[age == 0] == 0).sum(), 1)
    return {"recall_at_5fpr": r, "auprc": auprc(p, y), "fpr_ratio_50plus": float(fpr_old / max(fpr_young, 1e-9)),
            "n": int(len(y)), "fraud": int(y.sum())}


def build(df, feats):
    X = df[feats].astype("float32").to_numpy()
    y = df["y"].to_numpy().astype(int)
    tr = (df["split"] == "train").to_numpy()
    va = (df["split"] == "val").to_numpy()
    te = (df["split"] == "test").to_numpy()
    w = np.zeros(len(df))
    w[tr] = class_weights(y[tr], cap=50)
    banks, test = [], {}
    for b, n in NAMES.items():
        m = (df["bank"] == b).to_numpy()
        banks.append(Bank(n, X[m & tr], y[m & tr], w[m & tr], X[m & va], y[m & va]))
        test[n] = (X[m & te], y[m & te], df.loc[m & te, "age_50plus"].to_numpy())
    pooled = (X[te], y[te], df.loc[te, "age_50plus"].to_numpy())
    return banks, test, pooled


def run(df, feats, tag):
    banks, test, pooled = build(df, feats)
    out = {"local": {}, "fed": {}, "central": {}}
    t0 = time.time()
    for b in banks:
        m = run_local(b, PARAMS, feats)
        out["local"][b.name] = score(m, *test[b.name])
        print(f"  [{tag}] {b.name} local R@5%={out['local'][b.name]['recall_at_5fpr']:.3f} ({time.time()-t0:.0f}s)", flush=True)
    fed, log = run_fed(banks, PARAMS, feats, secure_agg=True, byzantine=True, weighting=True)
    out["fed"] = {n: score(fed, *test[n]) for n in NAMES.values()}
    out["fed"]["overall"] = score(fed, *pooled)
    cen = run_central(banks, PARAMS, feats, edges=log["edges"])
    out["central"]["overall"] = score(cen, *pooled)
    print(f"  [{tag}] fed R@5%={out['fed']['overall']['recall_at_5fpr']:.3f} "
          f"central={out['central']['overall']['recall_at_5fpr']:.3f} ({time.time()-t0:.0f}s)", flush=True)
    return out


def external_feed(df, reg: SuspectRegistry):
    """Simulated feed keyed by a synthetic phone id per application; matched through the HMAC registry."""
    rng = np.random.RandomState(SEED + 7)
    phones = np.array([f"9{rng.randint(10**8, 10**9)}" for _ in range(len(df))])
    y = df["y"].to_numpy()
    listed = np.where(y == 1, rng.rand(len(df)) < FEED["coverage"], rng.rand(len(df)) < FEED["false_hit_rate"])
    reg.entries.clear()
    reg.publish("feed:telecom-sim", phones[listed], source="simulated-external", kind="mobile")
    hits = np.asarray(reg.lookup(phones, kind="mobile"))
    return (hits > 0).astype("int8"), int(listed.sum())


def main():
    t0 = time.time()
    df = pd.read_parquet(BAF_WORK / "Base.parquet")
    df["split"] = np.where(df["month"] <= 4, "train", np.where(df["month"] == 5, "val", "test"))
    feats = [c for c in df.columns if c not in DROP]
    res = {"dataset": "BAF Base", "rows": len(df), "fraud_rate": float(df.y.mean()),
           "members": {NAMES[b]: {"applications": int((df.bank == b).sum()), "fraud": int(df[df.bank == b].y.sum())}
                       for b in NAMES},
           "protocol": "train months 0-4, validate month 5, test months 6-7; members by payment_type",
           "base": run(df, feats, "base")}
    reg = SuspectRegistry()
    df["ext_feed_hit"], n_listed = external_feed(df, reg)
    res["external_feed"] = {"simulated": True, **FEED, "identifiers_listed": n_listed,
                            "results": run(df, feats + ["ext_feed_hit"], "feed")}
    res["seconds"] = time.time() - t0
    print(f"saved {save('baf', res)} ({res['seconds']/60:.1f} min)")


if __name__ == "__main__":
    main()
