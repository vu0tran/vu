#!/bin/bash
# Memory that must stay bounded: values made on par worker threads and freed on another thread,
# round after round (tests/memory/*.vu print "ok", or how much resident memory grew). Plain
# release builds: sanitizers hold freed memory in quarantine, so they can't run these.
cd "$(dirname "$0")" || exit 1
VU=${VU:-../vu}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
pass=0; fail=0
# (glibc's mmap threshold fixed at 1 MB: otherwise freed blocks up to 32 MB stay in its heap for reuse
# and count as resident. int_map_spread grew 74 MB on Linux that way, and was within its 50 MB with
# the threshold fixed: memory glibc kept, not memory the program held. These measure Vu's own.)
# (macOS: libmalloc keeps a freed big block's pages resident in its large cache, so a 64 MB buffer
# freed stayed in the process's resident size, as glibc's heap did on Linux. MallocLargeCache=0 turns
# the cache off: a 64 MB block malloc'd, touched and freed brought the resident size from 69 MB to 3.5 MB,
# like glibc's threshold. (The variable isn't in man malloc; MallocSpaceEfficient=1 measured the same
# but changes more.) Resident memory is read with ps there, as memory/memrss.vu says.)
[ "$(uname)" = Darwin ] && export MallocLargeCache=0
for f in memory/*.vu; do
  [ "$f" = memory/memrss.vu ] && continue   # the shared rss_kb, not a test
  out=$($VU build --release "$f" -o "$work/p" 2>&1 && MALLOC_MMAP_THRESHOLD_=1048576 "$work/p" 2>&1)
  if [ "$out" = ok ]; then pass=$((pass+1)); echo "ok    $f"; else fail=$((fail+1)); echo "FAIL  $f: $out"; fi
done
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
