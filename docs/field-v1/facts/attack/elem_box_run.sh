#!/bin/bash
# elem_box_run.sh OUT: every program of elem_box_gen.py built by BASE_VU (a compiler without the
# element proofs) and by NEW_VU (the one under test), run on each input: the same output, exit code
# and panic. JOBS programs at a time (default 4).
out=$1; here="$(cd "$(dirname "$0")" && pwd)"; python3 -I "$here/elem_box_gen.py" "$out" || exit 1
export base=${BASE_VU:?the reference compiler} new=${NEW_VU:?the compiler under test}
cd "$out" || exit 1
one() {
  n=$1
  $base build $n.vu -o $n.base --emit-c $n.base.c > $n.base.build 2>&1 || { echo "BUILD FAIL (base): $(head -3 $n.base.build)" > $n.res; return; }
  $new build $n.vu -o $n.new --emit-c $n.new.c > $n.new.build 2>&1 || { echo "BUILD FAIL (new): $(head -3 $n.new.build)" > $n.res; return; }
  bad=0; first=""
  while IFS= read -r i; do
    a=$(echo "$i" | ./$n.base 2>&1; echo "exit ${PIPESTATUS[1]}")
    b=$(echo "$i" | ./$n.new 2>&1; echo "exit ${PIPESTATUS[1]}")
    if [ "$a" != "$b" ]; then bad=$((bad+1)); [ $bad = 1 ] && first="input: $i | base: $(echo "$a" | tr '\n' ' ' | cut -c1-120) | new: $(echo "$b" | tr '\n' ' ' | cut -c1-120)"; fi
  done < inputs.txt
  ops() { awk '/fn_main\(vu_cap v_os\) \{/{p=1} p' $1 | grep -o "vu_add(\|vu_sub(\|vu_mul(\|vu_neg(\|vu_iabs(\|vu_shl(" | wc -l; }
  fewer=0; [ $(ops $n.new.c) -lt $(ops $n.base.c) ] && fewer=1
  if [ $bad = 0 ]; then echo "same $fewer" > $n.res; else echo "DIFF on $bad inputs, $first" > $n.res; fi
}
export -f one
rm -f *.res
ls *.vu | sed 's/\.vu$//' | xargs -P ${JOBS:-4} -I{} bash -c 'one {}'
same=$(grep -l "^same" *.res | wc -l); total=$(ls *.vu | wc -l); fewer=$(grep -l "^same 1" *.res | wc -l)
for r in *.res; do grep -q "^same" $r || echo "${r%.res}: $(cat $r)"; done
echo "$((same)) same, $((total - same)) different ($((fewer)) with fewer checked operations in main than the reference compiler's)"
[ $same -eq $total ]
