#!/bin/sh
# Targeted attacks on the checker. Each file states what it attacks and what must happen:
#   reject MSG   compilation fails with MSG
#   output TEXT  the program prints exactly TEXT, with no AddressSanitizer/LeakSanitizer/UBSan report
#   panic MSG    the program stops with exit code 101 and MSG, instead of corrupting memory
#   compile MS   Vu's front end (not the C compiler) finishes within MS milliseconds
# leak checking (LeakSanitizer) where the platform has it: not on macOS
leaks=detect_leaks=1; [ "$(uname)" = Darwin ] && leaks=detect_leaks=0
cd "$(dirname "$0")"
# The compiler under test: ../vu (compiler/vuc) by default, or another build of it (VU=/path/to/vuc).
VU=${VU:-"$PWD/../vu"}
pass=0; fail=0
ARCHER=${ARCHER:-/usr/lib/llvm-18/lib/libarcher.so}
supp="$PWD/tsan.supp"   # (an absolute path: the programs run in $work)
self="$PWD/run_targeted.sh"
# where a sanitizer's report points: its first stack frames, on one line (CI shows only the result line)
where() { grep -A12 'ERROR' "$1" 2>/dev/null | grep -m6 '^ *#[0-9]' | sed 's/^ *//; s/ 0x[0-9a-f]* / /' | tr '\n' ' ' | cut -c1-600 | sed 's/^./; at: &/'; }
# (VU_SAME: tests built as in a run that passed needn't run again)
[ -z "${VU_SAME:-}" ] || [ -n "${SAME_STORE:-}" ] || eval "$(bash ./same_c_key.sh run_targeted.sh --env)"
# One test: its three lines (ok/FAIL, attack, result) on stdout, built and run in a folder of its own.
one() {
  f=$1; work=$(mktemp -d)
  attack=$(sed -n '1s/^# attack: //p' "$f")
  kind=$(sed -n '2s/^# expect: \([a-z]*\) .*/\1/p' "$f")
  want=$(sed -n '2s/^# expect: [a-z]* //p' "$f")
  args=$(sed -n '3s/^# args: //p' "$f")
  if [ "$kind" = compile ]; then
    ms=$(timeout 120 $VU build "$f" --debug --time -o "$work/prog" 2>&1 | sed -n 's/^vu: front end \([0-9]*\).*/\1/p')
    if [ -n "$ms" ] && [ "$ms" -le "$want" ]; then pass=$((pass+1)); echo "ok    $f"; why="front end took $ms ms"
    else fail=$((fail+1)); echo "FAIL  $f"; why="front end took ${ms:-?} ms (limit $want)"; fi
    echo "      attack: $attack"; echo "      result: $why"; rm -rf "$work"; return
  fi
  # A test whose builds give the C compiler what they gave it in a run that passed (same_c.sh, VU_SAME=1: a
  # pull request's gate) isn't even built. One with threads always is, and runs.
  skey=""
  if [ -n "${SAME_STORE:-}" ] && { [ "$kind" = output ] || [ "$kind" = panic ]; } && ! grep -q "par for\|spawn \|unordered for" "$f" && [ "${f#*parmap}" = "$f" ] && [ "${f#*_fj_}" = "$f" ]; then
    skey=$( { echo "\"\$VU\" build $f --san -o \"\$SAME_DIR/p\" && \"\$SAME_DIR/p\""
        [ "$kind" = output ] && [ "${VU_TARGETED_POOL:-1}" != 0 ] && echo "\"\$VU\" build $f --san-pool -o \"\$SAME_DIR/p\" && \"\$SAME_DIR/p\""
      } | VU="$VU" bash ./same_c_key.sh run_targeted.sh "$kind" "$leaks" "${VU_TARGETED_POOL:-1}" "$args" "$(cat "$f")")
    if [ "$VU_SAME" = 1 ] && [ -n "$skey" ] && [ -f "$SAME_STORE/$skey" ]; then
      touch "$SAME_STORE/$skey"
      pass=$((pass+1)); echo "ok    $f"; echo "      attack: $attack"
      echo "      result: built as in a run that passed"; rm -rf "$work"; return
    fi
  fi
  # (180 s: a sanitizer build of a program using std/re takes 8-9 s on an M1 Max and passed 60 s on
  # busy CI machines twice, reported as a hang; a real hang still stops here)
  out=$(timeout 180 $VU build "$f" --san -o "$work/prog" 2>&1); code=$?
  if [ $code -eq 124 ]; then fail=$((fail+1)); echo "FAIL  $f"; echo "      attack: $attack"; echo "      result: COMPILER HUNG (killed after 180 s)"; rm -rf "$work"; return; fi
  # The result cache (VU_CACHE set, VU_TARGETED_RESULTS not 0): an output or panic test whose file and
  # binaries (the sanitizer build, and the pool build where that runs) are byte for byte the ones of a
  # run that passed before, on the same machine image (VU_CACHE is per image in CI), can't do anything
  # else now: it isn't run again. Tests that also run under ThreadSanitizer (races are timing) always
  # run. The binaries are made from the C, so a change to the compiler or the runtime that changes a
  # test's C runs it again; one that doesn't is what a CI run mostly sees.
  rkey=""
  if [ $code -eq 0 ] && { [ "$kind" = output ] || [ "$kind" = panic ]; } && [ -n "${VU_CACHE:-}" ] && [ "${VU_TARGETED_RESULTS:-1}" != 0 ] \
     && ! { grep -q "par for\|spawn \|unordered for" "$f" || [ "${f#*parmap}" != "$f" ] || [ "${f#*_fj_}" != "$f" ]; }; then
    pb=""
    if [ "$kind" = output ] && [ "${VU_TARGETED_POOL:-1}" != 0 ] && $VU build "$f" --san-pool -o "$work/pprog" >/dev/null 2>&1; then pb="$work/pprog"; fi
    rkey=$( { printf 'targeted-v1 %s %s %s %s\n' "$kind" "$leaks" "${VU_TARGETED_POOL:-1}" "$args"; cat "$f" "$work/prog" $pb; } | { sha256sum 2>/dev/null || shasum -a 256; } | cut -c1-40)
    if [ -f "$VU_CACHE/results/$rkey" ]; then
      touch "$VU_CACHE/results/$rkey"
      pass=$((pass+1)); echo "ok    $f"; echo "      attack: $attack"
      echo "      result: passed before with these same binaries (result cache)"; rm -rf "$work"; return
    fi
  fi
  if [ "$kind" = panic ]; then
    if [ $code -ne 0 ]; then ok=0; why="failed to compile: $out"
    else
      got=$(cd "$work" && timeout ${VU_TARGETED_TIMEOUT:-20} ./prog $args 2>&1); rc=$?
      if [ $rc -eq 101 ] && printf '%s' "$got" | grep -qF -- "$want"; then ok=1; why="stopped safely: $(printf '%s' "$got" | grep -m1 panic)"
      elif [ $rc -eq 0 ]; then ok=0; why="RAN TO COMPLETION (should have stopped): $(printf '%s' "$got" | head -1)"
      # (a sanitizer's line first: one at the exit comes after the panic's, which hid it in CI)
      else ok=0; printf '%s\n' "$got" > "$work/err"
        why="exit $rc: $( { grep -m1 'Sanitizer\|runtime error' "$work/err" || grep -m1 panic "$work/err"; } | cut -c1-150)$(where "$work/err")"; fi
    fi
  elif [ "$kind" = reject ]; then
    if [ $code -eq 1 ] && printf '%s' "$out" | grep -qF -- "$want"; then ok=1; why="rejected: $(printf '%s' "$out" | head -1 | sed 's/^[^:]*:[0-9]*: error: //')"
    elif [ $code -eq 0 ]; then ok=0; run=$(cd "$work" && timeout 10 ./prog 2>&1 | grep -m1 'ERROR: AddressSanitizer[^ ]* [a-z-]*\|runtime error'); why="ACCEPTED (should be rejected)${run:+; at runtime: $run}"
    else ok=0; why="wrong error: $out"; fi
  else
    if [ $code -ne 0 ]; then ok=0; why="failed to compile: $out"
    else
      got=$(cd "$work" && ASAN_OPTIONS=$leaks timeout ${VU_TARGETED_TIMEOUT:-20} ./prog $args 2>"$work/err"); rc=$?
      reports=$(grep -c 'ERROR\|runtime error' "$work/err")
      if [ $rc -eq 124 ]; then ok=0; why="HUNG (killed after ${VU_TARGETED_TIMEOUT:-20} s)"
      elif [ "$got" = "$want" ] && [ $rc -eq 0 ] && [ "$reports" -eq 0 ]; then ok=1; why="ran correctly, sanitizers clean"
        # again with Vu's own node allocator (freed nodes poisoned), which --san replaces with malloc
        # (VU_TARGETED_POOL=0 skips it: CI does on ARM64 and macOS, where it repeated what Linux x86-64's
        # run checks, the same allocator's C, for a third of their targeted minutes)
        if [ "${VU_TARGETED_POOL:-1}" = 0 ]; then :
        elif $VU build "$f" --san-pool -o "$work/pprog" >/dev/null 2>&1; then
          # freed nodes are poisoned but still link the free list, so LeakSanitizer must follow pointers in them
          # (60 s, or VU_TARGETED_TIMEOUT when that is longer: CI's ARM runners, where AddressSanitizer is
          # slow, set it to 120; 1208 takes 47-55 s there alone in either mode, and more beside other tests)
          ptime=60; [ "${VU_TARGETED_TIMEOUT:-0}" -gt 60 ] && ptime=$VU_TARGETED_TIMEOUT
          pgot=$(cd "$work" && LSAN_OPTIONS=use_poisoned=1 timeout $ptime ./pprog $args 2>"$work/perr"); prc=$?
          if [ "$pgot" = "$want" ] && [ $prc -eq 0 ] && [ "$(grep -c 'ERROR\|runtime error' "$work/perr")" -eq 0 ]; then why="$why (malloc and pool)"
          else ok=0; why="POOL MODE: exit $prc, output [$pgot], $(grep -m1 'ERROR\|runtime error' "$work/perr" | cut -c1-120)$(where "$work/perr")"; fi
        else ok=0; why="failed to build with --san-pool"; fi
        # par, spawn and unordered programs (whose chunks may run on the pool) also run under
        # ThreadSanitizer (clang's OpenMP + Archer), when available; so do the parallel maps' tests
        # (plain for loops, which the compiler may run on the pool: parmap_wrap), and parallel recursion's (_fj_)
        if { grep -q "par for\|spawn \|unordered for" "$f" || [ "${f#*parmap}" != "$f" ] || [ "${f#*_fj_}" != "$f" ]; } && [ -f "$ARCHER" ] && command -v clang >/dev/null; then
          if CC=clang $VU build "$f" --tsan -o "$work/tprog" >/dev/null 2>&1; then
            tgot=$(cd "$work" && OMP_TOOL_LIBRARIES="$ARCHER" OMP_NUM_THREADS=2 TSAN_OPTIONS="suppressions=$supp" timeout 60 ./tprog $args 2>"$work/terr"); trc=$?
            races=$(grep -c 'WARNING: ThreadSanitizer' "$work/terr")
            if [ "$races" -eq 0 ] && [ $trc -eq 0 ] && [ "$tgot" = "$want" ]; then why="$why, no data races"
            elif [ "$races" -eq 0 ]; then ok=0; why="TSAN BUILD: exit $trc, output [$tgot], $(head -c 200 "$work/terr")"
            else ok=0; why="DATA RACES: $races: $(grep -m1 -A4 'WARNING: ThreadSanitizer' "$work/terr" | tr '\n' ' ' | cut -c1-300)"; fi
          else ok=0; why="failed to build with --tsan"; fi
        fi
      elif [ $rc -ge 128 ]; then ok=0; why="CRASHED (signal $((rc-128)))"
      else ok=0; why="exit $rc, output [$got], sanitizer reports $reports$(where "$work/err")"; fi
    fi
  fi
  if [ $ok -eq 1 ]; then pass=$((pass+1)); echo "ok    $f"
    [ -z "$skey" ] || : > "$SAME_STORE/$skey"
    [ -n "$rkey" ] && mkdir -p "$VU_CACHE/results" && : > "$VU_CACHE/results/$rkey"
  else fail=$((fail+1)); echo "FAIL  $f"; fi
  echo "      attack: $attack"
  echo "      result: $why"
  rm -rf "$work"
}

