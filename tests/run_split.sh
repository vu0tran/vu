#!/bin/bash
# Split builds (vu run and --debug of big programs compile the functions in parts, in parallel, and
# keep each part's object file): every targeted test that runs (expect: output or panic), and every
# example, built split into 2 to 40 parts (VU_SPLIT=always) and as one C file (VU_SPLIT=off), must
# print the same, exit the same way and say the same on stderr. Then: no part holds its own copy of
# the runtime's state (writable data that isn't in part 0), a rebuild after an edit compiles only
# the part that changed, and the parts folder stays bounded. And build's queue in parts gives the C
# it gives in order (run_pbuild.py).
# SPLIT_PART=programs or checks: only the programs (and run_pbuild.py), or only the blocks of checks
# (run_split_checks.sh), as the gate runs them: the blocks take minutes each and don't get shorter when
# the programs needn't run again, so dealt together they made some shards many times longer than others.
cd "$(dirname "$0")"
VU=${VU:-"$PWD/../vu"}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
export XDG_CACHE_HOME="$work/cache" VU_RUN_CACHE=off
# The gate's store of built binaries (VU_CACHE) is for the programs built whole, only: its key is the C
# and the C compiler's options, which are the same however a program is split. Given to the split builds,
# it would hand them the whole build's binary (or an earlier compiler's split one), and this would
# compare a program with itself.
export WHOLE_STORE=${VU_CACHE-}
. ./same_c.sh   # (a program built as in a run that passed needn't run again, with VU_SAME)
unset VU_CACHE
pass=0; fail=0
now() { python3 -c 'import time; print(time.time())'; }
since() { python3 -c "import time; print('%.2f' % (time.time() - $1))"; }
edit() {  # file, old line, new line: the first line that is exactly old becomes new
  python3 - "$@" <<'PY'
import sys
p, old, new = sys.argv[1:]
ls = open(p).read().split("\n")
ls[ls.index(old)] = new
open(p, "w").write("\n".join(ls))
PY
  # (an edit that finds nothing fails: the rebuilds after it would measure nothing)
  check "edit: the line to change is there: ${2%%(*}" $? "not found in $1"
}
check() {  # name, condition result (0 = ok), detail
  if [ "$2" -eq 0 ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  $1: $3"; fi
}
one() {  # a program: the same with and without splitting
  f=$1; d="$2/$(basename "$f" .vu)"; mkdir -p "$d"
  args=$(sed -n '3s/^# args: //p' "$f")
  key=""
  if [ -n "$SAME_STORE" ] && ! same_c_threads "$f"; then
    key=$(printf '%s\n' "VU_SPLIT=off \"\$VU\" run $RUNOPT $f" "VU_SPLIT=always VU_SPLIT_LINES=$SPLIT_LINES \"\$VU\" run $RUNOPT $f" | same_c_key split "$args" "$(cat "$f")")
    [ "$VU_SAME" = 1 ] && [ -n "$key" ] && [ -f "$SAME_STORE/$key" ] && { touch "$SAME_STORE/$key"; echo "ok (as before)"; return; }
  fi
  # (RUNOPT=--release: optimized builds, whose parts get copies of the small functions they call,
  # SPLIT_LINES: VU_SPLIT_LINES for the split one)
  (cd "$d" && VU_CACHE=$WHOLE_STORE VU_SPLIT=off timeout 120 "$VU" run $RUNOPT "$OLDPWD/$f" $args > off.out 2> off.err; echo $? > off.rc)
  (cd "$d" && VU_SPLIT=always VU_SPLIT_LINES=$SPLIT_LINES timeout 120 "$VU" run $RUNOPT "$OLDPWD/$f" $args > on.out 2> on.err; echo $? > on.rc)
  # (where a stack overflow happens depends on the frames' sizes, which differ: only its first line)
  same_err=1; cmp -s "$d/off.err" "$d/on.err" && same_err=0
  if head -1 "$d/off.err" | grep -q "stack overflow"; then [ "$(head -1 "$d/off.err")" = "$(head -1 "$d/on.err")" ] && same_err=0; fi
  # (which iteration of a par loop fails first depends on the threads: its first line without numbers)
  # (which iteration of a par loop or which task fails first depends on the threads: for a panic on
  # several threads, the exit code and the first line without numbers, and not what was printed first)
  multi=1; grep -q "par for\|spawn" "$f" && multi=0
  if [ $multi -eq 0 ] && head -1 "$d/off.err" | grep -q "^panic"; then
    [ "$(head -1 "$d/off.err" | tr -d 0-9)" = "$(head -1 "$d/on.err" | tr -d 0-9)" ] && same_err=0
    cp "$d/off.out" "$d/on.out"
  fi
  # (when the two sides' stderr differ, both's first 200 bytes on the FAIL line, which is the line the
  # suite reports: a failure seen once, as 1348's in the 40-line parts, shows its text in CI's log)
  errs=""
  [ $same_err -ne 0 ] && errs=" // off.err: $(head -c 200 "$d/off.err" | tr '\n' ' ') // on.err: $(head -c 200 "$d/on.err" | tr '\n' ' ')"
  if cmp -s "$d/off.out" "$d/on.out" && cmp -s "$d/off.rc" "$d/on.rc" && [ $same_err -eq 0 ]; then echo ok; [ -z "$key" ] || : > "$SAME_STORE/$key"; else echo "FAIL $f rc $(cat "$d/off.rc")/$(cat "$d/on.rc"): $(head -c 300 "$d/off.out" | tr '\n' ' ') // $(head -c 300 "$d/on.out" | tr '\n' ' ') // $(head -2 "$d/on.err" | tr '\n' ' ')$errs"; fi
}
export -f one; export VU RUNOPT SPLIT_LINES
# SHARD=I/N (CI runs the suite as N jobs): every Nth program from the Ith, and every Nth of the checks
# after the programs (the chk_* blocks below)
shard=${SHARD:-1/1}; si=${shard%/*}; sn=${shard#*/}
allprogs=$(grep -l -E '^# expect: (output|panic) ' targeted/${ONLY:-*}.vu; ls ../examples/*.vu)
[ "${SPLIT_PART:-}" = checks ] && allprogs=""
# (the blocks of checks after the programs: see chk_* below)
blocks="chk_compiler_opt chk_compiler_debug chk_edit_copy chk_memo_pch chk_golint chk_ffi chk_static_state chk_examples_opt chk_busy chk_edit_header"
[ "${SPLIT_PART:-}" = programs ] && blocks=""
# by measured time when tests/shard_times has the suite's (shard.py: the programs and the blocks dealt
# together, the blocks being most of shard 1's time before), else every Nth of each
times=run_split.sh; [ "${SPLIT_PART:-}" = checks ] && times=run_split_checks.sh
if [ "$sn" != 1 ] && picked=$(printf '%s\n' $allprogs $blocks | python3 shard.py "$times" "$si" "$sn" 2>/dev/null); then
  progs=$(printf '%s\n' $picked | grep -v '^chk_')
  mine=$(printf '%s\n' $picked | grep '^chk_')
else
  progs=$(printf '%s\n' $allprogs | awk -v i="$si" -v n="$sn" '(NR - 1) % n + 1 == i')
  mine=$(printf '%s\n' $blocks | awk -v i="$si" -v n="$sn" '(NR - 1) % n + 1 == i')
fi
# SPLIT_LIST=1: what this shard runs, and stop
if [ -n "$SPLIT_LIST" ]; then
  echo "shard $si/$sn: $(printf '%s\n' $progs | grep -c .) programs; checks: $(echo $mine)"; exit 0
fi
if [ "${SPLIT_PART:-}" != checks ]; then
# (programs that need input, a network or timing aren't in the targeted tests' output kind)
# (VU_SHARD_LOG=DIR: each program's and block's seconds into DIR/run_split.sh.tsv, for tests/shard_times)
# (the program is the script's last argument, not put into its text with -I{}: BSD xargs refuses a
# command over 255 bytes after the replacement, so on macOS this checked no program at all)
res=$(printf '%s\n' $progs | xargs -P "$(getconf _NPROCESSORS_ONLN)" -n 1 bash -c 's0=$(date +%s.%N); one "$2" "$1"; [ -z "$VU_SHARD_LOG" ] || printf "%s\t%s\n" "$2" "$(awk -v a="$s0" -v b="$(date +%s.%N)" "BEGIN{printf \"%.2f\", b - a}")" >> "$VU_SHARD_LOG/run_split.sh.tsv"' _ "$work/runs")
n=$(echo "$res" | grep -c '^ok')
bad=$(echo "$res" | grep '^FAIL')
[ -z "$bad" ]; check "every program prints the same split and whole ($n programs)" $? "$(echo "$bad" | head -20)"
echo "split and whole the same: $n programs, $(echo "$res" | grep -c 'as before') of them built as in a run that passed"
# optimized, in parts of 40 lines, where a part gets copies of the small functions of other parts it
# calls (split_link): the tests written for that (3000-3049 and *_splitlink_*) and every 25th of the others
if [ -z "$RUNOPT" ] && [ -z "$ONLY" ]; then
  oprogs=$(grep -l -E '^# expect: (output|panic) ' targeted/*.vu | awk -F/ '$2 ~ /^30[0-4][0-9]_/ || $2 ~ /_splitlink_/ || NR % 25 == 0' | awk -v i="$si" -v n="$sn" '(NR - 1) % n + 1 == i')
  res=$(printf '%s\n' $oprogs | RUNOPT=--release SPLIT_LINES=40 xargs -P "$(getconf _NPROCESSORS_ONLN)" -n 1 bash -c 'one "$2" "$1"' _ "$work/oruns")
  n=$(echo "$res" | grep -c '^ok')
  bad=$(echo "$res" | grep '^FAIL')
  [ -z "$bad" ] && [ "$n" -ge $((40 / sn)) ]; check "optimized programs in parts of 40 lines print the same split and whole ($n programs)" $? "$(echo "$bad" | head -20)"
fi

# build's queue in parts (pbuild): the C the same as in order, for every program (run_pbuild.py)
pb=$(SHARD=$shard python3 run_pbuild.py 2>&1)   # (its share of the programs, in every shard)
echo "$pb" | grep '^FAIL'
# (a last line that isn't the count, as from a crash, is a failure)
if last=$(echo "$pb" | tail -1 | grep -E '^[0-9]+ passed, [0-9]+ failed$'); then
  set -- $(echo "$last" | grep -oE '[0-9]+' | tr '\n' ' ')
  pass=$((pass + $1)); fail=$((fail + $2))
else
  fail=$((fail + 1)); echo "FAIL  run_pbuild.py didn't finish: $(echo "$pb" | tail -3 | tr '\n' ' ')"
fi
fi
# The checks below don't run per program: each is a block, and the blocks are dealt to the shards
# (the k-th in $blocks to shard (k-1) mod N + 1), so every block runs once across the N shards and no
# shard carries them all (bodies not indented: some edits below hold lines of Vu). The order deals the
# slowest ones to different shards: the optimized compiler, the debug one, the edited copy.
installed_c() {  # the C the installed compiler writes for its own source ($work/b.c), made once
  [ -s "$work/b.c" ] || "$VU" build "$src" --emit-c "$work/b.c" -o "$work/vuc3" >/dev/null 2>&1
}
src="$PWD/../compiler/vuc.vu"

# programs calling C, split and whole
chk_ffi() {
# programs that call C (extern blocks), in parts of 40 lines: the glue is in part 0 only, with the
# functions that call it, so its own state (a count of live handles, kept by two modules) is the
# same split
nf=0; badf=""
for m in ffi/*/main.vu; do
  want=$(sed -n '2s/^# expect: output //p' "$m"); [ -n "$want" ] || continue
  # (libvips only where it's installed, as run_ffi.py does)
  case "$m" in *vips*) pkg-config --exists vips || continue;; esac
  d=$(dirname "$m")
  o1=$(cd "$d" && VU_CACHE=$WHOLE_STORE VU_SPLIT=off timeout 120 "$VU" run main.vu 2>&1); o2=$(cd "$d" && VU_SPLIT=always VU_SPLIT_LINES=40 timeout 120 "$VU" run main.vu 2>&1)
  # (two of them print whether the program keeps x28 (VU_FTL_X28, macOS on arm64) before what it computes.
  # That choice rightly differs: 102's split build can't keep it, and 106's instruction that clears x28 is
  # only in optimized code, which a split vu run isn't. Only that digit is left out, on all three sides;
  # run_ffi.py checks the choice itself)
  nomode=""
  case "$m" in */102_x28_split_value/*) nomode='1s/^[01] /- /';; */106_x28_inline_branch/*) nomode='1s/^mode [01] /mode - /';; esac
  c1=$(printf '%s\n' "$o1" | sed "$nomode"); c2=$(printf '%s\n' "$o2" | sed "$nomode"); cw=$(printf '%s\n' "$want" | sed "$nomode")
  if [ "$c1" = "$c2" ] && [ "$c2" = "$cw" ]; then nf=$((nf+1)); else badf="$badf $m: [$o1] [$o2]"; fi
done
[ -z "$badf" ] && [ $nf -ge 10 ]; check "programs calling C print the same split and whole ($nf programs)" $? "$badf"
}

# the compiler built split (debug): no duplicated state, the same C
chk_compiler_debug() {
# a big program: the compiler's own source
src="$PWD/../compiler/vuc.vu"
rm -rf "$XDG_CACHE_HOME"
s=$(now); VU_SPLIT=always "$VU" build --debug "$src" -o "$work/vuc1" 2>"$work/e1"; rc=$?; t1=$(since $s)
slot=$(ls -d "$XDG_CACHE_HOME"/vu/parts/*/ | head -1)
nparts=$(ls "$slot" | grep -c '\.o$')
[ $rc -eq 0 ] && [ "$nparts" -ge 10 ]; check "the compiler builds split ($nparts parts, $t1 s)" $? "rc=$rc $(head -5 "$work/e1")"
# writable data defined in more than one part (state each part would have its own copy of; on
# macOS, constants show as s, so only b and d count; ltmpN are clang's local section labels there.
# Read-only all the same: vu_file_names, a const table of pointers, which Linux puts in
# .data.rel.ro (d), the vu_m_* math function pointers, set to the C library's and never written, and const
# lists (C_ pointer, VC_ header, VCd_ elements): `static ... const` in every part so they fold where read;
# lists of Str hold pointers, so Linux puts them in .data.rel.ro too, and a write to one wouldn't compile)
dup=$(for o in "$slot"/*.o; do nm "$o" 2>/dev/null | awk '$2 ~ /^[bdBD]$/ {print $3}' | sed 's/^_//; s/\.[0-9]*$//' | sort -u; done | grep -v -E '^(altstack|vu_guard_init\.altstack|__compound_literal|ltmp[0-9]+|vu_file_names|vu_m_[a-z0-9]+|(C|VC|VCd)_[A-Za-z0-9_]+)$' | sort | uniq -d)
[ -z "$dup" ]; check "no part has its own copy of the runtime's state" $? "$(echo "$dup" | head -20 | tr '\n' ' ')"
installed_c
"$work/vuc1" build "$src" --emit-c "$work/a.c" -o "$work/vuc2" >/dev/null 2>&1
cmp -s "$work/a.c" "$work/b.c"; check "the split-built compiler writes the same C as the installed one" $? "$(diff "$work/a.c" "$work/b.c" | head -5)"
}

# vgolint built split: no duplicated state
chk_golint() {
# and of the runtime the compiler doesn't use: Memo, tasks and channels (vgolint has them all). Memo's
# lock was once static, so each part had its own: two threads grew one Memo's table at once.
rm -rf "$XDG_CACHE_HOME"/vu/parts
VU_SPLIT=always "$VU" build --debug "$PWD/../golint/main.vu" -o "$work/vgl" 2>"$work/eg"; rc=$?
gslot=$(ls -d "$XDG_CACHE_HOME"/vu/parts/*/ | head -1)
gdup=$(for o in "$gslot"/*.o; do nm "$o" 2>/dev/null | awk '$2 ~ /^[bdBD]$/ {print $3}' | sed 's/^_//; s/\.[0-9]*$//' | sort -u; done | grep -v -E '^(altstack|vu_guard_init\.altstack|__compound_literal|ltmp[0-9]+|vu_file_names|vu_m_[a-z0-9]+|(C|VC|VCd)_[A-Za-z0-9_]+)$' | sort | uniq -d)
[ $rc -eq 0 ] && [ -z "$gdup" ] && nm "$gslot"/*.o 2>/dev/null | grep -q 'vu_memo_lock'; check "no part of vgolint has its own copy of the runtime's state (Memo, tasks, channels)" $? "rc=$rc $(head -3 "$work/eg") $(echo "$gdup" | tr '\n' ' ')"
}

# split_state.py on the header the parts include
chk_static_state() {
# and in the source: a static that isn't const in the header every part includes (the runtime, the
# templates, glue headers, tried copies), where nm can miss one (a part that only stores to its copy
# drops the store and the copy). ts/ctab.h's ct_slack_n was such a static: 0 for every part reading it.
# (split_state.py lists them, as clang parses the header for a part; each allowed one has its reason)
sbad=""; ns=0
for p in ../compiler/vuc.vu ../golint/main.vu ../ts/vtsc.vu ../ts/ctab_stress.vu ffi/36_glue_header/main.vu ffi/37_header_par/main.vu ffi/44_par_deep_generic/main.vu; do
  r=$(python3 split_state.py "$p" 2>&1) && ns=$((ns+1)) || sbad="$sbad $p: $(echo "$r" | tail -8 | tr '\n' ' ')"
done
[ -z "$sbad" ]; check "no static state in the header the parts include ($ns programs)" $? "$sbad"
# (and it finds one: a glue header's counter, at file scope and inside a function)
mkdir -p "$work/st"
printf '#include <stdint.h>\nstatic int64_t st_count;\nstatic inline int64_t st_bump(void) { static int64_t calls; calls += 1; st_count += 1; return st_count; }\n' > "$work/st/st.h"
printf 'extern "st.h":\n  fn st_bump(ffi: Ffi) -> Int\n\nfn main(ffi: Ffi):\n  print("{st_bump(ffi)}")\n' > "$work/st/main.vu"
r=$(python3 split_state.py "$work/st/main.vu" 2>&1); rc=$?
[ $rc -eq 1 ] && echo "$r" | grep -q "STATIC st_count " && echo "$r" | grep -q "STATIC st_bump.calls "; check "split_state.py finds a glue header's statics" $? "rc=$rc $r"
}

# the compiler built split and optimized, and rebuilt after edits
chk_compiler_opt() {
# optimized builds are split too: the compiler built that way writes the same C
# (built from a copy of its source, which the edits below change)
mkdir -p "$work/c3"; cp "$src" "$work/c3/vuc.vu"
s=$(now); VU_SPLIT=always "$VU" build "$work/c3/vuc.vu" -o "$work/vuc5" 2>"$work/e5"; rc=$?; t5=$(since $s)
oslot=$(ls -td "$XDG_CACHE_HOME"/vu/parts/*/ | head -1)  # (its parts, before vuc5 makes others)
installed_c; "$work/vuc5" build "$src" --emit-c "$work/c.c" -o "$work/vuc6" >/dev/null 2>&1
[ $rc -eq 0 ] && cmp -s "$work/c.c" "$work/b.c"; check "an optimized split build of the compiler writes the same C" $? "rc=$rc $(head -3 "$work/e5") $(diff "$work/c.c" "$work/b.c" | head -5)"
# optimized rebuilds after edits (in the copy), counting the objects made: lines added at the top of a
# function near the start of the file, which shift the lines of every function below it, compile the
# part the function was in, the part of the functions edited lately (it goes there, still counted where
# it was, so no cut moves), the table of line bases (each function's lines are its key and an offset)
# and the part that builds the checker's state (its fields' default values, written below the edit,
# keep their lines as numbers); editing that function again compiles only the part of the functions
# edited lately; a function added above it, the same few; the C of a rebuilt compiler is the same
nobj() { ls "$oslot" | grep -c '\.o$'; }
orebuild() {  # name, the most parts it may compile
  local n0 t; n0=$(nobj); s=$(now); VU_SPLIT=always "$VU" build "$work/c3/vuc.vu" -o "$work/vuc7" 2>"$work/e7"; rc=$?; t=$(since $s)
  local n=$(( $(nobj) - n0 )); echo "the compiler, optimized: $1: $n parts, $t s (cold $t5 s)"
  [ $rc -eq 0 ] && [ $n -le $2 ]; check "an optimized rebuild after $1 compiles at most $2 parts" $? "rc=$rc, $n parts $(head -3 "$work/e7")"
}
# (lex_lines: lex_q is a small wrapper since Round 22P, copied into its callers' parts, so editing it
# rebuilds those parts too)
lq="fn lex_lines(ctx: Ctx, var lines: [Str], at_line: Int, base: Int, quiet: Bool, end_line: Int, nbytes: Int, var depth_out: Int, skel: Bool, only: {Int: Bool}) -> [Tok]:"
edit "$work/c3/vuc.vu" "$lq" "$lq
  var unused_a = 1
  unused_a += 1
  unused_a += 2"
