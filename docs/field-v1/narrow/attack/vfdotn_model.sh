#!/bin/bash
# vfdotn_model.sh [CASES]: the runtime's vu_vf_dotn (compiler/rt/runtime.c: sums of products of an
# 8-byte list's elements with those of a list kept at 1 or 2 bytes), taken out of the runtime as it
# is, against a model that multiplies and adds one element at a time. Random lengths (most under 40,
# some to 300), both sizes of the narrow list, unaligned starts, buffers of exactly the elements'
# size, 8-byte values that are small, any 32 bits, the largest that fit, or sometimes past 32 bits
# (INT64_MIN too), and a bound that starts at 0 or not. Checked: the bound it leaves is no less than
# any operand's magnitude and holds no bit past the operands' and 16; and where that bound is within
# 32 bits (the caller's test for using the sum), the sum is the model's.
# Every form this machine can run: its own (m), the portable one (p), and on an ARM Mac with
# Rosetta, or on x86-64, the portable one as x86-64 compiles it without AVX2 (x) and with it (y).
# Under ASan and UBSan at -O2, then plain at -O3.
here="$(cd "$(dirname "$0")" && pwd)"; rt="$here/../../../../compiler/rt/runtime.c"
out=${TMPDIR:-/tmp}/vfdotn_model.$$; mkdir -p "$out"; trap 'rm -rf "$out"' EXIT
python3 -I - "$rt" "$here/vfdotn_model.c" "$out" <<'PY' || exit 1
import sys
rt, model, out = sys.argv[1:4]
s = open(rt).read()
def cut(start):
    k = s.index(start)
    return s[k:s.index("\n}\n", k) + 3]
fn = cut("static inline int64_t vu_vf_product(") + cut("static inline __attribute__((always_inline)) int64_t vu_nat(") + cut("static inline uint64_t vu_vf_dotn(")
t = open(model).read().replace("/*@KERNEL@*/", fn)
open(out + "/m.c", "w").write(t)
mark = "#if defined(__aarch64__) && defined(__clang__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__\n    typedef uint64_t U2"
assert t.count(mark) == 1, "the kernel's machine test has changed: update vfdotn_model.sh"
open(out + "/p.c", "w").write(t.replace(mark, "#if 0\n    typedef uint64_t U2"))
PY
n=${1:-300000}; bad=0
forms="m: p:"
case "$(uname -sm)" in
  "Darwin arm64") arch -x86_64 /usr/bin/true 2>/dev/null && forms="$forms x:-arch,x86_64 y:-arch,x86_64,-mavx2" ;;
  *x86_64) forms="p:-mno-avx"; grep -qw avx2 /proc/cpuinfo 2>/dev/null && forms="$forms y:-mavx2" ;;
esac
for form in $forms; do
  f=${form%%:*}; flags=$(echo "${form#*:}" | tr , ' '); src=m; [ "$f" = p ] && src=p
  ${CC:-cc} $flags -Wall -Wextra -Wno-unused-function -O2 -g -fsanitize=address,undefined -fno-sanitize-recover=all "$out/$src.c" -o "$out/$f.san" || exit 1
  ${CC:-cc} $flags -O3 "$out/$src.c" -o "$out/$f.o3" || exit 1
  echo -n "$f${flags:+ ($flags)}, sanitizers: "; "$out/$f.san" "$n" || bad=1
  echo -n "$f${flags:+ ($flags)}, -O3: "; "$out/$f.o3" $((n * 5)) || bad=1
done
exit $bad
