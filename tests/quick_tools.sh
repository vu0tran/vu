#!/bin/bash
# Installs what the suites of GATE_SUITES use and no more (all of the gate's tools take half a minute, most of it
# Python packages that one suite wants). From ~/gate-tools, the files gate.yml keeps, or the network.
# A tool missed here shows: GATE_NO_SKIPS=1 fails a suite that skips itself.
cd "$(dirname "$0")" || exit 1
wheels=~/gate-tools/wheels debs=~/gate-tools/debs
files=()
for u in $GATE_SUITES; do
  b=${u%@*}; b=${b%.sh}
  for f in "$b.sh" "$b.py" "${b#run_}"/*.py; do [ -f "$f" ] && files+=("$f"); done
done
[ ${#files[@]} -gt 0 ] || exit 0
uses() { grep -qE "(import|from) +([a-z_., ]*, *)?$1\b" "${files[@]}"; }
pys=()
for p in django stripe boto3 aiosmtpd websockets h2 hpack httpx ziglang wasmtime; do uses "$p" && pys+=("$p"); done
uses moto && pys+=("moto[server]")
uses botocore && pys+=(boto3)
uses httpx && pys+=(h2)   # (which httpx needs for HTTP/2, and imports itself)
if [ ${#pys[@]} -gt 0 ]; then
  echo "python: ${pys[*]}"
  python3 -m pip install -q --no-index --find-links "$wheels" "${pys[@]}" \
    || timeout 120 python3 -m pip install -q --retries 3 --timeout 30 "${pys[@]}" || exit 1
fi
# Archer (in libomp), for par loops under ThreadSanitizer
if grep -q 'libarcher\|--tsan' "${files[@]}" && [ ! -f /usr/lib/llvm-18/lib/libarcher.so ]; then
  sudo dpkg -i "$debs"/libomp*.deb >/dev/null 2>&1 \
    || { sudo apt-get update -q >/dev/null; sudo timeout 120 apt-get install -y -q --no-install-recommends libomp-18-dev >/dev/null; } || exit 1
fi
dpkg -s libsqlite3-dev >/dev/null 2>&1 || sudo timeout 120 apt-get install -y -q libsqlite3-dev >/dev/null
exit 0
