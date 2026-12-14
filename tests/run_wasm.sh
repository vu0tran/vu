#!/bin/bash
# The compiler built for WebAssembly gives the same `check` and `fmt` results as the native one, on
# every targeted test and example; and programs built with --wasm run as their native builds do. Skipped without zig or Python's wasmtime package.
cd "$(dirname "$0")/.." || exit 1
if ! command -v zig >/dev/null && ! python3 -c 'import ziglang' 2>/dev/null; then echo "skipped: no zig"; echo "0 passed"; exit 0; fi
if ! python3 -c 'import wasmtime' 2>/dev/null; then echo "skipped: no wasmtime (pip install wasmtime)"; echo "0 passed"; exit 0; fi
./vu check examples/json.vu >/dev/null || exit 1   # builds compiler/vuc if needed
out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
tools/wasm.sh "$out" >"$out/build.log" 2>&1 || { echo "FAIL: tools/wasm.sh"; tail -15 "$out/build.log" | cut -c1-300 | sed "s/^/FAIL    | /"; exit 1; }
python3 tests/wasm_diff.py "$out/vuc.wasm" compiler/vuc std tests/targeted/*.vu examples/*.vu || exit 1
# programs built with vu build --wasm
python3 tests/wasm_programs.py ./vu examples/*.vu tests/targeted/*.vu >"$out/prog.log" 2>&1; rc=$?
cat "$out/prog.log"
# (an exception ends it with no FAIL line or count, which the gate's summary keeps: show its end)
[ $rc = 0 ] || { echo "FAIL: wasm_programs.py exited $rc:"; tail -12 "$out/prog.log" | cut -c1-300 | sed "s/^/FAIL    | /"; exit 1; }
