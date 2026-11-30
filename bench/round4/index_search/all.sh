#!/bin/sh
# Every table in NOTES.md: the four programs at their default sizes, then small inputs (lists too
# short for an index, and big lists searched too few times for one). Run from this directory after
# build.sh.
for p in in_int find_str fn_str any_float; do python3 bench.py 5 $p; done
python3 bench.py 5 in_int N=20 Q=20000000
python3 bench.py 5 in_int N=64 Q=10000000
python3 bench.py 5 in_int N=1000000 Q=10
python3 bench.py 5 in_int N=100000 Q=40
python3 bench.py 5 find_str N=8 Q=5000000
python3 bench.py 5 find_str N=40 Q=2000000
python3 bench.py 5 fn_str N=8 Q=5000000
python3 bench.py 5 find_str N=1000000 Q=4
python3 bench.py 5 any_float N=30 Q=10000000
python3 bench.py 5 any_float N=100 Q=5000000
