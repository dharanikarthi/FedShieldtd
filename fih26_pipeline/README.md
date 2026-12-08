# FIH 2026 pipeline: the code behind our submissions and the FedShield results

This folder holds the code that produced our FIH 2026 leaderboard files and the FedShield comparison shown in the app.
**No competition data, submission files or trained models are included.** The dataset is licensed "do not
redistribute", and `.gitignore` blocks `*.csv`, `*.parquet` and `*.pkl`. The aggregate results (no account,
transaction or session ids) are in [`../results/fih26_final.json`](../results/fih26_final.json).

The scripts were run on two Windows PCs (DuckDB + pandas + LightGBM/CatBoost/XGBoost, Python 3.12). Kaggle sources are listed in the main README (Data). Paths inside
them point at our local copies of the data (`C:/fih_v3/...`, `D:/datasets/...`). Change them, or the `FIH_*`
environment variables, before running.

## Final result (revealed 5 Dec 2026)

Each board's final rank uses the private window (Jan to Mar 2026), scored on our best public file (Oct to Dec 2025).

| Board | Metric | Public | Private (final) | Final rank |
|---|---|---:|---:|---|
| Fraud transactions (D1 task 2) | AP | 0.745 | **0.763** | **1st** of 4 |
| Loan default (D4) | ROC AUC | 0.773 | **0.779** | **1st** of 2 |
| Payment sessions (D3) | AP | 0.957 | 0.959 | 2nd of 3 (leader 0.962) |
| Mule accounts (D1 task 1) | AP | 0.731 | 0.140 | 4th of 6 |

## What each folder does

| Folder | Scripts | Output |
|---|---|---|
| `features/` | `nb0_splits.py` → `nb0_features.py` → `nb0_contract.py` (helpers `fs_common.py`, `common.py`) | Account snapshots T1 30 Sep 2024, T2 30 Nov 2024 (train), T3 31 May 2025 (holdout), T5 31 Dec 2025 and T6 31 Mar 2026 (scored). 180-day look-back, ring-aware folds, a frozen feature contract with hashes |
| `mule/` | `ens_train.py`, `ens_improve.py` | Mule engine: negative bagging (every mule plus 120 normal accounts per mule), LightGBM/CatBoost/XGBoost rank blend chosen on validation (LightGBM won). T3 holdout AP 0.219 |
| `payments/` | `t2_features.py`, `t2_train.py`, `t2_score_saved.py` | Payment engine: 46 features, bag of 3 LightGBM models, July 2025 validation AP 0.658. Writes the fraud-transactions file and the per-payment scores used for sessions |
| `loans/` | `d4_features.py`, `d4_train.py`, `d4_ens.py` | Loan engine: 70 disbursal-day features, 3 LightGBM + 3 CatBoost, 50/50 blend |
| `submissions/` | `build_leaderboard_files.py`, `collect_final.py`, `FINAL_metrics.py`, `build_final_results.py` | Rebuilds the final mule and sessions files from saved scores (checked byte-for-byte against the uploads); collects and checks every file; writes `results/fih26_final.json` |
| `fedshield_runs/` | `nb23_local_fed.py`, `nb1_r1.py`, `make_r1_reference.py`, `compare_fed.py` | FedShield on the full data: each bank alone (L), federated (F), federated + PSI cross-bank features (FP), against the pooled ensemble (R1) on the T3 holdout |
| `federated_bagging/` | `fed_exp.py` | Alternative: banks train their own models and share the finished models (equal or mule-weighted) |
| `orchestration/` | `run_win_local.sh`, `run_ens_stage.sh`, `run_t2.sh`, `run_fed_fast.sh` | The order the steps ran in; `run_fed_fast.sh` runs F and FP in parallel, then L, the comparison and federated bagging |
| `dev_history/` | everything else from development: early data checks (`01_inventory.py` … `06_figs.py`), feature patches and ablations (`nb0/`), earlier label versions (`v3a/`, `v3b/`), the Kaggle notebook builder, run scripts and run logs | Reference only; the folders above are the final versions |

## FedShield on the full data (T3 holdout: 1,058,097 accounts, 2,892 mules)

| Model | AP | ROC AUC | Top 1% catches |
|---|---:|---:|---:|
| Each bank alone | 0.192 | 0.830 | 39.1% |
| **FedShield federated** | **0.206** | **0.862** | **40.9%** |
| FedShield + PSI | 0.204 | 0.862 | 40.6% |
| Pooled ensemble (all data, reference only) | 0.212 | 0.865 | 40.9% |

The federated model is ahead of each bank alone at all five banks (clearly, with the 95% interval above 0, at Meridian and Swift) and closes 70% of the gap to pooling. Per bank, the
federated model gains +4% (Sahyadri), +9% (Meridian), +38% (Unnati) and +8% (Swift); Deccan gains +22% with PSI.
On customers new after the training dates, Unnati goes from 0.140 to 0.212. Deccan has only 49 holdout mules (3 of
them new customers), so its numbers are noisy.

## How to re-run (sketch)

```bash
# 1. features + contract (FIH_ROOT = data copy, FIH_OUT = contract folder)
python nb0_splits.py --full && python nb0_features.py && python nb0_contract.py
# 2. engines
python ens_train.py SHARED ENS_OUT D1_DIR          # mule
python t2_features.py DATA T2_FEATS && python t2_train.py T2_FEATS T2_OUT D3_DIR   # payments, sessions
python d4_features.py ... && python d4_train.py ... && python d4_ens.py ...          # loans
# 3. FedShield comparison (FedShield venv; parts can run in parallel)
python nb23_local_fed.py SHARED --part=F ; python nb23_local_fed.py SHARED --part=FP ; python nb23_local_fed.py SHARED --part=L
python make_r1_reference.py ENS_OUT/ens_holdout_preds.parquet RES/nb1
python nb23_local_fed.py SHARED --merge
# 4. app artefacts (run from the repo root)
python -m fedshield.fih26.prepare --contract SHARED --models RES --today T5
```

## Lessons we would apply next time

- Putting bank-flagged accounts on top cut the mule public AP from 0.710 to 0.138: flagged accounts mostly stop acting as mules.
- One file is scored on both windows. Rules that hold only for the public window (accounts quiet in Oct to Dec moved last) took the public score to 0.731 but left 0.140 for Jan to Mar.
- Bank flags are incomplete labels: our holdout AP was 0.219, while the leaderboard's activity-based labels gave 0.71 for the same model.
