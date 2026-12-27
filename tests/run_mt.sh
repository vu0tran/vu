#!/bin/bash
# Tasks on several threads, run many times, since a race shows up only sometimes:
#   - every targeted test of tasks (targeted/*mt_*, and the others that spawn), of unordered loops
#     (whose chunks may run on the pool) and of nested par loops (targeted/*_par_nest_*: inner chunks
#     on idle pool threads) that expects output, ROUNDS times each under ThreadSanitizer
#     and ROUNDS times in an optimized build: same output, no race reported;
#   - mt/print_lines.vu: 8 tasks printing 2,000 lines each at once; every line must arrive whole.
cd "$(dirname "$0")" || exit 1
VU=${VU:-"$PWD/../vu"}
ROUNDS=${ROUNDS:-3}
ARCHER=${ARCHER:-/usr/lib/llvm-18/lib/libarcher.so}   # (for par loops inside tasks)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
supp="$PWD/tsan.supp"   # (an absolute path: the programs run in $work)
pass=0; fail=0
check() {  # name, ok (0/1), detail
  if [ "$2" -eq 0 ]; then pass=$((pass+1)); echo "ok    $1"; else fail=$((fail+1)); echo "FAIL  $1: $3"; fi
}
# (built first on every core, then run MT_JOBS programs at a time, default a quarter of the cores: each
# run starts threads of its own, and a race shows up only sometimes, so each keeps a few cores. One by
# one, the suite took 780 s of the gate, which runs it alone)
one_build() {  # a test, its folder
  CC=clang $VU build "$1" --tsan -o "$2/t" >/dev/null 2>&1 && $VU build "$1" -o "$2/o" >/dev/null 2>&1 && touch "$2/built"
}
one_run() {  # a test, its folder: writes the check's name, 0 or 1, and the detail, on three lines, to $2/res
  local f=$1 d=$2 want b bad="" got rc
  want=$(sed -n '2s/^# expect: [a-z]* //p' "$f"); b=$(basename "$f" .vu)
  if [ ! -f "$d/built" ]; then printf '%s\n1\n%s\n' "$b" "doesn't build" > "$d/res"; return; fi
  for i in $(seq "$ROUNDS"); do
    got=$(cd "$d" && OMP_TOOL_LIBRARIES="$ARCHER" OMP_NUM_THREADS=2 TSAN_OPTIONS="suppressions=$supp" timeout 120 ./t 2>"$d/err"); rc=$?
    if [ $rc -ne 0 ] || [ "$got" != "$want" ] || grep -q "WARNING: ThreadSanitizer" "$d/err"; then
      bad="tsan run $i: exit $rc, [$got], $(grep -m1 -A3 'WARNING: ThreadSanitizer' "$d/err" | tr '\n' ' ' | cut -c1-300)$(head -c 200 "$d/err")"; break
    fi
    # (stdout only, as in the TSan run and run_targeted.sh: 1184 writes to stderr on purpose)
    got=$(cd "$d" && timeout 60 ./o 2>/dev/null); rc=$?
    if [ $rc -ne 0 ] || [ "$got" != "$want" ]; then bad="run $i: exit $rc, [$got]"; break; fi
  done
  # The first spawn can now go straight to another thread. Exercise the
  # queued writer on the same loop as main as well, reusing the binary.
  if [ "$b" = 5805_blk_alone_with_queued_writer ] && [ -z "$bad" ]; then
    got=$(cd "$d" && VU_THREADS=1 timeout 60 ./o 2>"$d/err"); rc=$?
    if [ $rc -ne 0 ] || [ "$got" != "$want" ]; then
      bad="single thread: exit $rc, [$got], $(head -c 200 "$d/err")"
    fi
  fi
  printf '%s\n%s\n%s\n' "$b ($ROUNDS rounds, TSan and optimized)" "$([ -z "$bad" ] && echo 0 || echo 1)" "$(echo "$bad" | tr '\n' ' ')" > "$d/res"
}
export -f one_build one_run; export VU ROUNDS ARCHER supp
ncpu=$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc)
jobs=${MT_JOBS:-$(( ncpu / 4 > 1 ? ncpu / 4 : 1 ))}
tests=()
for f in $( (grep -l "^spawn \|  spawn \|unordered for" targeted/*.vu; ls targeted/*_par_nest_*.vu) | sort -u); do
  [ "$(sed -n '2s/^# expect: \([a-z]*\) .*/\1/p' "$f")" = output ] && tests+=("$f")
done
# SHARD=I/N (CI's gate): every Nth test from the Ith; the programs after them are shard 1's
sh=${SHARD:-1/1}; si=${sh%/*}; sn=${sh#*/}
if [ "$sn" != 1 ]; then tests=($(printf '%s\n' "${tests[@]}" | awk -v i="$si" -v n="$sn" '(NR - 1) % n + 1 == i')); fi
i=0; for f in "${tests[@]}"; do i=$((i+1)); mkdir -p "$work/$i"; printf '%s\0%s\0' "$f" "$work/$i"; done |
  xargs -0 -n 2 -P "$ncpu" bash -c 'one_build "$0" "$1"'
i=0; for f in "${tests[@]}"; do i=$((i+1)); printf '%s\0%s\0' "$f" "$work/$i"; done |
  xargs -0 -n 2 -P "$jobs" bash -c 'one_run "$0" "$1"'
i=0
for f in "${tests[@]}"; do
  i=$((i+1))
  if [ -f "$work/$i/res" ]; then { read -r name; read -r rc; read -r detail; } < "$work/$i/res"; check "$name" "$rc" "$detail"
  else check "$(basename "$f" .vu)" 1 "the runner itself failed"; fi
done
if [ "$si" != 1 ]; then echo "$pass passed, $fail failed"; [ $fail -eq 0 ]; exit; fi
$VU build mt/print_lines.vu -o "$work/p" >/dev/null 2>&1
for i in 1 2 3; do
  r=$("$work/p" | python3 -c "
import re, sys
ls = sys.stdin.read().split('\n')[:-1]
bad = [l for l in ls if not re.fullmatch(r'line \d \d+ abcdefghijklmnopqrstuvwxyz0123456789', l)]
print(len(ls), len(bad))")
  check "print_lines run $i: 16000 whole lines" $([ "$r" = "16000 0" ] && echo 0 || echo 1) "$r"
done
# idle threads take new tasks from a busy thread (two cores or more needed to see it)
if [ "$(nproc)" -ge 2 ]; then
  $VU build mt/steal.vu -o "$work/steal" >/dev/null 2>&1
  r=$("$work/steal")
  check "new tasks queued behind a task that never waits are taken by an idle thread" $([ "$r" = "short tasks first" ] && echo 0 || echo 1) "$r"
fi
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
