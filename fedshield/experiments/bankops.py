"""Running the model inside a bank: review budget, legitimate-profile pre-filter, recalibration,
prior shift, drift over time, the alert funnel and the drift response ladder (results/bankops.json).

  budget       precision / recall when a bank can review only its top k% of accounts; scored two ways:
               every labelled mule counts, or only confident mules (doubtful labels do not count as hits)
  prefilter    a rule step before alerting that suppresses accounts with a clearly legitimate profile
               (salary-style credits, money that stays for days). Chosen on validation, reported on test;
               kept only if it raises precision at the same budget
  calibration  per-bank isotonic recalibration on each bank's own validation rows: ECE / Brier before and
               after. Ranking is unchanged (AUC-PR identical)
  federated_calibration
               banks send only per-score-bin (accounts, mules) counts, masked and summed; one network
               curve. Cold start: a bank with 25 labelled mules uses the network curve vs its own
  prior_shift  EM estimate of each bank's current mule rate from unlabelled scores, incl. simulated shifts
  drift        quarter-by-quarter PSI of account activity vs the first year, per bank
  funnel       monthly run log: accounts scored, alerts, confirmed, false positives, confirmation rate
  ladder       stable / watch / act per bank and the action it triggers

    python -m fedshield.experiments.bankops
"""
import json
import pickle

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from fedshield.config import RESULTS, SEED, WORK
from fedshield.eval.calibration import (BINS, bin_counts, brier, ece, em_prior, federated_hist_cal,
                                        isotonic_fit, reliability)
from fedshield.experiments.monitor import psi
from fedshield.fl.privacy import SecureAggregator, make_session

BUDGETS = [0.005, 0.01, 0.02, 0.05]


def _top(p, k):
    n = max(1, int(np.ceil(k * len(p))))
    return np.argsort(-p, kind="stable")[:n]


def budget_section(te, names):
    out = {}
    groups = {**{nm: te[te.bank == b] for b, nm in enumerate(names)}, "Network": te}
    for nm, g in groups.items():
        p, y = g.score.to_numpy(), g.is_mule.to_numpy()
        conf = (g.is_mule.to_numpy() == 1) & (g.label_conf.to_numpy() >= 0.999)
        rows = []
        for k in BUDGETS:
            i = _top(p, k)
            rows.append({"budget": k, "reviewed": int(len(i)),
                         "precision": round(float(y[i].mean()), 4),
                         "recall": round(float(y[i].sum() / max(y.sum(), 1)), 4),
                         "precision_confident": round(float(conf[i].mean()), 4),
                         "recall_confident": round(float(conf[i].sum() / max(conf.sum(), 1)), 4)})
        out[nm] = {"accounts": int(len(g)), "mules": int(y.sum()), "confident_mules": int(conf.sum()), "rows": rows}
    return out


def prefilter_section(sc, F, la):
    d = sc.merge(F[["acct", "passthrough_48h", "ia_dwell_med_s", "ia_dwell_lt1d_share", "near_zero_bal_share"]],
                 on="acct", how="left").merge(la, on="acct", how="left")
    day = 86400.0
    rules = {
        "salary_and_keeps_money": (d.la_salary_month_share >= 0.5) & (d.passthrough_48h < 0.3),
        "money_stays_days": (d.ia_dwell_med_s >= 3 * day) & (d.ia_dwell_lt1d_share < 0.2),
        "salary_or_stays": ((d.la_salary_month_share >= 0.5) & (d.passthrough_48h < 0.3))
                           | ((d.ia_dwell_med_s >= 3 * day) & (d.ia_dwell_lt1d_share < 0.2)),
    }

    def at_budget(g, mask, k=0.01):
        n = max(1, int(np.ceil(k * len(g))))
        q = g[~mask.loc[g.index].fillna(False)]
        top = q.nlargest(n, "score")
        return float(top.is_mule.mean()), int(top.is_mule.sum())

    res, best = {}, None
    va, te = d[d.split == "val"], d[d.split == "test"]
    base_va = at_budget(va, pd.Series(False, index=d.index))[0]
    for nm, r in rules.items():
        pv = at_budget(va, r)[0]
        res[nm] = {"val_precision_at_1pct": round(pv, 4), "val_baseline": round(base_va, 4),
                   "share_of_accounts_matched": round(float(r.mean()), 4),
                   "mules_matched_share": round(float(r[d.is_mule == 1].mean()), 4)}
        if pv > base_va + 0.005 and (best is None or pv > res[best]["val_precision_at_1pct"]):
            best = nm
    out = {"rules": res, "chosen_on_validation": best}
    base_p, base_k = at_budget(te, pd.Series(False, index=d.index))
    out["test_baseline"] = {"precision_at_1pct": round(base_p, 4), "mules_found": base_k}
    if best:
        p, k = at_budget(te, rules[best])
        out["test_with_filter"] = {"precision_at_1pct": round(p, 4), "mules_found": k}
        out["enabled"] = p > base_p
    else:
        out["enabled"] = False
    out["note"] = ("kept only if it raises precision at the same review budget on test as well; "
                   "suppressed accounts are still scored and can be reviewed on request")
    return out


