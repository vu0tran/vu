#!/bin/bash
# Command-line behavior: `check` never calls the C compiler, `run` starts with a quick build unless --release,
# `build` builds optimized unless --debug, and arguments after the file go to the program.
# A stand-in C compiler records the flags it was given, then hands off to the real one.
cd "$(dirname "$0")"
VU=${VU:-"$PWD/../vu"}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
unset VU_CACHE   # (these checks watch the C compiler being called)
export XDG_CACHE_HOME="$work/cache"   # (where vu run keeps binaries)
real_cc=${CC:-cc}
cat > "$work/cc" <<EOF
#!/bin/sh
echo "\$*" >> "$work/cc.log"
exec $real_cc "\$@"
EOF
chmod +x "$work/cc"
export CC="$work/cc"
pass=0; fail=0
check() {  # name, condition result (0 = ok), detail
  if [ "$2" -eq 0 ]; then pass=$((pass+1)); echo "ok    $1"; else fail=$((fail+1)); echo "FAIL  $1: $3"; fi
}
printf 'fn main():\n  print("{arg(1, 7) * 6}")\n' > "$work/ok.vu"
printf 'fn main():\n  var xs = [1]\n  for x in xs:\n    xs.push(x)\n' > "$work/bad.vu"

: > "$work/cc.log"; out=$($VU check "$work/ok.vu" 2>&1); rc=$?
[ $rc -eq 0 ] && [ -z "$out" ] && [ ! -s "$work/cc.log" ]; check "check: a correct file prints nothing, exits 0, no C compiler" $? "rc=$rc out=[$out] cc=$(cat "$work/cc.log")"

out=$($VU check "$work/bad.vu" 2>&1); rc=$?
want=$($VU build "$work/bad.vu" -o "$work/x" 2>&1)
[ $rc -eq 1 ] && [ "$out" = "$want" ]; check "check: an error exits 1 with the same message as build" $? "rc=$rc out=[$out]"

out=$($VU check "$work/ok.vu" --time 2>&1)
case "$out" in "vu: front end "*" ms") r=0 ;; *) r=1 ;; esac; check "check --time reports the front-end time" $r "[$out]"

: > "$work/cc.log"; out=$($VU run "$work/ok.vu" 2>&1)
[ "$out" = "42" ] && grep -q -- '-O1' "$work/cc.log" && ! grep -q -- '-O3' "$work/cc.log"; check "run: a small program builds with -O1 by default" $? "out=[$out] cc=$(cat "$work/cc.log")"
: > "$work/cc.log"; out=$(VU_RUN_CACHE=off VU_QUICK_OPT=0 $VU run "$work/ok.vu" 2>&1)
[ "$out" = "42" ] && grep -q -- '-O0' "$work/cc.log" && ! grep -q -- '-O1' "$work/cc.log"; check "run: VU_QUICK_OPT=0 builds with -O0" $? "out=[$out] cc=$(cat "$work/cc.log")"
: > "$work/cc.log"; out=$(VU_RUN_CACHE=off VU_SPLIT=always $VU run "$work/ok.vu" 2>&1)
[ "$out" = "42" ] && grep -q -- '-O0' "$work/cc.log" && ! grep -q -- '-O1' "$work/cc.log"; check "run: a split (big) program's quick build stays -O0" $? "out=[$out] cc=$(cat "$work/cc.log")"

: > "$work/cc.log"; out=$($VU run --release "$work/ok.vu" 2 2>&1)
[ "$out" = "12" ] && grep -q -- '-O3' "$work/cc.log"; check "run --release: builds with -O3" $? "out=[$out] cc=$(cat "$work/cc.log")"

out=$($VU run "$work/ok.vu" 5 2>&1)
[ "$out" = "30" ]; check "run: arguments after the file go to the program" $? "out=[$out]"

: > "$work/cc.log"; VU_SYSLIBS=1 $VU build "$work/ok.vu" -o "$work/b" >/dev/null 2>&1
grep -q -- '-O3' "$work/cc.log" && grep -q -- '-fno-stack-protector' "$work/cc.log"; check "build: builds with -O3 (and no stack canaries) by default" $? "cc=$(cat "$work/cc.log")"

: > "$work/cc.log"; VU_SYSLIBS=1 $VU build "$work/ok.vu" --debug -o "$work/b" >/dev/null 2>&1
grep -q -- '-O0' "$work/cc.log" && ! grep -q -- '-O3' "$work/cc.log"; check "build --debug: builds with -O0" $? "cc=$(cat "$work/cc.log")"

out=$($VU check "$work/missing.vu" 2>&1); rc=$?
[ $rc -eq 2 ] && [ "$out" = "vu: can't read '$work/missing.vu': No such file or directory" ]; check "a missing file: a clear message and exit 2" $? "rc=$rc out=[$out]"

out=$($VU check --json "$work" 2>&1); rc=$?
[ $rc -eq 2 ] && [ "$out" = "{\"type\": \"error\", \"file\": \"$work\", \"line\": 0, \"message\": \"can't read '$work': Is a directory\", \"source\": \"\"}" ]; check "a directory, with --json: one JSON error" $? "rc=$rc out=[$out]"

printf 'type Cfg:\n  Missing(key: Str)\n\nfn need(k: Str) -> Int throws Cfg:\n  fail Missing(k + "")\n\nfn main() throws Cfg:\n  let v = need("port")?\n  print("{v}")\n' > "$work/typed.vu"
out=$($VU run "$work/typed.vu" 2>&1); rc=$?
[ $rc -eq 1 ] && [ "$out" = "error: Missing(port)" ]; check "main fails with an enum value: its message, exit 1" $? "rc=$rc out=[$out]"

# Int32 fields: stored in 4 bytes, so ten of them make a 40-byte struct (sizeof checked by the C compiler)
printf 'type Node:\n  k, pos, end, a, b, c, d, f, s, file: Int32\n\ntype Mix:\n  k: Int32\n  z: Byte\n  n: Int\n\nfn main():\n  var xs = [Node(1, 2, 3, 4, 5, 6, 7, 8, 9, 10)]\n  xs[0].file += Mix(1, 2, 3).k\n  print("{xs[0].file}")\n' > "$work/i32.vu"
$VU build "$work/i32.vu" -o "$work/i32" --emit-c "$work/i32.c" >/dev/null 2>&1
printf '_Static_assert(sizeof(T_Node) == 40, "Node"); _Static_assert(sizeof(T_Mix) == 16, "Mix");\n' >> "$work/i32.c"
out=$("$work/i32" 2>&1); $real_cc -std=gnu11 -c "$work/i32.c" -o "$work/i32.o" 2>"$work/i32.err"; rc=$?
[ $rc -eq 0 ] && [ "$out" = "11" ]; check "Int32 fields: 4 bytes each in the struct (sizeof 40 for ten)" $? "rc=$rc out=[$out] $(grep -m2 error "$work/i32.err")"

# vu new web NAME: the files, a starter that checks, and refusals that write nothing
out=$(cd "$work" && $VU new web demo-app 2>&1); rc=$?
[ $rc -eq 0 ] && for f in main.vu public/style.css Dockerfile .dockerignore .gitignore fly.toml railway.json README.md; do [ -s "$work/demo-app/$f" ] || exit 1; done \
  && grep -q 'app = "demo-app"' "$work/demo-app/fly.toml" && ! grep -q '@@' "$work/demo-app/README.md" "$work/demo-app/Dockerfile"
check "new web: writes the starter, with the name filled in" $? "rc=$rc out=[$out] $(ls -A "$work/demo-app" 2>&1)"
out=$($VU check "$work/demo-app/main.vu" 2>&1); check "new web: its main.vu checks" $? "$out"
before=$(ls -A "$work/demo-app" | wc -l); out=$(cd "$work" && $VU new web demo-app 2>&1); rc=$?
[ $rc -eq 1 ] && [ "$(ls -A "$work/demo-app" | wc -l)" = "$before" ]; check "new web: an existing folder is left alone (exit 1)" $? "rc=$rc out=[$out]"
for bad in "Demo" "1app" "a/b" "../x" "a b" ""; do
  out=$(cd "$work" && $VU new web "$bad" 2>&1); rc=$?; [ $rc -eq 2 ] || break
done
[ $rc -eq 2 ] && [ ! -e "$work/x" ]; check "new web: names that aren't lowercase letters, digits and '-' are refused" $? "bad=[$bad] rc=$rc out=[$out]"

# vu new api NAME
out=$(cd "$work" && $VU new api notes-api 2>&1); rc=$?
[ $rc -eq 0 ] && for f in main.vu migrations/001_init.sql Dockerfile .dockerignore .gitignore railway.json README.md; do [ -s "$work/notes-api/$f" ] || exit 1; done \
  && [ ! -e "$work/notes-api/public" ] && ! grep -q '@@\|public' "$work/notes-api/Dockerfile" && grep -q 'COPY migrations' "$work/notes-api/Dockerfile" && grep -q 'vu new api notes-api' "$work/notes-api/README.md" \
  && python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); assert d["deploy"]["healthcheckPath"] == "/health"' "$work/notes-api/railway.json"
