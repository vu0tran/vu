#!/bin/bash
# prettier_parity.sh: vuprettier against Prettier on the same files.
#   ./prettier_parity.sh PRETTIER [FILE_OR_DIR...]
# PRETTIER is a prettier executable (node_modules/.bin/prettier); with no files, every 8th source
# under probes/ and vtests/ is used. Each file is formatted by both with the default options
# (--no-config); the script prints how many outputs are byte-identical, and how many of Prettier's
# outputs vuprettier leaves unchanged. The differing files are listed in $OUT/fails.txt.
set -u
P=${1:?usage: prettier_parity.sh PRETTIER [FILE_OR_DIR...]}
shift
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${OUT:-$(mktemp -d)}
VP=$OUT/vuprettier
(cd "$HERE" && ../vu build --release vuprettier.vu -o "$VP" >/dev/null) || exit 2
if [ $# -eq 0 ]; then
  set -- $(cd "$HERE" && find probes vtests -type f \( -name '*.ts' -o -name '*.tsx' -o -name '*.js' -o -name '*.jsx' -o -name '*.mjs' \) -size +300c | sort | awk 'NR%8==0' | sed "s|^|$HERE/|")
fi
files=()
for a in "$@"; do
  if [ -d "$a" ]; then
    while IFS= read -r f; do files+=("$f"); done < <(find "$a" -path '*/node_modules' -prune -o -type f \( -name '*.ts' -o -name '*.tsx' -o -name '*.js' -o -name '*.jsx' -o -name '*.mjs' -o -name '*.cjs' -o -name '*.mts' -o -name '*.cts' \) -print | sort)
  else
    files+=("$a")
  fi
done
n=0; same=0; stable=0; skipped=0
: > "$OUT/fails.txt"
for f in "${files[@]}"; do
  b=$(basename "$f")
  if ! "$P" --no-config --stdin-filepath "$b" < "$f" > "$OUT/exp" 2>/dev/null; then skipped=$((skipped+1)); continue; fi
  n=$((n+1))
  if "$VP" --stdin-filepath "$b" < "$f" 2>/dev/null | cmp -s - "$OUT/exp"; then same=$((same+1)); else echo "$f" >> "$OUT/fails.txt"; fi
  if "$VP" --stdin-filepath "$b" < "$OUT/exp" 2>/dev/null | cmp -s - "$OUT/exp"; then stable=$((stable+1)); fi
done
echo "files $n (Prettier failed on $skipped)  identical $same  Prettier's output kept $stable  (differences: $OUT/fails.txt)"
