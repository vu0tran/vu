#!/bin/sh
# Run with a built formatter as the first argument, or use the local compiler.
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
vp=${1:-"$tmp/vuprettier"}
if [ "$#" -eq 0 ]; then ../vu build vuprettier.vu -o "$vp"; fi

# Removing parentheses can extend optional chaining to the next operation.
cat > "$tmp/chain.ts" <<'TS'
const x = (a?.b).c;
const y = (a?.b())();
const z = (a?.[0]).c();
const d = (a?.b.c).d;
const e = a?.b.c;
const f = /** @type {T} */ (x);
type Infer<T> = T extends [(infer F)?] ? F : never;
const make = () => ({ value: 1 } as Row);
const check = () => ({ value: 1 } satisfies Row);
class A {
  @(d[0])
  w = 3;
}
TS
"$vp" "$tmp/chain.ts" > "$tmp/out"
cmp "$tmp/chain.ts" "$tmp/out"
printf 'const obj=null;\n(obj?.foo).bar();\n' > "$tmp/asi.js"
printf 'const obj = null\n;(obj?.foo).bar()\n' > "$tmp/want"
"$vp" --no-semi --write "$tmp/asi.js"
cmp "$tmp/want" "$tmp/asi.js"
"$vp" --no-semi --check "$tmp/asi.js"
# An unreadable input must never be formatted as an empty file.
rc=0
"$vp" --write "$tmp/missing.js" 2>"$tmp/err" || rc=$?
test "$rc" -eq 2
test ! -e "$tmp/missing.js"
echo "formatter regression tests passed"
