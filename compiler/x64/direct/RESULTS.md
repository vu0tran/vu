# Results

## Loops merged and memory freed, 2026-12-27

What each pass does and the program in `cases/` that attacks it: HANDOFF.md, "Rewrites of the tree". Graviton4 (c8g.xlarge), of
LLVM's speed, before (1d9a027f) and after (81fcc88c):

| | Before | After |
|---|---:|---:|
| next/delta | 3.1% | 167% |
| design/tmpstruct | 3.5% | 8.5% |
| round4/narrow_lists/sort | 3.8% | 56% |
| design/tmplist | 5.5% | 9.3% |
| memo/memo | 5.9% | 98% |
| intent/distinct | 7.0% | 30% |
| round4/tiling/mm | 8.3% | 91% |
| intent/groupsum | 10% | 26% |
| lib/idmap | 11% | 34% |
| round4/tiling/mms | 11% | 92% |
| cold/text_consumers | 11% | 44% |
| round4/buf_reuse/ts | 11% | 20% |
| round4/buf_reuse/tl | 13% | 18% |
| round4/fusion/grid | 13% | 29% |
| workloads/par_tasks | 13% | 13% |
| intent/join | 14% | 39% |
| cold/case_match | 17% | 21% |
| workloads/par_skew | 19% | 72% |
| round4/par_map/pm | 20% | 66% |
| design/tree_search | 20% | 68% |
| interleave/bst | 20% | 68% |
| round4/fusion/walk | 22% | 87% |
| interleave/chain | 23% | 56% |
| the 164 that ran before, the 208 now: median | 57% | 73% |
| the same, geometric mean | 43% | 59% |

The 33 programs of dev.py: median 83 to 85%, geometric mean 78 to 82%. Slower: mem/recs, 88 to 47%, which now frees its memory.
C's runtime at -O2 instead of -O1 changed none of 13 text programs by more than the noise and took 8.3 s to build, not 4.7 (x86-64).

Peak memory, MB, x86-64:

| | Before | After | LLVM's |
|---|---:|---:|---:|
| design/hof2 | 2,061 | 28 | 27 |
| mem/grid | 1,266 | 66 | 64 |
| intent/topk | 600 | 155 | 33 |
| intent/groupsum | 322 | 33 | 33 |
| workloads/hof | 392 | 122 | 110 |
| rtscan/reslice | 251 | 252 | 32 |
| lib/idmap | 178 | 163 | 33 |


## Five more of the LLVM path's optimizations, 2026-12-27

What each does here, with the LLVM path's own analysis where it has one that works on the checked tree
(`once_calls` and `searches` in front.vu), and the program that shows it. Graviton4 (c8g.xlarge) at 1d9a027f,
of LLVM's speed; the earlier figures are from runs of the days before, with LLVM's builds of those days.

| | Program | Before | After |
|---|---|---:|---:|
| a pure call a loop repeats is made once | round4/pure_hoist/outlier | 0.1%, x86-64 | 65% |
| | round4/pure_hoist/rows | 0.8 to 3%, x86-64 | 54% |
| a list searched by two Int fields has one index | collection_paths/join | 2.0% | 65% |
| the first text that starts or ends with another | auto/path_lookup | 1 to 2%, x86-64 | 77% |
| one piece of a split, or how many, without the list | auto/split_count | 10 to 29%, x86-64 | 68% |
| | cold/split_tag | 10 to 29%, x86-64 | 22% |
| a set of Ints asked only for its size is counted | intent/distinct | 5%, x86-64 | 7% |

- round4/pure_hoist/heavy and worst stay at 34 and 35%: they spend their time on texts made before the loop.
- intent/distinct: 0.49 s to 0.16 s with 2M different keys on x86-64, nothing with 1,000. LLVM's build doesn't
  make the rows either.
- The 33 programs of dev.py: median 83%, geometric mean 78% (85 and 72% before; #258 changed LLVM's builds and
  the shared checker in between, so not all of it is from this). 164 others: median 57%, geometric mean 43% (55
  and 40%). vknip on pdf-lib 88.4%, on 1,002 files 108.8% (112.8%); cold build 3.0 s.

