"""Collect the FIH26 competition outcome into results/fih26_final.json: final leaderboard (public + private) per board,
the four submitted engines, the FedShield full-data comparison (local / federated / federated+PSI / pooled) and the
federated-bagging experiment. Aggregates only: no account, transaction or session ids.
    python build_final_results.py FED_VS_POOLED_JSON FED_REPORT_JSON NB23_DIR OUT_JSON"""
import json
import sys

import pandas as pd

fvp, frep, nb23, out = sys.argv[1:5]
LEADERBOARD = {   # final ranking revealed 5 Dec 2026: private = Jan-Mar 2026 score of each team's best public file
    "mule_accounts": {"metric": "AP", "teams": 6, "rank_private": 4, "rank_public": 1, "public": 0.731, "private": 0.140,
                      "private_auc": 0.676, "leader": {"team": "Cortex", "public": 0.696, "private": 0.551}},
    "fraud_transactions": {"metric": "AP", "teams": 4, "rank_private": 1, "rank_public": 1, "public": 0.745, "private": 0.763,
                           "private_auc": 0.994, "private_fraud_money_top1pct": 0.993, "runner_up": {"team": "Null Pointers", "private": 0.580}},
    "payment_sessions": {"metric": "AP", "teams": 3, "rank_private": 2, "rank_public": 2, "public": 0.957, "private": 0.959,
                         "private_auc": 0.992, "leader": {"team": "Cortex", "public": 0.966, "private": 0.962}},
    "loan_default": {"metric": "ROC AUC", "teams": 2, "rank_private": 1, "rank_public": 1, "public": 0.773, "private": 0.779,
                     "runner_up": {"team": "Cortex", "private": 0.754}},
}
ENGINES = {
    "mule": "132 account features from a 180-day look-back; 5 LightGBM bags, each with every mule and 120 normal accounts per mule; rank average. Submitted file: December snapshot, accounts with no money in or no money out in Oct-Dec moved last, March snapshot as tie-break within 0.1% bands.",
    "payments": "46 payment features (payee history, new payees in 7 days, session context, receiver look-ahead); bag of 3 LightGBM models; scores only successful debits to a person (every reported fraud is one).",
    "sessions": "Each session takes its riskiest payment score, cut slightly for sessions with many payments (score x (1 - 0.05 ln(1+n))).",
    "loans": "70 features known on the disbursal day; 3 LightGBM + 3 CatBoost, blended 50/50.",
}
LESSONS = [
    "Putting bank-flagged accounts on top cut mule public AP from 0.710 to 0.138: flagged accounts mostly stop acting as mules.",
    "Rules that hold only for the public window (accounts quiet in Oct-Dec moved last) lifted public AP to 0.731 but the same file scored 0.140 on Jan-Mar: one file is scored on both windows, so it must not carry window-specific rules.",
    "Bank flags are incomplete labels: holdout AP 0.219 against 0.71 on the leaderboard's activity labels.",
]
d = json.load(open(fvp)); r = json.load(open(frep))
comp = pd.read_csv(f"{nb23}/comparison_nb23.csv").to_dict("records")
m = pd.read_json(f"{nb23}/metrics_nb23.json")
nc = m[(m.split == "holdout_new_cust_after_T2") & (m.metric.isin(["auprc", "positives"]))].pivot_table(index="bank", columns=["model", "metric"], values="value")
newcust = {b: {k: {"auprc": float(nc.loc[b, (k, "auprc")]), "mules": int(nc.loc[b, (k, "positives")])} for k in ["L", "F", "FP"] if (k, "auprc") in nc.columns}
           for b in nc.index}
bag = {v: {k: {"overall": x["overall"], "per_bank": {b: y["ap"] for b, y in x["per_bank"].items()}} for k, x in r["views"][v].items()} for v in r["views"]}
res = {"leaderboard": LEADERBOARD, "engines": ENGINES, "lessons": LESSONS,
       "fedshield": {"holdout": "T3 = 31 May 2025, 1,058,097 accounts, 2,892 mules (bank flags); trained on T1 30 Sep 2024 + T2 30 Nov 2024",
                     "overall": d["overall"], "per_bank_ap": d["per_bank_AP"], "gap_closed_pct": d.get("gap_closed_pct"),
                     "comparison": comp, "new_customers": newcust},
       "federated_bagging": {"train_mules": r["train_mules"], "views": bag, "pooled": r.get("pooled")}}
json.dump(res, open(out, "w", encoding="utf-8"), indent=1, default=str)
print("written", out)
