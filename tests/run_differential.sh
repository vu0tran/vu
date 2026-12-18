#!/bin/bash
# Compare four builds (GCC, debug, clang and malloc) and audit the
# optimized C with GCC -O2 -Wall -Wextra. Keep both release compilers
# explicit because automatic selection can choose clang for both.
# A difference means the generated C depends on undefined or unspecified behavior somewhere.
cd "$(dirname "$0")"
# The compiler under test: ../vu (compiler/vuc) by default, or another build of it (VU=/path/to/vuc).
export VU=${VU:-"$PWD/../vu"}
self="$PWD/run_differential.sh"
# One program ("FILE|ARGS"): prints DIFF/WARN lines, then OK or BAD, built and run in a folder of its own.
one() {
  local entry=$1 f args same=1 w=0 work key
  f=${entry%%|*}; args=${entry#*|}; work=$(mktemp -d) || return 1
  local why="" n=0
  # (each build its own file: macOS kills a signed program whose file was overwritten in place since
  # it last ran, exit 137 with no output, which a load-dependent fraction of reruns hit)
  local mode driver opts rc
  for mode in GCC --debug CLANG --malloc; do
    n=$((n+1))
    driver=${CC:-}
    case "$mode" in
      GCC) driver=gcc; opts=(--emit-c "$work/c.c") ;;
      CLANG) driver=clang; opts=() ;;
      *) opts=("$mode") ;;
    esac
    if ! CC="$driver" "$VU" build "$f" "${opts[@]}" -o "$work/p$n" >"$work/e" 2>&1; then
      same=0; why="[$mode] build: $(head -c 300 "$work/e" | tr '\n' ' ')"; break
    fi
    (cd "$work" && OMP_NUM_THREADS=3 timeout 60 ./p$n $args > "$work/o" 2>&1
     rc=$?; printf 'exit %s\n' "$rc" >> "$work/o"; [ "$rc" != 124 ]) || {
      same=0; why="[$mode] timed out"; break
    }
    if [ "$n" -eq 1 ]; then mv "$work/o" "$work/o0" || { same=0; why="missing reference"; break; }
    elif ! cmp -s "$work/o0" "$work/o"; then same=0; why="[$mode] output: $(diff "$work/o0" "$work/o" | head -c 300 | tr '\n' ' ')"; fi
  done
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
  # Only successful, warning-free audits are reusable. The old cache
  # counted warnings without checking the compiler's exit status.
  local flags=(-std=gnu11 -fwrapv -fopenmp -Wall -Wextra -Wno-unused-parameter -Wno-unused-function -Wno-unused-variable
               -Wno-unused-but-set-variable -Wno-unknown-pragmas -Wno-infinite-recursion -Wno-array-bounds
               -Wno-stringop-overread -Wno-stringop-overflow -Wno-restrict -O2 -c)
  key=""
  if [ -n "$VU_CACHE" ] && [ -s "$work/c.c" ]; then
    local hash
    hash=$( (cat "$work/c.c"; gcc --version; printf '%s\n' "${flags[@]}") | sha256sum )
    [[ $hash =~ ^[a-f0-9]{64} ]] && key="$VU_CACHE/audit6-${hash:0:64}"
  fi
  if [ -n "$key" ] && [ -f "$key" ] && [ "$(< "$key")" = 0 ]; then
    touch "$key"
  elif [ ! -s "$work/c.c" ]; then
    [ "$same" -eq 0 ] || { same=0; why="no generated C to audit"; }
  elif ! gcc "${flags[@]}" "$work/c.c" -o /dev/null > "$work/w.txt" 2>&1; then
    same=0; why="[audit] $(head -c 300 "$work/w.txt" | tr '\n' ' ')"
  else
    w=$(grep -ac 'warning:' "$work/w.txt")
    # (a fresh audit keeps its first warnings to show: a count alone says nothing of what to fix)
    # (a warning in the generated C itself, c.c:LINE, shows that line too: the C isn't kept)
    if [ "$w" -gt 0 ]; then
      grep -a 'warning:' "$work/w.txt" | head -3 | sed -E 's/^[^:]*c\.c:/c.c:/' | while IFS= read -r wl; do
        echo "        $wl"
        case "$wl" in c.c:[0-9]*) ln=${wl#c.c:}; ln=${ln%%:*}; echo "          | $(sed -n "${ln}p" "$work/c.c" | cut -c1-240)";; esac
      done > "$work/w3.txt"
    fi
    if [ -n "$key" ] && [ "$w" = 0 ]; then
      echo 0 > "$key.$$" && mv "$key.$$" "$key"
    fi
  fi
  if [ "$w" -gt 0 ]; then echo "WARN  $f ($w warnings)"; [ -s "$work/w3.txt" ] && cat "$work/w3.txt"; fi
  rm -rf "$work"
  if [ $same -eq 1 ]; then echo "OK    $f"; else echo "DIFF  $f"; echo "      $why"; fi
}
if [ "${1:-}" = --one ]; then one "$2" > "$3"; exit 0; fi

work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT
progs=()
for f in valid/*.vu; do progs+=("$f|"); done
# One search for all output tests. Read optional line-three arguments
# with shell builtins instead of a process per file in every shard.
grep -l '^# expect: output' targeted/*.vu > "$work/outputs" || exit 1
while IFS= read -r f; do
  { IFS= read -r _; IFS= read -r _; IFS= read -r line; } < "$f"
  args=""
  if [[ $line == '# args: '* ]]; then args=${line#\# args: }; fi
  progs+=("$f|$args")
done < "$work/outputs"
progs+=("../examples/binarytrees.vu|12" "../examples/nbody.vu|10000" "../examples/spectralnorm.vu|200"
        "../examples/nsieve.vu|6" "../examples/fannkuch.vu|8" "../examples/mandelbrot.vu|200"
        "../examples/render.vu|48 4")
python3 json/gen.py 100 99 "$work/doc.json" || exit 1
progs+=("../examples/json.vu|$work/doc.json 1")
# SHARD=I/N checks every Nth program from the Ith (the gate runs the suite as N shards side by side);
# VU_DIFF_JOBS programs at a time (default one per core)
shard=${SHARD:-1/1}; si=${shard%/*}; sn=${shard#*/}
jobs=${VU_DIFF_JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 2)}
[[ $shard =~ ^[1-9][0-9]*/[1-9][0-9]*$ ]] && (( si <= sn )) || exit 2
mkdir -p "$work/res"
i=0
for entry in "${progs[@]}"; do
  i=$((i+1)); [ $(( (i - 1) % sn + 1 )) -eq "$si" ] || continue
  printf '%s\0%s\0' "$entry" "$work/res/$i"
done | xargs -0 -n 2 -P "$jobs" "$self" --one
pass=0; fail=0; warn=0
i=0
for entry in "${progs[@]}"; do
  i=$((i+1)); [ $(( (i - 1) % sn + 1 )) -eq "$si" ] || continue
  r=""
  [ -s "$work/res/$i" ] && r=$(< "$work/res/$i")
  if [ "$r" = "OK    ${entry%%|*}" ]; then pass=$((pass+1)); continue; fi
  [ -n "$r" ] || r="DIFF  ${entry%%|*} (the runner itself failed)"
  echo "$r" | grep -v '^OK'
  [[ $r == WARN* ]] && warn=$((warn+1))
  if [[ $r == *$'\n'"OK    ${entry%%|*}" ]]; then pass=$((pass+1)); else fail=$((fail+1)); fi
done
echo "$pass identical across builds, $fail different, $warn with C warnings"
[ $fail -eq 0 ] && [ $warn -eq 0 ]
