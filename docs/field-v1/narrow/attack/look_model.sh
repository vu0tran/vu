#!/bin/bash
# look_model.sh [CASES]: the runtime's look at an [Int] to keep it narrow (vu_nl_span, vu_nl_look and
# vu_nl_look12 in compiler/rt/runtime.c), taken out of the runtime as they are, against a model that
# finds the smallest and largest value by comparing and copies the elements one at a time. Random
# lengths (0 to 200, and around the scan's blocks of 1024 and the narrowing's of 32), values at the
# edges of 1, 2, 4 and 8 bytes with one wider value at a random place, buffers of exactly the list's
# size (a read or write past the end is ASan's to report). Under ASan and UBSan at -O2, then at -O3.
here="$(cd "$(dirname "$0")" && pwd)"; rt="$here/../../../../compiler/rt/runtime.c"
out=${TMPDIR:-/tmp}/look_model.$$; mkdir -p "$out"; trap 'rm -rf "$out"' EXIT
python3 -I - "$rt" "$here/look_model.c" "$out" <<'PY' || exit 1
import sys
rt, model, out = sys.argv[1:4]
s = open(rt).read()
def fn(start):
    k = s.index(start)
    return s[k:s.index("\n}\n", k) + 3]
parts = [fn("static inline unsigned vu_nl_need(int64_t v) {"), fn("static unsigned vu_nl_span(const int64_t *s, int64_t n, unsigned most) {"),
         fn("static unsigned vu_nl_narrow(vu_nl *l, unsigned nw) {"),
         fn("__attribute__((noinline)) VU_ONCE unsigned vu_nl_look(vu_nl *l) {"), fn("__attribute__((noinline)) VU_ONCE unsigned vu_nl_look12(vu_nl *l) {")]
open(out + "/m.c", "w").write(open(model).read().replace("/*@RUNTIME@*/", "\n".join(parts)))
PY
n=${1:-200000}
${CC:-cc} -O2 -g -fsanitize=address,undefined -fno-sanitize-recover=all "$out/m.c" -o "$out/m.san" || exit 1
${CC:-cc} -O3 "$out/m.c" -o "$out/m.o3" || exit 1
bad=0
echo -n "sanitizers: "; "$out/m.san" "$n" || bad=1
echo -n "-O3: "; "$out/m.o3" $((n * 5)) || bad=1
exit $bad
