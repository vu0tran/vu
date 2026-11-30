#!/bin/sh
# The size grid of NOTES.md: for each N (keys in the map) and Q (lookups), RUNS (default 5)
# alternating runs of origin/main's unordered loop, origin/main's plain for loop (fetched ahead),
# this branch's unordered loop, and Rust. GROUP=rdf for the Float sums. After build.sh.
RUNS=${RUNS:-5}
G=${GROUP:-rd}
for nq in ${SIZES:-16000000:48000000 16000000:16000000 16000000:4000000 8000000:24000000 8000000:8000000 4000000:12000000 4000000:4000000 2000000:6000000 500000:1500000 100000:20000000}; do
  n=${nq%:*}; q=${nq#*:}
  echo "### N=$n Q=$q"
  if [ "$G" = rd ]; then
    N=$n Q=$q python3 bench.py $RUNS main_unord=out/rd_main main_for=out/rd_for_main branch=out/rd_vu rust=out/rd_rs
  else
    N=$n Q=$q python3 bench.py $RUNS main_unord=out/rdf_main branch=out/rdf_vu rust=out/rdf_rs
  fi
done
