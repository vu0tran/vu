#!/bin/bash
# vu check --pure: each tests/pure/NAME.vu marks functions with a comment line just before them,
#   # pure: why          (vu check --pure -v must say "pure NAME")
#   # var: why           (deterministic, but writes a var parameter)
#   # impure: why        (any other reason)
# and every marked function must be classed so. The program must also check.
cd "$(dirname "$0")" || exit 1
VU=${VU:-"$PWD/../vu"}
pass=0; fail=0
pat=${1:-}
for f in pure/*.vu; do
  b=$(basename "$f" .vu)
  [ -n "$pat" ] && [[ "$b" != *$pat* ]] && continue
  why=""
  if ! out=$($VU check "$f" 2>&1); then why="doesn't check: $(echo "$out" | head -2 | tr '\n' ' ')"; fi
  if [ -z "$why" ]; then
    rep=$($VU check --pure "$f" -v 2>&1)
    why=$(python3 -I - "$f" "$rep" <<'EOF'
import re, sys
src, rep = open(sys.argv[1]).read().split("\n"), sys.argv[2].split("\n")
want = {}
for i, ln in enumerate(src):
    m = re.match(r"# (pure|var|impure): ", ln)
    if not m: continue
    j = i + 1
    while j < len(src) and src[j].startswith("#"): j += 1
    fm = re.match(r"fn (\w+)\(", src[j]) if j < len(src) else None
    if fm: want[fm.group(1)] = m.group(1)
got = {}
for ln in rep:
    if ln.startswith("pure "): got[ln[5:].strip()] = ("pure", "")
    m = re.match(r"     (\w+): (.*)", ln)
    if m: got[m.group(1)] = ("var" if m.group(2).startswith("has var") else "impure", m.group(2))
bad = [f"{n}: {got.get(n, ('missing', ''))[0]} ({got.get(n, ('', ''))[1]}), expected {w}" for n, w in want.items() if got.get(n, ("missing",))[0] != w]
if not want: bad = ["no marked functions"]
print("; ".join(bad))
EOF
)
  fi
  if [ -z "$why" ]; then pass=$((pass+1)); echo "ok    $b"; else fail=$((fail+1)); echo "FAIL  $b"; echo "      $why"; fi
done
echo "$pass passed, $fail failed (vu check --pure)"
[ $fail -eq 0 ]
