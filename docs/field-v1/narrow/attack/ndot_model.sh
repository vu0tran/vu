#!/bin/bash
# ndot_model.sh [CASES]: the runtime's vu_ndot (compiler/rt/runtime.c), taken out of the runtime as it
# is, against a model that multiplies and adds one element at a time in 128 bits. Random lengths
# (most under 70, some to 600, some past the kernel's blocks of 2^15 and 2^18 elements, one of 2^20
# bytes whose partial sums would pass 32 bits in a lane without the blocks), both widths
# for each operand, unaligned starts, buffers of exactly the elements' size (so a read past the end
# is ASan's to report), and values that are random, all the smallest, the largest and smallest mixed,
# or small. Both of the kernel's forms: the one for this machine, and the portable one (the #else).
# Under ASan and UBSan at -O2, then plain at -O3.
here="$(cd "$(dirname "$0")" && pwd)"; rt="$here/../../../../compiler/rt/runtime.c"
out=${TMPDIR:-/tmp}/ndot_model.$$; mkdir -p "$out"; trap 'rm -rf "$out"' EXIT
python3 -I - "$rt" "$here/ndot_model.c" "$out" <<'PY' || exit 1
import sys
rt, model, out = sys.argv[1:4]
s = open(rt).read()
k = s.index("static inline __attribute__((always_inline)) int64_t vu_nat(")
e = s.index("\n}\n", s.index("static inline int64_t vu_ndot(", k)) + 3
fn = s[k:e]
t = open(model).read().replace("/*@KERNEL@*/", fn)
open(out + "/m.c", "w").write(t)
mark = "#if defined(__aarch64__) && defined(__clang__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__\n    typedef int8_t B16"
assert t.count(mark) == 1, "the kernel's machine test has changed: update ndot_model.sh"
open(out + "/p.c", "w").write(t.replace(mark, "#if 0\n    typedef int8_t B16"))
PY
n=${1:-300000}; bad=0
for f in m p; do
  ${CC:-cc} -O2 -g -fsanitize=address,undefined -fno-sanitize-recover=all "$out/$f.c" -o "$out/$f.san" || exit 1
  ${CC:-cc} -O3 "$out/$f.c" -o "$out/$f.o3" || exit 1
  echo -n "$f, sanitizers: "; "$out/$f.san" "$n" || bad=1
  echo -n "$f, -O3: "; "$out/$f.o3" $((n * 5)) || bad=1
done
exit $bad
