#!/bin/bash
# One heavy stage at a time, low priority, 4 CPU threads, and a memory watchdog:
# a stage is killed if its physical footprint passes 8 GB or system free memory drops below 8%.
cd ~/Downloads/zerohop/experiments/deberta
export OMP_NUM_THREADS=4 PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.55 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4
for st in ${STAGES:-search frozen final latency}; do
  echo "$(date +%T) start $st" >> results/chain.log
  nice -n 10 ../../.venv-dl/bin/python run.py $st > results/$st.out 2>&1 &
  pid=$!
  while kill -0 $pid 2>/dev/null; do
    fp=0; for p in $(pgrep -f "run.py"); do
      f=$(footprint $p 2>/dev/null | awk '/phys_footprint:/ {v=$2; u=$3; if (u=="GB") v*=1024; if (u=="KB") v/=1024; print int(v)}')
      fp=$(( fp + ${f:-0} )); done
    free=$(memory_pressure | awk -F': ' '/free percentage/ {gsub("%","",$2); print $2}')
    if [ "${fp:-0}" -gt 9216 ] || [ "${free:-100}" -lt 8 ]; then
      pkill -f "run.py"; echo "$(date +%T) WATCHDOG killed $st (footprint ${fp} MB, free ${free}%)" >> results/chain.log; exit 1
    fi
    echo "$(date +%T) $st footprint ${fp} MB free ${free}%" > results/mem.now
    sleep 20
  done
  wait $pid || { echo "$(date +%T) FAILED $st" >> results/chain.log; exit 1; }
  echo "$(date +%T) done $st" >> results/chain.log
done