check "new api: writes the starter, with the name filled in" $? "rc=$rc out=[$out] $(ls -A "$work/notes-api" 2>&1)"
out=$($VU check "$work/notes-api/main.vu" 2>&1); check "new api: its main.vu checks" $? "$out"
out=$(cd "$work" && $VU new app notes-app 2>&1); rc=$?
[ $rc -eq 0 ] && for f in main.vu migrations/001_init.sql public/style.css Dockerfile railway.json README.md; do [ -s "$work/notes-app/$f" ] || exit 1; done \
  && grep -q 'COPY migrations' "$work/notes-app/Dockerfile" && grep -q 'COPY public' "$work/notes-app/Dockerfile" && ! grep -q '@@' "$work/notes-app/README.md"
check "new app: writes the starter" $? "rc=$rc out=[$out] $(ls -A "$work/notes-app" 2>&1)"
out=$($VU check "$work/notes-app/main.vu" 2>&1); check "new app: its main.vu checks" $? "$out"
out=$(cd "$work" && $VU new cli x 2>&1); rc=$?
[ $rc -eq 2 ] && [ ! -e "$work/x" ]; check "new: a kind other than web, app or api is refused (exit 2)" $? "rc=$rc out=[$out]"

# --static: no dynamic loader needed
: > "$work/cc.log"; VU_SYSLIBS=1 $VU build "$work/ok.vu" --static -o "$work/st" >/dev/null 2>&1
grep -q -- '-static' "$work/cc.log" && out=$("$work/st" 2>&1) && [ "$out" = "42" ] && python3 -c '
import struct, sys
d = open(sys.argv[1], "rb").read()
phoff, = struct.unpack_from("<Q", d, 32); size, n = struct.unpack_from("<HH", d, 54)
sys.exit(any(struct.unpack_from("<I", d, phoff + i * size)[0] == 3 for i in range(n)))' "$work/st"
check "build --static: linked with -static, runs, has no PT_INTERP (no dynamic loader)" $? "out=[$out] cc=$(cat "$work/cc.log")"

out=$($VU version 2>&1); rc=$?
[ $rc -eq 0 ] && [ "$out" = "vu 0.4.0" ]
check "version: prints the release" $? "rc=$rc out=[$out]"

# (t = t * 3 + xs[i]: a sum, t += xs[i], would be tried with its checks deferred and show none)
printf 'fn f(xs: [Int]) -> Int:\n  var t = 0\n  for i in 0..xs.len: t = t * 3 + xs[i]\n  return t\nfn main():\n  print("{f([1, 2])}")\n' > "$work/ck.vu"
: > "$work/cc.log"; out=$($VU check --checks "$work/ck.vu" 2>&1); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "for i: 2 checks on each pass" && echo "$out" | grep -q "'+' overflow" && echo "$out" | grep -q "'\*' overflow" && [ ! -s "$work/cc.log" ]
check "check --checks: lists the checks each loop makes on every pass, without the C compiler" $? "rc=$rc out=[$out]"

# build --report: the optimizations this build applied, by line, read off its C (c8_report.vu), then
# the loops as --checks lists them; the program is still built
printf 'fn main():\n  var t = 0\n  for i in 0..4: t += i * i\n  print("{t} and {t + 1}")\n' > "$work/rp.vu"
: > "$work/cc.log"; out=$($VU build --report "$work/rp.vu" -o "$work/rp" 2>&1); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "rp.vu: 3 of the [0-9]* optimizations the report knows by name applied, by line" \
  && echo "$out" | grep -A2 "rp.vu:3: for i in 0..4: t += i \* i" | grep -q "    Small loops written out whole" \
  && echo "$out" | grep -A1 "rp.vu:4: print" | grep -q "    Template built at its exact size" \
  && echo "$out" | grep -q "^  Small loops written out whole: a literal-bound range loop" \
  && echo "$out" | grep -q "^loops: the checks left on each pass" && echo "$out" | grep -q "rp.vu:3: for i: no checks on each pass" \
  && [ -s "$work/cc.log" ] && [ "$("$work/rp")" = "14 and 15" ]
