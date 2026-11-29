#!/bin/bash
# run.sh NAME ARGS at 1, 2, 4 and 8 threads (OMP_NUM_THREADS, which Vu's par loops and the Rust twins
# here both read), median of ROUNDS (default 3) alternated runs each: wall time per binary.
#   bench/design/threads.sh NAME [ARGS...]      (BASE=... adds an earlier compiler, as in run.sh)
cd "$(dirname "$0")" || exit 1
for t in ${THREADS:-1 2 4 8}; do
  echo "-- $t thread(s)"
  OMP_NUM_THREADS=$t ROUNDS=${ROUNDS:-3} ./run.sh "$@" | tail -n +2
done
