# Automatic optimization measurements

Build the compiler once with `compiler/build.sh`. From the repository root run

```sh
python3 bench/automatic/compare.py
python3 bench/lib/bench.py -n 5 lines wordfreq textops sort strings numfmt json intmap idmap
for job in topk distinct groupsum; do
  ROUNDS=11 python3 bench/intent/run.py "$job" 3000000 0
done
```

The last script reads macOS performance counters. The first needs Cargo
and the pinned serde and serde_json dependencies. All three compare
stdout before timing. These are median whole-process wall times in ms
on one arm64 Mac, including input construction where done by the program.
Compilation is excluded. Inputs are synthetic and deterministic. Differences
of a millisecond or two can be sensitive to startup and machine load.

## Same source with and without the automatic rewrites

The driver builds `rows.vu` with plain `vu build` and again with
`VU_BULK=off` to isolate the change. It builds `rows.rs` in release mode
with one codegen unit and the native CPU. It rotates invocation order
over nine rounds and checks each output, including the Float result bits.
The Rust reference uses ordinary loops, HashMap and typed serde_json
decoding. It measures those implementations, without manual specialization.

| Work | Size | Passes | Vu disabled | Vu default | Rust | Vu speedup over disabled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Group by store | 100000 | 80 | 68.86 | 22.18 | 101.32 | 3.10× |
| Sum single-field records | 100000 | 40 | 86.36 | 22.42 | 91.53 | 3.85× |
| Matrix-vector products | 512 | 600 | 117.59 | 40.23 | 117.95 | 2.92× |
| Build and traverse adjacency lists | 400000 | 1 | 18.33 | 16.59 | 24.47 | 1.11× |
| Byte substitution | 100003 | 2001 | 67.61 | 15.93 | 67.34 | 4.25× |
| Sum mixed order records | 100000 | 20 | 74.05 | 39.10 | 192.61 | 1.89× |

## Existing programs

An earlier measurement used five alternating runs with plain Vu and Rust 1.85 at opt-level 3, native
CPU, one codegen unit. These results measure the complete compiler and
libraries. They cannot isolate what the new rewrites contributed.

| bench/lib | Vu | Rust | Rust with FxHash where available |
| --- | ---: | ---: | ---: |
| lines | 148 | 432 | 415 |
| wordfreq | 254 | 609 | 481 |
| textops | 255 | 599 | 582 |
| sort | 319 | 542 | |
| strings | 47 | 155 | |
| numfmt | 233 | 1173 | |
| json | 106 | 335 | |
| intmap | 58 | 200 | 91 |
| idmap | 41 | 238 | 94 |

The intent tests use the plain Vu sources, 3 million rows, 1,000 possible
keys and eleven rounds. The faster Rust variant uses a heap for top-k or
FxHash for maps. The hand-tuned C references use `cc -O3 -mcpu=native`.

| bench/intent | Vu | Rust | Faster Rust variant | Hand-tuned C |
| --- | ---: | ---: | ---: | ---: |
| topk | 7 | 38 | 16 | 14 |
| distinct | 8 | 34 | 18 | 15 |
| groupsum | 11 | 37 | 19 | 15 |

The plain Vu programs used 1–2 MB of resident memory, compared with
47 MB for these C programs. Vu can discard each input record as it
is produced. These are end-to-end times. Subtracting the time to build
a list would give misleading results when the list never exists.

### Wider key ranges

The following medians come from 21 rounds of direct process timing on
the same Mac, alternating order, with each result checked against C.
Build the unchanged `bench/intent/NAME.vu` with and without `VU_BULK=off`,
and `NAME_best.c` with `cc -O3 -mcpu=native`. Pass the row count and
mode to each executable. Mode 1 has two million possible nearby keys.
Mode 2 spreads the same number across 44 bits. The one-million-row
grouped sum previously regressed about 4% with the first binning pass.
The two larger grouped sums here still lose to C.

| Program | Rows | Mode | Vu disabled | Vu default | C |
| --- | ---: | ---: | ---: | ---: | ---: |
| groupsum | 1000000 | 1 | 33.75 | 14.16 | 16.11 |
| groupsum | 3000000 | 1 | 56.15 | 36.06 | 25.87 |
| groupsum | 3000000 | 2 | 75.53 | 59.38 | 54.29 |
| distinct | 3000000 | 1 | 31.60 | 7.09 | 13.24 |
| distinct | 3000000 | 2 | 66.15 | 17.43 | 20.85 |
| topk | 3000000 | 1 | 46.33 | 6.63 | 12.41 |
| topk | 3000000 | 2 | 46.11 | 7.08 | 12.47 |

## Request handling and tool operations

`compare_services.py` checks identical results before accepting each timing.
The six kernels in `services.vu` and `services.rs` use the same inputs.
Rust uses a lazy split iterator, a pattern match for keywords, and a stable
key sort. Each language calls the project name helper inside the loop.
The project name and iteration counts come from the command line.