check "build --report: the optimizations applied at each line, what each needs, the loops' checks, and the binary" $? "rc=$rc out=[$out]"
printf 'fn main():\n  return\n' > "$work/rp0.vu"
out=$($VU build --report "$work/rp0.vu" -o "$work/rp0" 2>&1); rc=$?
[ $rc -eq 0 ] && [ "$out" = "$work/rp0.vu: none of the $(grep -c '^  t.push("[^-]' ../compiler/c8_report.vu) optimizations the report knows by name is applied" ]
check "build --report: a program with nothing to optimize says so, and counts the table's rows" $? "rc=$rc out=[$out]"
out=$($VU build --report "$work/bad.vu" -o "$work/rpb" 2>&1); rc=$?
[ $rc -eq 1 ] && ! echo "$out" | grep -q "optimizations the report knows"; check "build --report: a program with an error prints the error and no report" $? "rc=$rc out=[$out]"
# (runtime names in the program's own text, in a string or in what looks like a C comment, are not optimizations)
printf 'fn main():\n  let s = "vu_sints_drop VU_GPF vu_ndot( \\" vu_idist"\n  print(s)\n  print("x /* vu_fj_begin */ y")\n  print("it'"'"'s vu_ebox")\n' > "$work/rps.vu"
out=$($VU build --report "$work/rps.vu" -o "$work/rps" 2>&1); rc=$?
[ $rc -eq 0 ] && ! echo "$out" | grep -q "Dot product\|Gathers\|decoded from stdin\|checked distance\|forked\|Element ranges" && [ "$("$work/rps" | head -1)" = 'vu_sints_drop VU_GPF vu_ndot( " vu_idist' ]
check "build --report: runtime names inside the program's strings are not reported" $? "rc=$rc out=[$out]"
out=$($VU check --report "$work/rp.vu" 2>&1); rc=$?
[ $rc -eq 2 ] && [ "$out" = "vu: unknown option --report" ]; check "check --report: not an option of vu check" $? "rc=$rc out=[$out]"
# every runtime name in the report's table is still one the compiler or its runtime writes (a
# renamed name would silently stop being reported)
missing=""
for p in $(grep '^  t.push("' ../compiler/c8_report.vu | cut -d'|' -f2); do
  grep -q -- "${p%\*}" ../compiler/rt/*.c ../compiler/c[1-7]*.vu || missing="$missing $p"
done
[ -z "$missing" ]; check "build --report: every runtime name in its table exists in the compiler" $? "missing:$missing"

# --checks also says which structs' lists are kept as a list per field (c4b_soa.vu), and which aren't
printf 'type P:\n  x, y, z: Float\ntype Q:\n  a, b: Int\nfn main():\n  var ps: [P] = []\n  var qs: [Q] = []\n  for i in 0..9:\n    ps.push(P(1.0, 2.0, 3.0))\n    qs.push(Q(i, i))\n  var t = 0.0\n  for i in 0..ps.len: t += ps[i].x\n  var u = 0\n  for q in qs: u += q.a + q.b\n  print("{t} {u}")\n' > "$work/soa.vu"
out=$($VU check --checks "$work/soa.vu" 2>&1); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "soa.vu:1: \[P\] lists: a list per field" && ! echo "$out" | grep -q "\[Q\]"
check "check --checks: names the structs whose lists are a list per field (not one whose loop reads every field)" $? "rc=$rc out=[$out]"

# a list's own push is a built-in, whatever functions named push the program has (one that can exit
# would keep the loop serial)
printf 'fn push(var xs: [Int], v: Int):\n  if v < 0: exit(3)\n  xs.push(v)\nfn main():\n  let xs = ["a", "b", "c"]\n  var out: [Str] = []\n  for x in xs: out.push(x + "!")\n  var ys: [Int] = []\n  push(&ys, 1)\n  print("{out.len} {ys.len}")\n' > "$work/pushn.vu"
out=$($VU check --checks "$work/pushn.vu" 2>&1); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "a map or filter" && ! echo "$out" | grep -q "calls push"
check "check --checks: a list's push in a loop is the built-in, not the program's function push" $? "rc=$rc out=[$out]"

# --checks says which loops fetch their map lookups ahead (each_prefetch, c4_stmt.vu): the targeted
# tests' loops that only look keys up, and none of those that change the map
out=$($VU check --checks targeted/1082_prefetch_order.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/1085_prefetch_changed.vu 2>&1)
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'lookups in . fetched 16 keys ahead')" -eq 4 ] && ! echo "$out2" | grep -q "lookups in . fetched"
check "check --checks: names the loops whose map lookups are fetched ahead (none that change the map)" $? "rc=$rc out=[$out] out2=[$out2]"

# --checks names the lists whose elements, used as indexes, are tested once before a loop (ixv_plan,
# c4_stmt.vu): the records list of 7015 and 7022, the list of lists of 7020, the index list of 7025;
# then no index of theirs into the lists tested for is checked on a pass. Not 7019's list, which the
# loop stores into; in 7027, read for a value too, only the for-in's index is unchecked.
ixn() { $VU check --checks "$1" 2>&1 | grep 'tested once before it' | sed 's/.*indexes read from //; s/ are tested.*//' | sort -u | tr '\n' ';'; }
ixc() { $VU check --checks "$1" 2>&1 | grep -c "index into $2"; }
[ "$(ixn targeted/7015_index_values_records.vu)" = "a;" ] && [ "$(ixc targeted/7015_index_values_records.vu dist)" -eq 0 ] \
  && [ "$(ixn targeted/7022_index_values_outer_counter.vu)" = "a;" ] && [ "$(ixc targeted/7022_index_values_outer_counter.vu)" -eq 0 ] \
  && [ "$(ixn targeted/7020_index_values_rows.vu)" = "adj;" ] && [ "$(ixc targeted/7020_index_values_rows.vu seen)" -eq 0 ] && [ "$(ixc targeted/7020_index_values_rows.vu val)" -eq 0 ] \
  && [ "$(ixn targeted/7025_index_values_whole_list.vu)" = "idx;" ] && [ "$(ixc targeted/7025_index_values_whole_list.vu dist)" -eq 0 ] \
  && [ "$(ixn targeted/7019_index_values_list_stored_into.vu)" = "" ] && [ "$(ixc targeted/7019_index_values_list_stored_into.vu dist)" -eq 2 ] \
  && [ "$(ixn targeted/7027_index_values_list_read_otherwise.vu)" = "idx;" ] && [ "$(ixc targeted/7027_index_values_list_read_otherwise.vu dist)" -eq 1 ]
check "check --checks: names the lists whose elements are tested once before a loop as indexes (none the loop stores into)" $? "7015=[$(ixn targeted/7015_index_values_records.vu)] 7020=[$(ixn targeted/7020_index_values_rows.vu)] 7019=[$(ixn targeted/7019_index_values_list_stored_into.vu)]"

# --checks names the lists that loops worth threads read in runs, kept narrow all the same and looked
# at where the loop starts (nl_run_form, c4_stmt.vu), and the sums of products over them that the
# runtime's kernel computes (ndot_code): a in 7028; a without the kernel in 7046, whose sums are plain;
# neither in 7040, whose list a loop holding the parallel loop changes
nrn() { $VU check --checks "$1" 2>&1 | grep 'looked at where a loop that reads it in runs starts' | sed 's/^ *(//; s/ is kept narrow.*//' | sort -u | tr '\n' ';'; }
nrk() { $VU check --checks "$1" 2>&1 | grep -c 'a sum of products of elements: read 16 or 8 at a time'; }
[ "$(nrn targeted/7028_narrow_runs_bytes.vu)" = "a;" ] && [ "$(nrk targeted/7028_narrow_runs_bytes.vu)" -eq 1 ] \
  && [ "$(nrn targeted/7046_narrow_runs_plain_sums_big.vu)" = "a;" ] && [ "$(nrk targeted/7046_narrow_runs_plain_sums_big.vu)" -eq 0 ] \
  && [ "$(nrn targeted/7040_narrow_runs_changed_around.vu)" = "" ] && [ "$(nrk targeted/7040_narrow_runs_changed_around.vu)" -eq 0 ]
check "check --checks: names the lists read in runs that are kept narrow under loops worth threads, and the sums of products the kernel computes" $? "7028=[$(nrn targeted/7028_narrow_runs_bytes.vu)] $(nrk targeted/7028_narrow_runs_bytes.vu) 7046=[$(nrn targeted/7046_narrow_runs_plain_sums_big.vu)] $(nrk targeted/7046_narrow_runs_plain_sums_big.vu) 7040=[$(nrn targeted/7040_narrow_runs_changed_around.vu)] $(nrk targeted/7040_narrow_runs_changed_around.vu)"

# --checks says which list literals are looped over in place (lit_fusable, c4_stmt.vu): in 1423, the
# seven of plain values; not the 300-element one, the optionals or the lists of lists
out=$($VU check --checks targeted/1423_lit_loop_kinds.vu 2>&1); rc=$?
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'looped over in place')" -eq 7 ]
check "check --checks: names the list literals looped over in place (only plain values, at most 256)" $? "rc=$rc out=[$out]"

# --checks says which loops fetch their gathers ahead (gpf_plan, c4_stmt.vu): in 1125, the scatter,
# the loop that rewrites idx's elements and the one that replaces inner lists; not the loops that
# replace xs, push to xs or an inner list, pop idx or hand the lists' struct to a function
out=$($VU check --checks targeted/1125_gather_changed.vu 2>&1); rc=$?
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'reads of xs\[...\] fetched 64 passes ahead')" -eq 2 ] && [ "$(echo "$out" | grep -c 'lists in adj fetched')" -eq 1 ] && [ "$(echo "$out" | grep -c 'passes ahead')" -eq 3 ]
check "check --checks: names the loops whose gathers are fetched ahead (none whose lists change whole)" $? "rc=$rc out=[$out]"

# --checks says which nests over lists of lists run unchecked after one test, and in what order
# (c4c_tile.vu): in 1441 the transposes tiled with the assigned element's row walked along; in 1445
# Floyd-Warshall and the in-place swap in their own order, the matmul reading c[i][j] reordered; in
# 1449 the sums kept in a row; the dot product (already along rows) and the one reading c not
out=$($VU check --checks targeted/1441_tile_transpose.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/1445_tile_dependences.vu 2>&1)
out3=$($VU check --checks targeted/1449_tile_sum_rows.vu 2>&1)
[ $rc -eq 0 ] && echo "$out" | grep -A1 'transpose.vu:57: for i: no checks' | grep -q 'tiled 32 x 32, in the order j, i' \
  && echo "$out2" | grep -A1 'dependences.vu:71: for k: no checks' | grep -q 'in its own order' \
  && echo "$out2" | grep -A1 'dependences.vu:93: for i' | grep -q 'in the order i, k, j' \
  && [ "$(echo "$out3" | grep -c 'kept in a row of them')" -eq 4 ]
check "check --checks: names the nests reordered, tiled or run in their own order, and the sums kept in a row" $? "rc=$rc out=[$out] out2=[$out2] out3=[$out3]"

# --checks says which loops fetch their inserts ahead (ins_prefetch, c4_stmt.vu): in 1146, only the
# inclusive range and the list the body changes; a call, a variable changed in an if or passed with &, a
# nested loop and a step aren't
out=$($VU check --checks targeted/1146_ins_fetch_plain.vu 2>&1); rc=$?
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'inserts into . fetched 16 keys ahead')" -eq 2 ] && echo "$out" | grep -q 'inserts into g fetched' && echo "$out" | grep -q 'inserts into h fetched'
check "check --checks: names the loops whose inserts are fetched ahead (only those whose keys can be computed ahead)" $? "rc=$rc out=[$out]"

# --checks says which loops search a list through an index (lix_loop, c4_stmt.vu): in 1304, only the
# loop over r (none of its hand-written searches can use it), none of the loops that change their
# list; in 1306, the four calls of search functions on lists the loop doesn't change
out=$($VU check --checks targeted/1304_lix_plain.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/1306_lix_search_fns.vu 2>&1)
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'look in an index once they pay')" -eq 1 ] && echo "$out" | grep -q 'searches of r look' && ! echo "$out" | grep -q 'through its index' && [ "$(echo "$out2" | grep -c 'calls of .* look in its index')" -eq 4 ]
check "check --checks: names the loops whose searches look in an index (none that change the list)" $? "rc=$rc out=[$out] out2=[$out2]"
# --checks notes the loops that read [Int]s kept narrow (nl_versions, c4_stmt.vu): 1387's lists, read
# by 12 loops; none of 1392's, used as lists are (passed whole, sliced, moved, captured, par)
out=$($VU check --checks targeted/1387_nl_loop_copies.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/1392_nl_kept_as_list.vu 2>&1)
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'is kept narrow: 1, 2, 4 or 8 bytes an element')" -eq 12 ] && echo "$out" | grep -q '(e is kept narrow' && ! echo "$out2" | grep -q 'kept narrow'
check "check --checks: notes the loops that read [Int]s kept narrow (none for lists used as lists)" $? "rc=$rc out=[$out] out2=[$out2]"

