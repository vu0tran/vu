#!/bin/bash
# index_facts_run.sh OUT: writes the variants into OUT (index_facts_gen.py), builds each with the
# baseline compiler ($BASE_VU) and with this one ($NEW_VU, default this tree's ./vu), runs both on
# the same input and compares what they print, how they end and what the compilers said.
here="$(cd "$(dirname "$0")" && pwd)"; out=${1:?a folder for the programs}; mkdir -p "$out"
base=${BASE_VU:?the baseline compiler (its ./vu)}; new=${NEW_VU:-$here/../../../../vu}
python3 -I "$here/index_facts_gen.py" "$out" || exit 1
cd "$out"; same=0; diff=0
for f in *.vu; do
  n=${f%.vu}
  $base build $f -o $n.base > $n.base.build 2>&1; ./$n.base < in.txt > $n.base.out 2>&1; echo "exit $?" >> $n.base.out
  $new build $f -o $n.new --emit-c $n.c > $n.new.build 2>&1; ./$n.new < in.txt > $n.new.out 2>&1; echo "exit $?" >> $n.new.out
  u=$(grep -c '(int64_t)v_k + v_step' $n.c 2>/dev/null)
  if cmp -s $n.base.out $n.new.out && cmp -s $n.base.build $n.new.build; then same=$((same+1)); printf "same  %-30s proven in %3s places  %s\n" $n "$u" "$(head -1 $n.new.out | cut -c1-70)"; else diff=$((diff+1)); echo "DIFF  $n"; diff $n.base.out $n.new.out | head -4; diff $n.base.build $n.new.build | head -4; fi
done
echo "$same same, $diff different"
[ $diff -eq 0 ]
