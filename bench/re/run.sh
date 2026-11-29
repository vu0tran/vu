#!/bin/sh
# std/re's finditer on the patterns in pats.txt over 4 MB of log-like text (gen.py, seed 7), against
# Python's re (in-process: finditer only) and, for the first three, hand-written C (staged.c, from the
# idea-stage-regex probe). Prints the matches (count, total length; all must agree), instructions
# retired (macOS /usr/bin/time -l, one run) and the best of 10 wall times of the whole process.
#   bench/re/run.sh                  # BASE=path/to/an/older/bench binary adds its column
cd "$(dirname "$0")" || exit 1
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
python3 gen.py "$work/text.txt"
../../vu build bench.vu -o "$work/bench" > /dev/null || exit 1
cc -O2 -o "$work/staged" staged.c || exit 1
t="$work/text.txt"
ins() { /usr/bin/time -l "$@" 2>&1 >/dev/null | awk '/instructions retired/ {print $1}'; }
wall() { python3 -c '
import subprocess, sys, time
b = 1e9
for _ in range(10):
    s = time.perf_counter(); subprocess.run(sys.argv[1:], stdout=subprocess.DEVNULL); b = min(b, time.perf_counter() - s)
print(f"{b * 1000:.1f}ms")' "$@"; }
echo "C floor (read the file): $(ins "$work/staged" "$t" 0) instructions"
while IFS= read -r p; do
  o=$("$work/bench" "$t" "$p"); py=$(python3 refp.py "$t" "$p")
  ok=agree; [ "$o" = "$(echo "$py" | head -1)" ] || ok="DIFFER: python $py"
  line="$p | $o | vu $(ins "$work/bench" "$t" "$p") $(wall "$work/bench" "$t" "$p")"
  [ -n "$BASE" ] && line="$line | base $(ins "$BASE" "$t" "$p") $(wall "$BASE" "$t" "$p")"
  n=""
  case "$p" in '\w+@\w+\.com') n=1 ;; 'ERROR [a-z]+') n=2 ;; '[0-9]+ ms') n=3 ;; esac
  [ -n "$n" ] && line="$line | C $(ins "$work/staged" "$t" $n) $(wall "$work/staged" "$t" $n)"
  echo "$line | python $(python3 refp.py "$t" "$p" --time) | $ok"
done < pats.txt
