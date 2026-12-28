# Handoff for the direct Vu backend (x86-64, ARM64 Linux, ARM64 macOS)

## Start here

The backend compiles any Vu program (`sh compile.sh FILE.vu -o OUT`) or says what in it it can't do. The main
targets are ARM64: Graviton and Macs. Limits: vknip on pdf-lib at 80% of LLVM's speed or more, and its cold
build under 7.5 s. Both hold everywhere measured; **the Mac's cold build only just**.

Measured on 2026-12-27 at 81fcc88c on Graviton4 (a c8g.xlarge with nothing else running), and at 80e12a2f on GitHub's M1
runner: the Mac hasn't been timed since. All with overflow and range checks on.

| | Graviton4 | Apple M1 (older) |
|---|---|---|
| dev.py test, vknip's check.py | all match | all match |
| vknip, pdf-lib, of LLVM | 87.9% | 90.4% |
| vknip, 1,002 files, of LLVM | 106.2% | 164.2% |
| cold vknip build | 3.5 s | 7.1 s (4.1 s of it Apple's assembler) |
| 33 programs of dev.py, median of LLVM | 85% | 71% |
| the same, geometric mean | 82% | 54% |
| the other benchmarks (sweep.py bench), median | 73% | not run |
| the same, geometric mean | 59% | not run |

**Correctness**: `python3 sweep.py tests` runs the repository's tests through it: on x86-64, of 2,334 programs, 2,305 were right,
29 were refused and none was compiled wrongly. A wrong one is a bug, a refused one isn't. Use JOBS=2 on a small machine. The
sweep doesn't use regions (`--scoped`, vknip's build does): after a change to the allocator run vknip on a real project
(`PDF_LIB=... dev.py vknip`, which compares the reports).

**Memory**: every value goes when its holder ends (escapes, goes_out, fresh, dropvalue). `left.py` links each case with an account of the
allocator's blocks and says what is still there at the end: how much, which kind, made by which function. cases/left.txt has a
bound and a reason for each case that keeps more than 4,096 bytes. A new way to make or to keep a value needs a case for it, and a look with left.py.

Every value has one owner, and one rule says who. #283 came with a rule of its own (escapes, given, heavy, owned_part); it was taken out for this one:

| value | who frees it |
|---|---|
| a variable's list, map, struct, enum, box, handle | its scope's end, unless goes_out finds a place that may keep it; its slot is emptied when it moves on (hands) |
| a value made for a call or a comparison | the statement, once the call is done |
| a text | whoever has it last: each place counts (twin, dxdropstr); the pieces of a split hold the text they lie in (Vdxpin) |
| what a field, an element, a map or an enum holds | its holder, by the table of its type (droptable: 1 list, 2 and 5 map, 3 struct, 6 Shared, 7 enum, 8 function, 9 channel) |
| what a closure uses | the call that borrows it (envs), or the variable that owns it |
| a small list in the frame (framed), a struct of plain values there that is only read and lent (`b.lend`, holds) | nobody: it isn't a block, and can't leave; drop_args skips it |
| `let x = names[i]`, a text whose place nothing changes or gives away while x is there (stays_there) | the place; x counts nowhere, as a parameter |
| lists of 4-byte numbers, memo caches, sort buffers, the states of searches side by side | the code that made them (dxfree4, dxmemofree, dxfree): they are numbers to the rule |
| storage kept from turn to turn (rewind) | the variable, which lives outside the loop now; a text that something else has too gets new storage, and the old goes down by one place |

A word that a rewrite of the tree reads with a dx function, or takes as it is (raw), belongs to where it was read: `fresh` says no to it.

**How the checker's work reaches emit.vu** (front.sh, front.vu): the checker decides which function a call
means and makes every instance of a generic function, struct and interface. Patches in front.sh keep that
(`to`, `turn`, `chain` in its state), and front.vu's `settled()` writes a program without methods, templates
and interfaces: x.f(y) is f(x, y) with the name of the instance; an interface is an enum with one variant for
each type that implements it, made where a value becomes one, and each of its functions a match on that. So
emit.vu needs to know none of it. support.vu's own generic functions stay as they are: emit.vu calls them by name.

**What to do next**, by what it would give:

