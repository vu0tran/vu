#!/bin/bash
# The pipeline benchmark: build the Vu and Rust versions, check both print the expected line, and
# report instructions retired (the score: a busy machine barely moves it), wall time and peak memory,
# best of R runs (default 3). Usage: bench/pipeline/run.sh [N] [R]   (VU=path/to/vu to test another compiler)
set -u
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
VU=${VU:-"$root/vu"}
N=${1:-1000000}
R=${2:-3}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT

# expected lines from SPEC.md section 18
case $N in
  1000) want="pipeline N=1000 checksum=337da67ffae0a033" ;;
  1000000) want="pipeline N=1000000 checksum=129e86930f1b427f" ;;
  *) want="" ;;
esac

"$VU" build "$here/vu/pipeline.vu" -o "$work/vu_pipeline" || { echo "FAIL  vu build"; exit 1; }
rust=""
if command -v cargo >/dev/null; then
  (cd "$here/rust" && cargo build --release -q --target-dir "$work/rust") && rust="$work/rust/release/pipeline"
fi

# one run: prints "instructions wall_s peak_mb output"
measure() {
  local out; out=$( { /usr/bin/time -l "$@" > "$work/out" 2> "$work/err"; } 2>&1 )
  if [ "$(uname)" = Darwin ]; then
    local ins wall rss
    ins=$(awk '/instructions retired/ {print $1}' "$work/err")
    wall=$(awk '/ real / {print $1}' "$work/err")
    rss=$(awk '/maximum resident set size/ {printf "%.0f", $1/1048576}' "$work/err")
    echo "$ins $wall $rss $(cat "$work/out")"
  else
    local s e; s=$(date +%s.%N); "$@" > "$work/out"; e=$(date +%s.%N)
    echo "- $(echo "$e - $s" | bc) - $(cat "$work/out")"
  fi
}

status=0
for impl in vu rust; do
  if [ $impl = vu ]; then bin="$work/vu_pipeline"; else bin="$rust"; [ -n "$bin" ] || { echo "rust: skipped (no cargo)"; continue; }; fi
  best_i=""; best_w=""; peak=""; line=""
  for _ in $(seq "$R"); do
    read -r i w m o <<< "$(measure "$bin" "$N")"
    line=$o
    if [ -z "$best_i" ] || [ "$i" -lt "$best_i" ] 2>/dev/null; then best_i=$i; fi
    if [ -z "$best_w" ] || [ "$(echo "$w < $best_w" | bc)" = 1 ]; then best_w=$w; fi
    peak=$m
  done
  ok="ok"
  if [ -n "$want" ] && [ "$line" != "$want" ]; then ok="WRONG ($line)"; status=1; fi
  printf "%-5s instructions %6.2f G   wall %5.2f s   peak %4s MB   %s\n" \
    "$impl" "$(echo "${best_i:-0} / 1000000000" | bc -l)" "$best_w" "$peak" "$ok"
done
echo "(load average: $(uptime | sed 's/.*averages*: //'))"
exit $status
