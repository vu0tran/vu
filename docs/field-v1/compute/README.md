# Field compute round: loops over lists

After the input round, what the 15 development applications spend is their own loops. This round
changes how the compiler generates four things those loops do. None is a flag: every program gets
them.

Baseline `04b73c31d` (main after the input round). Branch `codex/field-compute`; the measured code
is `9a509426b` (benchmarked as `58abe9b27` on `bench-field-compute`: the same code with the
measurement workflow's defaults). The five holdouts were not opened and `evaluate.py` was not run. Benchmark
sources, fixtures, flags, runner and split are unchanged.

## Results

Medians of 15 alternating trials on GitHub's hosted runners, every output checked
(`tools/ci_repeat.py` from the input round, through `.github/workflows/bench-field.yml`; raw trials
in `ci/5-final-*.json`). Linux builds use clang 18, which `vu build` picks when it is installed;
Rust is 1.100.1 with `-O`. The Mac this was written on was loaded by other work throughout, so no
wall time here comes from it: only instruction counts do.

<!-- tables:begin (tools/report_tables.py 5-final) -->
### Change against the baseline

| case | aarch64 instructions | aarch64 CPU | aarch64 wall | x86_64 instructions | x86_64 CPU | x86_64 wall |
|---|---:|---:|---:|---:|---:|---:|
| arena | -1.4% | +0.8% | +2.1% | -0.0% | -1.5% | +0.2% |
| billiards | -2.6% | +0.4% | +0.4% | +0.8% | -3.5% | -3.1% |
| buildplan | -8.5% | -2.2% | -2.0% | -4.9% | -7.1% | -6.7% |
| classify | +0.1% | -0.4% | -0.3% | +0.0% | -0.0% | -0.6% |
| dispatch | -2.3% | +1.4% | +1.3% | -3.5% | +0.3% | +0.2% |
| edgecache | -0.0% | +0.0% | +2.6% | +0.0% | +3.3% | +2.8% |
| editor | -0.0% | -0.5% | -0.0% | -0.0% | -6.3% | -5.3% |
| inventory | +0.0% | -1.7% | -1.6% | -0.1% | -1.7% | -1.6% |
| motion | -5.6% | -2.8% | -2.9% | +0.0% | +0.2% | +0.6% |
| pack | -0.0% | -0.2% | -0.9% | +0.2% | -1.2% | -1.4% |
| picker | -19.8% | -18.0% | -18.0% | -18.3% | -9.2% | -9.2% |
| segments | -1.3% | -2.4% | -3.1% | +1.1% | -5.9% | -7.6% |
| sheet | -0.0% | +0.1% | +0.1% | +0.0% | -0.1% | -0.2% |
| track | -1.6% | -1.9% | -1.9% | +1.3% | -3.1% | -3.5% |
| transit | +0.0% | -0.5% | -1.0% | -0.0% | -1.1% | -1.2% |
| **geometric mean** | **-3.0%** | **-2.0%** | **-1.8%** | **-1.7%** | **-2.5%** | **-2.5%** |

Peak RSS, geometric mean: aarch64 -0.7%, x86_64 -0.1%.

### Vu's time over Rust's (below 1: Vu is faster)

| case | aarch64 wall | aarch64 CPU | x86_64 wall | x86_64 CPU | behind on |
|---|---:|---:|---:|---:|---|
| arena | 0.83 | 0.85 | 0.81 | 0.80 |  |
| billiards | 1.07 | 1.07 | 1.12 | 1.11 | aarch64, x86_64 |
| buildplan | 0.80 | 0.80 | 0.83 | 0.83 |  |
| classify | 0.94 | 0.97 | 0.50 | 0.51 |  |
| dispatch | 1.04 | 1.06 | 1.06 | 1.06 | aarch64, x86_64 |
| edgecache | 0.70 | 0.68 | 0.75 | 0.74 |  |
| editor | 0.34 | 0.32 | 0.31 | 0.29 |  |
| inventory | 0.79 | 0.78 | 0.90 | 0.89 |  |
| motion | 0.75 | 0.81 | 0.63 | 0.65 |  |
| pack | 0.75 | 0.73 | 0.77 | 0.77 |  |
| picker | 0.92 | 0.92 | 0.92 | 0.93 |  |
| segments | 0.70 | 0.68 | 0.70 | 0.69 |  |
| sheet | 0.97 | 0.97 | 1.04 | 1.04 | x86_64 |
| track | 0.69 | 0.73 | 0.71 | 0.72 |  |
| transit | 0.75 | 0.74 | 0.99 | 1.00 |  |
| **geometric mean** | **0.779** | **0.781** | **0.768** | **0.767** | |
| before this round | 0.794 | 0.796 | 0.787 | 0.787 | |

### The round's runs, in order (change against the same baseline)

| run | code | runner | instructions | CPU | wall | picker CPU | buildplan CPU | motion CPU |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 1-headers | `6520efc6f` | aarch64 | -1.8% | -0.8% | -0.6% | -3.5% | -1.2% | -4.4% |
| 1-headers | `6520efc6f` | x86_64 | -0.6% | +0.0% | +0.0% | +13.1% | -4.0% | -0.3% |
| 2-nested-loops | `3c356ae89` | aarch64 | -2.2% | -1.3% | -1.3% | -5.1% | -3.4% | -4.4% |
| 2-nested-loops | `3c356ae89` | macos |  | -0.5% | -1.6% | -5.6% | -9.5% | +0.3% |
| 2-nested-loops | `3c356ae89` | x86_64 |  | -0.9% | -1.3% | +2.2% | -6.3% | -1.6% |
| 3-fixed-values | `75273a030` | aarch64 | -2.4% | -1.3% | -1.4% | -6.0% | -3.6% | -4.2% |
| 3-fixed-values | `75273a030` | macos |  | -0.3% | -4.7% | -9.4% | +6.0% | -6.2% |
| 3-fixed-values | `75273a030` | x86_64 | -1.0% | +0.0% | +0.4% | -0.8% | +7.5% | +1.0% |
| 4-queue-proof | `3626a62c8` | aarch64 | -3.0% | -1.7% | -1.5% | -17.2% | -3.7% | -5.4% |
| 4-queue-proof | `3626a62c8` | x86_64 |  | -0.7% | -0.9% | -3.5% | -1.3% | +6.3% |
| 5-final | `58abe9b27` | aarch64 | -3.0% | -2.0% | -1.8% | -18.0% | -2.2% | -2.8% |
| 5-final | `58abe9b27` | x86_64 | -1.7% | -2.5% | -2.5% | -9.2% | -7.1% | +0.2% |
<!-- tables:end -->

The macOS job of the final run found no runner in three attempts (GitHub reported capacity
constraints for macOS ARM64 runners that day). The last macOS measurement is run 3
(`ci/3-fixed-values-macos.json`: this code without the queue proof, which changes picker alone, and
without item 6): wall time -4.7% and CPU time -0.3% by geometric mean, picker -13.2% wall and -9.4%
CPU; Vu's wall time over Rust's 0.779 to 0.742 (CPU 0.753 to 0.750); only billiards behind Rust
(1.10 wall, 1.08 CPU).

Read the x86-64 column with care. Its runners are not one machine type (an AWS host in run 3, Azure
hosts in the others), and the same code moved by up to 6% between runs there: motion, whose code
did not change after run 2, read -1.6%, +1.0% and +6.3% in runs 2, 3 and 4. ARM64 repeats within
about 1%, and counts instructions.

## What changed

1. **A loop holds the header of an `[Int]`, a `[Bool]` or a list of lists it only indexes**
   (`hdr_hold` in `c4_stmt.vu`). Lists of structs, Strs and Floats had this already: the loop works
   on a copy of the list's data pointer and length, so the C compiler stops reading them again
   after every store it can't tell apart from them. A loop inside one that holds a list uses the
   outer copy. The first form copied the header at every entry of every nested loop, and on x86-64
   picker ran 13% slower with 2.5% fewer instructions (run 1); using the outer copy fixed that
   (run 2). ARM64 instructions, with item 2: picker 539.4M to 483.4M, buildplan 317.0M to 290.2M, motion 229.4M
   to 216.7M, billiards 185.4M to 180.6M, track 646.7M to 636.0M, dispatch 275.6M to 269.2M.
2. **A for-in loop reads its list's element address once**, not through the list at each pass.
3. **A loop over a `let`'s short list of fixed values is its body once per value.**
   `let steps = [-w, w, -1, 1]` then `for step in steps:` becomes four copies of the body, each
   with its value as a `let` (at most 4 values of Int, Float or Bool, a body of at most 60 nodes,
   no `break`). The first form gave each copy its own range guard and its own checked and
   unchecked versions, and picker got slower (Linux clang 481.4M to 491.5M); the copies now share
   the loop's one decision. Picker on ARM64: 483.4M to 474.7M (run 3). Under gcc, which does not
   unroll that loop itself, 792.0M to 685.3M.
4. **Range proofs know two more things.** After `xs[x] = v`, `x` is a valid position, so it is in
   `0..2^56`: for a `let` to the end of its block, for a `var` until a statement that may assign
   it. And the variable of a loop over fixed values is one of them. Together they prove what a
   breadth-first walk does: every value pushed on picker's queue indexed a list first, so the
   queue holds positions, and `k + step` for a cell `k` taken from it cannot overflow once the
   step's range has been tested, once, before the outer loop. When that test fails the checked
   copy of the loop runs, and an overflow is reported as before. Picker on ARM64: 474.7M to 432.6M
   instructions, CPU time -17.2% against the baseline (run 4). Rust's picker: 449.3M.
5. **`fs.read` of a pipe gathers small pieces on macOS**, as `os.read_stdin()` has since the input
   round. 2 MB arriving in 512-byte pieces on the loaded Mac: 41.8M to 60.0M instructions before,
   37.7M to 39.2M after; voluntary context switches 663 to 2,104 before, about 145 after. No
   development application reads this way, so the tables above don't show it.
6. A fix that the gate asked for: a list that a loop holds and pushes to keeps its buffer's address
   in a slot after the loop. Without it the C compiler could forget the list after its last use,
   and in a function that never returns a later panic ended with that buffer reachable from
   nowhere, which LeakSanitizer reports (`tests/targeted/628_hoist_constant`, under gcc on x86-64
   only).

Six example programs outside the field (binarytrees, nbody, spectralnorm, nsieve, fannkuch,
mandelbrot) retire the same instructions as with the baseline compiler on the Mac, within 0.5%.

## Where Vu is still behind Rust, and why

On the final run Vu is behind Rust in time on **billiards** (1.07 on ARM64, 1.11 to 1.12 on
x86-64), **dispatch** (1.04 to 1.06 on both) and, on the x86-64 host only, **sheet** (1.04). The
other twelve are ahead on both. Picker, 2% and 12% behind before this round on these two hosts, is
7% and 8% ahead.

The runner labels hide several machine types, and the standing against Rust depends on which one a
run gets. Over the round's five runs (the table above): on the other ARM64 type (run 4) classify
read 1.19 and picker 0.82; on Azure's x86-64 hosts (runs 2 and 4) sheet read 0.86 to 0.90 and
dispatch 1.08 to 1.10; on macOS (runs 2 and 3) only billiards was behind (1.08 to 1.09) once picker
got its fixed-value loop. Billiards is behind on every host of every run.

Vu checks every Int operation for overflow, and Rust's `-O` builds do not. In a Linux ARM64
container (Ubuntu 24.04, clang 18.1.3, rustc 1.100.1, the program's own instructions counted by
callgrind with input from a file; `tools/checks_table.sh`, output in `checks_table.txt`), Rust
built with the same checks (`-C overflow-checks=on`) is the third column:

| case | Vu | Rust | Rust with overflow checks | Vu / Rust | Vu / checked Rust |
|---|---:|---:|---:|---:|---:|
| billiards | 179.0M | 143.7M | 174.3M | 1.25 | 1.03 |
| sheet | 564.8M | 456.9M | 580.9M | 1.24 | 0.97 |
| classify | 486.5M | 419.7M | 858.0M | 1.16 | 0.57 |
| transit | 166.3M | 157.7M | 158.1M | 1.05 | 1.05 |
| picker | 430.7M | 447.6M | 520.7M | 0.96 | 0.83 |
| dispatch | 260.3M | 291.6M | 343.4M | 0.89 | 0.76 |

(Classify's count under callgrind includes a worker pool waiting, which callgrind runs one thread
at a time; the runner's own count for it is 446.6M against Rust's 475.2M.) The other nine are
between 0.43 and 0.95 of Rust's instructions.

- **billiards** (behind on all three runners). With every overflow check taken out of its C by
  hand, as an experiment only, Vu's billiards is 141.1M instructions against Rust's 143.7M; with
  them it is 179.0M. The balls' positions and speeds come from the input, so nothing proves that
  `x1 - x2` cannot overflow: the first values are whatever the file says. Removing only the checks
  on `dx` and `dy` (by hand again) gives 164.2M. This is the price of the checks, not of the loops.
- **dispatch** (behind by 1% to 6% on ARM64 and 3% to 10% on x86-64, ahead on macOS). It retires fewer
  instructions than Rust everywhere. On x86-64 its inner loop reloads one list's address from the
  stack at every pass and carries four checks Rust doesn't make; with those checks removed by hand
  the loop, as clang compiles it for x86-64, is shorter than Rust's (17 operations against 21 in
  the half that computes a distance).
  The lists hold what the input says, so again nothing proves the checks away.
