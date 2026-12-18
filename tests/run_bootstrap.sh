#!/bin/sh
# Exercise the real bootstrap driver with a tiny two-file seed.
set -eu
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp compiler/bootstrap.sh "$work/"
cd "$work"
cat > vuc_seed.c <<'C'
#define VU_FN
#define VU_FNI static inline
VU_FN int left(void);
VU_FN int right(void);
#ifndef VU_PART
#include <stdio.h>
int main(void) {
#ifdef VU_PAR
    puts("parallel");
#else
    puts("serial");
#endif
    return left() + right() != 42;
}
#endif
/* vu-parts */
/* vu-part */
VU_FNI int twice(int x) { return x * 2; }
/* vu-part */
VU_FN int left(void) { return twice(10); }
#include "vuc_seed_tail.h" /* fixture */
C
cat > vuc_seed_tail.h <<'C'
/* vu-part */
VU_FN int right(void) { return twice(11); }
C
VU_BOOTSTRAP_JOBS=2 ./bootstrap.sh
./vuc
test "$(./vuc)" = parallel
VU_BOOTSTRAP_JOBS=1 ./bootstrap.sh
./vuc
test "$(./vuc)" = serial
# A local build keeps the usual flags. The Linux Actions bootstrap
# can use a faster compiler unless the caller chose one explicitly.
cat > clang <<'SH'
#!/bin/sh
printf '%s\n' "$@" > selected
exec cc "$@"
SH
chmod +x clang
PATH="$PWD:$PATH" CC= GITHUB_ACTIONS=true RUNNER_OS=Linux VU_BOOTSTRAP_JOBS=1 ./bootstrap.sh
grep -qx -- -O1 selected
test "$(./vuc)" = serial
GITHUB_ACTIONS=true RUNNER_OS=Linux CC=./clang VU_BOOTSTRAP_JOBS=1 ./bootstrap.sh
grep -qx -- -O2 selected
echo local > selected
PATH="$PWD:$PATH" CC= GITHUB_ACTIONS=false RUNNER_OS=Linux VU_BOOTSTRAP_JOBS=1 ./bootstrap.sh
test "$(cat selected)" = local
cat > reject-part <<'SH'
#!/bin/sh
for arg do
  case "$arg" in */1.c) exit 1 ;; esac
done
exec cc "$@"
SH
chmod +x reject-part
VU_BOOTSTRAP_JOBS=2 CC=./reject-part ./bootstrap.sh
./vuc
test "$(./vuc)" = serial
if VU_BOOTSTRAP_JOBS=2 CC=false ./bootstrap.sh; then exit 1; fi
./vuc
test "$(find . -type d | wc -l)" -eq 1
echo "bootstrap tests passed"
