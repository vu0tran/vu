#!/bin/sh
# Every table in NOTES.md: sh build.sh && sh run_all.sh > results.txt (from this directory)
R=${RUNS:-5}
python3 bench.py $R groupby rows_big.txt
python3 bench.py $R vocab words_big.txt
python3 bench.py $R wordfreq words_big.txt
python3 bench.py $R keywords kw_big.txt
# small inputs
python3 bench.py $R groupby rows_small.txt
python3 bench.py $R groupby rows_tiny.txt
python3 bench.py $R vocab words_small.txt
python3 bench.py $R wordfreq words_small.txt
python3 bench.py $R keywords kw_small.txt