To compare compiler revisions, set `BEFORE` to the previous compiler's
absolute path. Without it, the comparison uses the current compiler with
`VU_WORKLOAD=off`, which also disables older optimizations. From the repo root

```sh
export BEFORE=/path/to/previous/compiler/vuc
ROUNDS=21 python3 bench/automatic/compare_services.py
VU_THREADS=1 OMP_NUM_THREADS=1 ROUNDS=21 python3 bench/automatic/compare_services.py
```

Medians in milliseconds on a 10-core Apple M1 Max, macOS arm64, Apple
Clang 21, Rust 1.85 with `-O -C target-cpu=native -C codegen-units=1`.
The baseline here is Vu at `020c16852`. Each binary ran once to warm up
and then 21 times, rotating which ran first. Timing includes process startup.
The two default Vu builds can use all cores. The Rust program uses one.
The single-worker columns give a separate comparison at equal thread counts.

| Operation | Iterations | Previous Vu | Vu | Rust | Previous Vu, 1 worker | Vu, 1 worker | Rust, 1 worker |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Match a lowercased header name | 3,000,000 | 6.99 | 6.38 | 99.71 | 35.34 | 25.35 | 101.12 |
| Read the first and third log fields | 1,500,000 | 18.61 | 5.58 | 32.99 | 107.11 | 13.76 | 31.95 |
| Classify keywords | 24,000,000 | 15.66 | 12.64 | 64.72 | 85.17 | 59.52 | 65.15 |
| Compare a normalized project name | 1,500,000 | 12.88 | 4.36 | 96.90 | 41.62 | 4.13 | 93.44 |
| Reinitialize a scratch list | 150,000 | 53.59 | 52.33 | 114.77 | 53.57 | 52.23 | 114.75 |
| Get a page of 50 out of 50,000 hits | 50 | 7.41 | 5.34 | 36.43 | 20.80 | 10.66 | 36.25 |

The small repeated sets of strings fit in cache. These timings measure
specific operations. Server throughput, linter runtime on a project and
performance against hand-tuned implementations require separate tests.

A separate headless Mosaic comparison used 120,000 generated file entries,
25 alternating rounds and a version of `mosaic/bench.py` that compared
every response byte. The application source was unchanged. With the
string and bounded search optimizations, seven distinct queries went
from 10.42 to 7.35 ms and nine incremental queries from 21.38 to 20.16 ms.
Four navigation round trips went from 3.25 to 3.27 ms. The combined median
went from 227.71 to 220.78 ms. Scanning the filesystem accounted for most
of this time and varied widely. Treat the combined difference as noisy.

## What runs automatically

Ordinary builds already choose native CPU settings, bit packing by
platform, loop versioning and tiling, column layouts, narrow storage,
constant folding, common subexpressions, memoization and worker-pool
loops where eligible. The compiler also recognizes the loops above.
`vu build --explain` reports candidate rewrites. Input sizes, key
distribution and runtime guards can still select the original path.
See [the device probe](../next/README.md) for the GPU policy.

### Compiler controls

| Control | Ordinary behavior |
| --- | --- |
| `--release` | Native builds are optimized. A successful plain script execution of at least a second can promote the next invocation. |
| `--pgo` | Repeated slow single-threaded scripts can collect compiler counters on one real invocation when the tools are available. |
| `--memo-train`, `--memo-use` | Optimized builds infer caches. Eligible single-file scripts with expensive pure functions and no existing automatic cache can also learn from measured repeats. |
| `--malloc` | Scripts that generate allocation-heavy operations can try the system allocator. |
| `VU_CACHE` | Plain native builds can reuse a measured winner or a previous build. Copies are verified before use. Explicit cache directories retain their own behavior. |
| CPU, layouts, parallelism | Native CPU selection, bit packing, loop thresholds, split compilation and eligible device probes already run automatically. |

The tuning decision uses three steady cached optimized invocations with
the same argument digest and a median of at least 250 ms. Each candidate
gets one warm-up and three measurements. The slowest timed sample must be
within 1.5× of the fastest, and the median must improve by more than 5%.
The inputs on stdin, files, CPU load and wait times can change. Choices
are heuristics. Compilation and profiling cost extra and a trial can lose.
No extra invocation is made. User arguments are passed as an argument vector.
`VU_RUN_CACHE=off` skips this feedback and both automatic binary caches.

Explicit `--pgo` and `--memo-train` training commands can repeat side
effects. Diagnostic profiling writes reports. Debugging, sanitizers,
training commands, profile exports, foreign targets and ABI choices
stay explicit. `VU_SYSLIBS=1` binds to implementation details of macOS
and can make a binary fail on another OS release, so ordinary builds
keep libSystem.
