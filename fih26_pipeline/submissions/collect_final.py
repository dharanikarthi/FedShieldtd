"""Collect every submission into D:/datasets/work/FINAL and derive D5 Task 1 + Task 2 (D5 = 15% customer sample of D1:
same account_id / txn_id; AP is rank-based, so filtering the D1 files to D5's scope keeps the D1 ranking).
Checks each file against its scope (row count, duplicates, columns)."""
import glob, json, os, shutil
import duckdb, pandas as pd
F = "D:/datasets/work/FINAL"; UC = "D:/datasets/update_check"; os.makedirs(F, exist_ok=True)
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2; SET temp_directory='D:/datasets/analysis/tmp'")
rep = {}
def check(name, path, key, scope=None):
    r = c.execute(f"select count(*), count(distinct {key}), min(score), max(score), count(*) filter (where score is null) from read_csv('{path}', header=true)").fetchone()
    d = {"rows": r[0], "distinct": r[1], "min": r[2], "max": r[3], "null": r[4]}
    if scope:
        d["scope"] = c.execute(f"select count(*) from read_csv('{scope}', header=true)").fetchone()[0]
        d["in_scope"] = c.execute(f"select count(*) from read_csv('{path}', header=true) s semi join read_csv('{scope}', header=true) using({key})").fetchone()[0]
    rep[name] = d; print(name, d, flush=True)
W = "D:/datasets/work/win/full"; T2 = "D:/datasets/work/t2/full_out"
if os.path.exists(f"{W}/FINAL_D1_submission.csv"):
    shutil.copy(f"{W}/FINAL_D1_submission.csv", f"{F}/D1_task1_mule_accounts.csv")
    check("D1_task1", f"{F}/D1_task1_mule_accounts.csv", "account_id", f"{UC}/fih26-d1-core-banking/sample_submission_mule_accounts.csv")
    for p in sorted(glob.glob(f"{W}/FINAL_D2/*.csv")):
        shutil.copy(p, f"{F}/D2_{os.path.basename(p)}")
    # D5 Task 1
    c.execute(f"""copy (select d.account_id, coalesce(s.score, 0) score from read_csv('{UC}/fih26-d5-lite-sample/sample_submission_mule_accounts.csv', header=true) d
        left join read_csv('{F}/D1_task1_mule_accounts.csv', header=true) s using(account_id)) to '{F}/D5_task1_mule_accounts.csv' (header)""")
    check("D5_task1", f"{F}/D5_task1_mule_accounts.csv", "account_id", f"{UC}/fih26-d5-lite-sample/sample_submission_mule_accounts.csv")
if os.path.exists(f"{T2}/submission_D1_task2_fraud_transactions.csv"):
    shutil.copy(f"{T2}/submission_D1_task2_fraud_transactions.csv", f"{F}/D1_task2_fraud_transactions.csv")
    shutil.copy(f"{T2}/submission_D3_task1_payment_sessions.csv", f"{F}/D3_task1_payment_sessions.csv")
    check("D1_task2", f"{F}/D1_task2_fraud_transactions.csv", "txn_id")
    check("D3_task1", f"{F}/D3_task1_payment_sessions.csv", "session_id", f"{UC}/fih26-d3-digital-context/sample_submission_payment_sessions.csv")
    # D5 Task 2: debits from D5 accounts (candidate rows carry account_id in the T2 feature files)
    c.execute(f"""copy (select s.txn_id, s.score from read_csv('{F}/D1_task2_fraud_transactions.csv', header=true) s
        join (select txn_id from read_parquet('D:/datasets/work/t2/full/t2_*.parquet') where part = 'test'
              and account_id in (select account_id from read_csv('{UC}/fih26-d5-lite-sample/sample_submission_mule_accounts.csv', header=true))) using(txn_id))
        to '{F}/D5_task2_fraud_transactions.csv' (header)""")
    check("D5_task2", f"{F}/D5_task2_fraud_transactions.csv", "txn_id")
if os.path.exists("D:/datasets/work/d4/out/submission_D4_task1_loan_default.csv"):
    shutil.copy("D:/datasets/work/d4/out/submission_D4_task1_loan_default.csv", f"{F}/D4_task1_loan_default.csv")
    check("D4_task1", f"{F}/D4_task1_loan_default.csv", "loan_id", "C:/fih_v3/archive (6)/sample_submission_loan_default.csv")
json.dump(rep, open(f"{F}/checks.json", "w"), indent=1, default=str)
print("COLLECTED", sorted(os.listdir(F)))
