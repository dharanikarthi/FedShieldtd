"""BAF fairness mitigation: equal false-positive rates for applicants aged 50+ and under 50.

The federated model's score is unchanged; only the decision threshold differs per age group, each set so
its false-positive rate is 5% (the BAF paper's operating point). Thresholds are picked on the validation
month and applied to the test months. Reported: recall and the 50+/under-50 FPR ratio, before and after.

    python -m fedshield.experiments.baf_fair
"""
import numpy as np
import pandas as pd

from fedshield.config import BAF_WORK
from fedshield.experiments.baf import DROP, NAMES, PARAMS, build
from fedshield.experiments.common import run_fed, save


def rates(p, y, g, thr):
    flag = p >= (thr[g] if isinstance(thr, np.ndarray) else thr)
    fpr = lambda m: float(flag[m & (y == 0)].mean())
    return {"recall": float(flag[y == 1].mean()), "fpr": float(flag[y == 0].mean()),
            "fpr_50plus": fpr(g == 1), "fpr_under50": fpr(g == 0),
            "fpr_ratio_50plus": fpr(g == 1) / max(fpr(g == 0), 1e-9),
            "recall_50plus": float(flag[(y == 1) & (g == 1)].mean()), "recall_under50": float(flag[(y == 1) & (g == 0)].mean())}


def main():
    df = pd.read_parquet(BAF_WORK / "Base.parquet")
    df["split"] = np.where(df["month"] <= 4, "train", np.where(df["month"] == 5, "val", "test"))
    feats = [c for c in df.columns if c not in DROP]
    banks, _, _ = build(df, feats)
    fed, _ = run_fed(banks, PARAMS, feats, secure_agg=True, byzantine=True, weighting=True)
    va, te = df[df.split == "val"], df[df.split == "test"]
    pv = fed.predict_proba(va[feats].astype("float32").to_numpy())
    pt = fed.predict_proba(te[feats].astype("float32").to_numpy())
    yv, yt = va.y.to_numpy(), te.y.to_numpy()
    gv, gt = va.age_50plus.to_numpy(), te.age_50plus.to_numpy()
    one = float(np.quantile(pv[yv == 0], 0.95))
    per = np.array([float(np.quantile(pv[(yv == 0) & (gv == k)], 0.95)) for k in (0, 1)])
    out = {"single_threshold": rates(pt, yt, gt, one), "per_group_thresholds": rates(pt, yt, gt, per),
           "thresholds": {"single": one, "under50": per[0], "50plus": per[1]},
           "rule": "each age group's threshold gives a 5% false-positive rate on the validation month",
           "test_applications": int(len(te))}
    print(out)
    save("baf_fair", out)


if __name__ == "__main__":
    main()
