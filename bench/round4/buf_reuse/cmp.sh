#!/bin/sh
# cmp.sh FILE.vu [ARGS...]: runs a program built by origin/main's compiler (out/vuc_main) and by this
# branch's, and prints both outputs (stdout, then stderr's first lines and the exit code) if they differ.
here=$(cd "$(dirname "$0")" && pwd)
R=$here/../../..
export VU_STD=$R/std
f=$1; shift
t=$(mktemp -d)
$here/out/vuc_main build "$f" -o $t/m >/dev/null 2>&1 || { echo "main: build failed"; $here/out/vuc_main check "$f"; }
$R/compiler/vuc build "$f" -o $t/b >/dev/null 2>&1 || { echo "branch: build failed"; $R/compiler/vuc check "$f"; }
$t/m "$@" > $t/mo 2> $t/me; echo "exit $?" >> $t/mo
$t/b "$@" > $t/bo 2> $t/be; echo "exit $?" >> $t/bo
if cmp -s $t/mo $t/bo && cmp -s $t/me $t/be; then echo "same: $(head -c 300 $t/mo | tr '\n' '|')"; else
  echo "DIFFERENT"; echo "main:"; cat $t/mo; head -5 $t/me; echo "branch:"; cat $t/bo; head -5 $t/be; fi
rm -rf $t