Not on Graviton yet: **loops that look for one byte** (`while i < n and s[i] != c: i += 1`, and `for` loops whose
body is `if s[i] == c: ..`). x86-64, 120 MB in fields of one length, seconds:

| Bytes between two matches | 0 | 2 | 8 | 20 | 60 | 200 |
|---|---:|---:|---:|---:|---:|---:|
| while, as written | 0.094 | 0.056 | 0.056 | 0.045 | 0.060 | 0.045 |
| while, 12 passes, then 8 bytes at a time | 0.093 | 0.056 | 0.044 | 0.042 | 0.021 | 0.015 |
| for, as written | 0.037 | 0.037 | 0.109 | 0.121 | 0.069 | 0.046 |
| for, skipping where it pays | 0.048 | 0.044 | 0.095 | 0.043 | 0.025 | 0.011 |

The first version called a routine at every start and was up to 15 times slower on short fields. A call in the
loop's own path cost as much as the work: it takes the loop's variables out of their registers, so it's out of
line. scan/findbyte takes 0.028 s, LLVM's build 0.062 s.

Checks, x86-64: 105 of 105 tests, natively and as ARM64 under qemu (the first 103 on Graviton4 too); the
repository's tests as before, 1,649 right, 599 refused, 1 wrong. Random programs against stock vuc, all alike:
100 of fuzz_pure.py, 300 of fuzz_search.py, 60 rounds of fuzz_texts.py, 120 of fuzz_skip.py. For four of the six
changes the code was broken on purpose and the fuzzer noticed (not tried for split pieces and the counted set;
the set has only its test, no fuzzer).

## An index for lists searched again and again, 2026-12-27

front.vu runs the LLVM path's own analysis (lix_cands, lix_scan and lix_index_match in c4_stmt.vu) on the
checked tree and marks the loops that search a list they don't change. The emitter counts what those searches
look at, and past 24 times the list's length (6 for texts, as in the C runtime) puts the values' places in a
hash index (dxindex in support.vu). Searches for a text's start or end, and for two fields at once, came later.

x86-64, of LLVM's speed, from sweep.py (the first four with later changes on both sides; most LLVM times are
10 to 50 ms, so give or take a few points):

| Program | Before | After |
|---|---:|---:|
| round4/index_search, 4 programs | 0.1% | 34 to 60% |
| auto/record_lookup | 1.6% | 46% |
| auto/two_fields | 2.0% | 75% |
| next/join | 4.1% | 55% |

cold/join and automatic/pipeline/join went from 0.14 and 0.10 s to 0.01 s or less. For them a searched list of
structs is kept whole, where front.vu would have made it a list per field; finding that out checks such a
program twice, and a cold vknip build takes 3.6 s in place of 2.9.

In the same sweep 164 other benchmarks build (142 before; most of the new ones read standard input in parts):
median 56% of LLVM, geometric mean 41%. The 142 alone are at a median of 48%, 47% before. intent/distinct and
intent/groupsum fell from 34% to 5% because LLVM's builds got 5 to 10 times faster there with #252.

fuzz_search.py writes random programs that search every way the checker knows, and some it mustn't: 420 gave
stock's output. With the index broken on purpose (a match dropped, a place off by one) it noticed both.

## Does it hold for other programs? 2026-12-27

`sweep.py` runs programs nobody tuned the backend for. The same kind of machine (c8g.xlarge, Graviton4) and
clang-19 as below.

**Correctness**, tests/targeted, 2,146 programs that print something or must stop (x86-64; the first sweep
gave nearly the same on Graviton4):

| | Before | After |
|---|---:|---:|
| right | 1,212 | 1,565 |
| refused | 677 | 580 |
| wrong | 257 | 1 |

Of the 257, 129 were checks that weren't made (overflow, shifts, ranges), 54 printed something wrong, 38
didn't link, 20 crashed and 16 hung. Among the causes: removing a key rebuilt the whole map; `..=` and `by`
were ignored; `for var` and `match var` changed a copy; `let x: Float = 1` stored the Int's bits; `==` in a
generic function compared addresses; a marker the checker leaves on a loop was ignored.

