# vknip 6.44.1 on Linux x86-64

The direct build passed the 7.5 second cold target in every trial. It missed
70% of LLVM runtime throughput on both larger projects.

## Cold application builds

| Build | Wall time | Binary bytes |
|---|---:|---:|
| Native x86-64, median of five | 3.724 s | 2,683,112 |
| Stock vuc with Clang 19.1.7, one independent cold build | 123.355 s | 12,345,176 |

The ratio for this run was 33.1×. Native times ranged from 3.627 to 4.391 s.
All five builds produced the same executable hash. A second reference built
during tool bootstrap had the same hash. Its time is excluded because it
competed for CPU with the bootstrap.

A cold build starts with installed compiler tools, fresh compiler caches and
no previous project object files. It includes parsing and checking, tree
serialization, code generation, GNU assembly, compilation of the existing
runtime and handwritten C dependencies, and linking. The independent C library
build runs concurrently with the Vu compilation. The native driver compiles
no Vu application functions through C or LLVM. Neither compiler bootstrap nor
flushing the OS page cache is part of the benchmark. Stock vuc used its normal
optimized build with CC set to a Clang 19.1.7 wrapper from ziglang 0.14.1
targeting x86_64-linux-gnu. The VM reported AMD EPYC 9V74 with 9 available
CPUs. Shared host load varied. The one LLVM sample makes the speedup estimate
less precise than the observed native range.

## Full scans

| Project | Native | LLVM | LLVM time / native time | Native time needed for 70% |
|---|---:|---:|---:|---:|
| Generated, 3 files | 12.241 ms | 12.942 ms | 105.7% | 18.49 ms |
| Generated, 1,002 files | 79.806 ms | 41.674 ms | 52.2% | 59.53 ms |
| pdf-lib 1.17.1 | 261.017 ms | 114.984 ms | 44.1% | 164.26 ms |

Each cell is a median of 21 runs after one warmup per executable. The harness
alternates execution order, starts a fresh process and captures JSON output
with no --cache or upstream delegation. It compares exit status, stdout and
stderr byte for byte. Each scan reported findings and exited 1 as expected.
The tiny input is dominated by startup and is too noisy to infer a speed win.
The reports were 885, 308,361 and 255,528 bytes. measurements/runtime.jsonl
contains all timings, report hashes and three additional RSS probes.

Peak resident memory (median of three separate probes) on the 1,002-file
workload was 29.1 MiB native and 17.0 MiB LLVM. On pdf-lib it was 82.8 MiB
and 19.2 MiB. Linux wait4 high-water marks include launcher overhead, so
small-process numbers have a floor.

## Correctness and performance work

Nine checks passed, including help, version, invalid flags, production and
filtered JSON, compact and Markdown reports, a clean exit-0 project and
cache reads in both directions. The separate smoke program covers record
sorting with a captured variable, maps, exceptions and stack arguments.

The largest remaining problem is on the parser-heavy workload. A development
sampling profile identified scanning, identifier boundaries and AST traversal
as hot paths. This emitter still represents records by pointers, retains
temporary allocations until process exit and spills many expressions to
memory. The next useful experiments are lifetime-based reclamation, compact
unboxed storage of scalar records, and register allocation over live ranges.
To meet the throughput target on the measured inputs, native time needs to
fall by approximately 25% on the larger generated project and 37% on pdf-lib.
This build is experimental and the differential suite only covers the
reported cases.