# a list walked by a loop worth threads isn't kept narrow, which would keep the loop on one thread
# (1776: 15 times the CPU time, as its calls' shared cache serves only threads): each such loop of 1776
# and 7056 has its chunks go to the pool, and only b, which a cheap sum walks, is kept narrow
out=$($VU check --checks targeted/1776_narrow_vs_threads.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/7056_narrow_fixed_vs_threads.vu 2>&1)
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'its chunks go to the pool')" -eq 1 ] && ! echo "$out" | grep -q 'kept narrow' && [ "$(echo "$out2" | grep -c 'its chunks go to the pool')" -eq 4 ] && [ "$(echo "$out2" | grep 'kept narrow' | sed 's/^ *(//; s/ is kept.*//')" = b ]
check "check --checks: a list walked by loops worth threads isn't kept narrow" $? "rc=$rc out=[$out] out2=[$out2]"

# --checks says which loops skip the passes that only step their counter 16 at a time (c4d_scan.vu):
# the four scans in 1610 (a while, a for, one of three bytes, a skip in a set), not their references
# (whose tests call a function), and none of 1621's loops, which all call one
out=$($VU check --checks targeted/1610_scan_find_positions.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/1621_scan_call_in_test.vu 2>&1)
# (1610's line 8 tests a one-return Byte predicate, is_z, which the scan substitutes: bp_prepare.
# Of 1621's, only its guarded Byte offset qualifies: no call that changes the counter may skip)
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'skipped 16 at a time, testing s in blocks')" -eq 5 ] \
  && echo "$out" | grep -A1 '1610_scan_find_positions.vu:19: for i' | grep -q 'passes that do nothing skipped 16 at a time' \
  && echo "$out" | grep -A1 '1610_scan_find_positions.vu:8: while' | grep -q 'skipped' \
  && [ "$(echo "$out2" | grep -c 'skipped 16')" -eq 1 ] \
  && echo "$out2" | grep -A1 '1621_scan_call_in_test.vu:28: while' | grep -q 'skipped 16 at a time, testing t in blocks'
check "check --checks: names the loops that skip passes 16 at a time (a Byte predicate's too; none whose test calls a function with effects)" $? "rc=$rc out=[$out] out2=[$out2]"

# --checks says which loops run their chases' calls 16 at a time (chase_loop, c4_stmt.vu)
out=$($VU check --checks targeted/1087_tree_interleave.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/1090_tree_plain_loops.vu 2>&1)
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'at a time, interleaved')" -eq 7 ] && [ "$(echo "$out2" | grep -c 'at a time, interleaved')" -eq 1 ]
check "check --checks: names the loops whose chases are interleaved (only those of the form)" $? "rc=$rc out=[$out] out2=[$out2]"

# --checks says which values made on each pass reuse the buffer of the pass before (spare_prep,
# c4_stmt.vu): in 1465 only ys, which is lent; not xs or s, which are given to own parameters by
# method syntax and kept
out=$($VU check --checks targeted/1465_spare_method_own.vu 2>&1); rc=$?
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'reuses the buffer of the pass before')" -eq 1 ] && echo "$out" | grep -q "'ys' (line 33) reuses the buffer"
check "check --checks: names the values that reuse the buffer of the pass before (none that may be kept)" $? "rc=$rc out=[$out]"
# --checks says which unordered loops run their chunks on threads (autopar, c4_stmt.vu) and why the
# others don't: 1184's seven loops with effects, none on threads, and its eprint loop on threads (a chunk
# that reaches eprint runs again in order: vu_ap_effect); 1185's four that can, the one in a
# par loop's rows that can't, and the one nested in a parallel loop's body that can only where that runs in order
out=$($VU check --checks targeted/1184_autopar_effects_in_order.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/1185_autopar_nesting.vu 2>&1)
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'runs in order on one thread: it ')" -eq 7 ] && [ "$(echo "$out" | grep -c "run on threads")" -eq 1 ] \
  && [ "$(echo "$out2" | grep -c 'its chunks run on threads')" -eq 4 ] && [ "$(echo "$out2" | grep -c 'unordered for: ')" -eq 5 ] \
  && echo "$out2" | grep -q "1185_autopar_nesting.vu:6: unordered for" && echo "$out2" | grep -q "runs in order on one thread: inside a par loop" \
  && echo "$out2" | grep -q "in order on one thread inside the chunks of a loop that runs on threads"
check "check --checks: says which unordered loops run on threads, and why the others don't" $? "rc=$rc out=[$out] out2=[$out2]"

# --checks says which maps and filters run their chunks on threads (s_parmap, c4_stmt.vu) and why the
# others don't: 1347's eleven loops that must stay in order (ten with an effect, one too small) and
# the one that can; 1341's eight that can
out=$($VU check --checks targeted/1347_parmap_effects_in_order.vu 2>&1); rc=$?
out2=$($VU check --checks targeted/1341_parmap_forms.vu 2>&1)
[ $rc -eq 0 ] && [ "$(echo "$out" | grep -c 'a map or filter, kept in order on one thread: it')" -eq 11 ] \
  && [ "$(echo "$out" | grep -c 'a map or filter: its chunks go to the pool')" -eq 1 ] \
  && echo "$out" | grep -q "it uses d other than to push onto it" && echo "$out" | grep -q "it writes last" \
  && [ "$(echo "$out2" | grep -c 'a map or filter: its chunks go to the pool')" -eq 8 ]
check "check --checks: says which maps and filters run on threads, and why the others don't" $? "rc=$rc out=[$out] out2=[$out2]"

# a parallel map's panic, from a chunk on the pool run again on the loop's thread (1342) or from chunk
# 0 in place (1355), has the backtrace of the loop in order: the push's line in main, not the loop's;
# and so does a parallel unordered loop's (1181: the sum's line)
out=$($VU run targeted/1342_parmap_panic_first.vu 2>&1); rc=$?
out2=$($VU run targeted/1355_parmap_panic_trace.vu 2>&1); rc2=$?
out3=$($VU run targeted/1181_autopar_panic_first.vu 2>&1); rc3=$?
[ $rc -eq 101 ] && [ $rc2 -eq 101 ] && [ $rc3 -eq 101 ] && echo "$out" | grep -q "1342_parmap_panic_first.vu:15 in main" \
  && echo "$out2" | grep -q "1355_parmap_panic_trace.vu:14 in main" && echo "$out3" | grep -q "1181_autopar_panic_first.vu:15 in main"
check "parallel maps and unordered loops: a panic's backtrace names the line in the loop, as in order" $? "rc=$rc out=[$out] rc2=$rc2 out2=[$out2] rc3=$rc3 out3=[$out3]"

printf 'fn main(os: Os) throws:\n  let s = os.read_stdin()?\n  print("{s.len}")\n' > "$work/rd.vu"
out=$(head -c 200000 /dev/zero | $VU run "$work/rd.vu" 2>&1); rc=$?
[ $rc -eq 0 ] && [ "$out" = "200000" ]; check "os.read_stdin(): all of standard input" $? "rc=$rc out=[$out]"

# os.read_stdin()? followed by a loop that pushes its words as Ints: the complete words are decoded
# between the reads, while the input is still arriving, and the list, the text and every error are
# what decoding afterwards gives (run_stdin_ints.py: eight programs against a Python model, inputs
# around the 64 KB where it starts, words cut by a read, limits, overflow, bad words, in pieces)
out=$(CC="$real_cc" python3 run_stdin_ints.py 2>&1); rc=$?
check "os.read_stdin() then a loop of int pushes: decoded during the read, same list and errors" $rc "$(echo "$out" | tail -8)"

