#!/bin/bash
# The compiler builds itself:
#   1. compiler/vuc builds compiler/vuc.vu (stage 1), stage 1 builds it (stage 2), stage 2 builds it
#      again: the C must equal stage 2's (a fixed point);
#   2. the seed: C built from compiler/vuc_seed.c alone (no Vu compiler at all) builds the same vuc;
#   3. the edge cases in tests/selfhost/ (lexer and parser limits, escapes, C-name collisions...) give the
#      results recorded in tests/selfhost/expected.tsv: the first line of `vu check`, and for programs
#      that compile, a checksum of what `vu run` prints ('-': none).
cd "$(dirname "$0")/.." || exit 1
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
export VU_STD="$PWD/std"
fail=0
# SHARD=I/N (CI's gate): the four checks (the fixed point; the compiler with its loops on threads; the seed
# alone; the edge cases) dealt to the shards. The others start from the installed compiler, which writes
# the seed, which the first check shows is what the source makes.
sh=${SHARD:-1/1}; si=${sh%/*}; sn=${sh#*/}
mine() { [ $((($1 - 1) % sn + 1)) = "$si" ]; }
# (the parts of split builds in a folder of the shard's own: two shards on one machine build the same
# program at once, and one removed the parts the other was about to link)
[ "$sn" = 1 ] || export XDG_CACHE_HOME="$work/cache"
# A pull request (tests/quick.py): the installed compiler was built from the seed. If it writes the seed again from
# the source, the seed is what the source makes, and a fixed point: nothing need be compiled to know it. The
# source must be the parts joined, with the runtime as gen_runtime.vu makes it.
if [ -n "$SUITE_QUICK" ]; then
  cp -r compiler tools "$work/"
  (cd "$work/compiler" && ./vuc run ../tools/gen_runtime.vu >/dev/null) || { echo "FAIL tools/gen_runtime.vu doesn't run"; fail=1; }
  cmp -s compiler/runtime_gen.vu "$work/compiler/runtime_gen.vu" || { echo "FAIL compiler/runtime_gen.vu isn't what compiler/rt/ makes: run compiler/build.sh"; fail=1; }
  (cd compiler && cat $(sed -n 's/^cat \(.*\) > vuc\.vu$/\1/p' build.sh)) | cmp -s - compiler/vuc.vu || { echo "FAIL compiler/vuc.vu isn't its parts joined: run compiler/build.sh"; fail=1; }
  rm -rf "$work/compiler" "$work/tools"
  sn=4 si=4   # (the check of the seed, and the edge cases)
fi
cd compiler   # (built as build.sh does, so the #line paths in the C match the seed's)
# (and with VU_PARMAP_OFF=pm,pr,pf,pp, as build.sh: the seed builds with a plain cc, no -DVU_PAR -pthread)
if mine 1; then
  VU_PARMAP_OFF=pm,pr,pf,pp ./vuc build vuc.vu --debug -o "$work/s1" || exit 1
  VU_MEMO=off VU_PARMAP_OFF=pm,pr,pf,pp "$work/s1" build vuc.vu -o "$work/s2" --emit-c "$work/2.c" || exit 1
  # (the C of optimized builds compared, with no C compiler run for it (CC=true): a --debug build makes no
  # loop copies, so its C isn't an optimized build's)
  VU_MEMO=off VU_PARMAP_OFF=pm,pr,pf,pp CC=true "$work/s2" build vuc.vu -o "$work/s3" --emit-c "$work/3.c" || exit 1
  if cmp -s "$work/2.c" "$work/3.c"; then echo "ok   fixed point ($(wc -l <"$work/2.c") lines of C)"; else echo "FAIL no fixed point"; fail=1; fi
  if ./seed.sh check "$work/2.c" .; then echo "ok   compiler/vuc_seed.c is up to date"; else echo "FAIL compiler/vuc_seed.c is stale: run compiler/build.sh"; fail=1; fi
else
  VU_MEMO=off VU_PARMAP_OFF=pm,pr,pf,pp CC=true ./vuc build vuc.vu -o "$work/s3" --emit-c "$work/2.c" || exit 1
  # (the installed compiler must be the seed's: shard 1 compares the seed with the source, not with it)
  if ./seed.sh check "$work/2.c" .; then echo "ok   the installed compiler writes the seed"; else echo "FAIL the installed compiler doesn't write compiler/vuc_seed.c"; fail=1; fi
  cp vuc "$work/s2"
fi
# the compiler built with its loops on threads (parallel maps, element loops, sums, searches) builds
# the same compiler
if mine 2; then
  ./vuc build vuc.vu -o "$work/sp" || exit 1
  if VU_MEMO=off VU_PARMAP_OFF=pm,pr,pf,pp CC=true timeout 600 "$work/sp" build vuc.vu -o "$work/s5" --emit-c "$work/5.c" >/dev/null 2>&1 && cmp -s "$work/2.c" "$work/5.c"; then echo "ok   the compiler with its loops on threads builds the same compiler"; else echo "FAIL the compiler with its loops on threads doesn't build the same compiler"; fail=1; fi
fi
if mine 3; then
  ${CC:-cc} -std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -O1 vuc_seed.c -o "$work/seed" -lm
  VU_MEMO=off VU_PARMAP_OFF=pm,pr,pf,pp CC=true "$work/seed" build vuc.vu -o "$work/s4" --emit-c "$work/4.c" >/dev/null 2>&1
  if cmp -s "$work/2.c" "$work/4.c"; then echo "ok   the seed alone builds the same compiler"; else echo "FAIL the seed doesn't rebuild the compiler"; fail=1; fi
fi
if ! mine 4; then
  [ $fail -eq 0 ] && echo "PASS" || echo "FAIL"
  exit $fail
fi
pass=0; bad=0
cd ../tests/selfhost
# (and again with every file lexed and parsed in parts, split before every top-level fn and checked
# against the lexer and parser in order: VU_PARSE=split, Round 22P)
for pmode in "" split; do
while IFS=$'\t' read -r f want sum; do
  # (20,000 links: the unoptimized compiler's larger frames run out of stack. The whole gate checks it)
  [ -n "$SUITE_QUICK" ] && [ "$f" = r22_13_chain_20000.vu ] && continue
  got=$(VU_PARSE=$pmode "$work/s2" check "$f" 2>&1 | head -1)
  gsum=-
  [ -z "$got" ] && got=- && gsum=$(VU_PARSE=$pmode "$work/s2" run "$f" 2>&1 | md5sum | cut -c1-12)
  if [ "$got" = "$want" ] && [ "$gsum" = "$sum" ]; then pass=$((pass+1)); else bad=$((bad+1)); echo "FAIL $f${pmode:+ (VU_PARSE=$pmode)}: [$got] $gsum, expected [$want] $sum"; fi
done < expected.tsv
done
echo "     $pass edge cases as expected (twice: VU_PARSE=split), $bad not"
[ $bad -eq 0 ] || fail=1
[ $fail -eq 0 ] && echo "PASS" || echo "FAIL"
exit $fail
