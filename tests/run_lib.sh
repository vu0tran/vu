#!/bin/sh
# vu build --lib: tests/lib/words.vu as a shared library and its header. A C program calls every
# exported function from one thread and then eight (tests/lib/driver.c), plain and with
# AddressSanitizer/LeakSanitizer/UBSan; Python calls it through ctypes against the same functions in
# Python (tests/lib/model.py), plain and (Linux) with AddressSanitizer preloaded; only the exported
# functions are visible; a panic ends the caller with the report; and what --lib refuses.
d="$(cd "$(dirname "$0")" && pwd)"
VU=${VU:-"$d/../vu"}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
pass=0; fail=0
check() {  # name, condition result (0 = ok), detail
  if [ "$2" -eq 0 ]; then pass=$((pass+1)); echo "ok    $1"; else fail=$((fail+1)); echo "FAIL  $1: $3"; fi
}
ext=so; [ "$(uname -s)" = Darwin ] && ext=dylib
cc=${CC:-cc}
mkdir "$work/plain" "$work/san"
cp "$d/lib/words.vu" "$work/plain/"
out=$(cd "$work/plain" && $VU build --lib words.vu 2>&1); rc=$?
[ $rc -eq 0 ] && [ -f "$work/plain/libwords.$ext" ] && [ -f "$work/plain/words.h" ]
check "build --lib: libwords.$ext and words.h next to the source" $? "rc=$rc $out $(ls "$work/plain")"

if [ "$ext" = dylib ]; then syms=$(nm -gU "$work/plain/libwords.dylib" | awk '{print $3}' | sed 's/^_//' | sort | tr '\n' ' ')
else syms=$(nm -D --defined-only "$work/plain/libwords.so" | awk '{print $3}' | sort | tr '\n' ' '); fi
want="add boom check_name count_words evens exclaim flip greet half mean next_byte nothing psum reverse_bytes scaled squares total "
[ "$syms" = "$want" ]; check "only the exported functions are visible" $? "[$syms]"

$cc -O1 -I"$work/plain" "$d/lib/driver.c" -o "$work/drv" -L"$work/plain" -lwords -Wl,-rpath,"$work/plain" -lpthread 2>"$work/cc.err"
out=$("$work/drv" 2>&1); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "checks passed"; check "C calls every function, from 1 and 8 threads" $? "rc=$rc $out $(head -5 "$work/cc.err")"

$VU build --lib --san "$d/lib/words.vu" -o "$work/san/libwords.$ext" 2>&1 | tail -3
$cc -fsanitize=address,undefined -g -I"$work/san" "$d/lib/driver.c" -o "$work/drvs" "$work/san/libwords.$ext" -Wl,-rpath,"$work/san" -lpthread 2>"$work/cc.err"
out=$("$work/drvs" 2>&1); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "checks passed" && ! echo "$out" | grep -q "Sanitizer"; check "the same with AddressSanitizer, LeakSanitizer and UBSan" $? "rc=$rc $(echo "$out" | head -20) $(head -5 "$work/cc.err")"

# loops on threads in a library's functions that can fail: a chunk's panic on another thread comes back
# as the call's error, the calls after it are right and still on threads, from 8 threads at once, and
# in a child of fork (which has none of the pool's threads). The expected values: lib/par.vu's loops
# in Python (983068583 777994 150003246990).
mkdir "$work/par"
cp "$d/lib/par.vu" "$work/par/"
out=$(cd "$work/par" && $VU build --lib par.vu 2>&1); rc=$?
$cc -O1 -I"$work/par" "$d/lib/par_driver.c" -o "$work/pdrv" -L"$work/par" -lpar -Wl,-rpath,"$work/par" -lpthread 2>"$work/cc.err"
out=$("$work/pdrv" 983068583 777994 150003246990 2>&1); rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "checks passed"; check "loops on threads in a library: panics come back as errors, from 8 threads, after fork" $? "rc=$rc $out $(head -5 "$work/cc.err")"

for s in 1 2 3; do
  out=$(python3 "$d/lib/model.py" "$work/plain/libwords.$ext" --seed $s 2>&1); rc=$?
  [ $rc -eq 0 ]; check "Python (ctypes) against the same functions in Python, seed $s" $? "$out"
done
if [ "$ext" = so ]; then
  asan=$($cc -print-file-name=libasan.so)
  if [ -f "$asan" ]; then
    out=$(LD_PRELOAD="$asan" ASAN_OPTIONS=detect_leaks=0 python3 "$d/lib/model.py" "$work/san/libwords.so" --rounds 500 2>&1); rc=$?
    [ $rc -eq 0 ] && ! echo "$out" | grep -q "Sanitizer"; check "Python with AddressSanitizer preloaded" $? "$(echo "$out" | head -20)"
  fi
fi

