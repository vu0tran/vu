#!/bin/sh
# See run_norm.py: plain builds, then under AddressSanitizer/UBSan.
d="$(dirname "$0")"
# (a pull request: once, under the sanitizers; tests/quick.py)
[ -z "$SUITE_QUICK" ] || { python3 "$d/run_norm.py" --san; exit; }
python3 "$d/run_norm.py" && python3 "$d/run_norm.py" --san
