#!/bin/sh
# See run_web_sockets.py: plain builds, then under AddressSanitizer/UBSan.
d="$(dirname "$0")"
# (a pull request: once, under the sanitizers; tests/quick.py)
[ -z "$SUITE_QUICK" ] || { python3 "$d/run_web_sockets.py" --san; exit; }
python3 "$d/run_web_sockets.py" && python3 "$d/run_web_sockets.py" --san
