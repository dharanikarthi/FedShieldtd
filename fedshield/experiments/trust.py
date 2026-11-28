"""Trust checks before and during federation (results/trust.json).

  identity      canonical identifier hashing: cross-bank registry match rate when banks write the
                same accounts / mobiles in different formats, raw hashing vs canonical hashing
  placeholder   a catch-all value ("0000000000", one hash for thousands of rows) published to the
                registry: false cross-bank links with and without the placeholder guard
  polarity      label-inversion check: Bank C's labels coded the opposite way round. Verdict of the
                pre-join check, and what the network gets if C is (a) let in unchecked, (b) excluded by
                the gates, (c) recovered after the bank confirms the flip
  quality       per-run data-quality gate: Bank C sends balances in paise (x100) and one broken column;
                FedShield with the gate off vs on
  leakage       automatic screen for features the bank's own response may have produced (name
                provenance + single-feature dominance + drop-one retrain)

    python -m fedshield.experiments.trust
"""
import json
import re
import time

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from fedshield.config import RESULTS, SEED
from fedshield.experiments.common import class_weights, evaluate, run_fed, save
from fedshield.experiments.nfpc import FED_KW, NAMES, NON_FEATURES, PARAMS, build, splits_for
from fedshield.features.nfpc_master import build_master, partition
from fedshield.fl.federation import Bank
from fedshield.fl.onboarding import admit, label_polarity
from fedshield.registry import SuspectRegistry

CODES = ["BNKA", "BNKB", "BNKC"]


# ------------------------------------------------------------------ identity + placeholder (synthetic ids)
def _variant(acct_no, code, rng):
    """How another bank's core system might write the same account number."""
    r = rng.randint(5)
    s = f"{acct_no:012d}"
    return [f"{code}_{s}",                                   # canonical
            s,                                               # digits only (bank code implied)
            f"{s[:4]}-{s[4:8]}-{s[8:]}",                     # dashed
            f"{code.lower()} {s[:6]} {s[6:]}",               # lower case + spaces
            f" {code}{s} "][r], r                            # no separator, padded


def _mobile_variant(m, rng):
    return [f"+91{m}", f"0{m}", f"91{m}", f"+91-{m[:5]}-{m[5:]}", f"{m[:5]} {m[5:]}"][rng.randint(5)]


def identity_section(n=3000):
    rng = np.random.RandomState(SEED)
    accts = rng.randint(10**9, 10**11, size=n, dtype=np.int64)
    owner = rng.randint(3, size=n)
    mobiles = [str(rng.randint(6, 10)) + "".join(map(str, rng.randint(10, size=9))) for _ in range(n)]
    out = {}
    for canon in (False, True):
        reg = SuspectRegistry(canonical=canon)
        for b in range(3):                                   # each bank publishes its confirmed mules canonically
            sel = np.where(owner == b)[0]
            reg.publish(NAMES[b], [f"{CODES[b]}_{a:012d}" for a in accts[sel]], kind="account")
            reg.publish(NAMES[b], [f"+91{mobiles[i]}" for i in sel], kind="mobile")
        # another bank looks the same entities up, written its own way
        acc_hits = mob_hits = 0
        for i in range(n):
            v, _ = _variant(accts[i], CODES[owner[i]], rng)
            acc_hits += reg.lookup([v], kind="account", bank_code=CODES[owner[i]])[0] > 0
            mob_hits += reg.lookup([_mobile_variant(mobiles[i], rng)], kind="mobile")[0] > 0
        out["canonical" if canon else "raw"] = {"account_match_rate": round(acc_hits / n, 4),
                                                "mobile_match_rate": round(mob_hits / n, 4)}
    out["n_entities"] = n
    out["formats"] = ["BANK_000123456789", "000123456789", "0001-2345-6789", "bank 000123 456789", " BANK000123456789 "]
    return out


