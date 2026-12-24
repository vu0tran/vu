#!/bin/bash
# len_field_run.sh VU OUT: every program with its field named len and named ln, on each input: same output and exit
vu=$1; out=$2; here="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$out"; python3 -I "$here/len_field_gen.py" "$out" || exit 1
cd "$out"; same=0; diff=0
INPUTS=("10 3 4" "-9223372036854775807 3 4" "9223372036854775807 3 4" "4611686018427387904 2 3" "-4611686018427387904 2 3" "72057594037927937 5 2" "-3 1 4" "0 0 0" "3 9223372036854775807 5" "8 8 9" "2 -7 3" "-9223372036854775808 1 1")
for f in *.len.vu; do
  n=${f%.len.vu}
  for k in len ln; do $vu build $n.$k.vu -o $n.$k > $n.$k.build 2>&1 || echo "BUILD FAIL $n.$k: $(head -2 $n.$k.build)"; done
  bad=0
  for i in "${INPUTS[@]}"; do
    a=$(echo "$i" | ./$n.len 2>&1 | sed 's/\.len\.vu/.vu/; s/\.ln\.vu/.vu/'; echo "exit ${PIPESTATUS[1]}")
    b=$(echo "$i" | ./$n.ln 2>&1 | sed 's/\.len\.vu/.vu/; s/\.ln\.vu/.vu/'; echo "exit ${PIPESTATUS[1]}")
    if [ "$a" != "$b" ]; then bad=$((bad+1)); [ $bad = 1 ] && { echo "DIFF  $n  input: $i"; echo "   len: $(echo "$a" | tr '\n' ' ' | cut -c1-110)"; echo "   ln:  $(echo "$b" | tr '\n' ' ' | cut -c1-110)"; }; fi
  done
  if [ $bad = 0 ]; then same=$((same+1)); else diff=$((diff+1)); fi
done
echo "$same same, $diff different"
[ $diff -eq 0 ]