orebuild "lines added near the start" 4
edit "$work/c3/vuc.vu" "  unused_a += 2" "  unused_a += 3"
orebuild "the same function edited again" 1
edit "$work/c3/vuc.vu" "$lq" "fn unused_fn(a: Int) -> Int:
  return a * 3

$lq"
orebuild "a function added near the start" 4
"$work/vuc7" build "$src" --emit-c "$work/d.c" -o "$work/vuc8" >/dev/null 2>&1
cmp -s "$work/d.c" "$work/b.c"; check "the compiler rebuilt after the edits writes the same C" $? "$(diff "$work/d.c" "$work/b.c" | head -5)"
}

# every example, optimized, split and whole
chk_examples_opt() {
# and every example, optimized, prints the same split and whole
for f in ../examples/*.vu; do
  a=$(sed -n '3s/^# args: //p' "$f")
  VU_CACHE=$WHOLE_STORE VU_SPLIT=off "$VU" build "$f" -o "$work/w1" 2>/dev/null; VU_SPLIT=always "$VU" build "$f" -o "$work/w2" 2>/dev/null
  o1=$("$work/w1" 2>&1); o2=$("$work/w2" 2>&1)
  [ "$o1" = "$o2" ]; check "optimized split and whole: $(basename "$f")" $? "[$o1] [$o2]"
done
}

# a copy of the compiler: an edit compiles one part
chk_edit_copy() {
# an edit to one function: one part compiled again
cp -r ../compiler "$work/c2"; cp "$src" "$work/c2/vuc.vu"
edit "$work/c2/vuc.vu" "fn shq(s: Str) -> Str:" "fn shq(s: Str) -> Str:
  let unused_here = 1"
s=$(now); VU_SPLIT=always "$VU" build --debug "$work/c2/vuc.vu" -o "$work/vuc4" 2>"$work/e2"; rc=$?; t2=$(since $s)
echo "the copy of the compiler: split build (cold, one-line edit) $t2 s"
[ $rc -eq 0 ]; check "a rebuild after an edit works" $? "$(head -5 "$work/e2")"
# (a copy elsewhere is another program: its own folder)
s=$(now); VU_SPLIT=always "$VU" build --debug "$work/c2/vuc.vu" -o "$work/vuc4" 2>/dev/null; t3=$(since $s)
edit "$work/c2/vuc.vu" "  let unused_here = 1" "  let unused_here = 2"
s=$(now); VU_SPLIT=always "$VU" build --debug "$work/c2/vuc.vu" -o "$work/vuc4" 2>/dev/null; t4=$(since $s)
echo "the copy: unchanged $t3 s, after an edit $t4 s"
# (the C compiler's share: each time less the unchanged rebuild's, which is the front end and the link;
# the front end is a third of a quick build of the compiler since its runtime text compiles in seconds)
python3 -c "import sys; sys.exit(0 if $t4 - $t3 < ($t2 - $t3) / 3 else 1)"; check "an edit compiles a third of the C or less" $? "first (cold) $t2 s, unchanged $t3 s, after an edit $t4 s"
"$work/vuc4" check "$src"; check "the rebuilt compiler works" $? ""
}

# functions cached by default, and precompiled headers clang won't take
chk_memo_pch() {
# an optimized build with functions cached by default (memo_auto) splits too: their caches are VU_G,
# one for all the parts, and the wrapper and the function may land in different parts (1777, in parts
# of 40 lines), on threads and on one
o1=$(VU_SPLIT=off "$VU" run targeted/1777_auto_memo.vu 2>&1)
VU_SPLIT=always VU_SPLIT_LINES=40 "$VU" build targeted/1777_auto_memo.vu -o "$work/am" > "$work/am.e" 2>&1; rc=$?
o2=$("$work/am" 2>&1)
[ $rc -eq 0 ] && [ "$o1" = "$o2" ] && grep -q "vu_amw_" <("$VU" build targeted/1777_auto_memo.vu --emit-c /dev/stdout -o "$work/am2" 2>/dev/null)
check "functions cached by default split into parts" $? "rc=$rc [$o1] [$o2] $(head -3 "$work/am.e")"
# precompiled headers clang won't take (made by another clang at the same path, as after an Xcode
# update: their keys don't hold its version; here, junk in their place): a split rebuild and a one-file
# build still work, and the split one's is made again by the next build
mkdir -p "$work/pc"; printf 'fn f(x: Int) -> Int:\n  return x * 7 + 1\n\nfn g(x: Int) -> Int:\n  return x + 2\n\nfn main():\n  print("{f(3)} {g(1)}")\n' > "$work/pc/main.vu"
rm -rf "$XDG_CACHE_HOME"
if command -v clang >/dev/null; then
  (cd "$work/pc" && CC=clang VU_SPLIT=always VU_SPLIT_LINES=4 "$VU" run main.vu >/dev/null 2>&1 && CC=clang VU_SPLIT=off "$VU" run main.vu >/dev/null 2>&1)
  for f in "$XDG_CACHE_HOME"/vu/parts/*/head-*.pch "$XDG_CACHE_HOME"/vu/pch/*.pch; do echo junk > "$f"; done
  edit "$work/pc/main.vu" "  return x * 7 + 1" "  return x * 7 + 2"
  p1=$(cd "$work/pc" && CC=clang VU_SPLIT=always VU_SPLIT_LINES=4 "$VU" run main.vu 2>&1)
  p2=$(cd "$work/pc" && CC=clang VU_SPLIT=off "$VU" run main.vu 2>&1)
  edit "$work/pc/main.vu" "  return x * 7 + 2" "  return x * 7 + 3"
  p3=$(cd "$work/pc" && CC=clang VU_SPLIT=always VU_SPLIT_LINES=4 "$VU" run main.vu 2>&1)
  ls "$XDG_CACHE_HOME"/vu/parts/*/head-*.pch >/dev/null 2>&1 && ! grep -q junk "$XDG_CACHE_HOME"/vu/parts/*/head-*.pch
  pok=$?
  [ "$p1" = "23 3" ] && [ "$p2" = "23 3" ] && [ "$p3" = "24 3" ] && [ $pok -eq 0 ]; check "builds go without a precompiled header clang won't take, and make it again" $? "[$p1] [$p2] [$p3] pch remade: $pok"
fi
}

# a build still running keeps the objects it needs (sp_busy)
chk_busy() {
# another build cleans the parts' folder while one is between compiling its parts and linking them (its
# C compiler, a script named cc, waits at the link until told to go on): 1, builds of later versions of
# the same program, past the number of objects the folder keeps; 2, a build of a new program, once the
# first's stamp is over 10 minutes old (written here) and its source is gone; 3, the objects go in spite
# of the build's mark: it compiles them again in a folder of its own
local bz="$work/bz" i ok; mkdir -p "$bz"
cat > "$bz/cc" <<'CC'
#!/bin/bash
c=0; o=0; for a in "$@"; do case "$a" in -c) c=1;; *.o) o=1;; esac; done
if [ -n "$HOLD" ] && [ $c = 0 ] && [ $o = 1 ] && [ ! -e "$HOLD.go" ]; then
  : > "$HOLD.held"; for i in $(seq 1200); do [ -e "$HOLD.go" ] && break; sleep 0.1; done
fi
exec /usr/bin/env clang "$@"
CC
chmod +x "$bz/cc"
command -v clang >/dev/null || return
version() { printf 'fn f(x: Int) -> Int:\n  return x * 7 + %s\n\nfn g(x: Int) -> Int:\n  return x + %s\n\nfn h(x: Int) -> Int:\n  return x - %s\n\nfn main():\n  print("{f(3)} {g(1)} {h(9)}")\n' $1 $1 $1 > "$2"; }
bzb() { CC="$bz/cc" VU_SPLIT=always VU_SPLIT_LINES=4 VU_SPLIT_HOT=off "$VU" build "$@"; }
held() { for i in $(seq 1200); do [ -e "$1.held" ] && return 0; sleep 0.1; done; return 1; }
rm -rf "$XDG_CACHE_HOME/vu/parts"
version 1 "$bz/a.vu"
HOLD="$bz/h1" bzb "$bz/a.vu" -o "$bz/a1" 2> "$bz/e1" & local p=$!
held "$bz/h1"; ok=$?
for i in 2 3 4 5; do version $i "$bz/a.vu"; bzb "$bz/a.vu" -o "$bz/a2" 2>/dev/null || ok=1; done
: > "$bz/h1.go"; wait $p; local rc=$?
[ $ok -eq 0 ] && [ $rc -eq 0 ] && [ "$("$bz/a1")" = "22 2 8" ] && [ "$("$bz/a2")" = "26 6 4" ] && ! grep -q 'compiling again' "$bz/e1"
check "a build links while later versions of its program are built" $? "ok=$ok rc=$rc $(head -c 400 "$bz/e1")"
# (once it's over, the folder is cleaned again; a mark left by a build killed two days ago doesn't stop it)
for i in "$XDG_CACHE_HOME"/vu/parts/*/; do printf '%s' "$(($(date +%s) - 172800))" > "${i}busy-old"; done
for i in 6 7 8 9; do version $i "$bz/a.vu"; bzb "$bz/a.vu" -o "$bz/a2" 2>/dev/null; done
i=$(ls "$XDG_CACHE_HOME"/vu/parts/*/ | grep -c '\.o$')
[ "$i" -le 16 ] && ! ls "$XDG_CACHE_HOME"/vu/parts/*/ | grep -q '^busy-'; check "the parts' folder is cleaned after it" $? "$i objects, $(ls "$XDG_CACHE_HOME"/vu/parts/*/ | grep -c '^busy-') marks"

version 1 "$bz/b.vu"
HOLD="$bz/h2" bzb "$bz/b.vu" -o "$bz/b1" 2> "$bz/e2" & p=$!
held "$bz/h2"; ok=$?
for i in "$XDG_CACHE_HOME"/vu/parts/*/info; do
  grep -q '/b.vu$' "$i" && printf '%s\n%s' "$bz/b.vu" "$(($(date +%s) - 700))" > "$i.new" && mv "$i.new" "$i"
done
rm "$bz/b.vu"; version 1 "$bz/c.vu"; bzb "$bz/c.vu" -o "$bz/c1" 2>/dev/null || ok=1
: > "$bz/h2.go"; wait $p; rc=$?
[ $ok -eq 0 ] && [ $rc -eq 0 ] && [ "$("$bz/b1")" = "22 2 8" ] && ! grep -q 'compiling again' "$bz/e2"
check "a build that takes over 10 minutes keeps its folder when another program's cleans the cache" $? "ok=$ok rc=$rc $(head -c 400 "$bz/e2")"

version 1 "$bz/d.vu"
HOLD="$bz/h3" bzb "$bz/d.vu" -o "$bz/d1" 2> "$bz/e3" & p=$!
held "$bz/h3"; ok=$?
rm -rf "$XDG_CACHE_HOME"/vu/parts/*
: > "$bz/h3.go"; wait $p; rc=$?
[ $ok -eq 0 ] && [ $rc -eq 0 ] && [ "$("$bz/d1")" = "22 2 8" ] && grep -q 'compiling again' "$bz/e3"
check "a build whose objects are deleted makes them again" $? "ok=$ok rc=$rc $(head -c 400 "$bz/e3")"
}

# small edits that used to change the header every part compiles, and so compiled them all again
chk_edit_header() {
# 30 functions in parts of a few lines, using an Int const written as a sum. A line added above the const
# (its operation held the line) and a small loop added to one function (each loop written out made consts
# in the header, and renumbered the locals of those in every function after it): a few parts are compiled, not all
local eh="$work/eh" i all n1 n2 o1 o2 o3; mkdir -p "$eh"
{ echo '# first line'; echo 'const BASE = 1 << 10'; echo 'const STEP = BASE / 4 + 3'
  for i in $(seq 30); do printf 'fn f%s(x: Int) -> Int:\n  var t = x\n  for a in 0..x %% 3 + 2:\n    for k in 0..3:\n      let u = k * STEP + a\n      t += u\n  return t %% 1000 + %s\n\n' $i $i; done
  echo 'fn main():'; echo '  var t = 0'; for i in $(seq 30); do echo "  t += f$i(t)"; done; echo '  print("{t}")'; } > "$eh/m.vu"
ehb() { VU_SPLIT=always VU_SPLIT_LINES=4 VU_SPLIT_HOT=off "$VU" build "$eh/m.vu" -o "$eh/m" 2> "$eh/err" && "$eh/m"; }
# (the objects are named by what they are made from: those that weren't there are the parts compiled)
objs() { ls "$XDG_CACHE_HOME"/vu/parts/*/ | grep '\.o$' | sort; }
rm -rf "$XDG_CACHE_HOME/vu/parts"
o1=$(ehb); objs > "$eh/l1"; all=$(grep -c . "$eh/l1")
edit "$eh/m.vu" "# first line" "# first line
# and one more"
o2=$(ehb); objs > "$eh/l2"; n1=$(comm -13 "$eh/l1" "$eh/l2" | grep -c .)
edit "$eh/m.vu" "  return t % 1000 + 2" "  for a in 0..3:
    for j in 0..4:
      let w = j * a
      t += w
  return t % 1000 + 2"
o3=$(ehb); objs > "$eh/l3"; n2=$(comm -13 "$eh/l2" "$eh/l3" | grep -c .)
echo "a line above a const: $n1 of $all parts compiled again; a small loop more: $n2"
[ "$o1" = 12990 ] && [ "$o2" = "$o1" ] && [ "$o3" = 14889 ] && [ $all -ge 10 ] && [ $n1 -le $((all / 3)) ] && [ $n2 -le $((all / 3)) ]
check "a line above a const, and a small loop more in one function, compile few parts again" $? "[$o1] [$o2] [$o3] $n1 and $n2 of $all parts $(head -c 300 "$eh/err")"
}

for b in $mine; do
  bs=$(now); $b; echo "$b: $(since $bs) s"
  [ -z "${VU_SHARD_LOG:-}" ] || printf '%s\t%s\n' "$b" "$(since $bs)" >> "$VU_SHARD_LOG/$times.tsv"
done
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
