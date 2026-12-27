#!/bin/sh
# The compiler for a pull request's jobs: built from the seed without optimization, with clang where there is
# one. It writes the same C as the optimized one, and is there in seconds instead of a minute and a half.
#   sh tests/quick_compiler.sh [FOLDER]     (the repository by default) makes FOLDER/compiler/vuc
top=${1:-"$(cd "$(dirname "$0")/.." && pwd)"}
cc=cc; command -v clang >/dev/null 2>&1 && cc=clang
CC=$cc VU_BOOTSTRAP_OPT=-O0 VU_BOOTSTRAP_JOBS=8 sh "$top/compiler/bootstrap.sh"
