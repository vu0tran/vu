#!/bin/sh
# Rebuilds the compiler, compiler/vuc, from its Vu source after a change to it:
#   1. without a compiler/vuc yet, bootstrap.sh builds one from vuc_seed.c;
#   2. tools/gen_runtime.vu turns the C runtime in rt/ into runtime_gen.vu, and the parts are joined
#      into vuc.vu (Vu has no modules for the compiler's own source yet);
#   3. the current vuc builds vuc.vu (stage 1), stage 1 builds it (stage 2), and stage 2 builds it once
#      more: that C must equal stage 2's (a fixed point). Stage 2 becomes compiler/vuc and its C the new
#      vuc_seed.c.
# A failure leaves the working compiler and the seed as they were.
cd "$(dirname "$0")" || exit 1
[ -x vuc ] || ./bootstrap.sh || exit 1
export VU_STD="$(cd .. && pwd)/std"
# (of the loops that go on threads by themselves, only element loops in the compiler (Round 26A: vu
# check's functions, pcheck): its C must also build with the bootstrap script's serial fallback, without the pool's
# -DVU_PAR -pthread, where an element loop's chunks run in order (rt/runtime.c, "no pool of Vu's own");
# parallel maps, sums, searches and pipelines would need the pool)
export VU_PARMAP_OFF=pm,pr,pf,pp
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
./vuc run ../tools/gen_runtime.vu || exit 1
cat c1_front.vu c2_types.vu c3_expr.vu c3b_calls.vu c4_stmt.vu c4b_soa.vu c4c_tile.vu c4d_scan.vu c4e_keep.vu c5_build.vu c6_pkg.vu c7_fmt.vu c8_report.vu runtime_gen.vu > vuc.vu
# Stage 1 is temporary. Use the quick compiler without debugger symbols, and
# group more functions per object to amortize parsing the compiler's large header.
# Disable the run cache so even a warm build writes the requested stage 1 binary.
VU_RUN_CACHE=off VU_SPLIT_LINES="${VU_SPLIT_LINES:-12000}" \
  ./vuc run -o "$work/s1" vuc.vu version >/dev/null || { echo "FAIL: the current compiler can't build vuc.vu"; exit 1; }
# (VU_PGO=1: stage 2, the installed compiler, profile-guided, trained on checking vuc.vu: it checks
# 16-19% faster, and the build takes about 40 s more (CHANGELOG.md, "vu build --pgo"). A C compiler
# that can't do it gets the plain build. The releases' compiler is built that way.)
pgo=""
[ "${VU_PGO:-0}" = 1 ] && pgo="--pgo"
# (VU_MEMO=off: no functions cached by default, here and in stage 3's build below, whose C must equal this)
VU_MEMO=off "$work/s1" build vuc.vu -o "$work/s2" --emit-c "$work/2.c" ${pgo:+--pgo "check vuc.vu"} \
  || { [ -n "$pgo" ] && echo "build.sh: the profile-guided build failed; building without it" \
       && VU_MEMO=off "$work/s1" build vuc.vu -o "$work/s2" --emit-c "$work/2.c"; } \
  || { echo "FAIL: stage 1 can't build vuc.vu"; exit 1; }
# (stage 3's C only, with no C compiler run (CC=true): an optimized build's, as stage 2's is, since a
# --debug build makes no loop copies)
VU_MEMO=off CC=true "$work/s2" build vuc.vu -o "$work/s3" --emit-c "$work/3.c" || { echo "FAIL: stage 2 can't build vuc.vu"; exit 1; }
if ! cmp -s "$work/2.c" "$work/3.c"; then echo "FAIL: no fixed point (stage 2 and stage 3 make different C)"; exit 1; fi
cp "$work/s2" vuc.new && mv vuc.new vuc
./seed.sh write "$work/2.c" . || exit 1
echo "ok   compiler rebuilt: fixed point, $(wc -l < "$work/2.c") lines of C"
