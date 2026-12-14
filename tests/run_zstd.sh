#!/bin/bash
# std/zstd against the reference zstd (see run_zstd.py).
cd "$(dirname "$0")" && python3 run_zstd.py "$@"
