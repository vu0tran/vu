#!/bin/bash
# spectral-norm's inner loop, built four ways from the same Vu program: as the compiler builds it now
# (the matrix element in double arithmetic, the loop vectorized with its sum kept in order), with the
# element in Int arithmetic, and each of those with clang told not to vectorize in-order Float sums.
cd "$(dirname "$0")/.." || exit 1
if [ "$(uname)" = Darwin ]; then
  echo "processor: $(sysctl -n machdep.cpu.brand_string), $(sysctl -n hw.ncpu) cpus"; real=/usr/bin/clang; pin=""
else
  echo "processor: $(lscpu | grep -m1 'Model name' | sed 's/.*: *//'), $(nproc) cpus"; real=/usr/bin/clang; pin="taskset -c 0"
fi
echo "clang: $($real --version | head -1)"
here=$PWD/snprobe
mk() {  # mk NAME MODE...: a wrapper directory whose "clang" applies the modes
  d=/tmp/w_$1; mkdir -p $d; n=$1; shift
  printf '#!/bin/sh\nexec python3 %s/wrap.py %s -- %s "$@"\n' "$here" "$*" "$real" > $d/clang; chmod +x $d/clang
  CC=$d/clang ../vu build ../examples/spectralnorm.vu -o /tmp/sn_$n || exit 1
}
../vu build ../examples/spectralnorm.vu -o /tmp/sn_now || exit 1
mk int int
mk nsr nsr
mk int_nsr int nsr
mk int_novec int novec
if [ "$(uname)" = Darwin ]; then
  clang -O3 -mcpu=native -fno-vectorize -fno-slp-vectorize sn.c -o /tmp/sn_c_novec -lm
  clang -O3 -mcpu=native sn.c -o /tmp/sn_c -lm
else
  gcc -O3 -march=native -fopenmp sn.c -o /tmp/sn_c -lm
  clang -O3 -mcpu=native -fno-vectorize -fno-slp-vectorize sn.c -o /tmp/sn_c_novec -lm
fi
dis() { if [ "$(uname)" = Darwin ]; then otool -tv "$1"; else objdump -d "$1"; fi; }
for b in now int nsr int_nsr int_novec c c_novec; do
  echo "sn_$b: divisions several at a time $(dis /tmp/sn_$b | grep -cE 'fdivr?[[:space:]]+(z|v)[0-9]|vdivpd'), one at a time $(dis /tmp/sn_$b | grep -cE 'fdiv[[:space:]]+d[0-9]|divsd'), output $(OMP_NUM_THREADS=1 /tmp/sn_$b 500)"
done
rounds="1 2"; [ "$(uname)" = Darwin ] && rounds="1 2 3 4 5 6 7 8"
for round in $rounds; do
  for b in now int nsr int_nsr int_novec c c_novec; do
    OMP_NUM_THREADS=1 VU_THREADS=1 python3 timeit.py "sn_$b x1" $pin /tmp/sn_$b 8000
  done
done