def calibration_section(sc, names):
    out, isos = {}, {}
    va, te = sc[sc.split == "val"], sc[sc.split == "test"]
    for b, nm in enumerate(names):
        v, t = va[va.bank == b], te[te.bank == b]
        iso = isotonic_fit(v.score, v.is_mule)
        isos[nm] = iso
        pc = iso.predict(t.score)
        out[nm] = {"ece_before": round(ece(t.score, t.is_mule), 4), "ece_after": round(ece(pc, t.is_mule), 4),
                   "brier_before": round(brier(t.score, t.is_mule), 5), "brier_after": round(brier(pc, t.is_mule), 5),
                   "auprc_before": round(float(average_precision_score(t.is_mule, t.score)), 4),
                   "auprc_after": round(float(average_precision_score(t.is_mule, pc)), 4),
                   "reliability_before": reliability(t.score.to_numpy(), t.is_mule.to_numpy()),
                   "reliability_after": reliability(pc, t.is_mule.to_numpy())}
    return out, isos


def federated_calibration_section(sc, names, small_mules=25):
    rng = np.random.RandomState(SEED)
    va, te = sc[sc.split == "val"], sc[sc.split == "test"]
    edges = np.unique(np.concatenate([BINS[:-1], np.linspace(0, 1, 41), [1.0001]]))
    vals = {nm: va[va.bank == b] for b, nm in enumerate(names)}
    # cold start: Bank C keeps only `small_mules` labelled mules (and its non-mules in proportion)
    c = vals[names[2]]
    pos, neg = c[c.is_mule == 1], c[c.is_mule == 0]
    keep_pos = pos.sample(min(small_mules, len(pos)), random_state=SEED)
    keep_neg = neg.sample(int(len(neg) * len(keep_pos) / max(len(pos), 1)), random_state=SEED)
    c_small = pd.concat([keep_pos, keep_neg])
    vals_cs = {**vals, names[2]: c_small}
    maskers, publics = make_session(list(names))
    sa = SecureAggregator(list(names), session_seed=7, publics=publics)
    counts = {nm: bin_counts(g.score.to_numpy(), g.is_mule.to_numpy(), edges) for nm, g in vals_cs.items()}
    masked = [maskers[nm].mask(counts[nm], 7, 0) for nm in names]
    total = sa.unmask_sum(masked, counts[names[0]].shape)
    assert np.allclose(total, np.sum(list(counts.values()), axis=0), atol=1e-3)
    net = federated_hist_cal([total], edges)
    own_small = isotonic_fit(c_small.score, c_small.is_mule)
    t = te[te.bank == 2]
    y = t.is_mule.to_numpy()
    out = {"bins": len(edges) - 1, "what_a_bank_sends": "per score bin: number of validation accounts, number of mules",
           "secure_sum_matches_plain_sum": True,
           "cold_start_bank": names[2], "cold_start_labelled_mules": int(len(keep_pos)),
           "ece_test": {"uncalibrated": round(ece(t.score, y), 4),
                        "own_curve_25_mules": round(ece(own_small.predict(t.score), y), 4),
                        "network_curve": round(ece(net.predict(t.score), y), 4)},
           "brier_test": {"uncalibrated": round(brier(t.score, y), 5),
                          "own_curve_25_mules": round(brier(own_small.predict(t.score), y), 5),
                          "network_curve": round(brier(net.predict(t.score), y), 5)}}
    return out


def prior_section(sc, names, isos):
    va, te = sc[sc.split == "val"], sc[sc.split == "test"]
    out = {}
    rng = np.random.RandomState(SEED)
    for b, nm in enumerate(names):
        v, t = va[va.bank == b], te[te.bank == b]
        train_prior = float(v.is_mule.mean())
        pc = isos[nm].predict(t.score)
        rows = [{"scenario": "as is", "true_rate": round(float(t.is_mule.mean()), 4),
                 "estimated_rate": round(em_prior(pc, train_prior), 4)}]
        for f, lab in ((3.0, "mule rate x3 (new scam wave)"), (1 / 3, "mule rate / 3")):
            pos, neg = np.where(t.is_mule == 1)[0], np.where(t.is_mule == 0)[0]
            if f > 1:
                negk = rng.choice(neg, int(len(neg) / f), replace=False)
                idx = np.concatenate([pos, negk])
            else:
                posk = rng.choice(pos, max(1, int(len(pos) * f)), replace=False)
                idx = np.concatenate([posk, neg])
            rows.append({"scenario": lab, "true_rate": round(float(t.is_mule.to_numpy()[idx].mean()), 4),
                         "estimated_rate": round(em_prior(pc[idx], train_prior), 4)})
        out[nm] = {"validation_rate": round(train_prior, 4), "scenarios": rows}
    return out