def placeholder_section(n_legit=2000, n_unknown=3000):
    """Bank B's system writes one catch-all value for every counterparty it could not resolve. Some of
    those rows belong to confirmed mules, so the catch-all gets published. Every other account whose
    counterparty is also 'unknown' then looks linked to a mule."""
    rng = np.random.RandomState(SEED + 1)
    res = {}
    for guard in (False, True):
        reg = SuspectRegistry(canonical=guard)
        mules = [f"BNKA_{a:012d}" for a in rng.randint(10**9, 10**11, size=n_legit, dtype=np.int64)]
        reg.publish("Bank-A", mules, record_ids=list(range(n_legit)))
        # Bank B publishes counterparties of its confirmed mules: 400 resolved, 600 rows written as placeholders
        resolved = [f"BNKB_{a:012d}" for a in rng.randint(10**9, 10**11, size=400, dtype=np.int64)]
        catch_all = ["0000000000"] * 300 + ["BNKB_504183920117"] * 300   # zero-fill + one catch-all hash
        reg.publish("Bank-B", resolved + catch_all, record_ids=list(range(1000)))
        # Bank C (no mules among these) looks up 3,000 ordinary customers whose counterparty is unresolved
        innocent = ["0000000000"] * (n_unknown // 2) + ["BNKB_504183920117"] * (n_unknown // 2)
        false_links = int(sum(x > 0 for x in reg.lookup(innocent, exclude_bank="Bank-C")))
        true_links = int(sum(x > 0 for x in reg.lookup(resolved, exclude_bank="Bank-C")))
        res["guard_on" if guard else "guard_off"] = {"false_links_on_innocent": false_links,
                                                     "innocent_looked_up": n_unknown,
                                                     "true_links_kept": true_links, "of_true": len(resolved),
                                                     "registry": reg.stats()}
    return res


# ------------------------------------------------------------------ NFPC-based sections
def _fed_eval(banks, feats, sp, test, tag, **kw):
    t = time.time()
    mdl, log = run_fed(banks, PARAMS, feats, **{**FED_KW, **kw})
    r = evaluate(mdl, sp, test, tag)
    out = {"overall_auprc": round(r["overall"]["auprc"], 4),
           "per_bank_auprc": {b: round(v["auprc"], 4) for b, v in r["per_bank"].items()},
           "accepted": log["config"]["accepted"],
           "gate2": {b: {"peer_auprc": round(g["peer_auprc"], 4), "rejected": g["rejected"]} for b, g in log["gate2"].items()}}
    print(f"  [{tag}] overall {out['overall_auprc']}  per-bank {out['per_bank_auprc']}  accepted {out['accepted']}"
          f"  ({time.time() - t:.0f}s)", flush=True)
    return mdl, out


def _miscode(b: Bank):
    y = 1 - b.y
    return Bank(b.name, b.X, y, class_weights(y), b.X_val, 1 - b.y_val)


def polarity_and_quality(m, feats, bank):
    banks, test, sp = build(m, feats, bank)
    R = {}
    print("== probe: network model without Bank C", flush=True)
    probe, R["network_without_C"] = _fed_eval(banks[:2], feats, sp, test, "A+B only")
    C = banks[2]
    rng = np.random.RandomState(SEED)
    checks = {"honest": label_polarity(probe, C.X, C.y),
              "miscoded (Y/N read the other way)": label_polarity(probe, C.X, 1 - C.y),
              "random labels": label_polarity(probe, C.X, rng.permutation(C.y))}
    for k, v in checks.items():
        print(f"  polarity check, Bank C {k}: {v['verdict']} AUC {v['auc']} CI {v['ci']}", flush=True)
    R["polarity_checks"] = checks
    mis = banks[:2] + [_miscode(C)]
    _, R["miscoded_gates_off"] = _fed_eval(mis, feats, sp, test, "C miscoded, gates off", byzantine=False, weighting=False)
    _, R["miscoded_gates_on"] = _fed_eval(mis, feats, sp, test, "C miscoded, gates on")
    _, R["recovered_after_flip"] = _fed_eval(banks, feats, sp, test, "C flipped back after confirmation")

    # quality gate: Bank C sends balances in paise and a broken column
    bal = [i for i, f in enumerate(feats) if "bal" in f and not f.endswith("share")]
    broken = feats.index("n_cp") if "n_cp" in feats else 0
    Xc = C.X.copy()
    Xc[:, bal] *= 100
    Xc[:, broken] = -1.0
    Xv = C.X_val.copy()
    Xv[:, bal] *= 100
    Xv[:, broken] = -1.0
    Cb = Bank(C.name, Xc, C.y, C.w, Xv, C.y_val)
    # the bank's test rows come from the same broken feed
    Xt, yt = test["Bank-C"]
    Xt = Xt.copy()
    Xt[:, bal] *= 100
    Xt[:, broken] = -1.0
    test_b = {**test, "Bank-C": (Xt, yt)}
    qb = banks[:2] + [Cb]
    admitted, reports = admit(qb, feats)
    R["quality_reports"] = reports
    print(f"  quality gate admits {[b.name for b in admitted]}", flush=True)
    _, R["broken_feed_gate_off"] = _fed_eval(qb, feats, sp, test_b, "C broken feed, gate off")
    _, R["broken_feed_gate_on"] = _fed_eval(admitted, feats, sp, test_b, "C broken feed, gate on")
    R["broken_feed"] = {"balance_features_x100": [feats[i] for i in bal], "broken_column": feats[broken]}
    return R


PROVENANCE = re.compile(r"freez|frozen|lien|status|closed|closure|block|kyc_upd|days_since_kyc|edd|str_|alert|flagged|flag_date|investig|complain|dispute|chargeback", re.I)


def leakage_screen(m, feats):
    tr = (m["split"] == "train").to_numpy()
    y = m.loc[tr, "is_mule"].to_numpy()
    rows = []
    for f in feats:
        x = m.loc[tr, f].astype(float).to_numpy()
        ok = ~np.isnan(x)
        if ok.sum() < 100 or len(np.unique(x[ok])) < 2 or y[ok].min() == y[ok].max():
            continue
        a = roc_auc_score(y[ok], x[ok])
        rows.append({"feature": f, "single_auc": round(float(max(a, 1 - a)), 4), "coverage": round(float(ok.mean()), 3),
                     "name_provenance": bool(PROVENANCE.search(f))})
    rows.sort(key=lambda r: -r["single_auc"])
    # drop-one: does removing a top feature collapse a quick model? (label-proxy fingerprint)
    import lightgbm as lgb
    va = (m["split"] == "val").to_numpy()
    Xtr, Xva = m.loc[tr, feats].astype("float32"), m.loc[va, feats].astype("float32")
    yva = m.loc[va, "is_mule"].to_numpy()
    kw = dict(n_estimators=300, learning_rate=0.05, num_leaves=31, subsample=0.8, subsample_freq=1,
              colsample_bytree=0.7, verbose=-1, random_state=SEED, n_jobs=6)
    base = average_precision_score(yva, lgb.LGBMClassifier(**kw).fit(Xtr, y).predict_proba(Xva)[:, 1])
    top = [r["feature"] for r in rows[:5]] + [r["feature"] for r in rows if r["name_provenance"]][:5]
    drops = {}
    for f in dict.fromkeys(top):
        keep = [c for c in feats if c != f]
        ap = average_precision_score(yva, lgb.LGBMClassifier(**kw).fit(Xtr[keep], y).predict_proba(Xva[keep])[:, 1])
        drops[f] = round(float(base - ap), 4)
    flagged = [r["feature"] for r in rows if r["single_auc"] >= 0.85 or drops.get(r["feature"], 0) >= 0.05]
    return {"rule": "flag if one feature alone separates mules (AUC >= 0.85) or removing it costs >= 0.05 AUC-PR",
            "already_blocked": sorted(NON_FEATURES & set(m.columns)),
            "val_auprc_all_features": round(float(base), 4), "drop_one_auprc_loss": drops,
            "top_single_feature": rows[:10], "provenance_named": [r for r in rows if r["name_provenance"]],
            "flagged": flagged,
            "temporal_check": "see results/leakage.json: point-in-time features hold 0.896 vs 0.920 full-window"}


def main():
    t0 = time.time()
    R = {}
    print("== identity", flush=True)
    R["identity"] = identity_section()
    print(json.dumps(R["identity"]), flush=True)
    print("== placeholder", flush=True)
    R["placeholder"] = placeholder_section()
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "registry"} for k, v in R["placeholder"].items()}), flush=True)
    save("trust", R)
    m = build_master("full")
    m["split"] = splits_for(m)
    bank = partition(m, "state")
    m["bank"] = bank
    feats = [c for c in m.columns if c not in NON_FEATURES and pd.api.types.is_numeric_dtype(m[c])]
    print("== leakage screen", flush=True)
    R["leakage"] = leakage_screen(m, feats)
    print("  flagged:", R["leakage"]["flagged"], flush=True)
    save("trust", R)
    R.update(polarity_and_quality(m, feats, bank))
    R["seconds"] = round(time.time() - t0)
    save("trust", R)
    print(f"saved results/trust.json ({R['seconds'] / 60:.1f} min)")


if __name__ == "__main__":
    main()
