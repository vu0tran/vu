# Handoff for the direct Vu backend (x86-64, ARM64 Linux, ARM64 macOS)

## Start here

**2026-12-27:** the figures below were measured without overflow checks, on programs the backend was tuned
for. With the checks the 33 programs' median is 86%, and 142 others are at 47% (RESULTS.md, first section).
Run `python3 sweep.py tests` after a change to the emitter (3 minutes on 2 cores; it takes several GB): one
program is wrong there now, and a new one is a bug. `sh compile.sh FILE.vu -o OUT` builds any program.

Next, by what they'd give: (1) the optimizations the LLVM path decides while it writes C, moved to a step
both backends share: the index for repeated searches first (bench/round4/index_search and the joins run at
under 2% of LLVM). Not the range proofs: tried, see RESULTS.md; (2) the most frequent refusals `sweep.py` lists.

The main targets are ARM64: Graviton and Macs (Apple silicon). vknip on pdf-lib is over its target, 80%
of LLVM or more, on every machine measured, and the median of 33 other programs is 91% on Graviton4.
**What's left: the Mac's cold build**, which was over its 7.5 s limit when last measured, and the
programs far behind (below).

Measured on 2026-12-26. Graviton4 is a c8g.xlarge with nothing else running, at commit e2983393. The other
two are GitHub's runners and older: Neoverse V3 at e65cfe78, before the round that took the median from
69% to 91%, and the M1 at 2bdb5d47, before the one before that (no Mac runner was free since).

| | Graviton4 (Neoverse V2) | Neoverse V3 | Apple M1, older commit |
|---|---|---|---|
| dev.py test, fuzz.py, check.py | all match | all match | all match |
| vknip, pdf-lib, of LLVM | 88.6% (was 83.1%) | 84.3% (was 80.3%) | 84.9% |
| vknip, 1,002 files, of LLVM | 113.2% (was 100.9%) | 105.4% (was 93.5%) | 103.6% |
| cold vknip build | about 3.0 s (RESULTS.md) | 3.0 s | **8.4 to 8.8 s** |
| 33 other programs, median of LLVM | 91% (was 46%) | 73% (was 43%) | 32% |
| memory, geometric mean, of LLVM's | 1.5x | 1.6x | 2.6x |

Merged with main at c2a92d4f, against that LLVM path, at d93c8ecd: 87.0%, 113.8% and a median of 71%.

**Not known:** anything about a Mac since 2bdb5d47: tests, speed, or whether allocating registers on every
core brings its cold build back under 7.5 s. On a Mac: `sh front.sh`, `python3 dev.py test`, then
`VU_X64_TIME=1 sh build.sh /tmp/vknip`, which says when each step was done.

On an ARM64 Linux machine (Graviton), everything runs natively:

    sudo dnf install gcc clang binutils python3 git perf   # or apt; dev.py wants a clang-19 command
    sh compiler/x64/direct/front.sh
    python3 compiler/x64/direct/dev.py test
    PDF_LIB=/path/to/pdf-lib-1.17.1/package python3 compiler/x64/direct/dev.py vknip
    python3 compiler/x64/direct/dev.py bench

Graviton4 above ran Ubuntu 24.04 with clang-19 from apt; Amazon Linux isn't tried (its clang package may
have another name: CLANG in dev.py). Use 8 GB of memory or more, and a machine that isn't burstable for
timings. There, after an edit of the emitter: one test 1.4 s, all of them 13 s, vknip's checks and speed
16 s, all 33 programs against LLVM 68 s, and front.sh, only after front.vu or the checker changed, 130 s.
The workflow .github/workflows/direct-arm.yml runs on each push to this branch that touches the backend; a
new push cancels the run in progress. Its Mac job often waits for a machine that never comes.

## State on x86-64

Both targets are met: 87.2% of stock LLVM throughput on pdf-lib and 104.1% on the 1,002-file
project (target 80%), with a cold vknip build of 5.1 s (target 7.5 s). [RESULTS.md](RESULTS.md) has
the numbers, what each step gave, and what was tried and dropped. The backend is in Vu and the
application build has no generated C or LLVM IR. Stock vuc is unchanged.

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

After editing emit.vu or regalloc.vu, rebuild the emitter from the repo root with
`compiler/vuc build "$d/emit.vu" -o "$d/emit"` (`vuc run -o` is quicker to build, but its emitter
takes about four times as long).
Changes to support.vu are compiled on each build. Changes to front.vu or
the checker require rerunning front.sh. The cold metric includes every
application-specific step, including handwritten runtime and FFI compilation,
assembly and linking. Only compiler bootstrap is excluded. Do not prebuild
the libraries or serve cached results. The OS page cache stays warm.

