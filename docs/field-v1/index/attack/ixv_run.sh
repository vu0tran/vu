#!/bin/bash
# ixv_run.sh OUT: every program of ixv_gen.py built by BASE_VU (a compiler without the index values
# pass) and by NEW_VU (the one under test), run on each input: the same output, exit code and panic.
# JOBS programs at a time (default 4). Also counts the programs where the pass ran (vu_ixscan or
# vu_ixrows called in the C of the compiler under test).
out=$1; here="$(cd "$(dirname "$0")" && pwd)"; python3 -I "$here/ixv_gen.py" "$out" || exit 1
export base=${BASE_VU:?the reference compiler} new=${NEW_VU:?the compiler under test}
cd "$out" || exit 1
one() {
  n=$1
  $base build $n.vu -o $n.base > $n.base.build 2>&1 || { echo "BUILD FAIL (base): $(head -3 $n.base.build)" > $n.res; return; }
  $new build $n.vu -o $n.new > $n.new.build 2>&1 || { echo "BUILD FAIL (new): $(head -3 $n.new.build)" > $n.res; return; }
  $new build $n.vu --emit-c $n.c -o $n.tmp > /dev/null 2>&1; rm -f $n.tmp
  used=0; [ "$(grep -c 'vu_ixscan(\|vu_ixrows(' $n.c 2>/dev/null)" -gt 2 ] && used=1
  bad=0; first=""
  while IFS= read -r i; do
    a=$(echo "$i" | ./$n.base 2>&1; echo "exit ${PIPESTATUS[1]}")
    b=$(echo "$i" | ./$n.new 2>&1; echo "exit ${PIPESTATUS[1]}")
    if [ "$a" != "$b" ]; then bad=$((bad+1)); [ $bad = 1 ] && first="input: $(echo "$i" | cut -c1-80) | base: $(echo "$a" | tr '\n' ' ' | cut -c1-120) | new: $(echo "$b" | tr '\n' ' ' | cut -c1-120)"; fi
  done < inputs.txt
  if [ $bad = 0 ]; then echo "same $used" > $n.res; else echo "DIFF on $bad inputs, $first" > $n.res; fi
}
export -f one
rm -f *.res
ls *.vu | sed 's/\.vu$//' | xargs -P ${JOBS:-4} -I{} bash -c 'one {}'
same=$(grep -l "^same" *.res | wc -l); total=$(ls *.vu | wc -l); used=$(grep -l "^same 1" *.res | wc -l)
for r in *.res; do grep -q "^same" $r || echo "${r%.res}: $(cat $r)"; done
echo "$((same)) same, $((total - same)) different ($((used)) where the pass ran)"
[ $same -eq $total ]