- **classify** (behind on one of the two ARM64 runner types: 1.19 in run 4, 0.97 to 0.99 on the
  other; 0.50 to 0.73 on x86-64 and 0.60 to 0.61 on macOS). Its dot products are checked 8
  elements at a time with NEON: 24 vector operations for 8 elements, where Rust's unchecked loop is
  2 multiply-adds for 2. Cores with two vector units (the faster ARM64 runner) run Rust's form
  faster; cores with four (Apple's) run Vu's faster.
- **sheet** and **transit** retire more instructions than Rust (checks again) and still take less
  time on every host but the AWS x86-64 one (sheet 1.04 and transit 1.00 there; sheet 0.78 to 1.00
  and transit 0.72 to 0.83 elsewhere).

Whether Vu keeps overflow checks in optimized builds is a language decision, not an optimization:
this round did not touch it.

## Tried and not kept

- A header copy at every nested loop (run 1): fewer instructions, slower on x86-64. Replaced.
- Each fixed-value copy of a loop with its own guard and versions: more instructions. Replaced.
- Under gcc, `#pragma GCC unroll` on the fixed-value loop and a chain of selects for its value:
  855M, 724M and 692M instructions on picker against 792M without; the written-out copies give
  685M.
- gcc's peeling limit (`--param=max-completely-peeled-insns`, 100 today): at 130 and 200, picker,
  billiards and sheet retire the same instructions to within 33 of 216M, and compiling them costs
  0.7% to 4.2% more (`peelcost.log`). Left at 100.
- Converting narrow integer lists early from standard input: not attempted this round.
- Reads of a line or of a few bytes from a pipe don't pause, on purpose: their caller may answer
  what has arrived.

gcc against clang, for someone without clang: the same code built with `CC=gcc` (run 3's
variant) took 9% more CPU time on x86-64 and 10% more on ARM64 by geometric mean, classify 42% to
55% more and track 26% to 43% more. `vu build` already uses clang on Linux when it finds it.

## Tests and attack rounds

- Targeted tests 6974 to 6987: held headers of `[Int]`, `[Bool]` and lists of lists against a
  Python model, an index out of range, lists grown in the loop; the for-in address with a list
  that grows and one that is borrowed; nested holding loops; fixed-value loops (their values, an
  assignment to the loop variable rejected with the same message, a panic's line); the queue proof
  and four ways to break it.
- The queue proof was attacked with 26 variants of picker, one change each
  (`attack/index_facts_gen.py`): the position reassigned, added to, swapped, changed through `&`
  or by the store's own value; the index in a branch not taken or a loop of no passes; the queue
  filled by a function, given a literal, an element stored, the queue replaced, changed by
  `for var`; a map in the list's place; steps far outside the box, a `var` step, a `var` list. The
  baseline compiler and this one agree on every output, panic and exit code. Writing them found two
  holes in my first form of the rule, both closed before the commit: a store whose value changes
  the index (`xs[x] = f(&x)`), and a store that may not happen (a value that can fail). A first
  set of 21 generic programs found nothing because the proof never applied to them; the variants
  of picker are the ones that count (the proof applies in 68 places in 7 of them).
- `tests/run_stdin_ints.py` found a bug in the header change: a list declared before
  `os.read_stdin()` and pushed by the loop after it was named by the read through the loop's
  copy, which did not exist yet (the C did not compile). Fixed; the suite passes plain and under
  the sanitizers, with a new `fs.read` section (nothing, one byte, quick small pieces, 64 KB
  pieces, a slow writer, a file by path, `/dev/stdin` as a file, a named pipe).
- The gate found the leak report described in item 6.
- `python3 bench/field/run.py check` passes the 15 cases after every change.

## Gate and CI

- The gate on GitHub passes on `9a509426b`, all 16 parts (run 51554460718). The gate's run on the
  commit before it failed one test, the leak report of item 6.
- CI on `9a509426b` (run 51554467627): every Linux ARM64 job passes, and so does every macOS job
  that got a runner except `split3 (macos-15)`, which fails on main as well (programs calling C,
  ffi/102 and ffi/106, the same message). Four macOS jobs found no runner.
- The full gate was not run on the Mac: it was loaded, and the gate measures time.

## Reproduce

```
python3 docs/field-v1/compute/tools/report_tables.py 5-final      # the tables above
python3 docs/field-v1/compute/tools/vs_rust.py docs/field-v1/compute/ci/5-final-*.json
BASE_VU=/path/to/baseline/vu bash docs/field-v1/compute/attack/index_facts_run.sh /tmp/index-facts
```

A push to a branch named `bench-field-*` runs the benchmark on the three runners
(`.github/workflows/bench-field.yml`).

## Next

A value read from the input is anything, so proofs stop at the first list filled from it. The
general way past that is to keep, for a list the function owns, the largest magnitude ever stored
in it (a few instructions at each store), and let a loop that only reads the list test that bound
once: dispatch's inner loop and billiards' pair loop would then run unchecked on ordinary data and
checked on extreme data. The hand experiments above bound what it can give: about level with Rust
on those two, not clearly ahead.
