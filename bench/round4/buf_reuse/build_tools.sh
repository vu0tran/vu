#!/bin/sh
# Builds vgolint and vlint with origin/main's compiler (out/vuc_main) and this branch's (../../../compiler/vuc)
# into out/. Run from this directory.
set -e
R=../../..
O=$PWD/out
export VU_STD=$(cd ../../../std && pwd)
cd $R/golint
$O/vuc_main build main.vu -o $O/vgolint_main
../compiler/vuc build main.vu -o $O/vgolint_br
cd ../ts
VU_SPLIT=off $O/vuc_main build vlint.vu -o $O/vlint_main
VU_SPLIT=off ../compiler/vuc build vlint.vu -o $O/vlint_br
echo TOOLS BUILT
