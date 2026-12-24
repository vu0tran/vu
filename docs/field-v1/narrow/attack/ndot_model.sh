#!/bin/bash
# ndot_model.sh [CASES]: the runtime's vu_ndot (compiler/rt/runtime.c), taken out of the runtime as it
# is, against a model that multiplies and adds one element at a time in 128 bits. Random lengths
# (most under 70, some to 600, some past the kernel's blocks of 2^15 and 2^18 elements, one of 2^20
# bytes whose partial sums would pass 32 bits in a lane without the blocks), both widths
# for each operand, unaligned starts, buffers of exactly the elements' size (so a read past the end
# is ASan's to report), and values that are random, all the smallest, the largest and smallest mixed,
# or small. Every form of the kernel this machine can run: the one for this machine (m), the portable
# one (p: the #else), and on an ARM Mac with Rosetta, or on x86-64, the x86-64 forms without AVX2 (x)
# and with it (y). Under ASan and UBSan at -O2, then plain at -O3.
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
mark2 = "#elif defined(__SSE2__) && (defined(__clang__) || __GNUC__ >= 9)\n"
assert t.count(mark2) == 1, "the kernel's x86-64 test has changed: update ndot_model.sh"
open(out + "/p.c", "w").write(t.replace(mark, "#if 0\n    typedef int8_t B16").replace(mark2, "#elif 0\n"))
PY
n=${1:-300000}; bad=0
forms="m: p:"
case "$(uname -sm)" in
  "Darwin arm64") arch -x86_64 /usr/bin/true 2>/dev/null && forms="$forms x:-arch,x86_64 y:-arch,x86_64,-mavx2" ;;
  *x86_64) forms="$forms x:-mno-avx"; grep -qw avx2 /proc/cpuinfo 2>/dev/null && forms="$forms y:-mavx2" ;;
esac
for form in $forms; do
  f=${form%%:*}; flags=$(echo "${form#*:}" | tr , ' '); src=m; [ "$f" = p ] && src=p
  ${CC:-cc} $flags -Wall -Wextra -O2 -g -fsanitize=address,undefined -fno-sanitize-recover=all "$out/$src.c" -o "$out/$f.san" || exit 1
  ${CC:-cc} $flags -O3 "$out/$src.c" -o "$out/$f.o3" || exit 1
  echo -n "$f${flags:+ ($flags)}, sanitizers: "; "$out/$f.san" "$n" || bad=1
  echo -n "$f${flags:+ ($flags)}, -O3: "; "$out/$f.o3" $((n * 5)) || bad=1
done
exit $bad
