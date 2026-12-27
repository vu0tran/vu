# Automatic optimization measurements

Build the compiler once with `compiler/build.sh`. From the repository root run

```sh
python3 bench/automatic/compare.py
python3 bench/lib/bench.py -n 5 lines wordfreq textops sort strings numfmt json intmap idmap
for job in topk distinct groupsum; do
  python3 bench/intent/run.py "$job" 3000000 0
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
| Group by store | 100000 | 80 | 73.95 | 24.25 | 106.86 | 3.05× |
| Sum single-field records | 100000 | 40 | 85.85 | 23.48 | 94.83 | 3.66× |
| Matrix-vector products | 512 | 600 | 126.24 | 43.93 | 126.08 | 2.87× |
| Build and traverse adjacency lists | 400000 | 1 | 19.08 | 17.52 | 25.64 | 1.09× |
| Byte substitution | 100003 | 2001 | 70.83 | 17.02 | 70.76 | 4.16× |
| Sum mixed order records | 100000 | 20 | 78.16 | 41.91 | 207.68 | 1.86× |

## Existing programs

Five alternating runs with plain Vu and Rust 1.85 at opt-level 3, native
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
keys and five rounds. The faster Rust variant uses a heap for top-k or
FxHash for maps. The hand-tuned C references use `cc -O3 -mcpu=native`.

| bench/intent | Vu | Rust | Faster Rust variant | Hand-tuned C |
| --- | ---: | ---: | ---: | ---: |
| topk | 16 | 40 | 17 | 14 |
| distinct | 17 | 34 | 18 | 15 |
| groupsum | 15 | 36 | 19 | 14 |

## What runs automatically

Ordinary builds already choose native CPU settings, bit packing by
platform, loop versioning and tiling, column layouts, narrow storage,
constant folding, common subexpressions, memoization and worker-pool
loops where eligible. The compiler also recognizes the loops above.
`vu build --explain` reports candidate rewrites. Input sizes, key
distribution and runtime guards can still select the original path.
See [the device probe](../next/README.md) for the GPU policy.

A successful slow cached plain `vu run` can promote a loop-containing script
on its next invocation. No user program is replayed to collect a profile.
Explicit `--pgo` and `--memo-train` training runs can repeat side effects.
Debugging, sanitizers and target overrides remain explicit.
`VU_SYSLIBS=1` binds to implementation details of macOS and can make
a binary fail on another OS release, so portable builds keep libSystem.

`survey.py` times 49 whole programs with several Vu compilers and Rust, taking turns; `idioms.py` times everyday
patterns written the obvious way and tuned by hand, which shows what the compiler could still do itself:

```
python3 bench/automatic/survey.py /tmp/survey 9 main=../vu-main new=.
python3 bench/automatic/idioms.py main=../vu-main/vu new=./vu
```