The loop is [dev.py](dev.py), which keeps everything that doesn't depend on the backend:

    dev.py test                   every edit, about 25 s: cases/ and the bench programs' output
    dev.py bench [NAME...]        speed and memory against LLVM
    PDF_LIB=... dev.py vknip      vknip: check.py and paired.py. It must stay above 80%
    fuzz.py --seed N --known      a batch of edits; a new seed each time
    fuzz_texts.py --seed N        the same, for texts, numbers, maps, growing lists and closures
    stress.py NATIVE REFERENCE    the same

Compare speeds only between runs taken side by side, as dev.py and paired.py do: a shared machine's
speed moves by 20% within minutes. `dev.py arm` tests the ARM64 output on an x86-64 machine under
qemu-aarch64 (correctness only), and fuzz.py takes --arm64.

## Where to work

1. Memory per file on very large projects (stress.py --memory). A text stored in two places is marked
   shared (give_up) and then never freed. More moves on a last use (given) would leave fewer of them.
2. Parser speed: an allocation and a load for each struct in a list the front end's rewrite leaves alone.
3. Programs other than vknip: the list under "What to try next" below.
4. Optimization levels for the emitter itself. VU_RT_OPT covers only the C runtime.
5. The language gaps in [README.md](README.md), Limits.

## ARM64: how it works

emit.vu and regalloc.vu still write their small subset of x86-64 text, and [arm64.vu](arm64.vu) lowers
it instruction by instruction, the prelude too. Its header has the register map. The pieces:

* `emit --arm64` or `--macos`: the few places where calls or system constants differ (b.arm, mac).
* regalloc.run takes `arm`: eight more registers, named r16 to r23 (x24 to x27, x6 to x8, x30).
* arm64.vu: `entry` sets x28, the thread's variables, on each way in from C. `call` handles `sret:`
  (a struct result's address goes in x8). `polish` is the peephole pass over the ARM64 text.
* macOS (runtime.sh, build.sh, dev.py): no --wrap or objcopy there, so runtime.sh edits the C
  runtime's assembly: static functions become visible, malloc's family is pointed at the prelude's.

What to try next. The figures are Graviton4's, of LLVM:

1. The Mac, as above. The C runtime's build runs beside the rest: whichever ends last is the one to cut.
2. Structs of plain values inside lists, where the front end's rewrite into a list per field can't be
   used (generic functions, sort, a whole element read): msort 54%, graph 60% (twice LLVM's cache misses).
3. Floats in d registers across operations, not through x registers and slots: rays 11%, stc 16%, addt 60%.
4. Texts: their headers are blocks of their own, LLVM's lie in the list. deps 76% (a cache miss more for
   each name), logstats 57%, strings 55%, calc 68% (small texts made and freed in a loop).
5. Vector loops: sum 33%, hof 49%. This backend has none.
6. collection_paths/join is at 2%: stock vuc builds an index for the inner loop. That decision is made
   while C is written; made on the checked tree, both backends would have it. The same goes for the
   rule wraps() in emit.vu ((i + 1) % n in for i in 0..n), which took grid from 63% to 123%.

Things that cost time to find:

* A failed check aborts. With core dumps going to a pipe, the kernel wrote out the whole 64 GB
  reservation: 38 s to stop, which looked like a hang. dxinit leaves it out of dumps (MADV_DONTDUMP).
* A C function that returns a struct gives its address back in rax on x86-64, but not on ARM64.
* A locked add that crosses two cache lines stalls every core. dxnext is aligned for that reason.
* Moving a register's last use later must update the liveness forward() works from.
* `x.f = [v] * n` refills x.f's list in place, so the old value must not be freed (in_place).
* Only a path without an index may be loaded before a loop: a[i].b's bounds check can't run early.
* The second pass over a program (the rewrite of struct lists) must run under the first one's settings:
  with narrow lists on, 43 expressions of vknip lost their types, and `[0] * 256` became a product.
  All of the test programs passed; only vknip crashed. Run dev.py vknip as well as dev.py test.
* An append waits for the length the last one stored: pieces are written through one place (cat_all).
* An operand that is a variable's own slot is read when it is used, not when it is evaluated (early).

* A list a loop grows has its length and storage in slots as well (mirrored, reload in emit.vu). Whatever
  changes it by another way than push and pop through its own name must reload them, on every path out,
  and without touching %rax or %rdx: they may hold a call's result and whether it failed.
* build.sh uses the emit and arm64 that front.sh built, dev.py its own: after an edit, build both before timing
  a cold build. And run dev.py vknip on x86-64 as well as ARM64: an error in one can be silent in the other.
* A prefetch of a null pointer isn't free: it walks the page table each time.
* An empty text may have no address: copy 16 bytes at once only for 1 to 16.

Use disposable projects. Avoid --fix on real workspaces. This is a subset
compiler with known gaps in ownership and checked arithmetic. See
[README.md](README.md) for the compiler architecture and limitations.