def drift_section(sc, names):
    mo = pd.read_parquet(WORK / "nfpc" / "monthly_full.parquet")
    bank = dict(zip(sc.acct, sc.bank))
    mo["bank"] = mo.acct.map(bank)
    mo = mo.dropna(subset=["bank"])
    mo["q"] = pd.to_datetime(mo.month).dt.to_period("Q").astype(str)
    mo["vol"] = np.log1p(mo.credit + mo.debit)
    mo["ln_n"] = np.log1p(mo.n)
    score = dict(zip(sc.acct, sc.score))
    mo["score"] = mo.acct.map(score)
    qs = sorted(mo.q.unique())
    out = {"reference": "rolling: the previous four quarters (what the live model was last trained / calibrated on)",
           "quarters": qs[4:], "banks": {}}
    for b, nm in enumerate(names):
        g = mo[mo.bank == b]
        rows = []
        for i, q in enumerate(qs[4:], start=4):
            ref = g[g.q.isin(qs[i - 4:i])]
            c = g[g.q == q]
            if len(c) < 200:
                continue
            v = {"quarter": q, "active_accounts": int(c.acct.nunique()),
                 "volume_psi": round(psi(ref.vol.to_numpy(), c.vol.to_numpy()), 4),
                 "count_psi": round(psi(ref.ln_n.to_numpy(), c.ln_n.to_numpy()), 4),
                 "risk_mix_psi": round(psi(ref.score.to_numpy(), c.score.to_numpy()), 4)}
            w = max(v["volume_psi"], v["count_psi"], v["risk_mix_psi"])
            v["status"] = "stable" if w < 0.1 else "watch" if w < 0.25 else "act"
            rows.append(v)
        out["banks"][nm] = rows
    out["rule"] = "PSI < 0.1 stable, 0.1-0.25 watch, > 0.25 act (worst of activity volume, count and risk mix)"
    return out


def funnel_section(sc, thr, names):
    te = sc[sc.split == "test"].copy()
    te["alert"] = te.score >= thr
    a = te[te.alert].copy()
    a["alert_month"] = pd.to_datetime(a.win_start, errors="coerce").dt.to_period("M")
    a["alert_month"] = a.alert_month.fillna(pd.to_datetime(a.mule_flag_date, errors="coerce").dt.to_period("M"))
    a = a.dropna(subset=["alert_month"])
    rows = []
    for mth, g in a.groupby("alert_month"):
        rows.append({"month": str(mth), "alerts": int(len(g)), "confirmed": int(g.is_mule.sum()),
                     "false_positive": int((g.is_mule == 0).sum()),
                     "confirmation_rate": round(float(g.is_mule.mean()), 4),
                     **{f"alerts_{nm}": int((g.bank == b).sum()) for b, nm in enumerate(names)}})
    df = pd.DataFrame(rows)
    trend = None
    if len(df) >= 6:
        recent, past = df.tail(6), df.iloc[:-6]
        if len(past):
            trend = {"last_6_months": round(float(recent.confirmed.sum() / max(recent.alerts.sum(), 1)), 4),
                     "before": round(float(past.confirmed.sum() / max(past.alerts.sum(), 1)), 4)}
    return {"threshold": round(float(thr), 4), "scored_accounts": int(len(te)), "alerts": int(te.alert.sum()),
            "confirmed": int(te[te.alert].is_mule.sum()), "months": rows, "confirmation_trend": trend,
            "note": "alert month = start of the account's detected suspicious window (held-out accounts)"}


