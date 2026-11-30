#!/bin/bash
# Parallel unordered loops against the compiler before them and Rust (CHANGELOG.md, "Parallel unordered
# loops"): red.vu's kernels (sums, dot products, sums of squares and a sqrt-and-divide sum, timed by the
# program itself) at 10M, 1M and 100K Floats, with all threads and with VU_THREADS=1; red.rs (Rust, in
# order) and red_rayon.rs (rayon's par_iter); then spectral-norm and matrix-vector (../unordered) as
# whole programs. Median of 5 alternated runs, instructions retired from /usr/bin/time -l (macOS).
#   MAIN_VU=/path/to/old/vuc   the compiler to compare with (built from origin/main's vuc_seed.c)
#   RAYON_BIN=/path/to/binary  red_rayon.rs built with rayon (a Cargo project with rayon = "1.5")
cd "$(dirname "$0")" || exit 1
VU=${VU:-../../../vu}
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
rf="-C opt-level=3 -C target-cpu=native -C codegen-units=1"
$VU build red.vu -o $w/red_new || exit 1
rustc $rf red.rs -o $w/red_rs || exit 1
for p in sn snt mv; do $VU build ../unordered/$p.vu -o $w/${p}_new || exit 1; done
rustc $rf ../unordered/snt.rs -o $w/sn_rs && rustc $rf ../unordered/mv.rs -o $w/mv_rs || exit 1
if [ -n "$MAIN_VU" ]; then
  $MAIN_VU build red.vu -o $w/red_main || exit 1
  for p in sn snt mv; do $MAIN_VU build ../unordered/$p.vu -o $w/${p}_main || exit 1; done
fi
med() { sort -n | awk '{a[NR]=$1} END{print a[int((NR+1)/2)]}'; }
run() { # label cmd... (5 runs: the kernel time it prints on stderr, else the wall time; instructions)
  local l=$1; shift; local ts=() ins=() out=""
  for i in 1 2 3 4 5; do
    r=$( { /usr/bin/time -l "$@" > $w/out; } 2>&1 )
    k=$(echo "$r" | awk '/ s$/ && !/real/{print $(NF-1)}' | head -1)
    [ -z "$k" ] && k=$(echo "$r" | awk '/ real /{print $1}')
    ts+=($k); ins+=($(echo "$r" | awk '/instructions retired/{print $1}')); out=$(head -c 60 $w/out)
  done
  printf "%-16s %8s s %15s instr   %s\n" "$l" "$(printf '%s\n' "${ts[@]}" | med)" "$(printf '%s\n' "${ins[@]}" | med)" "$out"
}
echo "cores: $(sysctl -n hw.ncpu 2>/dev/null || nproc), load: $(uptime | sed 's/.*load averages*: //')"
for size in "10000000 20" "1000000 200" "100000 2000"; do
  for op in sum dot ssq heavy; do
    echo "== $op, ${size% *} Floats x ${size#* }"
    [ -n "$MAIN_VU" ] && run "main" $w/red_main $size $op
    run "auto-par" $w/red_new $size $op
    run "1 thread" env VU_THREADS=1 $w/red_new $size $op
    run "rust" $w/red_rs $size $op
    [ -n "$RAYON_BIN" ] && run "rayon" $RAYON_BIN $size $op
  done
done
echo "== spectral-norm 5500 (sn.vu, one thread) and 8000 (snt.vu, par for)"
[ -n "$MAIN_VU" ] && run "sn main" $w/sn_main 5500
run "sn" $w/sn_new 5500
run "sn rust" env THREADS=1 $w/sn_rs 5500
[ -n "$MAIN_VU" ] && run "snt main" $w/snt_main 8000
run "snt" $w/snt_new 8000
run "snt rust" env THREADS=$(sysctl -n hw.ncpu 2>/dev/null || nproc) $w/sn_rs 8000
echo "== matrix-vector 2000 x 2000 x 300 (mv.vu)"
[ -n "$MAIN_VU" ] && run "mv main" $w/mv_main 2000 300 8
run "mv" $w/mv_new 2000 300 8
run "mv rust" $w/mv_rs 2000 300