out=$(python3 -c "
import ctypes as C, sys
L = C.CDLL(sys.argv[1]); L.boom.restype = C.c_int64; L.boom.argtypes = [C.c_int64]
print(L.boom(1)); sys.stdout.flush(); L.boom(5); print('after the panic')" "$work/plain/libwords.$ext" 2>&1); rc=$?
[ $rc -eq 101 ] && echo "$out" | grep -q "^2$" && echo "$out" | grep -q "panic: index 5 out of bounds for a list of length 2" && ! echo "$out" | grep -q after
check "a panic ends the calling process (101) with the report" $? "rc=$rc $out"

printf 'fn main():\n  print("{exclaim("x")}")\nexport fn exclaim(s: Str) -> Str:\n  return s + "!"\n' > "$work/both.vu"
out=$($VU run "$work/both.vu" 2>&1)
[ "$out" = "x!" ]; check "a program can export functions and call them" $? "$out"
out=$(cd "$work" && $VU build --lib both.vu 2>&1); rc=$?
[ $rc -eq 0 ] && [ -f "$work/libboth.$ext" ]; check "a library may have a main (it isn't run)" $? "rc=$rc $out"

printf 'fn f() -> Int:\n  return 1\nfn main():\n  print("{f()}")\n' > "$work/none.vu"
out=$($VU build --lib "$work/none.vu" 2>&1); rc=$?
[ $rc -eq 2 ] && echo "$out" | grep -q "marked 'export fn'"; check "--lib without an export fn is refused" $? "rc=$rc $out"
printf 'fn feed(own c: Chan[Int]):\n  c.send(1)\nexport fn f() -> Int:\n  let c: Chan[Int] = chan(1)\n  spawn feed(c)\n  return 1\n' > "$work/tasks.vu"
out=$($VU build --lib "$work/tasks.vu" 2>&1); rc=$?
[ $rc -eq 2 ] && echo "$out" | grep -q "can't use tasks or channels"; check "--lib refuses tasks and channels" $? "rc=$rc $out"
printf 'export fn puts(s: Str) -> Int:\n  return s.len\n' > "$work/clash.vu"
out=$($VU build --lib "$work/clash.vu" -o "$work/libclash.$ext" 2>&1); rc=$?
[ $rc -eq 1 ] && echo "$out" | grep -q "already the C library's"; check "an export named like a C library function: told to rename it" $? "rc=$rc $(echo "$out" | tail -2)"
out=$($VU run --lib "$work/both.vu" 2>&1); rc=$?
[ $rc -eq 2 ]; check "--lib is only for build" $? "rc=$rc $out"

# --glue FILE.c (a library's own C, calling Vu functions that aren't exported, some only from a nested
# header or through a macro), -o NAME.o (an object for another program's link) and the split build, in
# every combination; only the exported functions and the glue's are visible
cp "$d/lib/glued.vu" "$d/lib/glue_driver.c" "$work/"; cp -r "$d/lib/glue" "$work/glue"
want="101 1 ab!:7 6 6 2 - 0 panic: index 9 out of bounds for a list  empty"
XDG_CACHE_HOME="$work/cache"; export XDG_CACHE_HOME
for sp in off always; do for o in glued.o libglued.$ext; do for f in "" --debug --san; do
  s=""; [ "$f" = --san ] && s="-fsanitize=address,undefined"
  out=$(cd "$work" && rm -f $o && VU_SPLIT=$sp VU_SPLIT_LINES=20 $VU build --lib $f --glue glue/glue.c glued.vu -o $o 2>&1 && $cc -w $s glue_driver.c $o -Wl,-rpath,"$work" -lpthread -lm -o gdrv 2>&1 && ./gdrv 2>&1)
  [ "$out" = "$want" ]; check "--glue $o ${f:-optimized}, split $sp" $? "$(echo "$out" | head -8)"
done; done
  syms=$(cd "$work" && VU_SPLIT=$sp VU_SPLIT_LINES=20 $VU build --lib --glue glue/glue.c glued.vu -o glued.o && nm -g glued.o | awk '$2 ~ /^[TDBSC]$/ {print $3}' | sed 's/^_//' | sort | tr '\n' ' ')
  [ "$syms" = "counter ex_boom ex_len glue_show glue_sum glue_value " ]; check "the object shows only the library's functions, split $sp" $? "[$syms]"
done

# an edit to any file the glue includes, however it names it, is seen by the caches
gv() { (cd "$work" && VU_SPLIT=$sp VU_SPLIT_LINES=20 VU_CACHE=$vc CPATH="$work/cp" $VU build --lib --glue glue/glue.c glued.vu -o glued.o 2>&1 && $cc -w glue_driver.c glued.o -lpthread -lm -o gdrv 2>&1 && ./gdrv | cut -d' ' -f1); }
mkdir -p "$work/cp"
for sp in off always; do for vc in "" "$work/vcache"; do
  got=""
  deep='#include "deep/c.h"'
  printf '%s\n#include <zz.h>\n' "$deep" > "$work/glue/inc/a.h"
  for v in 1 2; do echo "#define A_VALUE $v" > "$work/cp/zz.h"; got="$got $(gv)"; done
  printf '%s\n#define H "b.h"\n#include H\n' "$deep" > "$work/glue/inc/a.h"
  for v in 3 4; do echo "#define A_VALUE $v" > "$work/glue/inc/b.h"; got="$got $(gv)"; done
  printf '%s\n#if __has_include("opt.h")\n#include "opt.h"\n#else\n#define A_VALUE 5\n#endif\n' "$deep" > "$work/glue/inc/a.h"
  rm -f "$work/glue/inc/opt.h"; got="$got $(gv)"
  echo '#define A_VALUE 6' > "$work/glue/inc/opt.h"; got="$got $(gv)"
  [ "$got" = " 2 3 4 5 6 7" ]; check "an edit to a file the glue includes is built, split $sp, VU_CACHE ${vc:+on}" $? "[$got]"
done; done

# two libraries' objects in one program; --c-only; what's refused
sed 's/ex_len/ex2_len/;s/ex_boom/ex2_boom/' "$work/glued.vu" > "$work/two.vu"
printf '#include <stdio.h>\n#include "one.h"\n#include "two.h"\nint main(void) { printf("%%d %%d\\n", (int)ex_len("abc", -1), (int)ex2_len("abcd", -1)); return 0; }\n' > "$work/both_main.c"
cp "$work/glued.vu" "$work/one.vu"
for sp in off always; do
  out=$(cd "$work" && VU_SPLIT=$sp VU_SPLIT_LINES=20 && export VU_SPLIT VU_SPLIT_LINES && $VU build --lib one.vu -o one.o 2>&1 && $VU build --lib two.vu -o two.o 2>&1 && $cc both_main.c one.o two.o -lpthread -lm -o bothm 2>&1 && ./bothm)
  [ "$out" = "6 7" ]; check "two libraries' objects in one program, split $sp" $? "$out"
done
mkdir "$work/conly"; cp "$work/one.vu" "$work/conly/"
out=$(cd "$work/conly" && CC=/nonexistent $VU build --lib --c-only one.vu 2>&1; ls | tr '\n' ' ')
[ "$out" = "one.c one.h one.vu " ]; check "--c-only writes the C and the header, and runs no C compiler" $? "$out"
(cd "$work/conly" && $VU build --lib --emit-c want.c one.vu -o libone.$ext && sed "s/^#include.*//" want.c > w1 && sed "s/^#include.*//" one.c > w2 && cmp w1 w2) > "$work/cmp.log" 2>&1; check "--c-only's C is --emit-c's" $? "$(head -3 "$work/cmp.log")"
out=$($VU build --glue "$work/glue/glue.c" "$work/one.vu" 2>&1); rc=$?
[ $rc -eq 2 ] && echo "$out" | grep -q "extern blocks"; check "--glue without --lib is refused" $? "rc=$rc $out"
out=$($VU build --lib --glue "$work/none.c" "$work/one.vu" 2>&1); rc=$?
[ $rc -eq 2 ] && echo "$out" | grep -q "there's no file"; check "--glue with no such file is refused" $? "rc=$rc $out"
echo 'int bad(void) { return nope; }' > "$work/bad.c"
out=$($VU build --lib --glue "$work/bad.c" "$work/one.vu" -o "$work/bad.o" 2>&1); rc=$?
[ $rc -eq 1 ] && echo "$out" | grep -q "bad.c:1:" && echo "$out" | grep -q "errors in .*bad.c are shown above"; check "an error in the glue names its file and line" $? "rc=$rc $(echo "$out" | head -5)"
unset XDG_CACHE_HOME

# the Python package template (packaging/python): pip builds the Vu code into the wheel
if python3 -m venv "$work/venv" >/dev/null 2>&1; then
  cp -r "$d/../packaging/python" "$work/pkg"
  out=$(cd "$work" && VU="$VU" "$work/venv/bin/pip" install -q ./pkg 2>&1); rc=$?
  if [ $rc -eq 0 ]; then
    out=$("$work/venv/bin/python" "$work/pkg/tests/test_fuzzy.py" 1000 2>&1); rc=$?
    [ $rc -eq 0 ]; check "the Python package template installs with pip and matches pure Python" $? "$out"
  elif echo "$out" | grep -q -i "network\|connection\|resolve"; then echo "skip  the Python package template (pip can't reach the package index)"
  else check "the Python package template installs with pip" 1 "$out"; fi
fi

echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
