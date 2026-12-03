#!/bin/bash
# Runs heavy jobs one at a time from results/queue.txt (one "python args" line each; lines can be appended while it runs).
# Low priority, 4 CPU threads, MPS memory cap, and a watchdog: a job is killed if its footprint passes 9 GB or free
# memory drops below 8%. Finished lines are recorded in results/queue.done, so a restart skips them.
cd ~/Downloads/zerohop/experiments/bakeoff
export OMP_NUM_THREADS=4 PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.55 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4 TOKENIZERS_PARALLELISM=false
PY=../../.venv-dl/bin/python
touch results/queue.done
while true; do
  job=$(grep -vxF -f results/queue.done results/queue.txt | grep -v '^#' | grep -v '^STOP$' | head -1)
  if [ -z "$job" ]; then
    grep -qx STOP results/queue.txt && { echo "$(date +%T) queue empty, stop" >> results/queue.log; exit 0; }
    sleep 30; continue
  fi
  echo "$(date +%T) start $job" >> results/queue.log
  nice -n 10 $PY $job >> results/jobs.out 2>&1 &
  pid=$!
  while kill -0 $pid 2>/dev/null; do
    fp=0; for p in $(pgrep -f "bakeoff/|jobs.py|stages.py"); do
      f=$(footprint $p 2>/dev/null | awk '/phys_footprint:/ {v=$2; u=$3; if (u=="GB") v*=1024; if (u=="KB") v/=1024; print int(v)}')
      fp=$(( fp + ${f:-0} )); done
    free=$(memory_pressure | awk -F': ' '/free percentage/ {gsub("%","",$2); print $2}')
    if [ "${fp:-0}" -gt 9216 ] || [ "${free:-100}" -lt 8 ]; then
      kill $pid; echo "$(date +%T) WATCHDOG killed: $job (footprint ${fp} MB, free ${free}%)" >> results/queue.log; exit 1
    fi
    echo "$(date +%T) $job | footprint ${fp} MB free ${free}%" > results/mem.now
    sleep 20
  done
  wait $pid || { echo "$(date +%T) FAILED $job" >> results/queue.log; exit 1; }
  echo "$job" >> results/queue.done
  echo "$(date +%T) done $job" >> results/queue.log
done