# os.read_stdin(n) writes out what print and write buffered before it waits (a server over a pipe,
# as vu lsp is: the other side waits for the answer before sending more), and os.stdin_ready(wait)
# says whether input waits, without waiting or for at most wait seconds (Round 23G)
printf 'fn main(os: Os):\n  write("ready\\n")\n  while true:\n    let s = os.read_stdin(100) else ""\n    if s.len == 0: break\n    write("got {s.len}\\n")\n' > "$work/echo.vu"
printf 'fn main(os: Os):\n  print("{os.stdin_ready()} {os.stdin_ready(0.2)}")\n  let s = os.read_stdin(100) else ""\n  let t0 = os.clock()\n  let r = os.stdin_ready(5.0)\n  print("{s} {r} {os.clock() - t0 < 4.0}")\n' > "$work/ready.vu"
$VU build "$work/echo.vu" -o "$work/echo" >/dev/null 2>&1 && $VU build "$work/ready.vu" -o "$work/ready" >/dev/null 2>&1
out=$(python3 - "$work/echo" "$work/ready" <<'PY'
import subprocess, sys, select, time
def line(p, t=10):
    if not select.select([p.stdout], [], [], t)[0]: return 'TIMEOUT'
    return p.stdout.readline().decode().strip()
p = subprocess.Popen([sys.argv[1]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
a = line(p)
p.stdin.write(b'abc'); p.stdin.flush()
b = line(p)
p.stdin.close(); p.wait(10)
q = subprocess.Popen([sys.argv[2]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
c = line(q)
q.stdin.write(b'hi'); q.stdin.flush(); time.sleep(0.3); q.stdin.close()
d = line(q); q.wait(10)
print(a, b, p.returncode, '|', c, '|', d, q.returncode)
PY
)
[ "$out" = "ready got 3 0 | false false | hi true true 0" ]; check "os.read_stdin(n) writes out buffered output before it waits; os.stdin_ready(wait)" $? "out=[$out]"

# --wasm refuses what WebAssembly (WASI) can't do, before any C compiler runs
printf 'fn main(net: Net) throws:\n  let c = net.connect("x", 1)?\n' > "$work/wn.vu"
: > "$work/cc.log"; out=$($VU build --wasm "$work/wn.vu" -o "$work/wn.wasm" 2>&1); rc=$?
[ $rc -eq 2 ] && echo "$out" | grep -q "need threads and sockets" && [ ! -e "$work/wn.wasm" ]
check "build --wasm: a program using the network is refused (exit 2)" $? "rc=$rc out=[$out]"
out=$($VU run --wasm "$work/ok.vu" 2>&1); rc=$?
[ $rc -eq 2 ] && echo "$out" | grep -q "builds a .wasm file"
check "run --wasm: refused, with how to run a .wasm file" $? "rc=$rc out=[$out]"

# Simulate one long cache hit, with an isolated cache so this does not
# change the eviction test. Each request must run the program exactly once.
cat > "$work/hot.vu" <<'EOFVU'
fn main(os: Os):
  for i in 0..1:
    if arg(1, 0) == 1: os.sleep(1.05)
    print("{i}")
EOFVU
out1=$(XDG_CACHE_HOME="$work/hot" $VU run "$work/hot.vu" 2>&1)
out2=$(XDG_CACHE_HOME="$work/hot" $VU run "$work/hot.vu" 1 2>&1)
: > "$work/cc.log"
out3=$(XDG_CACHE_HOME="$work/hot" $VU run "$work/hot.vu" 2>&1)
[ "$out1/$out2/$out3" = "0/0/0" ] && grep -q -- '-O3' "$work/cc.log"; check "run: promote a slow cached loop without a flag" $? "out=[$out1/$out2/$out3] cc=$(cat "$work/cc.log")"
echo '  print("edited")' >> "$work/hot.vu"
: > "$work/cc.log"
out=$(XDG_CACHE_HOME="$work/hot" $VU run "$work/hot.vu" 2>&1)
[ "$out" = $'0\nedited' ] && grep -q -- '-O1' "$work/cc.log"; check "run: a source edit clears the speed hint" $? "out=[$out] cc=$(cat "$work/cc.log")"

# vu run keeps each program's binary (in $XDG_CACHE_HOME/vu/run): a second run calls no C compiler,
# an edit rebuilds, and VU_RUN_CACHE=off always builds
printf 'fn main():\n  print("one")\n' > "$work/sc.vu"
out1=$($VU run "$work/sc.vu" 2>&1); : > "$work/cc.log"; out2=$($VU run "$work/sc.vu" 2>&1)
[ "$out1" = "one" ] && [ "$out2" = "one" ] && [ ! -s "$work/cc.log" ]; check "run: a second run uses the kept binary" $? "out=[$out1][$out2] cc=$(cat "$work/cc.log")"
printf 'fn main():\n  print("two")\n' > "$work/sc.vu"
: > "$work/cc.log"; out=$($VU run "$work/sc.vu" 2>&1)
[ "$out" = "two" ] && [ -s "$work/cc.log" ]; check "run: an edited program is built again" $? "out=[$out]"
: > "$work/cc.log"; out=$($VU run --release "$work/sc.vu" 2>&1)
[ "$out" = "two" ] && grep -q -- '-O3' "$work/cc.log"; check "run: other options keep their own binary" $? "out=[$out] cc=$(cat "$work/cc.log")"
: > "$work/cc.log"; out=$(VU_RUN_CACHE=off $VU run "$work/sc.vu" 2>&1)
[ "$out" = "two" ] && [ -s "$work/cc.log" ]; check "run: VU_RUN_CACHE=off always builds" $? "out=[$out]"
rm -rf "$work/cache"; $VU run "$work/sc.vu" >/dev/null; $VU run --release "$work/sc.vu" >/dev/null
n=$(ls "$work/cache/vu/run" | wc -l)
[ "$n" -eq 4 ]; check "run: two files kept for each program and options" $? "n=$n $(ls "$work/cache/vu/run")"
cp "$work/sc.vu" "$work/gone.vu"; $VU run "$work/gone.vu" >/dev/null; rm "$work/gone.vu"
n1=$(ls "$work/cache/vu/run" | wc -l); printf 'fn main():\n  print("3")\n' > "$work/sc.vu"; $VU run "$work/sc.vu" >/dev/null
n2=$(ls "$work/cache/vu/run" | wc -l)
[ "$n1" -eq 6 ] && [ "$n2" -eq 4 ]; check "run: a program whose file is gone is dropped" $? "n=$n1 then $n2"
for i in $(seq 1 66); do printf 'fn main():\n  print("%d")\n' $i > "$work/p$i.vu"; done
for i in $(seq 1 66); do $VU run "$work/p$i.vu" >/dev/null; done
n=$(ls "$work/cache/vu/run" | wc -l); out=$(cat "$work/cache/vu/run"/*.key | grep -c "/p1.vu$")
[ "$n" -eq 128 ] && [ "$out" -eq 0 ]; check "run: the 64 programs used last are kept" $? "n=$n p1=$out"

# vu check --caps: what main asks for, and no C compiler
printf 'fn main(fs: Fs, net: Net):\n  print("x")\n' > "$work/cap.vu"
: > "$work/cc.log"; out=$($VU check --caps "$work/cap.vu" 2>&1); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "^  fs   files" && echo "$out" | grep -q "^  net  the network" && ! echo "$out" | grep -q "^  os" && [ ! -s "$work/cc.log" ]
check "check --caps: lists main's capabilities, and nothing else" $? "rc=$rc out=[$out]"
out=$($VU check --caps "$work/ok.vu" 2>&1)
echo "$out" | grep -q "uses nothing outside itself"; check "check --caps: a program with none says so" $? "[$out]"
out=$($VU check --caps "$work/bad.vu" 2>&1); rc=$?
[ $rc -eq 1 ]; check "check --caps: a program with errors reports them (exit 1)" $? "rc=$rc [$out]"

# vu def NAME FILE: where a name is defined in the program's modules; vu check --dups: names defined in several
mkdir -p "$work/defs"
printf 'import helpers\n\nconst LIMIT = 3\n\ntype Box:\n  n: Int = 1\n\nfn pick(x: Int) -> Int:\n  return x\n\nfn main():\n  print("{pick(helpers.pick(LIMIT))}")\n' > "$work/defs/main.vu"
printf 'fn pick(x: Int) -> Int:\n  return x + 1\n\nfn only_here() -> Int:\n  return 2\n' > "$work/defs/helpers.vu"
: > "$work/cc.log"; out=$($VU def pick "$work/defs/main.vu" 2>&1); rc=$?
want="$work/defs/main.vu:8: fn pick(x: Int) -> Int:
$work/defs/helpers.vu:1: fn pick(x: Int) -> Int:"
[ $rc -eq 0 ] && [ "$(echo "$out" | sort)" = "$(echo "$want" | sort)" ] && [ ! -s "$work/cc.log" ]; check "def: every module's definition, with its line" $? "rc=$rc out=[$out]"
out=$($VU def Box "$work/defs/main.vu" 2>&1)
[ "$out" = "$work/defs/main.vu:5: type Box:" ]; check "def: a type" $? "[$out]"
out=$($VU def missing "$work/defs/main.vu" 2>&1); rc=$?
[ $rc -eq 1 ] && echo "$out" | grep -q "no function, type, const or method named missing"; check "def: an unknown name exits 1" $? "rc=$rc [$out]"
out=$($VU check --dups "$work/defs/main.vu" 2>/dev/null); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "^pick: " && ! echo "$out" | grep -q "only_here"; check "check --dups: lists names defined in more than one module" $? "rc=$rc [$out]"

# VU_ONE_THREAD (the runtime's per-thread state as plain statics): only for a program that runs its Vu
# code on one thread: not with tasks, par loops, exported functions, or C glue that mentions threads
mkdir -p "$work/ot"
printf 'fn main():\n  print("{1.5}")\n' > "$work/ot/plain.vu"
printf 'fn show(own xs: [Int]):\n  print("{xs.len}")\n\nfn main():\n  spawn show([1, 2])\n' > "$work/ot/spawn.vu"
printf 'fn main():\n  var out = [0] * 100\n  par for i in 0..100:\n    out[i] = i\n  print("{out[99]}")\n' > "$work/ot/par.vu"
printf 'export fn add(a: Int, b: Int) -> Int:\n  return a + b\n\nfn main():\n  print("{add(1, 2)}")\n' > "$work/ot/export.vu"
printf 'static int64_t seven(void) { return 7; }\n' > "$work/ot/calm.c"
printf '#include <pthread.h>\nstatic int64_t seven(void) { return 7; }\n' > "$work/ot/threads.c"
for g in calm threads; do
  printf 'extern "%s.c":\n  fn seven(ffi: Ffi) -> Int\n\nfn main(ffi: Ffi):\n  print("{seven(ffi)}")\n' "$g" > "$work/ot/glue_$g.vu"
done
for p in plain spawn par export glue_calm glue_threads; do
  (cd "$work/ot" && $VU build $p.vu -o $p --emit-c $p.c >/dev/null 2>&1)
done
for p in plain glue_calm; do
  grep -q '^#define VU_ONE_THREAD 1' "$work/ot/$p.c" && [ "$("$work/ot/$p")" != "" ]; check "one thread: $p.vu keeps its per-thread state static" $? "$(head -1 "$work/ot/$p.c")"
done
for p in spawn par export glue_threads; do
  [ -s "$work/ot/$p.c" ] && ! grep -q '^#define VU_ONE_THREAD' "$work/ot/$p.c"; check "one thread: not for $p.vu" $? "$(head -1 "$work/ot/$p.c")"
done

# --pgo ARGS: built with counters, each training run (through sh: its own redirections win over the
# discarded output), then built with the profile; the binary does what a plain build does
mkdir -p "$work/pgo"
printf 'fn main():\n  var t = 0\n  for i in 0..arg(1, 10) * 1000:\n    if i %% 3 == 0: t += i\n  print("{t}")\n' > "$work/pgo/p.vu"
# Capture both descriptors. An inherited fd on the watchdog used to
# leave this substitution blocked for the full timeout under dash.
started=$SECONDS
: > "$work/cc.log"; out=$(cd "$work/pgo" && VU_PGO_TIMEOUT=60 $VU build p.vu -o p --pgo "5 > trained.txt" --pgo "7 >> trained.txt" 2>&1); rc=$?
elapsed=$((SECONDS - started))
[ "$elapsed" -lt 60 ]; check "build --pgo: successful training closes its output pipe before the timeout" $? "took ${elapsed}s"
[ $rc -eq 0 ] && [ "$("$work/pgo/p" 4)" = 2667333 ] \
  && [ "$(tr '\n' ' ' < "$work/pgo/trained.txt")" = "4165833 8167833 " ] \
  && grep -q -- '-fprofile-generate=' "$work/cc.log" && grep -q -- '-fprofile-use=' "$work/cc.log" && grep -q -- '-O3' "$work/cc.log" \
  && [ "$(ls "$work/pgo")" = "$(printf 'p\np.vu\ntrained.txt')" ]
check "build --pgo: two training runs, then a binary built with their profile (and nothing left behind)" $? "rc=$rc out=[$out] trained=[$(cat "$work/pgo/trained.txt" 2>/dev/null)] files=[$(ls "$work/pgo" | tr '\n' ' ')] cc=$(cat "$work/cc.log")"
out=$(cd "$work/pgo" && $VU build p.vu -o q --pgo "5; exit 127" 2>&1); rc=$?
[ $rc -eq 3 ] && [ "$out" = 'vu: the training run --pgo "5; exit 127" failed (exit status 127)' ] && [ ! -e "$work/pgo/q" ]; check "build --pgo: a training run that fails stops the build" $? "rc=$rc out=[$out]"
start=$(date +%s); out=$(cd "$work/pgo" && VU_PGO_TIMEOUT=2 $VU build p.vu -o q --pgo "5; sleep 31" 2>&1); rc=$?; took=$(( $(date +%s) - start ))
[ $rc -eq 3 ] && [ "$out" = 'vu: the training run --pgo "5; sleep 31" took more than 2 s (VU_PGO_TIMEOUT)' ] && [ $took -lt 20 ] && ! pgrep -f "sleep 31" >/dev/null
check "build --pgo: a training run past VU_PGO_TIMEOUT is stopped, with what it started" $? "rc=$rc took=${took}s out=[$out]"
out=$(cd "$work/pgo" && $VU build p.vu -o q --pgo 5 --debug 2>&1); rc=$?
[ $rc -eq 2 ] && case "$out" in "vu: --pgo makes an optimized binary"*) true ;; *) false ;; esac; check "build --pgo --debug: refused" $? "rc=$rc out=[$out]"
# par loops' pool sized by the cores the program may run on (taskset, a container's cpuset), not the
# cores online: the threads it has after a par loop, from /proc (Linux, with taskset and 3 cores or more)
if [ "$(uname -s)" = Linux ] && command -v taskset >/dev/null && [ "$(nproc --all)" -ge 3 ]; then
  mkdir -p "$work/aff"
  cat > "$work/aff/p.vu" <<'VU'
fn threads(fs: Fs) -> Str:
  let st = fs.read("/proc/self/status") else ""
  for line in st.split("\n"):
    if line.startswith("Threads:"): return line.split()[1]
  return "?"

fn main(fs: Fs):
  var xs = [0] * 1000000
  par for i in 0..1000000:
    xs[i] = (i * 7919) % 1000
  print("{xs[999999]} {threads(fs)}")
VU
  (cd "$work/aff" && $VU build p.vu -o p >/dev/null 2>&1)
  all=$(env -u OMP_NUM_THREADS -u VU_THREADS "$work/aff/p"); two=$(env -u OMP_NUM_THREADS -u VU_THREADS taskset -c 0,1 "$work/aff/p")
  n=$(nproc --all); [ "$n" -gt 256 ] && n=256
  # (the process has a thread or two besides the pool's, the same in both runs: on 4 cores it had 5
  # threads, and 3 under taskset -c 0,1; so what's compared is the difference, which the cores make)
  set -- $all; a1=$1 at=$2; set -- $two; t1=$1 tt=$2
  [ "$a1" = 81 ] && [ "$t1" = 81 ] && [ $((at - n)) -ge 0 ] && [ $((at - n)) -le 2 ] && [ $((at - n)) = $((tt - 2)) ]
  check "par loops' pool: as many threads as the cores the program may use (taskset -c 0,1: 2)" $? "all=[$all] (cores $n) two=[$two]"
fi
# clang, where it's there with llvm-profdata (Linux; macOS's cc is clang, checked above)
if [ "$(uname -s)" = Linux ] && command -v clang >/dev/null && { command -v llvm-profdata >/dev/null || command -v "llvm-profdata-$(clang --version | sed -n 's/.*clang version \([0-9]*\).*/\1/p' | head -1)" >/dev/null; }; then
  out=$(cd "$work/pgo" && CC=clang $VU build p.vu -o pc --pgo 5 2>&1); rc=$?
  [ $rc -eq 0 ] && [ "$("$work/pgo/pc" 4)" = "$("$work/pgo/p" 4)" ]; check "build --pgo with clang (llvm-profdata)" $? "rc=$rc out=[$out]"
fi

# Loop versioning's own cost (range proofs, copies of loops: c4_stmt.vu): a program of many loops
# checks at most 3 times as long as with versioning off. (A box search on every loop once made it 5
# times, and vtsc's check 55% slower, unseen by the timings of smaller programs.) Medians of 3.
{
  for f in $(seq 0 299); do
    printf 'fn f%d(xs: [Int], k: Int) -> Int:\n  var s = 0\n  var ys: [Int] = []\n  for i in 0..xs.len:\n    let a = xs[i] * %d + k\n    if a > 10:\n      s += a %% 13\n    else:\n      s -= (a + i) / 3\n    for j in i..xs.len:\n      s += (xs[j] ^ a) & 255\n      if s > 100000: break\n  for x in xs:\n    ys.push(x * %d - k)\n  for y in ys: s += y %% 5\n  return s\n\n' $f $((f % 7 + 1)) $((f + 2))
  done
  printf 'fn main():\n  let xs = [1, 2, 3]\n  var t = 0\n'
  for f in $(seq 0 299); do printf '  t += f%d(xs, %d)\n' $f $f; done
  printf '  print("{t}")\n'
} > "$work/loops.vu"
fe() { for r in 1 2 3; do env "$@" $VU check "$work/loops.vu" --time 2>&1 | sed -n 's/^vu: front end \([0-9.]*\) ms.*/\1/p'; done | sort -n | sed -n 2p; }
with=$(fe VU_NO_VERSIONING=0); without=$(fe VU_NO_VERSIONING=1)
awk -v a="$with" -v b="$without" 'BEGIN { exit !(a != "" && b != "" && a <= 3 * b) }'
check "check: loop versioning costs at most 3 times the front end of the same loops unversioned" $? "versioned ${with} ms, unversioned ${without} ms"

# A pure call in a loop is computed once (ph_enter), but not a function that may eprint a warning and go
# on (pure_why counts eprint with exit as aborting): every pass's warning is printed
printf 'fn clamp(x: Int) -> Int:\n  if x > 1000: exit(3)\n  if x < 0:\n    eprint("warning: negative")\n    return 0\n  var s = 0\n  for i in 0..x: s += 1\n  return s\n\nfn main():\n  let v = 0 - 5\n  var t = 0\n  for i in 0..3: t += clamp(v) + clamp(7)\n  print("{t}")\n' > "$work/warn.vu"
out=$($VU run "$work/warn.vu" 2>&1 >/dev/null | grep -c 'warning: negative')
[ "$out" = 3 ]; check "run: a pure-looking call that may warn and go on is made on every pass" $? "warnings: $out"

# exit and eprint in a loop the pool runs (a map, a sum, a search): a chunk that reaches one jumps out
# as a panic does and runs again in order on the loop's thread (vu_ap_effect), so the first pass's
# exit in order wins, an earlier pass's panic beats a later exit, and warnings come in order
cat > "$work/pexit.vu" <<'VU'
fn work(x: Int) -> Int:
  var h = x
  for i in 0..200:
    h = (h *% 6364136223846793005 +% 1442695040888963407) ^ (h >>> 29)
  return h & 1023

fn check(xs: [Int], x: Int, a: Int, b: Int, pb: Bool) -> Int:
  if x == a:
    eprint("first {x}")
    exit(7)
  if x == b:
    if pb: return xs[x + 300000]
    eprint("second {x}")
    exit(5)
  if x % 40000 == 39999: eprint("warn {x}")
  return work(x)

fn find_big(xs: [Int], a: Int, b: Int, pb: Bool) -> Int:
  for x in xs:
    if check(xs, x, a, b, pb) == 5000: return x
  return -1

fn main():
  let mode = arg(1, 0)
  let a = arg(2, -1)
  let b = arg(3, -1)
  let pb = arg(4, 0) == 1
  var xs: [Int] = []
  for i in 0..200000: xs.push(i)
  print("start")
  if mode == 0:
    var out: [Int] = []
    for x in xs: out.push(check(xs, x, a, b, pb))
    print("{out.len}")
  elif mode == 1:
    var t = 0
    for x in xs: t += check(xs, x, a, b, pb)
    print("{t}")
  else: print("{find_big(xs, a, b, pb)}")
VU
$VU build "$work/pexit.vu" -o "$work/pexit" >/dev/null 2>&1
pe_ok=0; pe_why=""
for mode in 0 1 2; do
  for i in 1 2 3; do
    out=$("$work/pexit" $mode 150007 180001 2>"$work/pe.err"); rc=$?
    [ $rc -eq 7 ] && [ "$out" = "start" ] && [ "$(tr '\n' ' ' < "$work/pe.err")" = "warn 39999 warn 79999 warn 119999 first 150007 " ] || { pe_ok=1; pe_why="mode $mode exit-order: rc=$rc out=[$out] err=[$(head -c 300 "$work/pe.err")]"; }
    out=$("$work/pexit" $mode 100003 150007 1 2>"$work/pe.err"); rc=$?
    [ $rc -eq 7 ] && grep -q "^first 100003$" "$work/pe.err" && ! grep -q panic "$work/pe.err" || { pe_ok=1; pe_why="mode $mode exit-before-panic: rc=$rc err=[$(head -c 300 "$work/pe.err")]"; }
    out=$("$work/pexit" $mode 150007 100003 1 2>"$work/pe.err"); rc=$?
    [ $rc -eq 101 ] && grep -q "panic: index 400003" "$work/pe.err" && ! grep -q "^first" "$work/pe.err" || { pe_ok=1; pe_why="mode $mode panic-before-exit: rc=$rc err=[$(head -c 300 "$work/pe.err")]"; }
  done
done
check "run: exit and eprint in a loop on the pool (map, sum, search) take effect as in order" $pe_ok "$pe_why"

# check, run and build --debug parse loops without the parallel forms the optimizer would choose from
# (every loop runs as written there): the same output as an optimized build that runs them on the
# pool, and the same error from a loop's body as build gives
out=$($VU run cli/par_loops.vu 2>&1); want=$($VU run --release cli/par_loops.vu 2>&1)
[ "$out" = "$want" ] && [ "$out" = "13333 812164 812165 10002199696 999949 8 20000 n0! 10002199696" ]; check "run: loops a release build runs on the pool (map, filter, elements, sum, max, search, for var) give its output" $? "out=[$out] release=[$want]"
for k in 1 2 3; do
  case $k in 1) pat='s/ys.push(work(x))/ys.push(work("x"))/' ;; 2) pat='s/zs\[i\] = work(i) + 1/zs[i] = work(i) + "1"/' ;; 3) pat='s/w = work(w)/w = label(w)/' ;; esac
  sed "$pat" cli/par_loops.vu > "$work/pbad$k.vu"
  out=$($VU check "$work/pbad$k.vu" 2>&1); rc=$?
  want=$($VU build "$work/pbad$k.vu" -o "$work/x" 2>&1)
  [ $rc -eq 1 ] && [ -n "$out" ] && [ "$out" = "$want" ]; check "check: an error in a loop with a parallel form ($k) is build's" $? "rc=$rc out=[$out] build=[$want]"
done

# functions that run at most once, at the end of the process (onecall_prepare in c5_build.vu), skip
# their last frees, as main does; a once function followed by a loop (setup) or by a call of the
# program's functions keeps them, and so does a function called in a loop, twice, recursively, through
# a closure or a function value, in a comprehension or a while condition, from a function called in a
# loop, or as x.f()
$VU build targeted/3850_onecall_drops.vu -o "$work/oc" --emit-c "$work/oc.c" >/dev/null 2>&1
out=$(python3 -c '
import re, sys, bisect
s = open(sys.argv[1]).read()
heads = [(m.start(), m.group(1)) for m in re.finditer(r"\n(?:VU_FN |static )[^\n;]*?\b(fn_\w+|vu_main)\(", s)]
pos = [h[0] for h in heads]
idx = [bisect.bisect_right(pos, m.start()) - 1 for m in re.finditer(r"VU_EXIT_DROP\(", s)]
print(" ".join(sorted({heads[i][1] for i in idx if i >= 0})))
' "$work/oc.c" 2>&1)
[ "$out" = "fn_last_inner fn_last_phase vu_main" ]; check "build: only functions that run at most once, at the end, skip their last frees" $? "out=[$out]"

# The ./vu script finds compiler/vuc from $0 without a subshell (absolute, relative, from another folder,
# with a stale PWD from the parent process): the standard library is found each way
printf 'import data\nfn main():\n  print("{data.popcount(255)}")\n' > "$work/std.vu"
vu_abs=$(cd .. && pwd)/vu
for how in abs rel stale; do
  case $how in
    abs) out=$(cd "$work" && "$vu_abs" run std.vu 2>&1) ;;
    rel) out=$(cd .. && ./vu run "$work/std.vu" 2>&1) ;;
    stale) out=$(cd .. && PWD=/ ./vu run "$work/std.vu" 2>&1) ;;
  esac
  [ "$out" = "8" ]; check "the vu script finds the compiler and std ($how)" $? "out=[$out]"
