#!/bin/sh
# proto2: encodes cases.txt with protoc (p2group.proto, which adds a group the Vu side doesn't know,
# so decoding must skip it) and compares with the Vu program's encoding and decoding.
set -e
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
work=${1:-$(mktemp -d)}
mkdir -p "$work"
"$root/vu" run "$root/proto/vuprotoc.vu" --out "$work" "$here/p2.proto" > /dev/null
cp "$root/proto/wire.vu" "$here/main.vu" "$work/"
i=0
while IFS= read -r line; do
  printf "%s\n" "$line" | protoc -I"$here" --encode=p2.Req p2group.proto > "$work/ref_$i.bin"
  i=$((i + 1))
done < "$here/cases.txt"
"$root/vu" run "$work/main.vu" "$work"
fail=0
i=0
while [ -f "$work/ref_$i.bin" ]; do
  # The reference without the group: what protoc writes for the same text minus G.
  grep -v '^$' "$here/cases.txt" | sed -n "$((i + 1))p" | sed 's/ G { [^}]*}//' | protoc -I"$here" --encode=p2.Req p2.proto > "$work/nog_$i.bin"
  if cmp -s "$work/vu_$i.bin" "$work/nog_$i.bin"; then echo "case $i: byte-identical"; else echo "case $i: DIFFERS"; fail=1; fi
  i=$((i + 1))
done
exit $fail
