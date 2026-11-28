"""Seed stability with validation early stopping (results/stability.json).

The headline seed check (nfpc.py "seeds") always uses the last tree. Here every model, local and
federated alike, keeps the round where ITS OWN validation AUC-PR peaked (the release rule a bank would
use), over 5 resplits. Reports local-only vs FedShield per resplit, both without and with early stopping.

    python -m fedshield.experiments.stability
"""
import json
import time

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score as ap

from fedshield.config import RESULTS
from fedshield.experiments.common import run_fed, run_local
from fedshield.experiments.nfpc import FED_KW, NAMES, NON_FEATURES, PARAMS, build, splits_for
from fedshield.features.nfpc_master import build_master, partition
from fedshield.fl.gbdt import GBDTParams

STEP = 10


def best_round(model, X_val, y_val, n):
    ks = list(range(STEP, n + 1, STEP))
    scores = [ap(y_val, model.predict_proba(X_val, n_trees=k)) for k in ks]
    return ks[int(np.argmax(scores))]


def main(seeds=(1, 2, 3, 4, 5)):
    t0 = time.time()
    m = build_master("full")
    bank = partition(m, "state")
    feats = [c for c in m.columns if c not in NON_FEATURES and pd.api.types.is_numeric_dtype(m[c])]
    rows = []
    for s in seeds:
        m["split"] = splits_for(m, seed=s)
        banks, test, sp = build(m, feats, bank)
        p = GBDTParams(**{**PARAMS.__dict__, "n_trees": 150, "seed": s})
        r = {"seed": s}
        loc_last, loc_es = [], []
        for b in banks:
            lm = run_local(b, p, feats)
            Xt, yt = test[b.name]
            k = best_round(lm, b.X_val, b.y_val, p.n_trees)
            loc_last.append(ap(yt, lm.predict_proba(Xt)))
            loc_es.append(ap(yt, lm.predict_proba(Xt, n_trees=k)))
        fm, _ = run_fed(banks, p, feats, **FED_KW)
        kf = best_round(fm, sp["X_val"], sp["y_val"], p.n_trees)
        fed_last = [ap(test[n][1], fm.predict_proba(test[n][0])) for n in NAMES]
        fed_es = [ap(test[n][1], fm.predict_proba(test[n][0], n_trees=kf)) for n in NAMES]
        r.update({"local_own_mean": round(float(np.mean(loc_last)), 4), "fed_own_mean": round(float(np.mean(fed_last)), 4),
                  "local_own_mean_es": round(float(np.mean(loc_es)), 4), "fed_own_mean_es": round(float(np.mean(fed_es)), 4),
                  "fed_round": kf})
        r["gain"] = round(r["fed_own_mean"] - r["local_own_mean"], 4)
        r["gain_es"] = round(r["fed_own_mean_es"] - r["local_own_mean_es"], 4)
        rows.append(r)
        print(r, f"{time.time() - t0:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    out = {"rows": rows, "rounds_max": 150,
           "summary": {"wins_last_tree": int((df.gain > 0).sum()), "wins_early_stop": int((df.gain_es > 0).sum()),
                       "n": len(df), "mean_gain_last_tree": round(float(df.gain.mean()), 4),
                       "mean_gain_early_stop": round(float(df.gain_es.mean()), 4),
                       "min_gain_early_stop": round(float(df.gain_es.min()), 4)}}
    (RESULTS / "stability.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["summary"]), f"{(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
