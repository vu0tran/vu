#!/bin/bash
# run_all.sh RESULTS RUNS : the field runner on each of the 15 development applications from both
# checkouts, one application at a time, alternating which checkout goes first.
set -u
results=$1; runs=$2
base=${FIELD_BASE:?the baseline checkout}; next=${FIELD_NEXT:?the candidate checkout}
mkdir -p "$results"
i=0
for c in arena billiards buildplan classify dispatch edgecache editor inventory motion pack picker segments sheet track transit; do
  if [ $(( (i + ${FIRST:-0}) % 2 )) -eq 0 ]; then order="base next"; else order="next base"; fi
  for w in $order; do
    if [ $w = base ]; then repo=$base; else repo=$next; fi
    (cd $repo && python3 bench/field/run.py bench --runs $runs --case $c --output "$results/$c.$w.json") >> "$results/log.txt" 2>&1 || echo "FAILED $c $w" | tee -a "$results/log.txt"
  done
  i=$((i + 1))
  echo "$c done $(uptime | sed 's/.*load averages: //')" >> "$results/progress.txt"
done
echo ALL DONE >> "$results/progress.txt"
