#!/bin/bash
# Adaptive memoization (vu build --memo-train / --memo-use / --memo-force). Each tests/memo/NAME.vu
# starts with:
#   # attack: what it tries
#   # memo: the build options (--memo-force f:64:0, --memo-train "ARGS", ...)
#   # cached: the functions that must end up cached (comma-separated, or none)
#   # args: the program's arguments (optional)
#   # tsan: yes   (optional: also built with --tsan, run ROUNDS times, no race reported)
# and is built four ways (stdout, stderr and the exit status compared): plain; with the options optimized; with the options under ASan/UBSan
# (LeakSanitizer on Linux); and plain and with the options, the C compared (memo_ccheck.py: every
# function that isn't cached has exactly the C it has without the options). The memo builds' output
# and exit status must be the plain build's, byte for byte.
cd "$(dirname "$0")" || exit 1
VU=${VU:-"$PWD/../vu"}
ROUNDS=${ROUNDS:-3}
leaks=detect_leaks=1; [ "$(uname)" = Darwin ] && leaks=detect_leaks=0
supp="$PWD/tsan.supp"
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
pass=0; fail=0
pat=${1:-}
for f in memo/*.vu; do
  b=$(basename "$f" .vu)
  [ -n "$pat" ] && [[ "$b" != *$pat* ]] && continue
  attack=$(sed -n 's/^# attack: //p' "$f" | head -1)
  opts=$(sed -n 's/^# memo: //p' "$f" | head -1)
  want=$(sed -n 's/^# cached: //p' "$f" | head -1)
  args=$(sed -n 's/^# args: //p' "$f" | head -1)
  tsan=$(sed -n 's/^# tsan: //p' "$f" | head -1)
  why=""
  d="$work/$b"; mkdir -p "$d"
  cp "$f" "$d/main.vu"
  if ! VU_MEMO=off $VU build "$d/main.vu" -o "$d/plain" --emit-c "$d/plain.c" > "$d/log" 2>&1; then why="plain build failed: $(head -3 "$d/log")"; fi
  if [ -z "$why" ] && ! eval "$VU build \"$d/main.vu\" $opts -o \"$d/memo\" --emit-c \"$d/memo.c\"" > "$d/log" 2>&1; then why="memo build failed: $(head -3 "$d/log")"; fi
  if [ -z "$why" ] && ! eval "$VU build \"$d/main.vu\" --san $opts -o \"$d/san\"" > "$d/log" 2>&1; then why="sanitizer build failed: $(head -3 "$d/log")"; fi
  if [ -z "$why" ]; then
    (cd "$d" && eval "timeout 120 ./plain $args" > out.plain 2> err.plain); rp=$?
    (cd "$d" && eval "timeout 120 ./memo $args" > out.memo 2> err.memo); rm_=$?
    (cd "$d" && eval "ASAN_OPTIONS=$leaks timeout 300 ./san $args" > out.san 2> err.san); rs=$?
    if ! cmp -s "$d/out.plain" "$d/out.memo" || [ $rp -ne $rm_ ]; then why="the memo build's output differs (exit $rm_ vs $rp): $(diff "$d/out.plain" "$d/out.memo" | head -4 | tr '\n' ' ')"
    elif ! cmp -s "$d/err.plain" "$d/err.memo"; then why="the memo build's stderr differs: $(diff "$d/err.plain" "$d/err.memo" | head -4 | tr '\n' ' ')"
    elif ! cmp -s "$d/out.plain" "$d/out.san" || [ $rp -ne $rs ]; then why="the sanitizer build's output differs (exit $rs vs $rp): $(grep -m1 -A4 'ERROR\|runtime error' "$d/err.san" | tr '\n' ' ' | cut -c1-300)"
    elif grep -q 'ERROR: \|runtime error' "$d/err.san"; then why="sanitizer report: $(grep -m1 -A4 'ERROR: \|runtime error' "$d/err.san" | tr '\n' ' ' | cut -c1-300)"
    fi
  fi
  if [ -z "$why" ]; then
    got=$(grep -o 'fn_[A-Za-z0-9_]*__mb(' "$d/memo.c" | sed 's/^fn_//; s/__mb($//' | sort -u | paste -sd, -)
    [ -z "$got" ] && got=none
    exp=$(echo "$want" | tr ',' '\n' | sort -u | paste -sd, -)
    if [ "$got" != "$exp" ]; then why="cached: $got, expected $exp"; fi
  fi
  if [ -z "$why" ]; then
    names=""; [ "$want" != none ] && names=$(echo "$want" | tr ',' ' ')
    r=$(python3 -I memo_ccheck.py "$d/plain.c" "$d/memo.c" $names 2>&1) || why="C check: $(echo "$r" | head -3 | tr '\n' ' ')"
  fi
  if [ -z "$why" ] && [ "$tsan" = yes ]; then
    if ! eval "CC=clang $VU build \"$d/main.vu\" --tsan $opts -o \"$d/tsan\"" > "$d/log" 2>&1; then
      # (a machine whose clang can't build this program with TSan at all, the options aside: CI's ARM
      # runners for par loops, which need OpenMP's TSan runtime)
      if ! CC=clang $VU build "$d/main.vu" --tsan -o "$d/tsan0" > /dev/null 2>&1; then echo "      (no TSan build of $b here, with or without the options)"
      else why="TSan build failed: $(grep -v '^vu: memo:' "$d/log" | head -3)"; fi
    else
      for i in $(seq "$ROUNDS"); do
        (cd "$d" && eval "TSAN_OPTIONS=suppressions=$supp timeout 300 ./tsan $args" > out.tsan 2> err.tsan); rt=$?
        if [ $rt -ne $rp ] || ! cmp -s "$d/out.plain" "$d/out.tsan" || grep -q "WARNING: ThreadSanitizer" "$d/err.tsan"; then
          why="TSan run $i: exit $rt: $(grep -m1 -A6 'WARNING: ThreadSanitizer' "$d/err.tsan" | tr '\n' ' ' | cut -c1-400)$(head -c 200 "$d/err.tsan")"; break
        fi
      done
    fi
  fi
  if [ -z "$why" ]; then pass=$((pass+1)); echo "ok    $b"; else fail=$((fail+1)); echo "FAIL  $b"; echo "      attack: $attack"; echo "      result: $why"; fi
done
echo "$pass passed, $fail failed (adaptive memoization)"
[ $fail -eq 0 ]