def ladder_section(drift, prior, cal, funnel, names):
    out = {}
    for nm in names:
        last = drift["banks"].get(nm, [])[-1:] or [{}]
        worst_psi = max([last[0].get(k, 0) for k in ("volume_psi", "count_psi", "risk_mix_psi")])
        sc = prior[nm]["scenarios"][0]
        shift = sc["estimated_rate"] / max(prior[nm]["validation_rate"], 1e-6)
        signals = {"latest_quarter_psi": worst_psi, "estimated_rate_vs_validation": round(shift, 3),
                   "ece_after_recalibration": cal[nm]["ece_after"]}
        if worst_psi > 0.25 or shift > 2 or shift < 0.5:
            level, action = "act", "recalibrate now on the latest confirmed outcomes, schedule a federation round; release it only if no bank's validation AUC-PR drops (rollback rule)"
        elif worst_psi > 0.1 or shift > 1.3 or shift < 0.77 or cal[nm]["ece_after"] > 0.02:
            level, action = "watch", "refit the bank's calibration curve; re-check next quarter"
        else:
            level, action = "stable", "no action"
        wave = prior[nm]["scenarios"][1]
        ws = wave["estimated_rate"] / max(prior[nm]["validation_rate"], 1e-6)
        out[nm] = {"level": level, "action": action, "signals": signals,
                   "if_scam_wave": {"estimated_rate_vs_validation": round(ws, 3),
                                    "level": "act" if ws > 2 else "watch" if ws > 1.3 else "stable",
                                    "detected_without_labels": bool(ws > 1.3)}}
    out["order"] = ["recalibrate (minutes, no retraining, ranking unchanged)",
                    "federated retraining round (guarded by the release / rollback rule)",
                    "feature-contract review if a single feature drives the drift"]
    return out


def window_section(sc, thr):
    """How early does the detected suspicious window open, relative to the bank's own flag date?
    The flag date is when the bank acted, usually well after the activity started, so 'flag date inside
    the window' undersells the window. Lead time is the officer-relevant number."""
    te = sc[(sc.split == "test") & (sc.score >= thr) & (sc.is_mule == 1)].copy()
    s, e = pd.to_datetime(te.win_start, errors="coerce"), pd.to_datetime(te.win_end, errors="coerce")
    f = pd.to_datetime(te.mule_flag_date, errors="coerce")
    ok = s.notna() & f.notna()
    s, e, f = s[ok], e[ok], f[ok]
    lead = (f - s).dt.days
    return {"true_mules_with_window": int(ok.sum()),
            "window_opens_before_flag": round(float((s <= f).mean()), 4),
            "median_lead_days": float(lead.median()),
            "lead_days_p25_p75": [float(lead.quantile(.25)), float(lead.quantile(.75))],
            "flag_inside_window": round(float(((s <= f) & (f <= e)).mean()), 4),
            "flag_inside_or_within_60d_after": round(float(((s <= f) & (f <= e + pd.Timedelta(days=60))).mean()), 4),
            "flag_before_window": round(float((f < s).mean()), 4),
            "median_window_days": float((e - s).dt.days.median())}


def main():
    art = pickle.load(open(WORK / "models" / "nfpc_full.pkl", "rb"))
    sc = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet")
    F = pd.read_parquet(WORK / "models" / "nfpc_full_features.parquet")
    la = pd.read_parquet(WORK / "nfpc" / "lookalike_full.parquet")
    names = art["bank_names"]
    te = sc[sc.split == "test"]
    R = {"budget": budget_section(te, names)}
    print("budget", json.dumps(R["budget"]["Network"]["rows"][1]), flush=True)
    R["prefilter"] = prefilter_section(sc, F, la)
    print("prefilter", R["prefilter"]["chosen_on_validation"], R["prefilter"].get("test_with_filter"), R["prefilter"]["test_baseline"], flush=True)
    R["calibration"], isos = calibration_section(sc, names)
    print("calibration", {k: (v["ece_before"], v["ece_after"]) for k, v in R["calibration"].items()}, flush=True)
    R["federated_calibration"] = federated_calibration_section(sc, names)
    print("fed cal", R["federated_calibration"]["ece_test"], flush=True)
    R["prior_shift"] = prior_section(sc, names, isos)
    print("prior", json.dumps(R["prior_shift"]), flush=True)
    R["drift"] = drift_section(sc, names)
    print("drift", {k: [r["status"] for r in v][-4:] for k, v in R["drift"]["banks"].items()}, flush=True)
    R["funnel"] = funnel_section(sc, art["threshold"], names)
    print("funnel", R["funnel"]["alerts"], R["funnel"]["confirmed"], R["funnel"]["confirmation_trend"], flush=True)
    R["windows"] = window_section(sc, art["threshold"])
    print("windows", R["windows"], flush=True)
    R["ladder"] = ladder_section(R["drift"], R["prior_shift"], R["calibration"], R["funnel"], names)
    print("ladder", {k: v["level"] for k, v in R["ladder"].items() if k != "order"}, flush=True)
    (RESULTS / "bankops.json").write_text(json.dumps(R, indent=1, default=float))
    print("saved results/bankops.json")


if __name__ == "__main__":
    main()
