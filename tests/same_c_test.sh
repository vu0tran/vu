#!/bin/bash
# tests/same_c.sh: a key stays the same when nothing changed, and changes with anything the C compiler,
# the program or the machine would see. Prints "N passed, M failed".
cd "$(dirname "$0")" || exit 1
export VU=${VU_REAL:-${VU:-"$PWD/../vu"}}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
export VU_CACHE="$work/store" VU_SAME=record GATE_SYSTEM=test; mkdir -p "$VU_CACHE"
. ./same_c.sh
pass=0; fail=0
is() { if [ "$2" = "$3" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  $1: [$2] [$3]"; fi; }
isnt() { if [ -n "$2" ] && [ "$2" != "$3" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  $1: [$2] [$3]"; fi; }
p="$work/p.vu"
printf 'fn f(x: Int) -> Int:\n  return x * 7\n\nfn main():\n  print("{f(arg(1, 3))}")\n' > "$p"
key() { printf '%s\n' "${C:-\"\$VU\" build $p -o \"\$SAME_DIR/p\" && \"\$SAME_DIR/p\"}" | same_c_key t; }
k=$(key)
isnt "a program has a key" "$k" ""
is "the same twice" "$(key)" "$k"
split="VU_SPLIT=always VU_SPLIT_LINES=2 \"\$VU\" run $p"
s=$(C=$split key); isnt "a split run has a key" "$s" ""; is "the split run's, twice" "$(C=$split key)" "$s"
isnt "other parts" "$(C="VU_SPLIT=always VU_SPLIT_LINES=9000 \"\$VU\" run $p" key)" "$s"
isnt "--debug" "$(C="\"\$VU\" build $p --debug -o \"\$SAME_DIR/p\" && \"\$SAME_DIR/p\"" key)" "$k"
isnt "--malloc" "$(C="\"\$VU\" build $p --malloc -o \"\$SAME_DIR/p\" && \"\$SAME_DIR/p\"" key)" "$k"
isnt "another CPU's build" "$(VU_MARCH=x86-64 key)" "$k"
isnt "another system" "$(GATE_SYSTEM=other; . ./same_c.sh; key)" "$k"
sed -i 's/x \* 7/x * 8/' "$p"; isnt "a number in the program" "$(key)" "$k"; isnt "the split one's" "$(C=$split key)" "$s"
# C glue, and a header it includes: neither is in the C the compiler writes, which names the files
printf 'extern "g.c":\n  fn g(ffi: Ffi) -> Int\n\nfn main(ffi: Ffi):\n  print("{g(ffi)}")\n' > "$p"
printf '#include <stdint.h>\n#include "h.h"\nstatic int64_t g(void) { return H; }\n' > "$work/g.c"; echo '#define H 1' > "$work/h.h"
k=$(key); isnt "glue has a key" "$k" ""; is "glue, twice" "$(key)" "$k"
echo '#define H 2' > "$work/h.h"; isnt "a header the glue includes" "$(key)" "$k"
printf '#include <stdint.h>\n#define F "h.h"\n#include F\nstatic int64_t g(void) { return H; }\n' > "$work/g.c"
is "an include that can't be followed is never the same" "$([ "$(key)" != "$(key)" ] && echo differs)" differs
printf 'fn main():\n  print(1 + "a")\n' > "$p"; is "a program that doesn't compile has none" "$(key)" ""
# a note is taken only for its own test: another program isn't skipped
is "threads: par for" "$(printf 'par for i in 0..2:' > "$work/t.vu"; same_c_threads "$work/t.vu" && echo yes)" yes
echo "$pass passed, $fail failed"; [ $fail -eq 0 ]
