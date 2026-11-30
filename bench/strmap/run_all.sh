#!/bin/sh
# Every table in NOTES.md: sh build.sh && sh run_all.sh > results.txt (from this directory)
R=${RUNS:-5}
for n in 1000000 4000000 10000000; do python3 bench.py $R dict N=$n Q=8000000; done
for n in 1000000 4000000 10000000; do python3 bench.py $R join N=$n P=8000000; done
for d in 1000000 4000000 10000000; do python3 bench.py $R wc D=$d; done
for d in 1000000 4000000 10000000; do python3 bench.py $R groups D=$d --only main,vu; done
# small maps: the plain copy
for n in 1000 50000 150000; do python3 bench.py $R dict N=$n Q=8000000 --only main,vu; done
for d in 1000 50000; do python3 bench.py $R wc D=$d W=8000000 --only main,vu; done
for d in 1000 50000; do python3 bench.py $R groups D=$d R=4000000 --only main,vu; done
