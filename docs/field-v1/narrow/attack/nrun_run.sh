#!/bin/bash
# nrun_run.sh OUT: every program of nrun_gen.py built by BASE_VU (a reference compiler) and by NEW_VU
# (the one under test), the latter twice: as it is, and with lists looked at for narrowing from 16
# elements on instead of 2^20 (VU_CDEFS=VU_NL_MIN=16), so that the inputs, all smaller than that,
# reach the loops' copies for 1, 2 and 4 bytes. Each is run on every input, the new ones on four
# threads and on one: the same output, exit code and panic all five times. JOBS programs at a time
# (default 4). Also counts the programs whose C, from the compiler under test, calls vu_ndot, and
# vu_vf_dotn.
out=$1; here="$(cd "$(dirname "$0")" && pwd)"; python3 -I "$here/nrun_gen.py" "$out" || exit 1
export base=${BASE_VU:?the reference compiler} new=${NEW_VU:?the compiler under test}
cd "$out" || exit 1
one() {
  n=$1
  $base build $n.vu -o $n.base > $n.base.build 2>&1 || { echo "BUILD FAIL (base): $(head -3 $n.base.build)" > $n.res; return; }
  $new build $n.vu -o $n.new > $n.new.build 2>&1 || { echo "BUILD FAIL (new): $(head -3 $n.new.build)" > $n.res; return; }
  VU_CDEFS=VU_NL_MIN=16 $new build $n.vu -o $n.low > $n.low.build 2>&1 || { echo "BUILD FAIL (new, low): $(head -3 $n.low.build)" > $n.res; return; }
  $new build $n.vu --emit-c $n.c -o $n.tmp > /dev/null 2>&1; rm -f $n.tmp
  used=0; [ "$(grep -c 'vu_ndot(' $n.c 2>/dev/null)" -gt 1 ] && used=1
  usedn=0; [ "$(grep -c 'vu_vf_dotn(' $n.c 2>/dev/null)" -gt 1 ] && usedn=1
  bad=0; first=""
  while IFS= read -r i; do
    a=$(echo "$i" | VU_THREADS=4 ./$n.base 2>&1; echo "exit ${PIPESTATUS[1]}")
    b=$(echo "$i" | VU_THREADS=4 ./$n.new 2>&1; echo "exit ${PIPESTATUS[1]}")
    c=$(echo "$i" | VU_THREADS=1 ./$n.new 2>&1; echo "exit ${PIPESTATUS[1]}")
    d=$(echo "$i" | VU_THREADS=4 ./$n.low 2>&1; echo "exit ${PIPESTATUS[1]}")
    e=$(echo "$i" | VU_THREADS=1 ./$n.low 2>&1; echo "exit ${PIPESTATUS[1]}")
    if [ "$a" != "$b" ] || [ "$a" != "$c" ] || [ "$a" != "$d" ] || [ "$a" != "$e" ]; then bad=$((bad+1)); [ $bad = 1 ] && first="input: $(echo "$i" | cut -c1-80) | base: $(echo "$a" | tr '\n' ' ' | cut -c1-120) | new: $(echo "$b" | tr '\n' ' ' | cut -c1-120) | new, one thread: $(echo "$c" | tr '\n' ' ' | cut -c1-120) | low: $(echo "$d" | tr '\n' ' ' | cut -c1-120) | low, one thread: $(echo "$e" | tr '\n' ' ' | cut -c1-120)"; fi
  done < inputs.txt
  if [ $bad = 0 ]; then echo "same $used $usedn" > $n.res; else echo "DIFF on $bad inputs, $first" > $n.res; fi
}
export -f one
rm -f *.res
ls *.vu | sed 's/\.vu$//' | xargs -P ${JOBS:-4} -I{} bash -c 'one {}'
same=$(grep -l "^same" *.res | wc -l); total=$(ls *.vu | wc -l); used=$(grep -l "^same 1" *.res | wc -l); usedn=$(grep -l "^same . 1" *.res | wc -l)
for r in *.res; do grep -q "^same" $r || echo "${r%.res}: $(cat $r)"; done
echo "$((same)) same, $((total - same)) different ($((used)) whose C calls vu_ndot, $((usedn)) vu_vf_dotn)"
[ $same -eq $total ]
