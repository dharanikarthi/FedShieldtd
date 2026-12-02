"""FedShield bank node: what a member bank installs on its own infrastructure.

    python -m fedshield.node export-model                      # operator: ship the network model (feature-store edition)
    python -m fedshield.node sample --bank Bank-C --n 300 --out work/node_sample
    python -m fedshield.node run --transactions work/node_sample/transactions.csv \
                                 --mapping work/node_sample/mapping.json --out work/node_sample/alerts.csv
    python -m fedshield.node onboard-demo                      # wizard checks for a joining bank -> results/onboarding_demo.json

`run` takes the bank's nightly transaction extract in ANY column layout. A mapping file names which of
the bank's columns is the account, time, amount, credit/debit flag, channel and counterparty. The node
maps them to the canonical event table, computes the shared feature definitions, checks them against the
contract, scores every account with the network model and writes alerts with reasons. Nothing leaves the
bank: the run report lists only counts.
"""
import argparse
import json
import pickle
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from fedshield.config import RESULTS, ROOT, WORK
from fedshield.fstore import compiler, events, specs

MODEL = WORK / "models" / "node_model.pkl"
CANON = ["account", "ts", "amount", "is_credit", "channel", "counterparty", "mcc", "balance", "device"]


def _feats():
    return [f.name for f in specs.for_dataset("nfpc")]


def export_model():
    from fedshield.eval.metrics import pick_threshold
    from fedshield.experiments.impact import FED, P, load, make_banks
    from fedshield.experiments.common import run_fed
    m, _ = load()
    feats = _feats()
    banks, _ = make_banks(m, feats, m.bank.to_numpy())
    model, log = run_fed(banks, P, feats, **FED)
    va = (m.split == "val").to_numpy()
    thr = pick_threshold(model.predict_proba(m.loc[va, feats].astype("float32").to_numpy()), m.is_mule[va].to_numpy())
    blob = {"model": model, "features": feats, "threshold": float(thr), "definitions": compiler.__name__,
            "version": time.strftime("%Y%m%d"), "trained_on": [b.name for b in banks]}
    MODEL.write_bytes(pickle.dumps(blob))
    print(f"exported {MODEL} ({len(feats)} features, threshold {thr:.3f})")


