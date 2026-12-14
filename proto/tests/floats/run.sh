#!/bin/sh
# Checks wire.vu's Float <-> bits conversions on 300,000 patterns against Python's struct.
set -e
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
cp "$root/proto/wire.vu" "$here/floats.vu" "$work/"
python3 "$here/gen.py" "${1:-5}" > "$work/in.txt"
"$root/vu" run "$work/floats.vu" < "$work/in.txt"
