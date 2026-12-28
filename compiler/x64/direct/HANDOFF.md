# Handoff for the direct Vu backend (x86-64, ARM64 Linux, ARM64 macOS)

## Start here

The backend compiles any Vu program (`sh compile.sh FILE.vu -o OUT`) or says what in it it can't do. The main
targets are ARM64: Graviton and Macs. Limits: vknip on pdf-lib at 80% of LLVM's speed or more, and its cold
build under 7.5 s. Both hold everywhere measured; **the Mac's cold build only just**.

Measured on 2026-12-27 at 5217e3e3 (Graviton4, a c8g.xlarge with nothing else running) and 80e12a2f (GitHub's
M1 runner). The two differ only in how a Mac loads large constants. All with overflow and range checks on,
which earlier figures were without: compare nothing with a figure from before that day. A later run on Graviton4
(1d9a027f, RESULTS.md) has the 33 programs at a median of 83% and a geometric mean of 78%; the Mac wasn't run.

| | Graviton4 | Apple M1 |
|---|---|---|
| dev.py test, vknip's check.py | all match | all match |
| vknip, pdf-lib, of LLVM | 88.4% | 90.4% |
| vknip, 1,002 files, of LLVM | 112.8% | 164.2% |
| cold vknip build | 2.9 s | 7.1 s (4.1 s of it Apple's assembler) |
| 33 programs of dev.py, median of LLVM | 85% (86 and 88% in two runs before) | 71% |
| the same, geometric mean | 72% | 54% |
| 164 other benchmarks (sweep.py bench), median | 55% | not run |
| the same, geometric mean | 40% | not run |

**Correctness**: `python3 sweep.py tests` runs the repository's tests through it: on 2026-12-27, of 2,296 programs, 2,269 were right, 27
were refused and none was compiled wrongly (ARM64 macOS).
On x86-64, before optionals, connections and the rest came in, with
the six optimizations of RESULTS.md, of 2,296: 2,084 right, 209 refused, 3 wrong: 1725 printed -nan for nan and 833
rounded 4503599627370497.5 down (both mended since: cases/number_texts.vu), and 5847 is right on its own but takes 6 GB.
A wrong one is
a bug, a refused one isn't. It takes several GB: JOBS=2 on a small machine.

**Memory**: every value goes when its holder ends (escapes, goes_out, fresh, dropvalue). `left.py` links each case with an account of the
allocator's blocks and says what is still there at the end: how much, which kind, made by which function. cases/left.txt has a
bound and a reason for each case that keeps more than 4,096 bytes. A new way to make or to keep a value needs a case for it, and a look with left.py.

**How the checker's work reaches emit.vu** (front.sh, front.vu): the checker decides which function a call
means and makes every instance of a generic function, struct and interface. Patches in front.sh keep that
(`to`, `turn`, `chain` in its state), and front.vu's `settled()` writes a program without methods, templates
and interfaces: x.f(y) is f(x, y) with the name of the instance; an interface is an enum with one variant for
each type that implements it, made where a value becomes one, and each of its functions a match on that. So
emit.vu needs to know none of it. support.vu's own generic functions stay as they are: emit.vu calls them by name.

**What to do next**, by what it would give:

1. Optimizations the LLVM path decides while it writes C. Moved to the checked tree, both backends have them, as
   with the index for repeated searches (`searches` in front.vu runs c4_stmt.vu's own analysis on the finished
   tree and marks loops; emit.vu acts on the marks). Done since: repeated pure calls, searches by two fields and
   by a text's start or end, split pieces, a set asked only for its size, loops that look for one byte. Next, by
   how far behind they are on Graviton4: next/delta (3%), design/tmpstruct and tmplist (4 and 6%),
   round4/narrow_lists/sort (4%), memo/memo (6%), intent/distinct and groupsum (7 and 10%: LLVM's builds don't
   make the rows), round4/tiling/mm (8%).
   Not the range proofs: tried, they took out no check (RESULTS.md).
2. What stays refused, on purpose (`sweep.py tests` lists the 27 programs; vuc builds them):
   * Shared's unique(): handles aren't counted, and counting them wrongly would be a silent wrong ("Shared's `unique`", below).
   * TLS (tls_connect, tls_listen, start_tls, protocol): the runtime here is built without OpenSSL; std's http needs it.
   * Connections in channels, lists and maps: nothing is known to close one that is never taken out.
3. The Mac: assembling is over half of its cold build.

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
    fuzz_order.py N SEED          N programs whose lines change what they have just read, against their steps one by one
    left.py [-v] [NAME|FILE.vu]   what a case or a program still holds when it ends (ARM64)
    names.py                      functions of a program's own named like each built-in method (dev.py test runs it)
    stress.py NATIVE REFERENCE    the same

Compare speeds only between runs taken side by side, as dev.py and paired.py do: a shared machine's
speed moves by 20% within minutes. `dev.py arm` tests the ARM64 output on an x86-64 machine under
qemu-aarch64 (correctness only), and fuzz.py takes --arm64.

## Where to work

1. What still stays until the end (cases/left.txt): what's lent to a function value that gives a text, what from_json gives in some uses, a list, map
   or text copied because a later part of the line changes it (as_it_was), and what a task makes for a shared map.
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
* A Mac's object file is written without the assembler: `arm64 IN.s --macos --object OUT.o`
  ([macho.vu](macho.vu)) encodes the lines arm64.vu has made and writes the Mach-O file. What it doesn't know
  it names and stops. Without --object: the text, as before, to read or to give to `cc -c`.
* dev.py's VU_X64_OBJECT: `own` (the default on a Mac), `text`, or `both`: both ways, and every section of the
  object files and of the linked programs compared, byte for byte. sweep.py counts a difference as wrong. Run it
  that way after a change to macho.vu or a new instruction in emit.vu.

What to try next. The figures are Graviton4's, of LLVM:

1. The Mac, as above. The C runtime's build runs beside the rest: whichever ends last is the one to cut.
2. Structs of plain values inside lists, where the front end's rewrite into a list per field can't be
   used (generic functions, sort, a whole element read): msort 54%, graph 60% (twice LLVM's cache misses).
3. Floats in d registers across operations, not through x registers and slots: rays 11%, stc 16%, addt 60%.
4. Texts: their headers are blocks of their own, LLVM's lie in the list. deps 76% (a cache miss more for
   each name), logstats 57%, strings 55%, calc 68% (small texts made and freed in a loop).
5. Vector loops: sum 33%, hof 49%. This backend has none.
6. The rule wraps() in emit.vu ((i + 1) % n in for i in 0..n) took grid from 63% to 123%: the LLVM path
   may want it too.

The checked tree (front.vu writes it, emit.vu's parse reads it) has a line for a node: how many children, its
kind, line and number, then a letter and a value for each field that isn't empty (tree_line in front.vu lists
them). `front` and `emit` must be of one version.

Shared's `unique` is refused, on purpose: vuc stops the program unless the handle is the only one, and here handles
aren't counted. What counting would take, so that nobody starts it by accident:

* Only the types on which `unique` is called need it. For them share(), copy() and .share() each add one: the small part.
* The drops are the work: locals, `own` parameters, fields and elements that are overwritten, and every list, map and
  struct that contains such a value.
* What stays until the end in some uses (cases/left.txt) would stay counted, and `unique` would stop a right program.
* The danger is the other way round. One drop too many makes a shared value look like the only one: a silent wrong
  answer, where a refusal is loud. Every new drop needs its cases for that.
* The builds that people use come from vuc and LLVM, which count. So it stays out until somebody needs it here.

Connections and listeners close when their owner ends (Info.shut in emit.vu). The checker's own moves say where one
is given away: front.sh notes in move_place which name it was (g.gone, `M` in the tree). The emitter empties the variable
there, and closes at each way out of a scope what a variable still holds (Local.shut, Vdxshut); a struct with a connection in
a field is closed the same way, its memory stays. `placed` refuses every place that isn't known to give or to keep one,
a name that moves without the mark among them. So a new kind of expression is refused until it's thought through.

Things that cost time to find:

* front.vu runs the checker without the passes that copy loops for C, so facts found there (lt_facts, lix_*) have
  to be asked for: front.sh patches a private copy of the checker with awk, and stops if a line it looks for
  has gone.
* The checker leaves markers on the tree (op "droplast" on a loop, say). One that's ignored gives a wrong
  program, not an error: refuse what isn't known.
* A Mac's assembler puts the numbers of `ldr x,=N` behind the whole file, too far away in vknip. `clang -target
  arm64-apple-macos13 -c` on the output of `arm64 --macos` finds that on any machine.
* A plain Int literal can have the type Float (`let x: Float = 1`).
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
