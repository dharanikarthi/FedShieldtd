#!/bin/bash
LOG=/d/datasets/analysis/win/logs; PY=/d/FedShield/.venv/Scripts/python.exe
stamp() { echo "== $(date '+%H:%M:%S') $*" | tee -a "$LOG/progress.txt"; }
stamp "lean payee/network start"
$PY -I /d/datasets/work/vm_win/lean_payee.py >> "$LOG/features.log" 2>&1 || { LEAN_MEM=9GB LEAN_THREADS=2 $PY -I /d/datasets/work/vm_win/lean_payee.py >> "$LOG/features.log" 2>&1 || { stamp "LEAN FAILED"; exit 1; }; }
stamp "lean done; restarting ensemble stage (features resume from checkpoints)"
cd /d/datasets/analysis/win && FIH_MEM_OVERRIDE=1 bash run_ens_stage.sh >> "$LOG/ens_runner.out" 2>&1