**What the checks cost** (commit 7b34d0cc without them, bccba2e5 with them). A check is left out where the
values are seen to fit (`span_of` in emit.vu):

| | Without | With |
|---|---:|---:|
| 33 programs of dev.py, median of LLVM | 92% | 86% |
| the same, geometric mean | 75% | 72% |
| vknip, pdf-lib | 88.4% (at d76ef7b4) | 86.8% |
| vknip, 1,002 files | 111.9% (at d76ef7b4) | 111.0% |
| cold vknip build | about 3.0 s | 2.9 s |

They cost most in life (92 to 75%), mem/grid (132 to 102%), scan/skipws (93 to 80%) and scan/tokens (98 to 90%).
A second run, at 2d6b6301, gave a median of 88% (72% geometric mean) and 86.9% and 112.0% on vknip; its test
sweep on Graviton4 gave the same 1,565 right, 580 refused and 1 wrong as on x86-64.

**The checker's proofs** (2026-12-27, x86-64, median of 9 runs). front.vu now passes on what a loop's own test
proves, as in `while i < s.len`: `s[i]` is in range and `i += 1` fits. 13 of the 385 overflow checks in the 33
programs go, 12 of them in two programs: scan/tokens is 7% faster and scan/skipws 4%. The checker's range
proofs (rprove) were tried as well and took out none: nearly all need a test before the loop and a second
copy of it. What's left is mostly sums of a list's elements (life, mem/grid), where nothing is known.

LLVM's builds always had the checks, so the figures with them are the fair ones; every older figure in this
file flatters this backend.

