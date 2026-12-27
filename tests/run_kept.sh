#!/bin/bash
# Scans kept between calls (compiler/c4e_keep.vu): random programs (kept_gen.py) must print the same
# with them and with VU_KEEP=off. run_kept.sh [FIRST [COUNT]]; SAN=1 also builds with sanitizers.
cd "$(dirname "$0")/.." || exit 1
first=${1:-1}; count=${2:-40}; vu=${VU:-$PWD/vu}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
one() {
  s=$1; d="$work/$s"; mkdir -p "$d"; python3 tests/kept_gen.py "$s" > "$d/p.vu"
  VU_KEEP=off "$vu" build "$d/p.vu" -o "$d/off" > "$d/err" 2>&1 || { echo "BAD  $s: not a program: $(grep -m1 error "$d/err")"; rm -rf "$d"; return; }
  VU_KEEP=${KEEP:-64} "$vu" build "$d/p.vu" -o "$d/on" --emit-c "$d/on.c" > "$d/err" 2>&1 || { echo "FAIL $s: doesn't build: $(grep -m1 error "$d/err")"; return; }
  kept=$(grep -c 'vu_kp_begin(&' "$d/on.c")
  timeout 60 "$d/off" > "$d/o0" 2> "$d/e0"; c0=$?
  timeout 60 "$d/on" > "$d/o1" 2> "$d/e1"; c1=$?
  if [ $c0 != $c1 ] || ! cmp -s "$d/o0" "$d/o1" || ! cmp -s "$d/e0" "$d/e1"; then echo "FAIL $s: exit $c0 and $c1, $(cmp "$d/o0" "$d/o1" 2>&1)"; return; fi
  if [ -n "$SAN" ]; then
    VU_KEEP=${KEEP:-64} "$vu" build "$d/p.vu" --san -o "$d/san" > "$d/err" 2>&1 || { echo "FAIL $s: sanitizer build"; return; }
    timeout 120 "$d/san" > "$d/o2" 2> "$d/e2"
    if ! cmp -s "$d/o0" "$d/o2" || grep -q 'Sanitizer\|runtime error' "$d/e2"; then echo "FAIL $s: sanitizers: $(grep -m1 'Sanitizer\|runtime error' "$d/e2")"; return; fi
  fi
  echo "ok   $s kept=$kept exit=$c0"; rm -rf "$d"
}
export -f one; export vu work SAN
seq "$first" $((first + count - 1)) | xargs -P "${JOBS:-$(nproc)}" -I{} bash -c 'one {}' > "$work/log"
grep -v '^ok' "$work/log"
echo "run_kept: $(grep -c '^ok' "$work/log") same, $(grep -c '^FAIL' "$work/log") differ, $(grep -c '^BAD' "$work/log") not programs; scans kept: $(sed -n 's/.*kept=\([0-9]*\).*/\1/p' "$work/log" | paste -sd+ | bc)"
echo "$(grep -c '^ok' "$work/log") passed, $(grep -c '^FAIL\|^BAD' "$work/log") failed"
! grep -q '^FAIL\|^BAD' "$work/log"