done
# A quick build without CC uses the first clang on PATH (found without a shell), skipping a folder named clang
if command -v clang >/dev/null 2>&1; then
  mkdir -p "$work/p1/clang" "$work/p2"
  printf '#!/bin/sh\necho "$*" >> "%s/clang.log"\nexec %s "$@"\n' "$work" "$(command -v clang)" > "$work/p2/clang"; chmod +x "$work/p2/clang"
  : > "$work/clang.log"; out=$(env -u CC PATH="$work/p1:$work/p2:$PATH" VU_RUN_CACHE=off $VU run "$work/ok.vu" 2>&1)
  [ "$out" = "42" ] && grep -q -- '-O1' "$work/clang.log"; check "run: a quick build without CC uses clang from PATH" $? "out=[$out] log=$(cat "$work/clang.log")"
  out=$(env -u CC PATH="$work/p1:/usr/bin:/bin" VU_RUN_CACHE=off $VU run "$work/ok.vu" 2>&1)
  [ "$out" = "42" ]; check "run: a folder named clang on PATH isn't taken for clang" $? "out=[$out]"
fi
# macOS: a program's C library functions are bound to the libraries that define them (libsystem_c...),
# not looked up through libSystem at every launch, with VU_SYSLIBS=1 (Round 23C); by default, and with CC, libSystem
if [ "$(uname -s)" = Darwin ] && command -v dyld_info >/dev/null 2>&1; then
  env -u CC VU_SYSLIBS=1 $VU build "$work/ok.vu" -o "$work/sl1" >/dev/null 2>&1
  env -u CC $VU build "$work/ok.vu" -o "$work/sl0" >/dev/null 2>&1
  o1=$("$work/sl1" 2>&1); o0=$("$work/sl0" 2>&1)
  d1=$(dyld_info -fixups "$work/sl1" | grep -c 'bind  libsystem_c/'); d0=$(dyld_info -fixups "$work/sl0" | grep -c 'bind  libsystem_')
  [ "$o1" = "42" ] && [ "$o0" = "42" ] && [ "$d1" -gt 0 ] && [ "$d0" -eq 0 ]; check "build (macOS): VU_SYSLIBS=1 binds C library functions to their own libraries; by default libSystem" $? "out=[$o1/$o0] binds=[$d1/$d0]"
  : > "$work/cc.log"; VU_SYSLIBS=1 $VU build "$work/ok.vu" -o "$work/sl2" >/dev/null 2>&1
  ! grep -q -- '-lsystem_c' "$work/cc.log"; check "build (macOS): CC set leaves libSystem's binding alone" $? "cc=$(cat "$work/cc.log")"