# (VU_SHARD_LOG=DIR: each test's seconds into DIR/run_targeted.sh.tsv, for tests/shard_times; GNU date)
if [ "${1:-}" = --one ]; then
  if [ -n "${VU_SHARD_LOG:-}" ]; then t0=$(date +%s.%N); one "$2" > "$3"
    printf '%s\t%s\n' "$2" "$(awk -v a="$t0" -v b="$(date +%s.%N)" 'BEGIN{printf "%.2f", b - a}')" >> "$VU_SHARD_LOG/run_targeted.sh.tsv"
  else one "$2" > "$3"; fi
  exit 0
fi

# The tests run several at a time (VU_TARGETED_JOBS, default one per core): each is a C build and a run
# under the sanitizers, and the C compiler is most of the time. The compile-time tests run alone
# afterwards, so the others' load doesn't count in their timings. The report keeps the files' order.
jobs=${VU_TARGETED_JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 2)}
res=$(mktemp -d); mkdir -p "$res/targeted"
# SHARD=I/N runs the Ith of N shards (the gate runs the suite as N shards side by side): by measured
# time (shard.py, tests/shard_times/) when there are times, else by a checksum of the name
shard=${SHARD:-1/1}; si=${shard%/*}; sn=${shard#*/}
bytime=0
if [ "$sn" != 1 ] && ls targeted/${ONLY:-*}.vu 2>/dev/null | python3 shard.py run_targeted.sh "$si" "$sn" > "$res/mine" 2>/dev/null; then bytime=1; fi
# Select once. Keep the existing POSIX checksum assignment and report order.
# Timing-sensitive cases run alone after the worker pool drains.
: > "$res/selected"; : > "$res/timed"; : > "$res/parallel"
for f in targeted/${ONLY:-*}.vu; do
  [ -f "$f" ] || continue
  if [ $bytime = 1 ]; then grep -qxF "$f" "$res/mine" || continue
  elif [ "$sn" != 1 ]; then
    sum=$(printf '%s' "$f" | cksum) || exit 1
    [ $((${sum%% *} % sn + 1)) -eq "$si" ] || continue
  fi
  printf '%s\n' "$f" >> "$res/selected"
  second=
  { IFS= read -r first && IFS= read -r second; } < "$f"
  case "$second" in
    '# expect: compile '*) printf '%s\n' "$f" >> "$res/timed" ;;
    *) printf '%s\n' "$f" >> "$res/parallel" ;;
  esac
done
xargs -P "$jobs" -I{} sh "$self" --one {} "$res/{}.out" < "$res/parallel"
while IFS= read -r f; do
  one "$f" </dev/null > "$res/$f.out"
done < "$res/timed"
while IFS= read -r f; do
  if [ -s "$res/$f.out" ]; then cat "$res/$f.out"
  else printf 'FAIL  %s\n      attack: \n      result: NO RESULT (the runner itself failed)\n' "$f"; fi
done < "$res/selected" > "$res/all"
cat "$res/all"
pass=$(grep -c '^ok    ' "$res/all"); fail=$(grep -c '^FAIL  ' "$res/all")
rm -rf "$res"
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
