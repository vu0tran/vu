#!/bin/bash
# Adaptive memoization on recursive functions with overlapping subproblems (memo.vu): Vu as written,
# Vu built with --memo-train (trained on smaller inputs than the ones measured), Rust as written
# (memo.rs) and Rust with a hand-written HashMap memo (memo_hand.rs). Each binary's output is checked
# against plain Vu's; each is run ROUNDS times (default 5), alternating; prints the median wall time
# and, on macOS, the instructions retired (/usr/bin/time -l) of the median run.
#   bench/memo/run.sh                 every kernel at its default size
#   bench/memo/run.sh KERNEL SIZE     one
cd "$(dirname "$0")" || exit 1
VU=${VU:-../../vu}
ROUNDS=${ROUNDS:-5}
mkdir -p out
rflags="-C opt-level=3 -C target-cpu=native -C codegen-units=1"
$VU build memo.vu -o out/memo_vu || exit 1
# (training: one run of each kernel, smaller than below)
$VU build memo.vu --memo-train "1 300" --memo-train "2 18" --memo-train "3 50" --memo-train "4 5" \
  --memo-save out/memo.profile -o out/memo_vumemo 2> out/memo.decisions || { cat out/memo.decisions; exit 1; }
cat out/memo.decisions
rustc $rflags --edition 2021 memo.rs -o out/memo_rs || exit 1
rustc $rflags --edition 2021 memo_hand.rs -o out/memo_hand_rs || exit 1
bins=(memo_vu memo_vumemo memo_rs memo_hand_rs)
if [ $# -ge 2 ]; then sets=("$1 $2"); else sets=("1 4000" "2 26" "3 90" "4 500"); fi
for set in "${sets[@]}"; do
  # shellcheck disable=SC2086
  want=$(out/memo_vu $set)
  for b in "${bins[@]}"; do
    # shellcheck disable=SC2086
    got=$(out/$b $set)
    [ "$got" = "$want" ] || { echo "$b: output differs on $set: '$got' vs '$want'"; exit 1; }
  done
  echo "== kernel/size $set (output $want)"
  for b in "${bins[@]}"; do : > "out/$b.times"; done
  for r in $(seq "$ROUNDS"); do
    for b in "${bins[@]}"; do
      if [ "$(uname)" = Darwin ]; then
        # shellcheck disable=SC2086
        /usr/bin/time -l "out/$b" $set 2>&1 >/dev/null | awk '/real/ {r=$1} /instructions retired/ {i=$1} END {print r, i}' >> "out/$b.times"
      else
        s=$(date +%s.%N); out/$b $set > /dev/null; e=$(date +%s.%N)
        echo "$(echo "$e - $s" | bc) 0" >> "out/$b.times"
      fi
    done
  done
  for b in "${bins[@]}"; do
    sort -n "out/$b.times" | awk -v b="$b" '{t[NR]=$1; n[NR]=$2} END {m=int((NR+1)/2); printf "  %-14s %8.3f s  %15s instructions\n", b, t[m], n[m]}'
  done
done
