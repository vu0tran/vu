#!/bin/sh
# tools/rxfuzz/run.sh VGOLINT OUTDIR [SEED N]
# Builds an oracle from go-critic v0.15.0's badRegexp and regexpSimplify checkers (copied from the
# module cache, their Warn collected) and quasilyte/regex/syntax, then compares its output with
# `VGOLINT rx-check` on random patterns (gen_tokens.py and gen_classes.py). Needs Go and the module
# cache (GOPROXY=off: nothing is downloaded).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
vgl=$1; out=$2; seed=${3:-1}; n=${4:-20000}
gc=$(go env GOMODCACHE)/github.com/go-critic/go-critic@v0.15.0
mkdir -p "$out/oracle"
cd "$out/oracle"
cat > go.mod <<'MOD'
module example.com/rxoracle

go 1.22

require github.com/quasilyte/regex/syntax v0.0.0-20210819130434-b3f0c404a727
MOD
grep quasilyte/regex "$gc/go.sum" > go.sum
cp "$here/oracle_main.go.txt" main.go
python3 - "$gc/checkers" <<'PY'
import re, sys
C = sys.argv[1]
for name in ['badRegexp', 'regexpSimplify']:
    s = open(f'{C}/{name}_checker.go').read()
    s = s.replace('package checkers', 'package main')
    s = re.sub(r'func init\(\) \{.*?\n\}\n', '', s, flags=re.S)
    for imp in ['"github.com/go-critic/go-critic/checkers/internal/astwalk"', '"github.com/go-critic/go-critic/linter"', '"go/constant"']:
        s = s.replace('\t' + imp + '\n', '')
    s = s.replace('astwalk.WalkHandler\n', '').replace('*linter.CheckerContext', '*Ctx')
    s = re.sub(r'func \(c \*\w+\) VisitExpr\(x ast.Expr\) \{.*?\n\}\n', '', s, flags=re.S)
    s = s.replace('if debug() {', 'if false {')
    open(f'{name}.go', 'w').write(s)
PY
GOFLAGS=-mod=mod GOPROXY=off go build -o oracle .
cd "$out"
for g in gen_tokens gen_classes; do
  python3 "$here/$g.py" "$seed" "$n" > "in.$g"
  ./oracle/oracle < "in.$g" > "want.$g"
  "$vgl" rx-check "in.$g" > "got.$g"
  if cmp -s "want.$g" "got.$g"; then echo "$g: $n patterns, same"; else echo "$g: differs (lines: diff want.$g got.$g; hex)"; fi
done
