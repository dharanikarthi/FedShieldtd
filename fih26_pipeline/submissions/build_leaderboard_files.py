"""Rebuild the two leaderboard files that were made by re-sorting saved scores (no retraining).

  mule accounts (D1 task 1), final file 20, public AP 0.731 / private 0.140:
    December-snapshot (T5) rank of the pooled mule ensemble; accounts with no non-system credit or no non-system
    debit in Oct-Dec 2025 moved below every other account (ordered among themselves by the March T6 rank); the
    T6 rank breaks ties inside 0.1% bands of the T5 rank.
    NOTE: the Oct-Dec activity rule raised the public score but hurt Jan-Mar (private): accounts that were quiet in
    Oct-Dec but became mules in Jan-Mar were pushed to the bottom. Kept here to reproduce the submitted file.
  payment sessions (D3 task 1), final file 27, public AP 0.957 / private 0.959:
    riskiest payment score in the session x (1 - 0.05 ln(1 + number of scored payments)).

    python build_leaderboard_files.py ENS_TEST_SCORES D1_DIR D3_DIR PAYMENT_SCORE_DIR OUT_DIR
Fraud transactions (D1 task 2) and loans (D4) were uploaded exactly as written by t2_score_saved.py and d4_ens.py.
"""
import sys

import duckdb
import numpy as np
import pandas as pd

ENS, D1, D3, PAY, OUT = sys.argv[1:6]
c = duckdb.connect(); c.execute("SET memory_limit='4GB'; SET threads=4")

# ---- mule accounts
scope = pd.read_csv(f"{D1}/sample_submission_mule_accounts.csv", usecols=["account_id"]).set_index("account_id")
sc = pd.read_parquet(ENS)
scope["t5"] = sc[sc.snap == "T5"].set_index("account_id").ens_rank
scope["t6"] = sc[sc.snap == "T6"].set_index("account_id").ens_rank
scope["t6"] = scope.t6.fillna(scope.t5).fillna(0); scope["t5"] = scope.t5.fillna(0)
act = c.execute(f"""select account_id,
    count(*) filter (where status_std='SUCCESS' and dc='C' and not is_system_entry) n_cr,
    count(*) filter (where status_std='SUCCESS' and dc='D' and not is_system_entry) n_db
  from read_parquet('{D1}/transactions_BNK_*/month=2025-1[012]/*.parquet', hive_partitioning=false) group by 1""").df().set_index("account_id")
scope = scope.join(act).fillna({"n_cr": 0, "n_db": 0})
quiet = (scope.n_cr == 0) | (scope.n_db == 0)
score = (scope.t5.round(3) + 1e-4 * scope.t6).where(~quiet, scope.t6 - 2.0)
out = score.rename("score").reset_index()
assert len(out) == len(scope) and out.score.notna().all()
out.to_csv(f"{OUT}/MULES_D1_task1.csv.gz", index=False, compression={"method": "gzip", "compresslevel": 3}, lineterminator="\n")
print("mule file", len(out), "| quiet in Oct-Dec:", int(quiet.sum()))

# ---- payment sessions
c.execute(f"""copy (select s.session_id, coalesce(max(p.score) * (1 - 0.05 * ln(1 + count(p.score))), 0) score
    from read_csv('{D3}/sample_submission_payment_sessions.csv', header=true) s
    left join read_parquet('{D3}/devices/session_txn/*.parquet') st using(session_id)
    left join read_parquet('{PAY}/t2_*.parquet') p using(txn_id) group by 1)
  to '{OUT}/SESSIONS_D3_task1.csv.gz' (header, compression gzip)""")
print("sessions file", c.execute(f"select count(*) from read_csv('{OUT}/SESSIONS_D3_task1.csv.gz', header=true)").fetchone()[0])
