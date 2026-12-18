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
| groupsum | 3,000,000 | 0 | 13.89 | 8.29 | 12.70 | 36.89 | 16.87 |
| groupsum | 3,000,000 | 1 | 36.96 | 14.12 | 25.07 | 119.84 | 63.72 |
| groupsum | 3,000,000 | 2 | 65.18 | 30.27 | 52.50 | 112.99 | 57.97 |
| groupsum | 1,000,000 | 1 | 15.75 | 7.88 | 15.73 | 38.48 | 26.06 |
| groupsum | 4,000,000 | 2 | 81.24 | 39.22 | 62.58 | 146.17 | 70.08 |
| groupsum | 10,000,000 | 1 | 84.97 | 31.31 | 57.12 | 408.97 | 161.23 |
| groupsum | 10,000,000 | 2 | 188.54 | 92.38 | 112.58 | 420.82 | 167.28 |
| distinct | 3,000,000 | 0 | 16.41 | 6.69 | 12.96 | 36.35 | 16.07 |
| distinct | 3,000,000 | 1 | 29.46 | 6.97 | 13.11 | 100.53 | 51.55 |
| distinct | 3,000,000 | 2 | 57.72 | 17.24 | 20.52 | 101.50 | 50.57 |
| topk | 3,000,000 | 0 | 46.03 | 6.18 | 12.81 | 36.97 | 14.83 |
| topk | 3,000,000 | 1 | 44.43 | 6.32 | 12.07 | 65.32 | 14.83 |
| topk | 3,000,000 | 2 | 45.11 | 6.88 | 12.09 | 64.87 | 14.50 |

The million-row mode 1 sum previously regressed about 4% with the
first binning pass. Here it took 7.88 ms against 15.75 ms with the
rewrites off. All 13 ordinary Vu medians beat the supplied C and Rust
programs on this Mac. These timings include startup and generation.
The implementations can use different algorithms. For instance, Vu
can consume a row as soon as it is produced. The C programs build a
list. Each program prints a checksum, and the correctness tests also
exercise ordered traversal and later mutations.

For a comparison on Linux x86-64 and ARM64, run the `bench-compare`
workflow with `names` set to `automatic`. It checks each output and
uses 11 measured rounds on each of the two standard runners.

## Request handling and tool operations

`compare_services.py` checks identical results before accepting each timing.
The seven kernels in `services.vu` and `services.rs` use the same inputs.
Rust uses a lazy split iterator, a pattern match for keywords, and a stable
key sort. Each language calls the project name helper inside the loop.
The project name and iteration counts come from the command line.
The path test searches eight already normalized paths with a mixed-case
query inside the loop and conditionally includes hidden entries.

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
| Match a lowercased header name | 3,000,000 | 7.57 | 4.11 | 102.58 | 34.93 | 5.31 | 99.84 |
| Read the first and third log fields | 1,500,000 | 16.91 | 3.51 | 31.97 | 109.84 | 4.07 | 32.93 |
| Classify keywords | 24,000,000 | 15.76 | 7.53 | 64.83 | 85.24 | 14.82 | 66.76 |
| Compare a normalized project name | 1,500,000 | 12.29 | 4.31 | 96.86 | 43.15 | 4.86 | 98.60 |
| Reinitialize a scratch list | 150,000 | 55.30 | 53.55 | 117.72 | 54.49 | 52.39 | 115.26 |
| Get a page of 50 out of 50,000 hits | 50 | 7.58 | 5.61 | 36.64 | 21.61 | 11.06 | 37.19 |
| Match a query against indexed paths | 1,500,000 | 12.91 | 6.39 | 134.22 | 44.21 | 20.54 | 131.90 |

The first three tests reuse small dictionaries. With at most 128
names and enough iterations, the new compiler can keep up to 64
scalar results per eligible call and worker chunk. Calls on other
indices still go through the helper. Larger dictionaries take the
original loop. In a separate filename suffix test with 65,536 names
and 6.4 million indirect lookups, the median of 29 rounds went from
11.63 ms at `5e84c79ef` to 11.68 ms with the size guard.

These timings measure specific operations. Server throughput, linter runtime on a project and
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

## Line-length check

Run `python3 bench/automatic/compare_text.py` from the root. Set
`BEFORE` to another checkout's `vu` executable to include it. Each
program reads the same UTF-8 file made from CHANGELOG.md and SPEC.md.
It counts lines over 100 characters without `http` and sums their
character counts. The Rust program uses `chars().count()` and
`contains()`. Vu uses ordinary `chars().len` and `count() == 0`.

On an M1 Max the input had 25,318 lines. All programs matched the
Python result of 3,104 long lines and 336,562 characters. In 21
rotating runs after a warm-up, including launch and file I/O, the
medians were 17.34 ms on `d3a2d06de`, 4.26 ms on the updated Vu
compiler and 4.61 ms on native optimized Rust. Median absolute
deviations were 0.34, 0.10 and 0.20 ms respectively. The small
difference between languages can vary with launch time and file
caching. The documentation input changes as the project grows.

## Byte scans, typed JSON and HTTP

Compare a build from `6d1811821` with the same source built by the
updated compiler. On an M1 Max, alternate the two binaries, check
stdout on every run and discard the warmup. These are process times
in milliseconds with one Vu worker for the token and HTTP loops.

| Input | Runs | Before | After |
|---|---:|---:|---:|
| `bench/scan/tokens.vu`, R=420 | 17 | 95.46 | 84.85 |
| Same comparisons in two nested name helpers | 17 | 92.27 | 85.74 |
| Same loop with a local byte and a break | 17 | 86.15 | 81.77 |
| `bench/rtscan/jdec.vu`, N=20000, indented | 15 | 111.88 | 99.78 |
| Same order with whitespace removed | 15 | 70.97 | 71.07 |
| `bench/rtscan/jdocs.vu`, R=75, 256 orders | 15 | 86.76 | 77.02 |
| HTTP parsing and response construction, 81 requests repeated 2300 times | 13 | 94.21 | 77.41 |

The HTTP row uses the standard library in memory. It parses the
request, validates the method and version, checks keep-alive and
encodes the reply. One third of requests have just Host, one third
add Accept, User-Agent and Connection, and the rest add seven more
headers. Socket throughput needs a separate measurement.

On Linux with wrk and four available cores, compare ordinary builds
with a second checkout and the locked Hyper/Tokio server. Each
server handles the same request and the harness checks the response
before timing. The GitHub Actions `bench-http` workflow runs both
endpoints at one and two workers on x86-64 and ARM64.

```sh
BEFORE=/path/to/baseline/vu TEST=hello bench/http/run.sh vumain vustd rust
BEFORE=/path/to/baseline/vu TEST=json bench/http/run.sh vumain vustd rust
```

For the 292-file Go input above, 21 alternating rounds gave 97.65
and 97.95 ms with the standard rules, 79.60 and 79.67 ms with
`--enable-only misspell,revive,gocyclo`. All diagnostics matched.
Neither change was distinguishable from run-to-run variation.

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
