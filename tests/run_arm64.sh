#!/bin/bash
# ARM64 (Linux): every runnable targeted test and example that prints its expected output, cross-compiled
# with aarch64-linux-gnu-gcc and run under qemu-aarch64, quick (-O0) and optimized. Skipped if the
# cross compiler or qemu isn't installed. (No sanitizers or TLS: they aren't available for the target here.)
cd "$(dirname "$0")" || exit 1
VU=${VU:-"$PWD/../vu"}
if ! command -v aarch64-linux-gnu-gcc >/dev/null || ! command -v qemu-aarch64 >/dev/null; then echo "0 passed, 0 failed (skipped: no ARM64 cross compiler or qemu)"; exit 0; fi
work=$(mktemp -d) || exit 1; trap 'rm -rf "$work"' EXIT
export CC=aarch64-linux-gnu-gcc VU_MARCH= QEMU_LD_PREFIX=/usr/aarch64-linux-gnu
set -o pipefail
pass=0; fail=0
jobs=${VU_ARM64_JOBS:-1}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || exit 2
shard=${SHARD:-1/1}
si=${shard%/*}; sn=${shard#*/}
[[ $shard =~ ^[1-9][0-9]*/[1-9][0-9]*$ ]] && (( si <= sn )) || exit 2
# A test gets its own executable, working directory and diagnostics. Count
# a result only after the worker finished both builds and both runs.
one_arm64() {
  local f=$1 dir="$work/${1##*/}" pass=0 fail=0 mode got rc want args second
  mkdir "$dir" || return 1
  second=$(sed -n '2p' "$f")
  want=${second#\# expect: output }
  args=$(sed -n '3s/^# args: //p' "$f")
  for mode in --debug ""; do
    if ! $VU build "$f" $mode -o "$dir/p" >"$dir/err" 2>&1; then fail=$((fail+1)); echo "FAIL  $f $mode: build: $(head -c 300 "$dir/err")"; continue; fi
    got=$(cd "$dir" && timeout 120 qemu-aarch64 ./p $args 2>"$dir/rerr"); rc=$?
    if [ "$got" = "$want" ] && [ $rc -eq 0 ]; then pass=$((pass+1))
    else fail=$((fail+1)); echo "FAIL  $f ${mode:-optimized}: exit $rc, [$(echo "$got" | head -c 200)] $(head -c 200 "$dir/rerr")"; fi
  done
  echo "$pass $fail" > "$dir/count"
}
export -f one_arm64
export work VU
index=0; selected=0
for f in targeted/*.vu; do
  second=
  { IFS= read -r first && IFS= read -r second; } < "$f"
  [[ $second == '# expect: output '* ]] || continue
  # (no OpenSSL or SQLite for ARM64 here: skip programs that use TLS, directly or through http/web/ws/pg, or sqlite)
  grep -q 'tls_\|extern "\|^import \(http\|web\|ws\|h2\|pg\|sqlite\)$' "$f" && continue
  # qemu-user runs posix_spawn's child as a plain fork, so a program that can't be started shows up
  # as exit status 127 instead of an error (a qemu limitation, not ARM64's)
  [ "$f" = targeted/180_os_run_bad_args.vu ] && continue
  # (a program that starts itself, by args()[0]: the child is an ARM64 binary, which this machine runs
  # only through qemu-aarch64, not when it's started directly; it printed nothing)
  [ "$f" = targeted/4002_eprint_one_write.vu ] && continue
  index=$((index + 1))
  (( (index - 1) % sn + 1 == si )) || continue
  printf '%s\0' "$f" >> "$work/list" || exit 1
  selected=$((selected + 1))
done
if (( selected )); then
  xargs -0 -n1 -P "$jobs" bash -c 'one_arm64 "$1"' _ < "$work/list" || {
    echo "FAIL  ARM64 worker exited early"; exit 1; }
  while IFS= read -r -d '' f; do
    if read -r ok bad < "$work/${f##*/}/count" && (( ok + bad == 2 )); then
      pass=$((pass + ok)); fail=$((fail + bad))
    else
      fail=$((fail + 1)); echo "FAIL  $f: missing ARM64 result"
    fi
  done < "$work/list"
fi
# The first shard also owns the warning check and all six examples.
if (( si != 1 )); then
  echo "$pass passed, $fail failed"
  exit $((fail != 0))
fi
# the runtime as the cross compiler sees it: no attribute it ignores (GCC ignores naked on ARM64, which
# once broke task switching without a word), no implicit declarations
if $VU build targeted/490_chan_closed.vu --emit-c "$work/r.c" -o "$work/r" >"$work/err" 2>&1 &&
   aarch64-linux-gnu-gcc -std=gnu11 -fwrapv -O2 -c -Werror=attributes -Werror=implicit-function-declaration "$work/r.c" -o "$work/r.o" 2>"$work/err"; then pass=$((pass+1))
else fail=$((fail+1)); echo "FAIL  the runtime has warnings on ARM64: $(head -c 400 "$work/err")"; fi
for b in "binarytrees 12" "nbody 1000" "spectralnorm 100" "nsieve 4" "fannkuch 7" "mandelbrot 200"; do
  set -- $b
  if ref=$(cd ../examples && CC= VU_MARCH= $VU run "$1.vu" "$2" | md5sum) &&
     $VU build "../examples/$1.vu" -o "$work/e" >/dev/null 2>&1 &&
     got=$(qemu-aarch64 "$work/e" "$2" | md5sum) && [ "$got" = "$ref" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  examples/$1.vu differs on ARM64"; fi
done
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
