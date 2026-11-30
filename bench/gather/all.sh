#!/bin/sh
# Every table in NOTES.md: the big lists against origin/main and Rust, then small ones (in cache: the
# prefetch is off) against origin/main. Run from this directory after build.sh.
R=${RUNS:-5}
for p in g1 g1h g2 g2a g3; do python3 bench.py $R $p; done
VARIANTS=main,vu python3 bench.py $R g3 N=16000000 D=4 REPS=1
VARIANTS=main,vu python3 bench.py $R g1 N=100000 REPS=300
VARIANTS=main,vu python3 bench.py $R g1h N=100000 REPS=100
VARIANTS=main,vu python3 bench.py $R g2 N=100000 REPS=100
VARIANTS=main,vu python3 bench.py $R g2a N=50000 REPS=200
VARIANTS=main,vu python3 bench.py $R g3 N=1000 REPS=6000
VARIANTS=main,vu python3 bench.py $R g3 N=10000 REPS=600
VARIANTS=main,vu python3 bench.py $R g3 N=100000 REPS=60
