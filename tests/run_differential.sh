#!/bin/bash
# Every runnable program, built five ways (gcc -O3, gcc -O0, clang -O3, malloc instead of the node pool,
# and gcc -O3 again with the generated C audited under -Wall -Wextra), must print identical output.
# A difference means the generated C depends on undefined or unspecified behavior somewhere.
cd "$(dirname "$0")"
# The compiler under test: ../vu (compiler/vuc) by default, or another build of it (VU=/path/to/vuc).
export VU=${VU:-"$PWD/../vu"}
self="$PWD/run_differential.sh"
[ "${1:-}" = --one ] || . ./same_c.sh   # (a program built as in a run that passed needn't run again, with VU_SAME)
# One program ("FILE|ARGS"): prints DIFF/WARN lines, then OK or BAD, built and run in a folder of its own.
one() {
  local entry=$1 f args ref="" same=1 out w work key
  f=${entry%%|*}; args=${entry#*|}; work=$(mktemp -d)
  local why="" n=0 same_key=""
  if [ -n "${SAME_STORE:-}" ] && ! same_c_threads "$f"; then
    # (every build below, the audit's C too; the file an argument names goes in by its text)
    same_key=$(for mode in "" "--debug" "CLANG" "--malloc" "--emit-c \"\$SAME_DIR/c.c\""; do
        m=$mode; c=""; [ "$mode" = CLANG ] && m="" && c="CC=clang "
        echo "$c\"\$VU\" build $f $m -o \"\$SAME_DIR/p\" && \"\$SAME_DIR/p\""
      done | same_c_key differential "$(for a in $args; do if [ -f "$a" ]; then cat "$a"; else echo "$a"; fi; done)" "$(cat "$f")")
    [ "$VU_SAME" = 1 ] && [ -n "$same_key" ] && [ -f "$SAME_STORE/$same_key" ] && { touch "$SAME_STORE/$same_key"; echo "OK    $f (built as in a run that passed)"; rm -rf "$work"; return; }
  fi
  # (each build its own file: macOS kills a signed program whose file was overwritten in place since
  # it last ran, exit 137 with no output, which a load-dependent fraction of reruns hit)
  for mode in "" "--debug" "CLANG" "--malloc"; do
    n=$((n+1))
    if [ "$mode" = CLANG ]; then CC=clang $VU build "$f" -o "$work/p$n" >"$work/e" 2>&1 || { same=0; why="[$mode] build: $(head -c 300 "$work/e" | tr '\n' ' ')"; break; }
    else $VU build "$f" $mode -o "$work/p$n" >"$work/e" 2>&1 || { same=0; why="[$mode] build: $(head -c 300 "$work/e" | tr '\n' ' ')"; break; }; fi
    (cd "$work" && OMP_NUM_THREADS=3 timeout 60 ./p$n $args > "$work/o" 2>&1; echo "exit $?" >> "$work/o")
    out=$(md5sum < "$work/o")
    if [ -z "$ref" ]; then ref=$out; cp "$work/o" "$work/o0"
    elif [ "$out" != "$ref" ]; then same=0; why="[$mode] output: $(diff "$work/o0" "$work/o" | head -c 300 | tr '\n' ' ')"; fi
  done
  $VU build "$f" --emit-c "$work/c.c" -o "$work/p" >/dev/null 2>&1
  # -Wno-infinite-recursion: that warning describes the Vu program (a function that can only end
  # through exit() really never returns), not a mistake in the generated C.
  # -Wno-array-bounds -Wno-stringop-overread: gcc 13 with glibc's fortified memcpy and memchr warned on
  # paths that can't run once inlined (vu_find_byte's 16-byte path for a short literal, a channel's
  # element copy into a 40-byte result). Hiding the pointers from gcc instead (an empty asm) doubled
  # split's and find's instructions (522M to 1149M). The sanitizer builds above check real bounds.
  # -Wno-stringop-overflow: the same for writes (vu_chan_copy's 16-byte branch inlined into a receive
  # of an 8-byte Int, which only runs for 16-byte elements). -Wno-restrict: the same for memcpy's
  # overlap check (5410: 18446744073709551611 bytes at a negative offset). Restrict parameters given the
  # same place twice are avoided by the compiler itself (call_user, 2450).
  # (the count depends only on the C and gcc: cached under their hash next to the binaries)
  key=""; [ -n "$VU_CACHE" ] && [ -s "$work/c.c" ] && key="$VU_CACHE/audit5-$( (cat "$work/c.c"; gcc --version) | sha256sum | cut -c1-32)"
  if [ -n "$key" ] && [ -f "$key" ] && { [ "$(cat "$key")" = 0 ] || [ -f "$key.txt" ]; }; then
    w=$(cat "$key"); touch "$key"; [ -f "$key.txt" ] && cp "$key.txt" "$work/w3.txt"
  else
    gcc -std=gnu11 -fwrapv -fopenmp -Wall -Wextra -Wno-unused-parameter -Wno-unused-function -Wno-unused-variable \
        -Wno-unused-but-set-variable -Wno-unknown-pragmas -Wno-infinite-recursion -Wno-array-bounds -Wno-stringop-overread -Wno-stringop-overflow -Wno-restrict -O2 -c "$work/c.c" -o /dev/null > "$work/w.txt" 2>&1
    w=$(grep -c 'warning:' "$work/w.txt")
    # (a fresh audit keeps its first warnings to show: a count alone says nothing of what to fix)
    # (a warning in the generated C itself, c.c:LINE, shows that line too: the C isn't kept)
    if [ "$w" -gt 0 ]; then
      grep -a 'warning:' "$work/w.txt" | head -3 | sed -E 's/^[^:]*c\.c:/c.c:/' | while IFS= read -r wl; do
        echo "        $wl"
        case "$wl" in c.c:[0-9]*) ln=${wl#c.c:}; ln=${ln%%:*}; echo "          | $(sed -n "${ln}p" "$work/c.c" | cut -c1-240)";; esac
      done > "$work/w3.txt"
    fi
    [ -n "$key" ] && [ -s "$work/w3.txt" ] && cp "$work/w3.txt" "$key.txt"
    [ -n "$key" ] && echo "$w" > "$key.$$" && mv "$key.$$" "$key"
  fi
  if [ "$w" -gt 0 ]; then echo "WARN  $f ($w warnings)"; [ -s "$work/w3.txt" ] && cat "$work/w3.txt"; fi
  rm -rf "$work"
  if [ $same -eq 1 ]; then echo "OK    $f"; [ -z "$same_key" ] || [ "$w" -gt 0 ] || : > "$SAME_STORE/$same_key"; else echo "DIFF  $f"; echo "      $why"; fi
}
# (VU_SHARD_LOG=DIR: each program's seconds into DIR/run_differential.sh.tsv, for tests/shard_times)
if [ "${1:-}" = --one ]; then
  t0=$SECONDS; s0=$(date +%s.%N 2>/dev/null)
  one "$2" > "$3"
  [ -n "${VU_SHARD_LOG:-}" ] && printf '%s\t%s\n' "${2%%|*}" "$(awk -v a="$s0" -v b="$(date +%s.%N)" 'BEGIN{printf "%.2f", b - a}')" >> "$VU_SHARD_LOG/run_differential.sh.tsv"
  exit 0
fi

work=$(mktemp -d)
progs=()
for f in valid/*.vu; do progs+=("$f|"); done
for f in targeted/*.vu; do
  grep -q "^# expect: output" "$f" && progs+=("$f|$(sed -n '3s/^# args: //p' "$f")")
done
progs+=("../examples/binarytrees.vu|12" "../examples/nbody.vu|10000" "../examples/spectralnorm.vu|200"
        "../examples/nsieve.vu|6" "../examples/fannkuch.vu|8" "../examples/mandelbrot.vu|200"
        "../examples/render.vu|48 4")
python3 json/gen.py 100 99 "$work/doc.json"
progs+=("../examples/json.vu|$work/doc.json 1")
# SHARD=I/N checks every Nth program from the Ith (the gate runs the suite as N shards side by side);
# VU_DIFF_JOBS programs at a time (default one per core)
shard=${SHARD:-1/1}; si=${shard%/*}; sn=${shard#*/}
jobs=${VU_DIFF_JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 2)}
mkdir -p "$work/res"
# (by measured time when tests/shard_times has the suite's: shard.py; else every Nth program)
bytime=0
if [ "$sn" != 1 ] && printf '%s\n' "${progs[@]%%|*}" | python3 shard.py run_differential.sh "$si" "$sn" > "$work/mine" 2>/dev/null; then bytime=1; fi
mine() {
  if [ $bytime = 1 ]; then grep -qxF "${1%%|*}" "$work/mine"
  else [ $(( ($2 - 1) % sn + 1 )) -eq "$si" ]; fi
}
i=0
for entry in "${progs[@]}"; do
  i=$((i+1)); mine "$entry" "$i" || continue
  printf '%s\0%s\0' "$entry" "$work/res/$i"
done | xargs -0 -n 2 -P "$jobs" "$self" --one
pass=0; fail=0; warn=0
i=0
for entry in "${progs[@]}"; do
  i=$((i+1)); mine "$entry" "$i" || continue
  r=$(cat "$work/res/$i" 2>/dev/null)
  [ -n "$r" ] || r="DIFF  ${entry%%|*} (the runner itself failed)"
  echo "$r" | grep -v '^OK'
  echo "$r" | grep -q '^WARN' && warn=$((warn+1))
  if echo "$r" | grep -q '^OK'; then pass=$((pass+1)); else fail=$((fail+1)); fi
done
rm -rf "$work"
echo "$pass identical across builds, $fail different, $warn with C warnings"
[ $fail -eq 0 ] && [ $warn -eq 0 ]
