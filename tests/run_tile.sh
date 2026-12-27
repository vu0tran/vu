#!/bin/bash
# Loop nests reordered, tiled or run unchecked (compiler/c4c_tile.vu): random programs from
# tile_gen.py, each built as usual and with VU_NO_VERSIONING=1 (no copies of loops, no nests
# reordered), must print the same and stop the same way (message, line, exit status).
#   tests/run_tile.sh [COUNT] [FIRST_SEED]
cd "$(dirname "$0")" || exit 1
VU=${VU:-"$PWD/../vu"}
count=${1:-100}; first=${2:-0}
[ -z "$SUITE_QUICK" ] || count=20   # (a pull request; tests/quick.py)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
python3 tile_gen.py "$first" $((first + count)) "$work" || exit 1
# SHARD=I/N checks every Nth seed from the Ith (the gate runs the suite as N shards side by side)
shard=${SHARD:-1/1}; si=${shard%/*}; sn=${shard#*/}
pass=0; fail=0
for s in $(seq "$first" $((first + count - 1))); do
  [ $(( (s - first) % sn + 1 )) -eq "$si" ] || continue
  f="t$s.vu"
  if ! (cd "$work" && "$VU" build "$f" -o "$work/v" >"$work/err" 2>&1) || ! (cd "$work" && VU_NO_VERSIONING=1 "$VU" build "$f" -o "$work/n" >>"$work/err" 2>&1); then
    fail=$((fail+1)); echo "FAIL  seed $s doesn't build: $(head -3 "$work/err")"; continue
  fi
  a=$(cd "$work" && timeout 30 ./v 2>&1; echo "exit $?")
  b=$(cd "$work" && timeout 30 ./n 2>&1; echo "exit $?")
  if [ "$a" == "$b" ]; then pass=$((pass+1))
  else fail=$((fail+1)); echo "FAIL  seed $s"; echo "      tiled: $(echo "$a" | tr '\n' ' ' | cut -c1-300)"; echo "      plain: $(echo "$b" | tr '\n' ' ' | cut -c1-300)"; fi
done
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
