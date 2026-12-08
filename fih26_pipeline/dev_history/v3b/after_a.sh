#!/bin/bash
# wait for Option A (runner + R1 chain) to finish, re-merge A with R1, then start Option B
until grep -q "ALL DONE" /d/datasets/analysis/v3a/logs_runner.txt 2>/dev/null && grep -q "R1 chain rc=" "C:/Users/Admin/AppData/Local/Temp/claude/ecccd152a8ce54f1/48d89bcf-75c6-4ed5-9a93-43444bf9c141/tasks/bnc6cy79q.output" 2>/dev/null; do sleep 30; done
echo "$(date +%H:%M) A finished; re-merging with R1"
cd /d/datasets/analysis
/d/FedShield/.venv/Scripts/python.exe -I nb23/nb23_local_fed.py D:/datasets/work/v3a/shared/v1 --merge > v3a/logs/merge_with_R1.log 2>&1; echo "A merge rc=$?"
echo "$(date +%H:%M) starting Option B"
bash /d/datasets/analysis/v3b/run_v3b.sh
