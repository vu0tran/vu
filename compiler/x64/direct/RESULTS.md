# vknip on Linux x86-64: direct backend against stock vuc with Clang 19

Targets: 80% of LLVM throughput on both larger projects, cold build under 7.5 s. Both are met.
Everything here was measured on one 2-core cloud VM (Intel Xeon 2.1 GHz, clang-19, GCC 13.3). Its
speed drifts: LLVM's own pdf-lib median ranged from 55 to 74 ms over the session, so only figures
from the same run compare. Raw samples are in [measurements](measurements/).

## Result

These are from the build before strings were freed by their last holder. The current one gave 82.9%
on pdf-lib with paired.py, within the noise of the 84.0% and 85.8% of an earlier side-by-side run, and
a cold build of 3.3 s (median of five).

| Project (bench.py, 21 runs) | Native | LLVM | Throughput | First version, same VM |
|---|---:|---:|---:|---:|
| Generated, 3 files | 4.83 ms | 5.83 ms | 120.6% (startup only) | 93.6% |
| Generated, 1,002 files | 21.01 ms | 21.87 ms | 104.1% | 64.9% |
| pdf-lib 1.17.1 | 72.23 ms | 62.97 ms | 87.2% | 51.5% |

paired.py (60 interleaved runs, neighbours compared) gave 88.5% for pdf-lib. The build just before it,
which differs only in number formatting and a few built-ins, gave 84.7% with bench.py and 85.1% and
90.6% with paired.py: read the pdf-lib figure as 85 to 90%.

| Cold build | Time |
|---|---:|
| Native, median of five (4.91 to 6.24 s; 4.26 s in an earlier five) | 5.12 s |
| Stock vuc with Clang 19, one run | 128.9 s |

| Peak memory (single wait4 probe) | First version | Now | LLVM |
|---|---:|---:|---:|
| 1,002 files | 27.6 MiB | 18.3 MiB | 18.1 MiB |
| pdf-lib | 77.3 MiB | 22.6 to 23.1 MiB | 18.4 MiB |

bench.py's own peak_kib has a floor of about 20 MiB here (its launcher), which hides the first row.

## Build time against speed

The Vu part of the build doesn't change; VU_RT_OPT sets how hard GCC works on the handwritten C
runtime. paired.py, one session:

| VU_RT_OPT | Cold build | pdf-lib | 1,002 files |
|---|---:|---:|---:|
| -Og | 2.5 s | 85.5% | 97.9% |
| -O1 (default) | 3.8 s | 90.3% | 102.5% |
| -O2 | 5.9 s (slowest 7.2 s) | 87.4% | 100.2% |

-O1 and -O2 are the same within the noise (about 1.5 points each).

## Programs it wasn't tuned for

`dev.py bench` runs 33 programs from bench/ on one core, with the LLVM build of each run in turn with
it. All give stock vuc's output ([programs.txt](measurements/programs.txt)).

| Programs | Median throughput | Geometric mean |
|---|---:|---:|
| everyday | 50% | 49% |
| workloads | 57% | 46% |
| text and maps | 48% | 43% |
| memory layout | 43% | 26% |
| numeric | 32% | 27% |
| All 33 | 48% | 38% |

Peak memory is 1.7 times LLVM's (geometric mean). When this was first measured the median was 45% and
memory 2.8 times. Since then strings and structs are freed by their last holder, and a map lookup is
reused for the same key. Lengths and storage of lists a loop leaves alone are loaded before it, which
took tiling/addt from about 40% to 65%. Building one program takes about 0.06 s against 1.2 s, once the C runtime's
object exists (about 3 s, the same for every program).

Integer overflow isn't checked here and is in the stock build, so the figures flatter this backend a
little. round4/narrow_lists/hist is left out: the stock build of it segfaults on this VM. Of the 290
programs under bench/, 197 compiled when last counted.

Why vknip does so much better: its hot code is calls, branches, maps and strings. These programs
lean on what this backend doesn't do: vector code, numbers held in floating-point registers, structs
and bytes stored inline in lists, and the stock compiler's own rewrites
(collection_paths/join is turned into an indexed join there).

## What each step gave

Quick 15 to 41 run comparisons as the work went on, percent of LLVM. Steps under about 3 points are
within the noise and are listed for what they do, not as proven gains.

| Step | 1,002 files | pdf-lib | pdf-lib peak |
|---|---:|---:|---:|
| First version | 66 | 52 | 77 MiB |
| Scratch region around analyze_tc | 64 | 55 | 45 MiB |
| Register allocator (regalloc.vu) | 76 | 62 | 45 MiB |
| Inlining, faster maps, keyword table reused | 80 | 66 | 47 MiB |
| Path caching | 78 | 66 to 68 | 47 MiB |
| Free lists, own malloc | 89 | 68 | 42 MiB |
| Frees at the end of an owner's scope | 89 | 71 | 30 MiB |
| Branches instead of Bools, constants, loop ends | 93 | 78 | 30 MiB |
| C runtime at -O1 | 95 to 98 | 77 | 30 MiB |
| String hash, constant lists as data, shared tables | 91 to 94 | 80 to 81 | 29 MiB |
| Map lookups in assembly, stored values remembered | 97 | 78 to 80 | 29 MiB |
| Correct string and struct copies | 97 | 80 | 26 MiB |
| 2 MiB chunks as large pages | 100 | 81.6 | 26 MiB |
| Jump tables, function alignment | 101 | 82 to 83 | 26 MiB |
| File texts freed after analysis | 100 | 88 (one run) | 23 MiB |

Tried and dropped: inlining limits of 80 and 200 (binary up to 2.5 times the size, no faster), and
turning the scratch region into a large page (no gain, 3 MiB more).

## Correctness

* check.py: all ten checks match, including cache files read across backends.
* stress.py: 279 comparisons of exit code, stdout and stderr on malformed, truncated, empty, very
  long, non-ASCII and deeply nested sources. 278 match. In the other (`1+1+...` 30,000 terms) the
  reference stops with a stack overflow and native finishes.
* fuzz.py --known: random programs compared with vuc. The final emitter had 0 differences in 618
  programs with freed memory overwritten (MALLOC_PERTURB_) and 0 in 251 more.
* A build that overwrote the scratch region after each file passed check.py and both projects. That
  was right after the region was added, not on the final build.
* An earlier round of these tests found strings and plain structs shared where Vu copies them,
  operands read at the wrong time around & calls, and `s += t + s`. Those are fixed. Constructs
  found to compile wrongly now stop the build (README, Limits).
* The bench/ programs found two more: a Float sum whose left side came from a map's get was added as
  an Int, and widths, zero fill and precision in "{x:04x}" or "{x:.2}" were ignored. The second
  reached vknip: a control character in a file name was written \u1 instead of \u0001 in JSON.
  Both are fixed, and check.py has that case.

## What is left

* Memory still grows faster than the reference's on very large projects: 14.1 against 8.8 KiB per
  4.5 KB file from 1,000 to 4,000 files (63 against 44 MiB at 4,000). stress.py --memory reports it.
  Strings are the main thing never freed.
* On pdf-lib the parser is the largest remaining gap. Lists of structs hold pointers here, and values
  in the reference.