**Speed on the other programs of bench/** (142 that built, with the checks): median 47% of LLVM, a quarter
under 19%, geometric mean 27%. Many of them were written to show one optimization of the LLVM path, which
this backend doesn't have. The programs written by language models (bench/llm) are more ordinary. 38 of 59
build at 3974bf38: median 80%, from 70 to 99%, all with the right output; 21 are refused.

## ARM64, second round: the other programs, 2026-12-26

The same kind of machine as below (c8g.xlarge, Graviton4), the same stock vuc and clang-19, commit e2983393.

| | Start | End |
|---|---:|---:|
| 33 other programs (dev.py bench, twice), median of LLVM | 70% | 91% |
| the same, geometric mean | 58% | 69% |
| programs at 90% or more | 9 | 17 or 18 |
| vknip, pdf-lib (paired.py) | 86.9% | 88.6% |
| vknip, 1,002 files | 108.2% | 113.2% |
| cold vknip build | 2.9 s | about 3.0 s (not timed there: see below) |
| memory, geometric mean, of LLVM's | 1.6x | 1.5x |

The median is the 17th of 33, and the programs around it are at 88 to 92%: a run may give 90 or 92. A single
short program moves by several points between runs (join: 85 to 97%).

| Change | Program: before, after |
|---|---|
| A map looks at a pair of slots without a branch, in a third fewer instructions | bigrams 84, 101; interleave/small 69, 93 |
| Up to 8 keys need no slots, and a loop over a list fetches ahead in a big map | template 72, 82; wc 69, 96; dict 80, 98 |
| A list that a loop pushes to keeps its length and storage in registers | vm 54, 117 |
| int, float, strip and split written for this backend, no heap cells for their results | parse_strip 67, 153; workloads/wordfreq 66, 81; csvroll 72, 78 |
| A search for one byte 8 bytes at a time; slices as keys without a header | template 83, 94 |
| 1 if c else 0 is c | life 85, 94 |
| Lists grow from 4 to 16, and are dropped backwards | recs 87, 97 |
| `while i < n and s[i]`: one comparison, one branch; loops aligned | tokens 90, 96; vm 117, 138 |
| Closures expanded where a small function calls them; `if c: n += 1` without a branch | hof 18, 49; sum 21, 33 |

Tried and dropped: fetching the next free block when one is taken. The lists of free blocks are often one
long, and a prefetch of address 0 costs a page walk: wordfreq fell from 130% to 64%. -O2 for the C runtime
gives nothing (it takes 2 s longer).

Correctness: all 86 programs of dev.py test match on Graviton4 and on x86-64. fuzz.py: 2,063
programs on Graviton4 (1,231 on the last commit) and 417 on x86-64, none differ. fuzz_texts.py, new, is aimed at
what this round added: 270 programs on Graviton4 (150 on the last commit) and 152 on x86-64, none differ. stress.py: 279 comparisons, the same one
differs as before; peak memory on 4,000 files 48.6 MiB against 42.8. Rereading the changes found two bugs
that fuzz.py had missed, both in lists kept in registers: a list changed by a function called in a
condition kept its old length, and loading it again after a call that can fail lost the failure. cases/lists_cond.vu
has both, and fuzz_texts.py finds the first in 11 of 12 rounds with the fixes taken out.

The cold build: build.sh runs the emitter that front.sh made, and the five builds timed on Graviton4 (2.88 to
2.93 s) still had the one from before this round. Side by side on a 2-core x86-64 machine, writing vknip's ARM64
code takes 1.04 s with this round's emitter and 0.96 s with the earlier one, and a whole x86-64 build 2.76 to
2.89 s (five). Rebuild it (front.sh, or HANDOFF.md's one command) before timing.

x86-64, merged with main at c2a92d4f: 86 of 86 match, vknip passes check.py, 84.7% on pdf-lib and 106.7% on 1,002
files. vknip had not built there since the commit that put argument counts on calls: the scoped wrapper
isn't read by regalloc.vu, which takes the counts out, and ARM64's lowering ignored them. It stops on one now.

Not done: a Mac, Neoverse V3, the merged version on Graviton4, the full gate. Integer overflow still isn't checked
here.

## ARM64, first round, 2026-12-26

One c8g.xlarge (Graviton4, 4 cores), Ubuntu 24.04, stock vuc with clang-19 run in turn with it.

| | Start | End |
|---|---:|---:|
| vknip, pdf-lib (paired.py), of LLVM | 83.1% | 87.5% |
| vknip, 1,002 files | 100.9% | 111.8% |
| 33 other programs (dev.py bench), median | 46% | 69% |
| the same, geometric mean | 39% | 58% |
| cold vknip build (five: 2.88 to 2.93 s) | 2.93 s | 2.90 s |

Benchmarks were run on batches of changes, the tests on each one, fuzz.py on most. What moved most, of LLVM:

| Change | Program: before, after |
|---|---|
| Maps: a key of up to 15 bytes in its entry, 32-bit slots with part of the hash | ledger 32, 67; sessions 58, 114; wc 34, 61 |
| (i + 1) % n and (i + n - 1) % n in for i in 0..n without a division | grid 63, 123; life 66, 85 |
| Pieces of a text written through one place, its length stored once | strbuild 46, 83 |
| A local changed through & or += stays in its register; small texts from the free lists | bigrams 63, 85; template 62, 73 |
| Choices without a branch, `% 2147483648` without the divider | calc 42, 60; bigrams 52, 63 |
| split and strip give views; a split on one byte 8 bytes at a time | parse_strip 48, 66; csvroll 61, 71 |
| Lists of plain structs as a list per field (the front end's own rewrite) | graph 54, 60 |
| Division by constants, copies looked through, seldom-run code moved away | vknip 83.1, 85.1 |

stress.py: 279 comparisons, 1 differs, as on x86-64 (the reference runs out of stack on `1+1+...`, this
backend finishes). fuzz.py: about 1,900 programs over the round, none differ; 490 of them on the
last commit. Peak memory of vknip on 4,000 files: 46.8 MiB against 43.1. As on x86-64, integer overflow
isn't checked here and is in the stock build, which flatters these figures a little.

The programs furthest behind then: join 2%, rays 11%, stc 16%, hof 18%, sum 21%.

## Linux x86-64: vknip: direct backend against stock vuc with Clang 19

Targets: 80% of LLVM throughput on both larger projects, cold build under 7.5 s. Both are met.
Everything here was measured on one 2-core cloud VM (Intel Xeon 2.1 GHz, clang-19, GCC 13.3). Its
speed drifts: LLVM's own pdf-lib median ranged from 55 to 74 ms over the session, so only figures
from the same run compare. Raw samples are in [measurements](measurements/).

### Result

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
