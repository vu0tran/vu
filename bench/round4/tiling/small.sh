#!/bin/sh
# Small inputs (in cache): each kernel on small matrices, many times. Run from this directory after build.sh.
# RUNS (default 5) runs of each variant, round-robin.
R=${RUNS:-5}
V=${VARIANTS:-main,vu,rs,go}
for a in "mm N=2 REPS=10000000" "tr N=2 REPS=20000000" "stc N=3 REPS=20000000" "mm N=4 REPS=2000000" "mm N=16 REPS=40000" "mm N=64 REPS=600" "mms N=4 REPS=2000000" "mms N=8 REPS=500000" "mms N=16 REPS=40000" "mms N=64 REPS=600" \
         "tr N=8 REPS=4000000" "tr N=40 REPS=200000" "tr N=100 REPS=30000" "tr N=127 REPS=20000" \
         "addt N=8 REPS=4000000" "addt N=100 REPS=30000" \
         "stc N=8 REPS=2000000" "stc N=100 REPS=10000" "str N=8 REPS=2000000" "str N=100 REPS=10000" \
         "fw N=8 REPS=500000" "fw N=40 REPS=5000"; do
  VARIANTS=$V python3 bench.py $R $a
done
