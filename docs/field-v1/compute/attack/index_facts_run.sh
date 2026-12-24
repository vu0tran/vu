#!/bin/bash
cd "$(dirname "$0")"; same=0; diff=0
for f in *.vu; do
  n=${f%.vu}
  ${BASE_VU:?the compiler to compare against} build $f -o $n.base > $n.base.build 2>&1; ./$n.base < in.txt > $n.base.out 2>&1; echo "exit $?" >> $n.base.out
  ${NEW_VU:-../../../../vu} build $f -o $n.new --emit-c $n.c > $n.new.build 2>&1; ./$n.new < in.txt > $n.new.out 2>&1; echo "exit $?" >> $n.new.out
  u=$(grep -c '(int64_t)v_k + v_step' $n.c 2>/dev/null)
  if cmp -s $n.base.out $n.new.out && cmp -s $n.base.build $n.new.build; then same=$((same+1)); printf "same  %-30s proven in %3s places  %s\n" $n "$u" "$(head -1 $n.new.out | cut -c1-70)"; else diff=$((diff+1)); echo "DIFF  $n"; diff $n.base.out $n.new.out | head -4; diff $n.base.build $n.new.build | head -4; fi
done
echo "$same same, $diff different"
