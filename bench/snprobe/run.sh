#!/bin/bash
# spectral-norm on this runner: Vu's C built with and without the vectorizer, the C version built by
# gcc and by clang, and the core's division rate one and two values at a time.
cd "$(dirname "$0")/.." || exit 1
echo "processor: $(lscpu | grep -m1 'Model name' | sed 's/.*: *//'), $(nproc) cpus, max MHz $(lscpu | awk '/max MHz/{print $NF}')"
echo "clang: $(clang --version | head -1)"; echo "gcc: $(gcc --version | head -1)"
echo "clang -mcpu=native is: $(clang -mcpu=native -### -c -x c /dev/null 2>&1 | grep -o '"-target-cpu" "[^"]*"' | head -1)"
echo "gcc -march=native is: $(gcc -march=native -Q --help=target 2>/dev/null | grep -E '^\s+-m(arch|cpu|tune)=' | tr -s ' \t' ' ' | tr '\n' ';')"
mkdir -p /tmp/nv /tmp/il1
printf '#!/bin/sh\nexec /usr/bin/clang "$@" -fno-vectorize -fno-slp-vectorize\n' > /tmp/nv/clang
printf '#!/bin/sh\nexec /usr/bin/clang "$@" -mllvm -force-vector-interleave=1\n' > /tmp/il1/clang
chmod +x /tmp/nv/clang /tmp/il1/clang
which clang
../vu build ../examples/spectralnorm.vu -o /tmp/sn_vu || exit 1
CC=/tmp/nv/clang ../vu build ../examples/spectralnorm.vu -o /tmp/sn_vu_novec || exit 1
CC=/tmp/il1/clang ../vu build ../examples/spectralnorm.vu -o /tmp/sn_vu_il1 || exit 1
gcc -O3 -march=native -fopenmp sn.c -o /tmp/sn_c -lm
clang -O3 -mcpu=native sn.c -o /tmp/sn_c_clang -lm
clang -O3 -mcpu=native -fno-vectorize -fno-slp-vectorize sn.c -o /tmp/sn_c_clang_novec -lm
for b in sn_vu sn_vu_novec sn_vu_il1 sn_c sn_c_clang sn_c_clang_novec; do
  echo "$b: divisions two at a time $(objdump -d /tmp/$b | grep -cE 'fdivr?\s+(z|v)[0-9]'), one at a time $(objdump -d /tmp/$b | grep -cE 'fdiv\s+d[0-9]'), output $(OMP_NUM_THREADS=1 /tmp/$b 500)"
done
for b in sn_vu sn_vu_novec sn_vu_il1 sn_c sn_c_clang sn_c_clang_novec; do
  OMP_NUM_THREADS=1 python3 timeit.py "$b x1" taskset -c 0 /tmp/$b 8000
done
for b in sn_vu sn_vu_novec sn_c; do
  OMP_NUM_THREADS=2 python3 timeit.py "$b x2" taskset -c 0-1 /tmp/$b 8000
done
gcc -O2 -fno-tree-vectorize -DSCALAR snprobe/div.c -o /tmp/div_scalar && gcc -O2 snprobe/div.c -o /tmp/div_neon
echo "scalar: $(objdump -d /tmp/div_scalar | grep -cE 'fdiv\s+d[0-9]') scalar divides in the binary; neon: $(objdump -d /tmp/div_neon | grep -cE 'fdiv\s+v[0-9]') vector divides"
for r in 1 2 3; do echo "one at a time: $(taskset -c 0 /tmp/div_scalar)   two at a time: $(taskset -c 0 /tmp/div_neon)"; done
