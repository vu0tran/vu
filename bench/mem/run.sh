#!/bin/bash
# Allocation-heavy benchmarks, Vu against a Rust twin of each (std only, the usual safe shape: Box,
# Option<Box>, Vec). Each output is checked against Vu's, then both run alternated N times (default 5).
# Reported: median wall time, the fewest instructions retired (macOS /usr/bin/time -l; on Linux the
# instructions column is left out), and the largest maximum resident set.
#   bench/mem/run.sh                 # all
#   bench/mem/run.sh bst expr        # some
#   OUT=dir N=9 VU=path/to/vu bench/mem/run.sh
cd "$(dirname "$0")" || exit 1
VU=${VU:-../../vu}
N=${N:-5}
OUT=${OUT:-$(mktemp -d)}
mkdir -p "$OUT"
names=("$@"); [ ${#names[@]} -eq 0 ] && names=(bt btp bst expr llist recs grid points rows memo shapes rays clos)
for b in "${names[@]}"; do
  case $b in
    bt) args="18" ;;
    btp) args="18" ;;
    bst) args="200000 5" ;;
    expr) args="3000 14" ;;
    llist) args="4000 1000" ;;
    recs) args="200000 10" ;;
    grid) args="2000 40" ;;
    points) args="1000000 30" ;;
    rows) args="2000000 20" ;;
    memo) args="3000000" ;;
    shapes) args="100000 40" ;;
    rays) args="2400 1800" ;;
    clos) args="200000 20" ;;
    *) echo "unknown benchmark $b"; exit 1 ;;
  esac
  $VU build $b.vu -o "$OUT/${b}_vu" || exit 1
  rustc -C opt-level=3 -C target-cpu=native -C codegen-units=1 $b.rs -o "$OUT/${b}_rs" || exit 1
  echo "== $b $args"
  python3 measure.py "$N" $args -- "$OUT/${b}_vu" "$OUT/${b}_rs"
done
