#!/bin/bash
# fixtest.sh [VGOLINT]: vgolint --fix on each folder of fixcases/ (go.mod, .golangci.yml, NAME.go.in):
# the files after the fix must be NAME.go.want. The expected files are vgolint's own output, read and
# checked by hand (golangci-lint wasn't at hand to compare with); a change shows up as a diff.
cd "$(dirname "$0")"
V=${1:-$PWD/../main}
pass=0; fail=0
for d in fixcases/*/; do
  w=$(mktemp -d)
  cp "$d"/go.mod "$d"/.golangci.yml "$w"/
  for f in "$d"/*.go.in; do cp "$f" "$w/$(basename "$f" .in)"; done
  (cd "$w" && "$V" run --fix ./... > /dev/null 2>&1)
  ok=1
  for f in "$d"/*.go.want; do
    b=$(basename "$f" .want)
    if ! diff -u "$f" "$w/$b" > "$w/diff.txt"; then ok=0; echo "FAIL $d$b"; cat "$w/diff.txt"; fi
  done
  if [ $ok = 1 ]; then pass=$((pass + 1)); else fail=$((fail + 1)); fi
  rm -rf "$w"
done
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
