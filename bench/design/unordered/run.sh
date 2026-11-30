#!/bin/bash
# unordered for against Rust (CHANGELOG.md, "Unordered sums"): Float sums, dot products and sums of
# squares (red.*), matrix-vector products (mv.*) and spectral-norm (sn.vu, snt.vu, sn_hand.c,
# snt.rs), each the median of 5 runs, with instructions retired. On a quiet machine:
#   bench/design/unordered/run.sh
# red.* time only their kernels (their own timer); the rest are whole runs (/usr/bin/time).
cd "$(dirname "$0")" || exit 1
VU=${VU:-../../../vu}
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
cf="-O3 -march=native -ffp-contract=off -fno-math-errno -fno-trapping-math"
[ "$(uname -m)" = arm64 ] && cf="-O3 -mcpu=native -ffp-contract=off -fno-math-errno -fno-trapping-math"
rf="-C opt-level=3 -C target-cpu=native -C codegen-units=1"
cc $cf red.c -o $w/red_c || exit 1
rustc $rf red.rs -o $w/red_rs && rustc $rf mv.rs -o $w/mv_rs && rustc $rf snt.rs -o $w/sn_rs || exit 1
$VU build red.vu -o $w/red_vu && $VU build mv.vu -o $w/mv_vu || exit 1
$VU build sn.vu -o $w/sn_vu && $VU build snt.vu -o $w/snt_vu && $VU build ../../../examples/spectralnorm.vu -o $w/snt_plain || exit 1
sed 's/    unordered for j in/    for j in/' sn.vu > $w/sn_plain.vu && $VU build $w/sn_plain.vu -o $w/sn_plain || exit 1
for k in 1 8; do cc $cf -DK=$k sn_hand.c -o $w/sn_c$k -lm || exit 1; done
med() { sort -n | awk '{a[NR]=$1} END{print a[int((NR+1)/2)]}'; }
kern() { # label cmd... (the program prints its kernel time on stderr, ending in " s")
  local l=$1; shift; local ts=() ins=""
  for i in 1 2 3 4 5; do
    out=$( { /usr/bin/time -l "$@" >/dev/null; } 2>&1 )
    ts+=($(echo "$out" | awk '/ s$/{print $(NF-1)}' | head -1)); ins=$(echo "$out" | awk '/instructions retired/{print $1}')
  done
  printf "%-24s %8s s %15s instr\n" "$l" "$(printf '%s\n' "${ts[@]}" | med)" "$ins"
}
whole() { # label cmd...
  local l=$1; shift; local ts=() ins=()
  for i in 1 2 3 4 5; do
    out=$( { /usr/bin/time -l "$@" >/dev/null; } 2>&1 )
    ts+=($(echo "$out" | awk '/ real /{print $1}')); ins+=($(echo "$out" | awk '/instructions retired/{print $1}'))
  done
  printf "%-24s %8s s %15s instr\n" "$l" "$(printf '%s\n' "${ts[@]}" | med)" "$(printf '%s\n' "${ins[@]}" | med)"
}
for size in "100000 2000" "10000000 20"; do
  echo "== reductions over ${size% *} Floats, ${size#* } times"
  for op in sum dot ssq; do
    kern "$op: rust" $w/red_rs $size $op
    kern "$op: C, in order" $w/red_c $size $op 1
    kern "$op: C, 8 accumulators" $w/red_c $size $op 8
    kern "$op: vu for" $w/red_vu $size $op 1
    kern "$op: vu unordered for" $w/red_vu $size $op 8
  done
done
echo "== matrix-vector products, 2000 x 2000, 300 times"
whole "rust" $w/mv_rs 2000 300
whole "vu for" $w/mv_vu 2000 300 1
whole "vu unordered for" $w/mv_vu 2000 300 8
echo "== spectral-norm 5500, one thread"
whole "rust" env THREADS=1 $w/sn_rs 5500
whole "C, in order" $w/sn_c1 5500
whole "C, 8 accumulators" $w/sn_c8 5500
whole "vu for" $w/sn_plain 5500
whole "vu unordered for" $w/sn_vu 5500
for t in 2 4; do
  echo "== spectral-norm 8000, $t threads"
  whole "rust" env THREADS=$t $w/sn_rs 8000
  whole "vu par for" env VU_THREADS=$t $w/snt_plain 8000
  whole "vu par + unordered for" env VU_THREADS=$t $w/snt_vu 8000
done
