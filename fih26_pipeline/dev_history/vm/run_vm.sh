#!/bin/bash
# FIH26 models on the org VM. Run from the unzipped bundle folder:  bash run_vm.sh
# 1) makes a venv with the right libraries (numpy < 2.3 for numba), 2) runs all 7 model jobs in parallel,
# 3) merges, 4) zips the results as fih26_full_results.zip in this folder.
set -u
B=$(cd "$(dirname "$0")" && pwd); cd "$B"
if [ ! -x "$B/venv/bin/python" ]; then
  echo "== creating venv"; python3 -m venv "$B/venv"
  "$B/venv/bin/pip" install -q --upgrade pip
  "$B/venv/bin/pip" install -q "numpy<2.3" "numba>=0.60" "pandas>=2.2,<3" "pyarrow>=15" "duckdb>=1.1" "scikit-learn>=1.5" lightgbm pyyaml
fi
PY="$B/venv/bin/python"
export FEDSHIELD_SRC="$B/FedShield" FIH_CONFIG="$B/project/fedshield_config.yaml" FIH_CUSTOMERS="$B/psi_ids.parquet"
export OMP_NUM_THREADS=2 NUMBA_NUM_THREADS=2    # 7 jobs x 2 threads on 20 cores
S="$B/work/full/shared/v1"; LOG="$B/logs"; mkdir -p "$LOG"
"$PY" -c "import numba, lightgbm, sklearn, duckdb; print('libs ok', numba.__version__)" || exit 1
job() { n=$1; shift; t=$(date +%s); "$@" > "$LOG/$n.log" 2>&1; echo "$(date +%H:%M) $n rc=$? $(( ($(date +%s)-t)/60 )) min"; }
echo "== $(date +%H:%M) starting 7 jobs"
job F            "$PY" -I analysis/nb23/nb23_local_fed.py "$S" --part=F &
job FP           "$PY" -I analysis/nb23/nb23_local_fed.py "$S" --part=FP &
job F_with_liens "$PY" -I analysis/nb23/nb23_local_fed.py "$S" --part=F_with_liens &
job L            "$PY" -I analysis/nb23/nb23_local_fed.py "$S" --part=L &
job L_with_liens "$PY" -I analysis/nb23/nb23_local_fed.py "$S" --part=L_with_liens &
job PSI          "$PY" -I analysis/nb23/nb23_local_fed.py "$S" --part=PSI &
job NB1          bash -c "'$PY' -I analysis/nb1/nb1_r1.py '$S' && '$PY' -I analysis/nb1/nb1_r2_lr.py '$S'" &
wait
echo "== $(date +%H:%M) merging"
job merge "$PY" -I analysis/nb23/nb23_local_fed.py "$S" --merge
tail -25 "$LOG/merge.log"
cd "$B" && rm -f fih26_full_results.zip && "$PY" - <<EOF
import zipfile, os
z = zipfile.ZipFile("fih26_full_results.zip", "w", zipfile.ZIP_DEFLATED)
for d in ["work/full/nb1", "work/full/nb23", "logs"]:
    for r, _, fs in os.walk(d):
        for f in fs: z.write(os.path.join(r, f))
z.close(); print("== results zip:", os.path.abspath("fih26_full_results.zip"))
EOF
