#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
d=compiler/x64/direct
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
# VU_RT_OPT: -Og builds about 1 s faster, -O2 about 2 s slower (see RESULTS.md)
${VU_X64_CROSS:-}gcc -w ${VU_RT_OPT:--O1} -fwrapv -fkeep-static-functions -fkeep-inline-functions -ffunction-sections -fdata-sections -DVU_MT -DVU_NO_LIB -DVU_NO_CARVE -DVU_MALLOC -DVU_NO_CLONES -pthread -include compiler/rt/runtime.c -include compiler/rt/case.c -include compiler/rt/norm.c -include compiler/rt/pow10.c -include compiler/rt/float.c -include compiler/rt/tasks.c -include compiler/rt/ffi.c -include std/dir_glue.c -include std/stdio_glue.c -c knip/term_glue.c -o "$w/base.o"
${VU_X64_CROSS:-}nm "$w/base.o" | awk '$2=="t" && $3!~/\./ {print $3}' >"$w/public"
${VU_X64_CROSS:-}objcopy --globalize-symbols="$w/public" "$w/base.o" "$1"
