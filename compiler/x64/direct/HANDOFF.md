# Handoff for the direct Vu x86-64 backend

## Task for the next agent

Continue on `codex/vu-x64-direct-vknip` in `vu0tran/vu`. Fix temporary memory
retention and reach **at least 80% of stock LLVM throughput on each larger
workload**, with a median **cold vknip build below 7.5 seconds**. Keep the
backend in Vu and the application build free of generated C or LLVM IR.
Keep vknip behavior and benchmark inputs unchanged. Reproduce the baseline
first, then report raw samples, peak RSS, output equality and any regressions.

## What you are inheriting

The direct backend runs vknip. The memory work and 80% goal are **unfinished**.
The last session inspected lifetimes but did not implement a reclamation pass.
The benchmark base is `9490781726d809729b27436195c01710c3909f66`.
This branch adds the prototype under `compiler/x64/direct`. It does not change
stock vuc. Build the tools locally. No prebuilt executables are tracked.

| Workload | Native median | LLVM median | Throughput | 80% time budget on the measured VM | Peak RSS native / LLVM |
|---|---:|---:|---:|---:|---:|
| 1,002 generated files | 79.806 ms | 41.674 ms | 52.2% | 52.09 ms | 29.1 / 17.0 MiB |
| pdf-lib 1.17.1 | 261.017 ms | 114.984 ms | 44.1% | 143.73 ms | 82.8 / 19.2 MiB |

Compute throughput as LLVM median wall time divided by native median wall
time. Recompute the budgets on your host. The 3-file case tests startup only.
Cold builds were 3.724 s native (five runs) and 123.355 s stock (one run).
[RESULTS.md](RESULTS.md) records the earlier 70% target. The new target is
80%. See [raw measurements](measurements/) for the baseline.

## Reproduce from the repository root

Use Linux x86-64, GCC, GNU binutils, Python 3, Clang 19 and an unpacked copy
of the published pdf-lib 1.17.1 npm package. Set PDF_LIB to that package root,
including es, cjs, src, declarations and package.json. Do not use an empty
fixture or the upstream source checkout. Use a fresh shell with no tuning
flags. The original VM reported 9 CPUs and an AMD EPYC 9V74.

```sh
set -eu
d=compiler/x64/direct
work=$(mktemp -d)
sh "$d/front.sh"
sh "$d/smoke.sh"
CC=clang-19 python3 "$d/measure.py" llvm -o "$work/llvm" > "$work/llvm.jsonl"
python3 "$d/measure.py" native --runs 5 -o "$work/native" > "$work/cold.jsonl"
python3 "$d/check.py" "$work/native" "$work/llvm"
python3 "$d/bench.py" "$work/native" "$work/llvm" --runs 21 --pdf-lib "${PDF_LIB:?Set PDF_LIB}" > "$work/runtime.jsonl"
cat "$work/cold.jsonl" "$work/runtime.jsonl"
```

After editing emit.vu, rebuild only the emitter from the repo root with
`compiler/vuc run -o "$PWD/$d/emit" "$d/emit.vu" --version`.
Changes to support.vu are compiled on each build. Changes to front.vu or
the checker require rerunning front.sh. The cold metric includes every
application-specific step, including handwritten runtime and FFI compilation,
assembly and linking. Only compiler bootstrap is excluded. Do not prebuild
the libraries or serve cached results. The OS page cache stays warm.

## Where to work

1. Inspect [emit.vu](emit.vu) in prelude, alloc, push_record, repeat_into,
   closure and invoke. dxalloc bumps a TLS pointer in 1 MiB mappings. Requests
   above 256 KiB use calloc. Neither path frees previous allocations. Some
   strings also use the separate stock runtime allocator. Measure allocation
   bytes and retained bytes by site on both workloads before choosing a fix.
2. [support.vu](support.vu) contains dxreserve and dxentry. Growth copies
   older storage and leaves it allocated. Slices can point inside previous
   buffers, and truncated record vectors reuse cells beyond logical length.
   Check ownership before freeing or reusing storage.
3. A candidate boundary is extract.analyze_tc in knip/extract.vu. Trace
   spec_worker and worker in knip/vknip.vu and parse_file_v in knip/parse.vu.
   AST and keyword state persist across files. Results, nested strings, lists
   and closures can escape through channels. A blind thread-local reset risks
   dangling references across tasks. Separate scratch from escaping data,
   account for recursive analysis and release oversized allocations too.
   This is a hypothesis to test, not a proven fix.
4. Profile after reclamation. Earlier samples highlighted scanning, identifier
   checks and AST traversal. The current body pass promotes a few frequently
   accessed slots. Inspect spills and pointer chasing before further tuning.
5. Exercise malformed input, nested lists, slices across growth, worker
   handoff, cache interoperability and repeated scans. Compare exit codes,
   stdout and stderr exactly. The two benchmark reports intentionally exit 1
   for findings. Add a memory stress test showing temporary usage stabilizes
   across files, separate from growth in retained results.

Use disposable projects. Avoid --fix on real workspaces. This is a subset
compiler with known gaps in ownership and checked arithmetic. See
[README.md](README.md) for the compiler architecture and limitations.
