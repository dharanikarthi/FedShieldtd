#!/bin/bash
# Autopilot (user away until 05:00): waits for the full chain, repairs failures with fixed rules, builds the FedShield
# FIH26 serving artefacts, and starts the FedShield server on :8000. Every decision is written to AUTOPILOT_STATUS.md.
PY=/d/FedShield/.venv/Scripts/python.exe
A=/d/datasets/analysis; CH=$A/full_chain.log; ST=/d/datasets/AUTOPILOT_STATUS.md
S=D:/datasets/work/full/shared/v1; W=/d/datasets/work/full
export FIH_CUSTOMERS="D:/datasets/archive (8)/customers/customers.parquet"
log() { echo "- $(date '+%H:%M') $*" | tee -a $ST; }
echo "# Autopilot log (started $(date '+%Y-%m-%d %H:%M'))" > $ST

# 1) wait for the running chain (features -> contract -> models)
until grep -qE "CHAIN DONE|FAILED" $CH; do sleep 60; done
if grep -q "FEATURES FAILED" $CH; then
  log "Features failed 3 times. Decision: retry from checkpoints with memory cap 10 GB, threads unchanged."
  for t in 1 2; do
    FIH_MEM=10GB bash -c "cd $A/nb0 && FIH_MEM=10GB $PY -I nb0_features.py --full" >> $CH 2>&1 && { log "Features OK on retry $t"; break; }
  done || { log "STOP: features still failing; see full_chain.log"; exit 1; }
  cp /d/datasets/work/dev/shared/v1/{feature_dict.csv,leakage_log.csv,data_card.md} $S/
  (cd $A/nb0 && $PY -I nb0_contract.py --full >> $CH 2>&1) || { log "STOP: contract failed after features retry"; exit 1; }
  bash $A/run_full_models.sh >> $CH 2>&1
elif grep -q "CONTRACT FAILED" $CH; then
  log "Contract failed once. Decision: retry once (it is deterministic; a second failure means a real check failed)."
  (cd $A/nb0 && $PY -I nb0_contract.py --full >> $CH 2>&1) || { log "STOP: contract check failed twice; G1 blocked. See the last lines of full_chain.log"; exit 1; }
  bash $A/run_full_models.sh >> $CH 2>&1
fi
log "Chain finished. Contract: $(grep -c 'CONTRACT OK' $CH) OK line(s)."

# 2) repair model parts: any part without its outputs is re-run alone (one at a time = most memory)
for p in F FP F_with_liens L L_with_liens; do
  if [ ! -f $W/nb23/part_${p}_metrics.json ]; then
    log "Model part $p missing. Decision: re-run alone."
    (cd $A && $PY -I nb23/nb23_local_fed.py $S --part=$p > $A/full_models_logs/${p}_retry.log 2>&1) && log "$p OK on retry" || log "$p FAILED again (see full_models_logs/${p}_retry.log); continuing without it"
  fi
done
[ -f $W/nb23/psi_demo.csv ] || { log "PSI check missing. Decision: re-run alone."; (cd $A && $PY -I nb23/nb23_local_fed.py $S --part=PSI > $A/full_models_logs/PSI_retry.log 2>&1) || log "PSI check failed again; continuing"; }
if [ ! -f $W/nb1/metrics_nb1_r2_lr.json ]; then
  log "Pooled NB1 incomplete. Decision: re-run R1 then R2+LR alone."
  (cd $A && $PY -I nb1/nb1_r1.py $S > $A/full_models_logs/NB1_retry.log 2>&1 && $PY -I nb1/nb1_r2_lr.py $S >> $A/full_models_logs/NB1_retry.log 2>&1) && log "NB1 OK on retry" || log "NB1 FAILED again; continuing (pooled rows will be missing)"
fi
# merge needs every part; if a part is still missing, merge what exists by marking it
if ls $W/nb23/part_*_metrics.json >/dev/null 2>&1; then
  (cd $A && $PY -I nb23/nb23_local_fed.py $S --merge > $A/full_models_logs/merge_final.log 2>&1) && log "Merge OK: comparison table written" || log "Merge failed (a part is missing); per-part metrics remain in work/full/nb23"
fi

# 3) FedShield FIH26 serving artefacts from the full contract + models
cd /d/FedShield
for top in 3000 1000; do
  $PY -m fedshield.fih26.prepare --contract $S --models D:/datasets/work/full --top $top > $A/full_models_logs/fedshield_prepare.log 2>&1 && { log "FedShield FIH26 artefacts built (top $top per bank/date)"; break; }
  log "FedShield prepare failed with top=$top; retrying smaller"
done

# 4) start FedShield on :8000 (UI already built) so it is ready at 05:00
P=$(netstat -ano | grep ":8000 " | grep LISTEN | awk '{print $5}' | head -1); [ -n "$P" ] && taskkill //F //PID $P >/dev/null
nohup $PY -m uvicorn fedshield.api.server:app --port 8000 > $A/full_models_logs/fedshield_server.log 2>&1 &
sleep 20; curl -s localhost:8000/api/health >/dev/null && log "FedShield running at http://localhost:8000 (FIH26 tab on the login page)" || log "FedShield server did not start; see full_models_logs/fedshield_server.log"
log "AUTOPILOT DONE"
