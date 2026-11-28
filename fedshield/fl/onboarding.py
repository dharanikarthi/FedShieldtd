"""Pre-join checks a bank passes before its histograms are used (run inside the bank; only verdicts leave).

label_polarity   Scores the bank's OWN labelled rows with the current network model and asks whether
                 its mules rank above its non-mules. Three verdicts:
                   consistent    AUC clearly above 0.5: labels mean what the network means
                   inverted      AUC clearly below 0.5: the file is probably coded the other way round
                                 (e.g. a due-diligence Y/N field read opposite to the spec). The bank is
                                 asked to CONFIRM a flip; nothing is flipped automatically, because a
                                 deliberate label-flipping attacker looks the same. Flipped labels still
                                 go through the Byzantine gates.
                   uninformative AUC near 0.5: labels carry no signal the network recognises; the
                                 existing gates decide.
quality_gate     Validates the bank's feature table against the shared feature contract (units, ranges,
                 missingness, 0/1 flags) each federation run. A bank with a broken feed (wrong unit,
                 a column filled with nonsense) sits the run out instead of corrupting the model.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score


def label_polarity(model, X, y, n_boot=200, seed=0, lo=0.40, hi=0.60):
    y = np.asarray(y).astype(int)
    if y.sum() == 0 or y.sum() == len(y):
        return {"verdict": "uninformative", "auc": None, "ci": None, "n": int(len(y)), "mules": int(y.sum())}
    p = model.predict_proba(X)
    auc = float(roc_auc_score(y, p))
    rng = np.random.RandomState(seed)
    pos, neg = np.where(y == 1)[0], np.where(y == 0)[0]
    boots = []
    for _ in range(n_boot):
        i = np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])
        boots.append(roc_auc_score(y[i], p[i]))
    ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
    verdict = "inverted" if ci[1] < lo else "consistent" if ci[0] > hi else "uninformative"
    action = {"inverted": "ask the bank to confirm its label coding; if confirmed, flip and re-check",
              "consistent": "join", "uninformative": "join under the Byzantine gates"}[verdict]
    return {"verdict": verdict, "auc": round(auc, 4), "ci": [round(c, 4) for c in ci],
            "n": int(len(y)), "mules": int(y.sum()), "action": action}


def quality_gate(X, feature_names, bank="bank", spec=None):
    """Feature-contract validation on the bank's training matrix. Returns (ok, report)."""
    from fedshield.contract import validate
    df = pd.DataFrame(np.asarray(X, dtype="float64"), columns=list(feature_names))
    rep = validate(df, bank, spec)
    return rep["ready_to_join"], rep


def admit(banks, feature_names, spec=None):
    """Run the quality gate on every bank; return (admitted banks, {bank: report})."""
    keep, reports = [], {}
    for b in banks:
        ok, rep = quality_gate(b.X, feature_names, b.name, spec)
        reports[b.name] = {k: rep[k] for k in ("pass", "fail", "missing", "ready_to_join")} | {
            "failed": [c["feature"] for c in rep["checks"] if c["status"] == "fail"][:10]}
        if ok:
            keep.append(b)
    return keep, reports