1. What's furthest behind is mostly what LLVM's builds do several numbers at a time: design/tmplist and tmpstruct, workloads/par_tasks
   and par_nested (loops with a test to leave them), round4/fusion/grid, design/soa_branchy. `nest` and `lined` are the start
   of that here: Floats, whole numbers without overflow checks. Next to it: texts put together in a loop (round4/buf_reuse), sorting
   by texts, `sort(by:)`, looking up texts.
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

1. What still stays until the end (cases/left.txt): what's lent to a function value that gives a text, what from_json had read when it finds a mistake, a list, map
   or text copied because a later part of the line changes it (as_it_was), and what a task makes for a shared map.
2. Parser speed: an allocation and a load for each struct in a list the front end's rewrite leaves alone.
3. Programs other than vknip: the list under "What to try next" below.
4. Optimization levels for the emitter itself. VU_RT_OPT covers only the C runtime.
5. The language gaps in [README.md](README.md), Limits.

## Lists of bytes

A `[Byte]` has a byte for each element (`g.bytes`, `packs`), and every other list words. Its head is as any
list's; its cap is in bytes and a multiple of 8, so its storage comes from and goes back to the same
allocator. The functions for it in `support.vu` end in b (`dxpushb`, `dxsliceb` and so on); a table of a type says
-1 (`shapetable`) or 0 (`droptable`) where another list has its elements' words. The sorts work on a
copy with words (`dxwide`, `dxnarrow`).

Code that reads such a list as words, or the other way round, gives a wrong result without a message. So where a
list's type isn't known, or an element's address is wanted (`&xs[i]`, `for var`), the emitter calls `widen`, and
the whole program is compiled again with a word for each byte, as before. `VU_X64_BYTES=say` prints where that was,
`VU_X64_BYTES=0` asks for it. What takes or gives a `[Byte]` has to do so in both modes (`cases/write_bytes`, `cases/send_bytes`). A new use of a list has to ask `packs` or call `widen`; `fuzz_bytes.py` compares random
programs that do everything a `[Byte]` can be asked with stock vuc.

## Rewrites of the tree (`simplify` in `emit.vu`)

Before any code is written each function goes through these, in this order. Each one is a function of its own with
a comment on when it applies, and a program in `cases/` that attacks it. To see whether one is at fault, take its
call out of `simplify` (or `simpler`) and run the program again.

| pass | what it does | case |
|---|---|---|
| `memoized` | a pure recursion that meets the same arguments again gets a cache | `memo_recursion` |
| `one_piece`, `same_letters`, `looked_into` | `s.split(",")[2] == "x"`, `s.split(",").len`, `s[a..b] == "x"` and `s.lower() == "x"` without the list or the copy; a list made only to look into is freed at once | `pieces` |
| `unrolled` | `for d in [-1, 1, w]` written out | `unrolled` |
| `topped` | a list that's sorted by a number and read at its front keeps only that many | `top_few` |
| `piecewise` | `for line in text.split("\n")` without the list | `pieces` |
| `blocked`, `made_once` | calls of functions that loop: 4,096 turns' worth in a par loop first; the same call at every turn made once | `once` |
| `pour` | a list made in one loop only to be read in another is never made | `poured` |
| `kept_storage` | `var line = ""` in a loop's body keeps its storage from turn to turn | `emptied` |
| `sum_loops` | sums and counts of whole numbers, two at a time | `lanes` |
| `sided` | searches down a tree or along links, 32 side by side when that's sooner (timed as it runs) | `searches` |
| `mapped`, `fanned` | `par for`, and loops that push what a function with a loop gives, on the runtime's pool of threads | `once` |
| `lined` | several assignments along lists of Floats, 512 turns at a time, so that `nest` can do two at a time | `lines` |
| `gathered` | `for k in ids: ... prices[k]` fetches 32 turns ahead | `lines` |
| `slim` | a list whose numbers all fit in 32 bits, used in one function: 4 bytes each | `slim`, `slim_fn` |
| `looped` | a function that calls itself last is a loop | `searches` |

`ending` says whether running something can stop the program or be seen from outside: what moves code to another
place asks it, and lets at most one of the parts that change places be able to stop.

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
  that way after a change to macho.vu or a new instruction in emit.vu. Without a Mac: `python3 macho_check.py` (needs clang).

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
