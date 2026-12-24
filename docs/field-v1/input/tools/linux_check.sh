#!/bin/bash
# The short Linux check for the final commit (not the gate).
set -u
export DEBIAN_FRONTEND=noninteractive
mkdir /src && cd /src && tar -xf -
apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential clang libomp-18-dev libclang-rt-18-dev python3 ca-certificates procps time file > /tmp/install.log 2>&1 || { tail -20 /tmp/install.log; exit 1; }
uname -srm; gcc --version | head -1; nproc
./vu version
compiler/build.sh | tail -1
echo "== regression suite, as shipped"; python3 tests/run_stdin_ints.py | tail -6
echo "== regression suite, --san (ASan, UBSan, LeakSanitizer)"; VU_STDIN_INTS_FLAGS=--san python3 tests/run_stdin_ints.py | tail -6
echo "== regression suite, --san-pool"; VU_STDIN_INTS_FLAGS=--san-pool LSAN_OPTIONS=use_poisoned=1 python3 tests/run_stdin_ints.py | tail -6
echo "== scan suite"; tests/run_scan.sh | tail -1
echo "== gcc -Wall -Wextra on the regression programs' C"
for p in narrow wide before filled twice param tasks library; do
  ./vu build tests/stdin_ints/$p.vu -o /tmp/$p --emit-c /tmp/$p.c >/dev/null 2>&1
  w=$(gcc -std=gnu11 -fwrapv -fopenmp -Wall -Wextra -Wno-unused-parameter -Wno-unused-function -Wno-unused-variable -Wno-unused-but-set-variable -Wno-unknown-pragmas -Wno-infinite-recursion -O2 -c /tmp/$p.c -o /dev/null 2>&1 | grep -c 'warning:\|error:')
  echo "$p: $w warnings"
done
echo "== reads and pauses on Linux (a 2 MB text in 512-byte pieces, then 4096-byte pieces)"
VU_CDEFS="VU_RNAP_STAT" ./vu build tests/stdin_ints/narrow.vu -o /tmp/narrow.stat >/dev/null 2>&1
python3 - <<'PY'
import os, subprocess
d = b"12345 " * 350000
for piece in (512, 4096, 65536):
    p = subprocess.Popen(["/tmp/narrow.stat"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    fd = p.stdin.fileno()
    for i in range(0, len(d), piece):
        v = memoryview(d)[i:i + piece]
        while len(v): v = v[os.write(fd, v):]
    p.stdin.close(); out = p.stdout.read(); err = p.stderr.read(); p.wait()
    print(piece, out.decode().strip(), "|", err.decode().strip())
PY
echo "== related targeted tests (600 s limit, as the baseline gate had)"; VU_TARGETED_TIMEOUT=600 tests/run_quick.sh split presize word stdin narrow fill parse hint 2>&1 | tail -4
echo CHECK DONE
