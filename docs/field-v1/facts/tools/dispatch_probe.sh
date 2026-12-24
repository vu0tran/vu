#!/bin/bash
# dispatch_probe.sh: the machine's own counters (cycles, instructions, branches, branch misses) for
# dispatch built by main's compiler, by the one with the rare-branch hint (5d627183f), by this one
# (with clang and with gcc), and by rustc. For the question the facts round left open: why the
# ARM64 runner is slower with the select clang makes once the overflow checks are gone.
set -u
W=${RUNNER_TEMP:-/tmp}/probe; mkdir -p "$W"; C=bench/field/cases/dispatch
git worktree add --detach "$W/base" 46b53d3294b8549f79a5d162ea1d558ba5969965 >/dev/null 2>&1
git worktree add --detach "$W/hint" 5d627183f >/dev/null 2>&1
(cd "$W/base" && ./vu version); (cd "$W/hint" && ./vu version); ./vu version
uname -srm; if [ "$(uname)" = Linux ]; then grep -m1 'model name' /proc/cpuinfo || lscpu | grep -m1 'Model name'; fi
python3 - "$C" "$W/in" <<'PY'
import json, subprocess, sys
g = json.load(open(sys.argv[1] + "/golden.json"))["work"]
open(sys.argv[2], "wb").write(subprocess.check_output([sys.executable, sys.argv[1] + "/fixture.py", str(g["scale"]), str(g["seed"])]))
PY
(cd "$W/base" && ./vu build $C/app.vu -o "$W/d_base") || exit 1
(cd "$W/hint" && ./vu build $C/app.vu -o "$W/d_hint") || exit 1
./vu build $C/app.vu -o "$W/d_final" || exit 1
CC=gcc ./vu build $C/app.vu -o "$W/d_gcc" || echo "no gcc build"
rustc --edition=2021 -O $C/app.rs -o "$W/d_rust" || exit 1
for p in base hint final gcc rust; do [ -x "$W/d_$p" ] && echo "$p $("$W/d_$p" < "$W/in" | md5sum)"; done
echo '```'
for round in 1 2; do for p in base hint final gcc rust; do
  [ -x "$W/d_$p" ] || continue
  echo "== $p (round $round)"
  perf stat -r 7 -e cycles,instructions,branches,branch-misses "$W/d_$p" < "$W/in" 2>&1 >/dev/null | grep -E "cycles|instructions|branches|branch-misses|elapsed"
done; done
echo '```'
