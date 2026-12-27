#!/bin/bash
# A pull request's checks on Linux ARM64 and macOS (gate.yml, the "other" jobs): the compiler from its seed and
# its fixed point, the examples, and the targeted tests of VU_TARGETED_ONLY. SHARD=I/N: the tests in N jobs, the
# rest in the first. ci.yml runs every group there after the merge.
cd "$(dirname "$0")/.." || exit 1
fail=0
step() {  # name, command...
  local t=$SECONDS name=$1; shift
  if "$@" > step.log 2>&1; then echo "ok    $name [$((SECONDS - t)) s]"
  else
    fail=1; echo "FAIL  $name [$((SECONDS - t)) s]"; tail -40 step.log
    echo "::error::$name: $(grep -a -A2 '^FAIL' step.log | head -60 | cut -c1-300 | sed 's/%/%25/g' | awk '{printf "%s%%0A", $0}')"
  fi
}
if [ "${SHARD%/*}" = 1 ]; then
  step "the seed is what the source makes" tests/run_selfhost.sh
  step "binarytrees" ./vu run examples/binarytrees.vu 12
  step "nbody" ./vu run examples/nbody.vu 1000
  step "fannkuch, optimized" ./vu run --release examples/fannkuch.vu 8
  step "whitespace-separated integers" tests/run_scan.sh
fi
[ -z "$VU_TARGETED_ONLY" ] || step "targeted tests" tests/run_targeted.sh
rm -f step.log
exit $fail
