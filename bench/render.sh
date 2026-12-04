#!/bin/bash
# The path tracer (examples/render.vu) against the same algorithm in C (bench/rd.c, gcc and clang),
# Rust (rd.rs) and Go (rd.go): every image must be the same bytes as Vu's before it's timed (median
# of 5, bench/timeit.py). Run it on a quiet machine.
#   bench/render.sh                  # 512 x 512, 64 paths per pixel, on every core
#   THREADS=1 bench/render.sh 256 64 # one thread
# clang's OpenMP comes from libomp (Homebrew's on macOS, LIBOMP=prefix elsewhere); without it the
# clang build is left out of the threaded run.
cd "$(dirname "$0")" || exit 1
VU=${VU:-../vu}
size=${1:-512}; spp=${2:-64}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
cflags="-O3 -march=native -ffp-contract=off"
[ "$(uname -m)" = arm64 ] && cflags="-O3 -mcpu=native -ffp-contract=off"
GCC=${GCC:-$(command -v gcc-14 || command -v gcc)}
LIBOMP=${LIBOMP:-/opt/homebrew/opt/libomp}
$VU build ../examples/render.vu -o "$work/vu" || exit 1
$GCC $cflags -fopenmp rd.c -o "$work/gcc" -lm || exit 1
if [ -n "$THREADS" ] && [ "$THREADS" = 1 ]; then
  clang $cflags -Wno-unknown-pragmas rd.c -o "$work/clang" -lm || exit 1
elif [ -d "$LIBOMP/include" ]; then
  clang $cflags -Xclang -fopenmp -I"$LIBOMP/include" -L"$LIBOMP/lib" -lomp rd.c -o "$work/clang" 2>/dev/null || exit 1
fi
rustc -C opt-level=3 -C target-cpu=native -C codegen-units=1 rd.rs -o "$work/rs" 2>/dev/null || exit 1
(mkdir -p "$work/gosrc" && cp rd.go "$work/gosrc/main.go" && cd "$work/gosrc" && go mod init rd >/dev/null 2>&1 && go build -o "$work/go" .) || exit 1
if [ -n "$THREADS" ]; then export VU_THREADS=$THREADS OMP_NUM_THREADS=$THREADS GOMAXPROCS=$THREADS
else export GOMAXPROCS=$(getconf _NPROCESSORS_ONLN); fi
want=$("$work/vu" "$size" "$spp" | cksum)
echo "== render $size x $size, $spp paths per pixel, ${THREADS:-every core}"
for l in vu clang gcc rs go; do
  [ -x "$work/$l" ] || continue
  if [ "$("$work/$l" "$size" "$spp" | cksum)" != "$want" ]; then echo "$l: image differs from Vu's"; continue; fi
  python3 timeit.py "$l" "$work/$l" "$size" "$spp"
done
