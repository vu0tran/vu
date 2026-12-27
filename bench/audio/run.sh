#!/bin/bash
# Usage: bench/audio/run.sh [frames [runs [block_size]]]
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

"${VU:-"$here/../../vu"}" build "$here/vu/audio.vu" -o "$work/vu"
rustc --edition=2021 -O "$here/rust/audio.rs" -o "$work/rust"
python3 "$here/compare.py" "$work" "$@"
