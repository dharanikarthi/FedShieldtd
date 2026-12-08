#!/bin/bash
PY=/d/FedShield/.venv/Scripts/python.exe; S=D:/datasets/work/full/shared/v1; ST=/d/datasets/AUTOPILOT_STATUS.md; A=/d/datasets/analysis
log() { echo "- $(date '+%H:%M') $*" >> $ST; }
log "FIX: pooled R1 never ran (launcher quoting bug: 'bash -c bash -c ...'). Decision: run R1 alone now, then redo merge + FedShield build once autopilot is done."
cd $A && $PY -I nb1/nb1_r1.py $S > $A/full_models_logs/NB1_R1_fix.log 2>&1 && log "FIX: R1 done" || { log "FIX: R1 failed (see NB1_R1_fix.log)"; exit 1; }
until grep -q "AUTOPILOT DONE\|STOP:" $ST; do sleep 60; done
export FIH_CUSTOMERS="D:/datasets/archive (8)/customers/customers.parquet"
cd $A && $PY -I nb23/nb23_local_fed.py $S --merge > $A/full_models_logs/merge_with_R1.log 2>&1 && log "FIX: merge redone with R1 (gap closed vs pooled now filled)" || log "FIX: merge failed (see merge_with_R1.log)"
cd /d/FedShield && $PY -m fedshield.fih26.prepare --contract $S --models D:/datasets/work/full > $A/full_models_logs/fedshield_prepare_R1.log 2>&1 && log "FIX: FedShield artefacts rebuilt with pooled R1" || log "FIX: FedShield rebuild failed"
P=$(netstat -ano | grep ":8000 " | grep LISTEN | awk '{print $5}' | head -1); [ -n "$P" ] && taskkill //F //PID $P >/dev/null
nohup $PY -m uvicorn fedshield.api.server:app --port 8000 > $A/full_models_logs/fedshield_server.log 2>&1 &
sleep 25; curl -s localhost:8000/api/health >/dev/null && log "FIX: FedShield restarted at http://localhost:8000 — ALL DONE" || log "FIX: server restart failed"
