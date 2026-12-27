#!/bin/bash
# The programs written in Vu that people use (the linters, the type checker, the formatter, vjq, vgrep...),
# built optimized, as their releases are: the C must compile, with gcc and with clang. Nothing else in
# the gate built them that way: on Dec 26 neither vtsc nor vgolint had compiled for three days, over a rule
# whose bad C no targeted test showed. The C compilers only check the C here (-fsyntax-only: seconds, not
# minutes); the C is the one written for no C compiler (CC=true), which both must take.
cd "$(dirname "$0")/.." || exit 1
VU=${VU:-"$PWD/vu"}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
one() {
  local p=$1 n out; n=$(echo "$p" | tr '/.' '__')
  if ! (cd "$(dirname "$p")" && CC=true VU_CACHE= "$VU" build "$(basename "$p")" -o "$work/$n" --emit-c "$work/$n.c") > "$work/$n.err" 2>&1 && [ ! -s "$work/$n.c" ]; then
    echo "FAIL  $p doesn't compile: $(head -3 "$work/$n.err" | tr '\n' ' ' | cut -c1-300)"; return
  fi
  for cc in gcc clang; do
    command -v $cc >/dev/null || { echo "skip  $p with $cc"; continue; }
    out=$($cc -std=gnu11 -fwrapv -w -fsyntax-only -DVU_PAR -pthread -I "$(dirname "$p")" "$work/$n.c" 2>&1 | grep -m2 'error:')
    if [ -z "$out" ]; then echo "ok    $p with $cc"; else echo "FAIL  $p with $cc: $(echo "$out" | tr '\n' ' ' | cut -c1-400)"; fi
  done
}
export -f one; export VU work
# every tool folder's program: a file with a main, listed so that a tool's own probes aren't built
printf '%s\n' golint/main.vu ts/vtsc.vu ts/vlint.vu ts/vuprettier.vu knip/vknip.vu jq/vjq.vu shellcheck/vsc.vu grep/main.vu char/vchar.vu redis/main.vu proto/vuprotoc.vu |
  xargs -P "$(getconf _NPROCESSORS_ONLN)" -n 1 bash -c 'one "$1"' _ > "$work/res"
sort "$work/res"
n=$(grep -c '^ok' "$work/res"); f=$(grep -c '^FAIL' "$work/res"); s=$(grep -c '^skip' "$work/res")
echo "$n passed, $f failed$([ "$s" = 0 ] || echo " ($s skipped: no such C compiler)")"
[ "$f" = 0 ] && [ "$n" -gt 0 ]
