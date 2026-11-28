"""Quick screen for accuracy ideas before any federated retrain (results/ablate.json).

Fast centralised LightGBM, 3 different train/val/test resplits; a change is worth a federated run only
if its mean gain beats the seed spread.

  baseline      current features + label confidence weights
  graph         + unsupervised graph-structure features (features/graph.py)
  clean_cohort  legitimate training accounts that look like hidden mules (out-of-fold score in the top
                0.5% of legitimate accounts) down-weighted to 0.3, i.e. train on confirmed mules vs
                accounts we are confident are clean
  both

    python -m fedshield.experiments.ablate
"""
import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold

from fedshield.config import RESULTS, SEED, WORK
from fedshield.experiments.common import class_weights
from fedshield.experiments.nfpc import NON_FEATURES, splits_for
from fedshield.features.nfpc_master import build_master

KW = dict(n_estimators=400, learning_rate=0.05, num_leaves=63, subsample=0.8, subsample_freq=1,
          colsample_bytree=0.7, min_child_samples=20, verbose=-1, n_jobs=6)


def clean_cohort_factor(X, y, w, seed, q=0.995, factor=0.3):
    oof = np.zeros(len(y))
    for tr, va in StratifiedKFold(5, shuffle=True, random_state=seed).split(X, y):
        m = lgb.LGBMClassifier(**KW, random_state=seed).fit(X.iloc[tr], y[tr], sample_weight=w[tr])
        oof[va] = m.predict_proba(X.iloc[va])[:, 1]
    cut = np.quantile(oof[y == 0], q)
    return np.where((y == 0) & (oof >= cut), factor, 1.0)


def main():
    m = build_master("full")
    g = pd.read_parquet(WORK / "nfpc" / "graph_full.parquet")
    m = m.merge(g, on="acct", how="left")
    base = [c for c in m.columns if c not in NON_FEATURES and pd.api.types.is_numeric_dtype(m[c])
            and not c.startswith("gr_") and c != "split"]
    graph = base + [c for c in g.columns if c != "acct"]
    out = {"rows": []}
    for seed in (1, 2, 3):
        m["split"] = splits_for(m, seed=seed)
        tr, te = (m.split == "train").to_numpy(), (m.split == "test").to_numpy()
        y = m.loc[tr, "is_mule"].to_numpy()
        w = class_weights(y, m.loc[tr, "label_conf"].to_numpy())
        cc = clean_cohort_factor(m.loc[tr, base].astype("float32"), y, w, seed)
        for name, feats, ww in (("baseline", base, w), ("graph", graph, w),
                                ("clean_cohort", base, w * cc), ("both", graph, w * cc)):
            mdl = lgb.LGBMClassifier(**KW, random_state=seed).fit(m.loc[tr, feats].astype("float32"), y, sample_weight=ww)
            ap = average_precision_score(m.loc[te, "is_mule"], mdl.predict_proba(m.loc[te, feats].astype("float32"))[:, 1])
            out["rows"].append({"seed": seed, "variant": name, "test_auprc": round(float(ap), 4)})
            print(seed, name, round(ap, 4), flush=True)
    df = pd.DataFrame(out["rows"])
    piv = df.pivot(index="seed", columns="variant", values="test_auprc")
    gains = {v: {"mean_gain": round(float((piv[v] - piv["baseline"]).mean()), 4),
                 "min_gain": round(float((piv[v] - piv["baseline"]).min()), 4)} for v in piv.columns if v != "baseline"}
    out["baseline_mean"] = round(float(piv["baseline"].mean()), 4)
    out["baseline_spread"] = round(float(piv["baseline"].max() - piv["baseline"].min()), 4)
    out["gains"] = gains
    out["rule"] = "worth a federated run if mean gain > 0.005 and the gain is positive on every resplit"
    out["worth_federating"] = [v for v, gg in gains.items() if gg["mean_gain"] > 0.005 and gg["min_gain"] > 0]
    (RESULTS / "ablate.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
