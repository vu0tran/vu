#!/bin/sh
# See run_path.py: plain builds, then under AddressSanitizer/UBSan (fewer cases).
d="$(dirname "$0")"
# (a pull request: once, under the sanitizers; tests/quick.py)
[ -z "$SUITE_QUICK" ] || { N=3000 python3 "$d/run_path.py" --san; exit; }
python3 "$d/run_path.py" && N=3000 python3 "$d/run_path.py" --san
