#!/bin/sh
# The memory-latency transformations' targeted tests with their size thresholds moved (vu_tune in
# compiler/rt/runtime.c scales them to the machine's cache), to show that only speed depends on them:
# every test must pass as built (this machine's thresholds), with every threshold forced to 1 (each loop runs its fetching copy from the
# first pass), with the smallest caches vu_tune takes and with the largest (so that nothing in a test
# fetches ahead but x86's inserts). The tests' outputs and panics are the same in all three.
#   tests/run_tune.sh [PATTERN...]   (default: the prefetch, chase, gather, insert and tune tests)
cd "$(dirname "$0")/.." || exit 1
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir -p "$work/t/targeted"
cp tests/run_targeted.sh tests/tsan.supp "$work/t/"
[ $# -gt 0 ] || set -- _prefetch_ _tree_ _chase_ _gather_ _ins_fetch_ _strpf_ _pf_ _tune_
for p in "$@"; do cp tests/targeted/*"$p"*.vu "$work/t/targeted/" 2>/dev/null; done
echo "-- $(ls "$work/t/targeted" | wc -l | tr -d ' ') targeted tests matching: $*"
vu="$PWD/vu"
fail=0
for defs in "" "VU_PF_BYTES=1 VU_IPF_BYTES=1 VU_SPF_BYTES=1 VU_PFS_BYTES=1 VU_PF_KEYS=1 VU_GPF_BYTES=1 VU_GPF_LBYTES=1 VU_CHASE_BYTES=1 VU_CHASE_HOPS=1" \
            "VU_TUNE_L2=1 VU_TUNE_LLC=1" "VU_TUNE_L2=(1ULL<<40) VU_TUNE_LLC=(1ULL<<41)"; do
  r=$(cd "$work/t" && VU_CDEFS="$defs" VU="$vu" ./run_targeted.sh 2>&1)
  echo "$r" | grep -a -A2 '^FAIL'
  echo "[$defs] $(echo "$r" | tail -1)"
  echo "$r" | tail -1 | grep -q ' 0 failed' || fail=1
done
[ $fail -eq 0 ] && echo "TUNE CHECK PASSED" || echo "TUNE CHECK FAILED"
exit $fail