def sample(bank="Bank-C", n=300, out="work/node_sample"):
    """A realistic extract: the bank's own column names, not FedShield's."""
    S = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet", columns=["acct", "bank", "split", "is_mule"])
    b = ["Bank-A", "Bank-B", "Bank-C"].index(bank)
    pick = S[(S.bank == b) & (S.split == "test")]
    pick = pd.concat([pick[pick.is_mule == 1].head(n // 10), pick[pick.is_mule == 0].head(n - n // 10)])
    con = duckdb.connect()
    ev = con.execute(events.nfpc_sql(list(range(21)), pick.acct.tolist())).df()
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    bank_cols = pd.DataFrame({"ACCT_NO": "ACC" + ev.account.astype(str).str.zfill(8), "TXN_DATETIME": ev.ts,
                              "TXN_AMT": ev.amount, "DR_CR": np.where(ev.is_credit, "C", "D"), "CHANNEL_CD": ev.channel,
                              "BENEF_ID": ev.counterparty, "MCC": ev.mcc, "CLOSING_BAL": ev.balance, "IP_HASH": ev.device})
    bank_cols.to_csv(o / "transactions.csv", index=False)
    (o / "mapping.json").write_text(json.dumps({
        "account": "ACCT_NO", "ts": "TXN_DATETIME", "amount": "TXN_AMT", "is_credit": "DR_CR = 'C'",
        "channel": "CHANNEL_CD", "counterparty": "BENEF_ID", "mcc": "MCC", "balance": "CLOSING_BAL", "device": "IP_HASH"}, indent=1))
    print(f"wrote {len(bank_cols):,} transactions for {len(pick)} accounts -> {o}")


def events_from_csv(path, mapping):
    sel = []
    for c in CANON:
        e = mapping.get(c)
        sel.append(f"{e if e and (' ' in e or '(' in e) else (chr(34) + e + chr(34) if e else 'NULL')} AS {c}")
    from fedshield.fstore.events import CHANNEL_GROUP
    return f"""SELECT account, CAST(ts AS TIMESTAMP) AS ts, CAST(amount AS DOUBLE) AS amount, abs(CAST(amount AS DOUBLE)) AS amt,
        is_credit, channel, {CHANNEL_GROUP} AS channel_group, channel = 'ATW' AS is_atm, counterparty, mcc,
        CAST(balance AS DOUBLE) AS balance, device, CAST(ts AS DATE) AS day, date_trunc('month', CAST(ts AS TIMESTAMP)) AS month
      FROM (SELECT {', '.join(sel)} FROM read_csv_auto('{Path(path).as_posix()}'))"""


def run(transactions, mapping, out, as_of=None):
    t0 = time.time()
    blob = pickle.loads(MODEL.read_bytes())
    mp = json.loads(Path(mapping).read_text(encoding="utf-8"))
    fs = [specs.BY_NAME[n] for n in blob["features"]]
    con = duckdb.connect()
    F = con.execute(compiler.compile_sql(fs, events_from_csv(transactions, mp), as_of=as_of)).df()
    from fedshield.contract import validate
    rep = validate(F[blob["features"]], bank="this bank")
    X = F[blob["features"]].astype("float32").to_numpy()
    p = blob["model"].predict_proba(X)
    con_ = blob["model"].contributions(X)
    reasons = []
    for row in con_:
        top = np.argsort(-row)[:3]
        reasons.append(" | ".join(specs.BY_NAME[blob["features"][j]].title for j in top if row[j] > 0))
    A = pd.DataFrame({"account": F.account, "score": p.round(4), "alert": p >= blob["threshold"], "reasons": reasons}).sort_values("score", ascending=False)
    A.to_csv(out, index=False)
    report = {"accounts_scored": int(len(A)), "alerts": int(A.alert.sum()), "threshold": blob["threshold"],
              "model_version": blob["version"], "contract": {k: rep[k] for k in ("pass", "fail", "missing", "ready_to_join")},
              "seconds": round(time.time() - t0, 1), "left_the_bank": "nothing (scoring is local)"}
    Path(out).with_suffix(".report.json").write_text(json.dumps(report, indent=1, default=str))
    print(json.dumps(report, indent=1, default=str))
    return report


def onboard_demo():
    """Wizard checks for 'Deodar Bank' joining: a held-out slice of real accounts the network never trained on."""
    from fedshield.fl.onboarding import label_polarity
    from fedshield.contract import validate
    from sklearn.metrics import average_precision_score
    art = pd.read_pickle(WORK / "models" / "nfpc_full.pkl")
    F = pd.read_parquet(WORK / "models" / "nfpc_full_features.parquet")
    S = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet", columns=["acct", "split", "is_mule"])
    d = F.merge(S, on="acct")
    d = d[d.split == "test"].sample(4000, random_state=11)
    X = d[art["features"]].astype("float32").to_numpy()
    y = d.is_mule.to_numpy()
    steps = []
    rep = validate(d[art["features"]], bank="Deodar Bank")
    steps.append({"k": "contract", "title": "Feature contract", "ok": rep["ready_to_join"],
                  "detail": {k: rep[k] for k in ("contract_version", "rows_checked", "pass", "fail", "missing", "ready_to_join")}})
    broken = d[art["features"]].copy()
    broken["sum_credit"] = broken["sum_credit"] * 1000            # a feed sent in paise instead of rupees
    rep_b = validate(broken, bank="Deodar Bank (broken feed)")
    steps.append({"k": "quality", "title": "Data-quality gate", "ok": True,
                  "detail": {"clean_feed": {k: rep[k] for k in ("pass", "fail", "ready_to_join")},
                             "broken_feed_example": {"problem": "credits sent in paise instead of rupees", "ready_to_join": rep_b["ready_to_join"],
                                                     "failed": rep_b["checks"][:3]}}})
    lp = label_polarity(art["model"], X, y)
    lp_inv = label_polarity(art["model"], X, 1 - y)
    steps.append({"k": "labels", "title": "Label check", "ok": lp.get("verdict") == "consistent", "detail": {"as_sent": lp, "if_coded_backwards": lp_inv}})
    p = art["model"].predict_proba(X)
    thr = art["threshold"]
    al = p >= thr
    steps.append({"k": "shadow", "title": "Shadow mode", "ok": True, "detail": {
        "accounts": int(len(d)), "mules": int(y.sum()), "alerts": int(al.sum()), "precision": float(y[al].mean()) if al.any() else 0.0,
        "recall": float(al[y == 1].mean()), "auprc": float(average_precision_score(y, p)),
        "note": "Network model scored on the joining bank's accounts with no training on them: what the bank gets on day one."}})
    steps.append({"k": "live", "title": "Go live", "ok": all(s["ok"] for s in steps), "detail": {
        "rule": "Joins federation rounds after the contract passes and the labels are consistent; alerts go to the triage desk."}})
    (RESULTS / "onboarding_demo.json").write_text(json.dumps({"bank": "Deodar Bank", "steps": steps}, indent=1, default=float))
    print("onboarding demo written")


def main():
    ap = argparse.ArgumentParser(prog="fedshield.node")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("export-model")
    s = sp.add_parser("sample"); s.add_argument("--bank", default="Bank-C"); s.add_argument("--n", type=int, default=300); s.add_argument("--out", default="work/node_sample")
    r = sp.add_parser("run"); r.add_argument("--transactions", required=True); r.add_argument("--mapping", required=True); r.add_argument("--out", required=True); r.add_argument("--as-of")
    sp.add_parser("onboard-demo")
    a = ap.parse_args()
    if a.cmd == "export-model":
        export_model()
    elif a.cmd == "sample":
        sample(a.bank, a.n, a.out)
    elif a.cmd == "run":
        run(a.transactions, a.mapping, a.out, a.as_of)
    else:
        onboard_demo()


if __name__ == "__main__":
    main()