fi
# macOS: main's 256 MB stack is linked in (-stack_size, Round 24B): no pthread_create for it; CC set,
# --san and VU_MAIN_LINK=0 keep the thread
if [ "$(uname -s)" = Darwin ]; then
  env -u CC $VU build "$work/ok.vu" -o "$work/ms1" >/dev/null 2>&1
  env -u CC VU_MAIN_LINK=0 $VU build "$work/ok.vu" -o "$work/ms0" >/dev/null 2>&1
  o1=$("$work/ms1" 2>&1); o0=$("$work/ms0" 2>&1)
  s1=$(otool -l "$work/ms1" | grep -c 'stacksize 268435456'); s0=$(otool -l "$work/ms0" | grep -c 'stacksize 268435456')
  p1=$(nm -u "$work/ms1" | grep -c '_pthread_create$'); p0=$(nm -u "$work/ms0" | grep -c '_pthread_create$')
  [ "$o1" = "42" ] && [ "$o0" = "42" ] && [ "$s1" -eq 1 ] && [ "$s0" -eq 0 ] && [ "$p1" -eq 0 ] && [ "$p0" -eq 1 ]; check "build (macOS): main's stack is linked in, no thread for it; VU_MAIN_LINK=0 keeps the thread" $? "out=[$o1/$o0] stack=[$s1/$s0] create=[$p1/$p0]"
  : > "$work/cc.log"; $VU build "$work/ok.vu" -o "$work/ms2" >/dev/null 2>&1
  ! grep -q -- '-stack_size' "$work/cc.log"; check "build (macOS): CC set links no stack size" $? "cc=$(cat "$work/cc.log")"
