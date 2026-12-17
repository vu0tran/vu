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

### Direct comparisons across key ranges

Run `python3 bench/automatic/compare_intent.py` from the repository
root. This is a separate measurement using direct process timing on
the same Mac. One warm-up precedes 21 rounds in rotating order. The
script compares stdout on every invocation and prints each median
and median absolute deviation in milliseconds.

`off` sets `VU_BULK=off`. The Vu column uses an ordinary build of
the same program. The C column uses `cc -O3 -mcpu=native`. Rust uses
`rustc -O`, native CPU and one codegen unit. The last column uses FxHash
for maps and the faster of a heap and selection for top-k. Mode 0 uses
1,000 possible keys, mode 1 uses two million possible nearby keys, and
mode 2 spreads that many keys across 44 bits.

| Program | Rows | Mode | off | Vu | C | Rust | Faster Rust variant |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| groupsum | 3,000,000 | 0 | 14.36 | 8.60 | 12.80 | 37.91 | 17.37 |
| groupsum | 3,000,000 | 1 | 53.79 | 18.72 | 24.41 | 111.42 | 61.55 |
| groupsum | 3,000,000 | 2 | 72.43 | 47.59 | 51.43 | 112.26 | 57.97 |
| groupsum | 1,000,000 | 1 | 32.61 | 11.05 | 15.42 | 38.45 | 25.84 |
| groupsum | 4,000,000 | 2 | 93.56 | 61.21 | 63.73 | 150.54 | 72.83 |
| groupsum | 10,000,000 | 1 | 109.43 | 38.55 | 61.33 | 440.64 | 167.33 |
| groupsum | 10,000,000 | 2 | 216.90 | 147.96 | 112.13 | 405.54 | 166.18 |
| distinct | 3,000,000 | 0 | 15.61 | 6.46 | 12.25 | 34.86 | 15.49 |
| distinct | 3,000,000 | 1 | 31.32 | 6.99 | 12.92 | 100.67 | 51.48 |
| distinct | 3,000,000 | 2 | 65.56 | 17.27 | 20.55 | 100.88 | 50.58 |
| topk | 3,000,000 | 0 | 45.57 | 6.13 | 12.35 | 36.35 | 14.50 |
| topk | 3,000,000 | 1 | 43.82 | 6.40 | 11.94 | 64.88 | 14.43 |
| topk | 3,000,000 | 2 | 45.02 | 7.05 | 12.11 | 64.60 | 14.39 |

The million-row mode 1 sum previously regressed about 4% with the
first binning pass. All 13 Vu medians here beat the measured Rust
implementations. C won the ten-million-row mode 2 sum. Repeated small
sums shrink the temporary table for nearby keys. Sparse keys call for
more memory and can force the hash table to grow. These comparisons
measure the supplied implementations and include startup and generation.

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
every response byte. The application source was unchanged. In a repeat
with the compiler at ef8cb639, seven distinct queries went from 8.92 to
6.14 ms and nine incremental queries from 16.88 to 15.64 ms. Four
navigation round trips went from 2.82 to 2.85 ms, scan through first view
from 131.82 to 133.83 ms, and the combined workload from 163.87 to
159.50 ms. Filesystem timings varied widely.

Two other application checks compared 020c16852 and ef8cb639. On
`bench/http/server_std.vu`, with the generated listener restricted to
IPv4 loopback for both builds, the response checks passed. In nine
rounds with one server worker and `wrk -t1 -c20 -d2s`, GET throughput
was essentially unchanged at 218,272 and 218,041 requests/s. JSON POST
went from 84,317 to 86,455 requests/s. The ranges overlapped.
With 292 Go source files (119,247 lines) from the local Go distribution,
vgolint returned identical diagnostics. In 11 alternating runs using
`run --no-config --no-cache --color never ./...`, the medians were
97.68 and 97.63 ms. No clear change was measured on that workload.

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
