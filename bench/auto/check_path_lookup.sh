#!/bin/sh
# Correct output alone would also pass if the compiler silently resumed scanning.
set -eu
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
for test in path_index path_helpers; do
    ./vu build tests/targeted/*_"$test".vu -o "$work/app" --emit-c "$work/out.c"
    test "$("$work/app")" = 0
    sed -n '/^VU_FN .* fn_check(.*{$/,/^}/p' "$work/out.c" > "$work/check.c"
    for op in startswith endswith; do
        grep -q "vu_lix_$op(&" "$work/check.c"
        # All indexed searches belong to check(). The mutating loop is in main.
        test "$(grep -c "vu_lix_$op(&" "$work/check.c")" = "$(grep -c "vu_lix_$op(&" "$work/out.c")"
    done
    echo "$test passed"
done