fi

# A program on one thread reads VU_PANIC from the environment itself (VU_SOLO, Round 24E): the same
# answers getenv gave, for the name alone, a longer name, a longer value and an empty one
printf 'fn main():\n  let xs = [1, 2]\n  print("{xs[arg(1, 5)]}")\n' > "$work/pj.vu"
$VU build "$work/pj.vu" -o "$work/pj" >/dev/null 2>&1
e1=$(VU_PANIC=json "$work/pj" 2>&1); r1=$?
e2=$(env XVU_PANIC=json VU_PANICX=json "$work/pj" 2>&1)
e3=$(VU_PANIC=jsonx "$work/pj" 2>&1)
e4=$(VU_PANIC= "$work/pj" 2>&1)
[ $r1 -eq 101 ] && [ "${e1:0:1}" = "{" ] && [ "${e2:0:6}" = "panic:" ] && [ "${e3:0:6}" = "panic:" ] && [ "${e4:0:6}" = "panic:" ]; check "run: VU_PANIC=json read by a one-thread program as getenv would" $? "rc=$r1 [$e1] [$e2] [$e3] [$e4]"
# macOS: a one-thread program imports no stdio locks, thread-local, stack bounds or getenv, and one
# with no map makes no hash key (getentropy); a map brings it back (Round 24E)
if [ "$(uname -s)" = Darwin ]; then
  printf 'fn main():\n  var m: {Str: Int} = {}\n  m["k"] = arg(1, 7)\n  print("{m["k"]}")\n' > "$work/hm.vu"
  env -u CC $VU build "$work/ok.vu" -o "$work/so1" >/dev/null 2>&1
  env -u CC $VU build "$work/hm.vu" -o "$work/so2" >/dev/null 2>&1
  o1=$("$work/so1" 2>&1); o2=$("$work/so2" 2>&1)
  u1=$(nm -u "$work/so1" | grep -cE '^_(flockfile|getenv|getentropy|pthread_self|pthread_get_stacksize_np|pause)$|tlv_bootstrap')
  g2=$(nm -u "$work/so2" | grep -c '^_getentropy$')
  [ "$o1" = "42" ] && [ "$o2" = "7" ] && [ "$u1" -eq 0 ] && [ "$g2" -eq 1 ]; check "build (macOS): a one-thread program's imports trimmed; a map makes the hash key" $? "out=[$o1/$o2] imports=[$u1] entropy=[$g2]"
fi

# VU_CACHE: a hit is a hard link to the cached binary (macOS checks a new file the first time it runs,
# one at a time across the machine), the output is replaced, never written into (a second program built
# onto a link leaves the cached one as it was), and -o /dev/null stays a device
cw=$(mktemp -d)
printf 'fn main():\n  print("one")\n' > "$cw/a.vu"; printf 'fn main():\n  print("two")\n' > "$cw/b.vu"
VU_CACHE="$cw/c" $VU build "$cw/a.vu" -o "$cw/a1" >/dev/null 2>&1
VU_CACHE="$cw/c" $VU build "$cw/a.vu" -o "$cw/a2" >/dev/null 2>&1
i1=$(ls -i "$cw/a1" | awk '{print $1}'); i2=$(ls -i "$cw/a2" | awk '{print $1}')
VU_CACHE="$cw/c" $VU build "$cw/b.vu" -o "$cw/a2" >/dev/null 2>&1
VU_CACHE="$cw/c" $VU build "$cw/a.vu" -o /dev/null >/dev/null 2>&1; rn=$?
oa=$("$cw/a1"); ob=$("$cw/a2")
[ -n "$i1" ] && [ "$i1" = "$i2" ] && [ "$oa" = one ] && [ "$ob" = two ] && [ $rn -eq 0 ] && [ -c /dev/null ]
check "VU_CACHE: a hit is a link to the cached binary; building onto it leaves the cache as it was" $? "inodes=[$i1/$i2] out=[$oa/$ob] rc=$rn"
rm -rf "$cw"
# a function that eprints and goes on prints at every call: not computed once (once_call), at compile
# time (ce_fns) or shared between calls (cse_key), with constant arguments, in a written-out loop or not
cat > "$work/ep.vu" <<'EOF'
fn f(n: Int) -> Int:
  var s = 0
  for i in 0..n: s += i
  if n == 3: eprint("three")
  return s

fn main():
  var s = 0
  for r in 0..3:
    s += f(3)
  for r in 0..2:
    for d in 2..4:
      s += f(d) + f(d)
  print("{s}")
EOF
$VU build "$work/ep.vu" -o "$work/ep" >/dev/null 2>&1; eo=$("$work/ep" 2>"$work/ep.err"); en=$(grep -c three "$work/ep.err")
[ "$eo" = 25 ] && [ "$en" = 7 ]; check "build: a function that eprints and goes on runs at every call (constant arguments, written-out loops, twice in one expression)" $? "out=[$eo] eprints=$en (want 25, 7)"
# macOS: CC naming the Mac's own compiler (clang, /usr/bin/clang, gcc) still finds Homebrew's OpenSSL
if [ "$(uname -s)" = Darwin ] && [ -n "$(ls /opt/homebrew/opt/openssl*/include/openssl/ssl.h /usr/local/opt/openssl*/include/openssl/ssl.h 2>/dev/null)" ]; then
  printf 'import web\nfn main():\n  print("tls")\n' > "$work/tls.vu"
  r=""; for c in clang /usr/bin/clang gcc; do CC=$c $VU build "$work/tls.vu" -o "$work/tls" >/dev/null 2>"$work/tls.err" && r="$r$("$work/tls") " || r="$r[$c: $(head -c 200 "$work/tls.err")] "; done
  [ "$r" = "tls tls tls " ]; check "build (macOS): CC=clang, /usr/bin/clang or gcc finds Homebrew's OpenSSL" $? "$r"
fi

echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
