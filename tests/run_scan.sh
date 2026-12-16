#!/bin/sh
# See run_scan.py: plain builds, then under AddressSanitizer/UBSan.
d="$(dirname "$0")"
python3 "$d/run_scan.py" && python3 "$d/run_scan.py" --san
