#!/bin/sh
# Verify both layouts. Output alone cannot catch a regression to a full scan.
set -eu
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp bench/auto/record_lookup.vu "$work/mixed.vu"
sed 's/label: Str/weight: Int/;s/"entry{i}"/i/' "$work/mixed.vu" > "$work/numeric.vu"
for kind in mixed numeric; do
    ./vu build "$work/$kind.vu" -o "$work/app" --emit-c "$work/out.c"
    for fn in query direct; do
        sed -n "/^VU_FN .* fn_${fn}(.*{\$/,/^}/p" "$work/out.c" | grep 'vu_lix_i64_field(&' >/dev/null
    done
    for mode in 0 1; do
        test "$("$work/app" 16384 32768 "$mode")" = 134225920
    done
    echo "$kind: indexed helper and inline lookups passed"
done

# A third column must still scan. Verify that we actually build two tables.
./vu build tests/targeted/5853_lix_two_fields.vu -o "$work/three" --emit-c "$work/three.c"
${CC:-cc} -std=gnu11 -fwrapv -O1 -DVU_LIX_TRACE "$work/three.c" -o "$work/trace" -lm -pthread
test "$("$work/trace" 2>"$work/log")" = 0
test "$(grep -c '^lix: built 300$' "$work/log")" = 2
echo "two field indexes built, three columns checked"
