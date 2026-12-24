# Field facts round: what a list holds

After the loops round, the applications where Vu was still behind Rust were behind by their overflow
checks, which Rust's `-O` builds don't make. Those checks guard sums over the elements of lists, and
the range proofs knew nothing about what a list holds. This round teaches them, for lists a function
makes itself. Nothing is a flag: every program gets it.

Baseline `46b53d329` (main after the loops round). Branch `codex/field-facts`. The five holdouts
were not opened and `evaluate.py` was not run. Benchmark sources, fixtures, flags, runner and split
are unchanged.

## What changed

- **A bug fixed first.** A struct field named `len` was taken for a list's length (0 to 2^56), so
  `q.len * k` in a loop could lose its overflow check and wrap silently. 9 of the 27 programs of
  `attack/len_field_gen.py` printed a wrapped number on main; none does now.
- `abs(e)` without its check when `e` can't be the lowest Int; `if abs(x) < e:` narrows `x`.
- **Lists made as `[k] * n` and used in one loop only** hold `k` and what the loop stores.
- **Any other list the function makes** (of Ints, kept at 8 bytes an element or narrower, or of
  structs with `Int` fields) is read once before the loop, when sums in a loop inside it would lose
  their checks if the elements were within a range. The loop's stores are followed, through a local
  struct too (`var b = Ball(...)`, `b.x += b.vx`, `balls[i] = b`).
- **A third copy of the loop** for when that read finds an element out of range: the proofs the
  loop had without any element's range, under their own tests, so a failed read costs only what it
  would have added.
- `if e < lo: lo = e` keeps `lo` within what it held.
- A loop's size no longer counts the pool's version of the loops inside it twice.

How it stays sound: the list must be a local the function declares once, outside any loop; the loop
must be inside no other loop; every use of the list in it must be one the proofs follow (an index
read, `.len`, a `for x in`, a store by index, a push), or the list's range is given up. A list made
as `[k] * n` and named outside the loop is read like any other. Where a loop inside is compiled as
chunks for the pool and the chunks do more than read the list, the loop around is compiled again
without these proofs. The loop's copy with checks is unchanged, and it is what runs when the tests
before the loop fail.

## Instructions (Linux ARM64, clang 18, callgrind, one thread)

`instructions_arm64.txt`: each case's instructions and conditional branches for main's compiler,
this one's, and Rust's; every output the same as Rust's.

| case | main | this round | change | Rust | Vu / Rust |
|---|---:|---:|---:|---:|---:|
| billiards | 179.0M | 141.2M | -21.1% | 143.7M | 0.98 |
| track | 592.5M | 477.4M | -19.4% | 763.2M | 0.63 |
| arena | 64.8M | 60.6M | -6.6% | 105.8M | 0.57 |
| motion | 191.2M | 187.1M | -2.1% | 261.6M | 0.72 |
| sheet | 564.8M | 555.9M | -1.6% | 456.9M | 1.22 |
| the other ten | | | within 0.1% | | |

By instructions Vu is behind Rust on three: sheet (1.22), transit (1.05) and classify (1.01). By
CPU time on the CI runners it is ahead on those three; see below.

## On CI (GitHub's hosted runners, 15 trials a case, medians)

Run 51606159566: this compiler (`10cb29465`) against main (`46b53d329`) and Rust, each built on
the runner. Raw trials: `ci/3-final-*.json`; `tools/report_tables.py 3-final` prints these tables.

### Change against the baseline

| case | aarch64 instructions | aarch64 CPU | aarch64 wall | x86_64 CPU | x86_64 wall |
|---|---:|---:|---:|---:|---:|
| arena | -5.2% | -4.7% | +0.0% | +11.6% | +9.6% |
| billiards | -20.9% | -10.1% | -10.1% | -7.1% | -7.3% |
| buildplan | +0.0% | -0.4% | -0.6% | -3.0% | -3.0% |
| classify | -0.0% | -0.5% | -0.1% | -1.1% | -1.3% |
| dispatch | +0.0% | +2.7% | +2.7% | -11.9% | -11.7% |
| edgecache | +0.0% | -1.5% | -0.1% | +5.3% | +2.3% |
| editor | -0.0% | -1.6% | -4.2% | -11.8% | -15.5% |
| inventory | -0.3% | -2.5% | -2.1% | +5.2% | +4.7% |
| motion | -2.4% | -1.5% | -1.7% | +1.1% | +0.9% |
| pack | +0.0% | -0.0% | -0.1% | +1.3% | +1.9% |
| picker | +0.0% | -0.2% | -0.2% | -0.6% | -0.6% |
| segments | +0.0% | -1.7% | -0.5% | -0.4% | +0.5% |
| sheet | -1.6% | -2.6% | -2.6% | -5.8% | -5.8% |
| track | -18.0% | -15.5% | -15.3% | -18.7% | -18.6% |
| transit | +0.0% | -0.2% | -0.2% | -1.5% | -2.9% |
| **geometric mean** | **-3.5%** | **-2.8%** | **-2.4%** | **-2.8%** | **-3.4%** |

Peak RSS, geometric mean: aarch64 +0.4%, x86_64 +0.6%.

### Vu's time over Rust's (below 1: Vu is faster)

| case | aarch64 wall | aarch64 CPU | x86_64 wall | x86_64 CPU | behind on |
|---|---:|---:|---:|---:|---|
| arena | 0.76 | 0.78 | 0.78 | 0.83 |  |
| billiards | 0.96 | 0.96 | 0.98 | 0.98 |  |
| buildplan | 0.80 | 0.80 | 0.89 | 0.89 |  |
| classify | 0.96 | 0.99 | 0.70 | 0.71 |  |
| dispatch | 1.06 | 1.08 | 0.89 | 0.90 | aarch64 |
| edgecache | 0.66 | 0.70 | 0.67 | 0.72 |  |
| editor | 0.34 | 0.32 | 0.22 | 0.20 |  |
| inventory | 0.78 | 0.77 | 0.95 | 0.95 |  |
| motion | 0.73 | 0.80 | 0.68 | 0.72 |  |
| pack | 0.74 | 0.73 | 0.80 | 0.78 |  |
| picker | 0.92 | 0.92 | 0.92 | 0.92 |  |
| segments | 0.71 | 0.70 | 0.61 | 0.59 |  |
| sheet | 0.97 | 0.97 | 0.84 | 0.84 |  |
| track | 0.58 | 0.62 | 0.57 | 0.59 |  |
| transit | 0.76 | 0.76 | 0.84 | 0.84 |  |
| **geometric mean** | **0.761** | **0.767** | **0.719** | **0.726** | |
| before this round | 0.780 | 0.789 | 0.744 | 0.747 | |

### The round's runs, in order (change against the same baseline)

| run | code | runner | instructions | CPU | wall | billiards CPU | track CPU | dispatch CPU | arena CPU |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1-own-lists | `dfadc8d73` | aarch64 | -3.0% | -2.1% | -2.3% | -10.1% | -13.9% | +0.8% | -0.3% |
| 1-own-lists | `dfadc8d73` | x86_64 |  | -3.8% | -2.5% | -4.9% | -13.7% | -15.1% | +1.7% |
| 2-hint | `e80caf11d` | aarch64 | -4.0% | -2.5% | -2.0% | -10.0% | -15.6% | -0.1% | -3.4% |
| 2-hint | `e80caf11d` | macos |  | -2.9% | -3.6% | -8.3% | -24.2% | -5.6% | -1.7% |
| 2-hint | `e80caf11d` | x86_64 |  | -2.4% | -2.0% | -7.8% | -9.2% | -5.0% | -0.3% |
| 3-final | `4f9df673c` | aarch64 | -3.5% | -2.8% | -2.4% | -10.1% | -15.5% | +2.7% | -4.7% |
| 3-final | `4f9df673c` | x86_64 |  | -2.8% | -3.4% | -7.1% | -18.7% | -11.9% | +11.6% |

What the tables don't settle. The short cases move by 10% between runs of the same code on the
x86-64 runner: arena there was -12.0% in the run before (the same program C) and +11.6% in this one,
editor -11.8% here with no change to its code. Read the x86-64 column for billiards, dispatch,
sheet and track, which moved the same way in all three runs. On ARM64 the trials are within 1% of
each other and the instruction counts agree with callgrind's.

dispatch on Linux ARM64 is the one case behind Rust, and this round moved it the wrong way there:
+2.7% CPU (1.055 of Rust's time to 1.08), while it gained 12% on x86-64. With its overflow checks
gone, clang turns `if ready + travel < best:` and its three assignments into three selects, on
both machines; the x86-64 runner is faster for it and the ARM64 one slower. See the failed
experiment below for the other choice.

### macOS (hosted, 3 CPUs)

The macOS job of that run found no runner. These are from the run before (51600773500,
`ci/2-hint-macos.json`), its variant `norare`: the same compiler as this one, whose programs' C is
the same line for line.

| case | CPU against main | wall against main | Vu / Rust, CPU | Vu / Rust, wall |
|---|---:|---:|---:|---:|
| arena | -4.3% | -4.9% | 0.72 | 0.69 |
| billiards | -8.0% | -8.6% | 0.99 | 0.99 |
| buildplan | +0.1% | +4.8% | 0.73 | 0.80 |
| classify | -0.5% | +0.8% | 0.68 | 0.66 |
| dispatch | -7.0% | -6.7% | 0.91 | 0.87 |
| edgecache | -2.1% | -8.3% | 0.75 | 0.69 |
| editor | -17.8% | -21.9% | 0.30 | 0.42 |
| inventory | +2.8% | -2.0% | 0.83 | 0.86 |
| motion | +0.9% | +1.2% | 0.77 | 0.76 |
| pack | +0.0% | +0.6% | 0.61 | 0.66 |
| picker | -1.4% | -1.0% | 0.91 | 0.90 |
| segments | -0.9% | +0.9% | 0.70 | 0.80 |
| sheet | -2.7% | -1.4% | 0.83 | 0.84 |
| track | -22.3% | -17.0% | 0.59 | 0.59 |
| transit | -1.0% | +0.5% | 0.82 | 0.84 |
| **geometric mean** | **-4.5%** | **-4.5%** | **0.720** | **0.744** |
| before this round | | | 0.754 | 0.779 |

editor's -17.8% there is between two builds of the same C: the short cases are no steadier on this
runner than on the x86-64 one.

## What it costs

- The compiler generating C for its own source: 11.70G instructions to 12.32G (+5.3%), 1.0% more C,
  peak memory 633 MB to 625 MB. vtsc: 20.87G to 21.74G (+4.2%), 0.4% more C.
- The C of an application whose large loop gets a third copy: motion 13,687 lines to 17,626,
  dispatch 18,350 to 21,275, sheet 17,500 to 20,287, arena 14,642 to 16,089.
- A pass over a list before a loop, when it is made: one vectorized read of each element (or field).

## Experiments that failed

- **A pass over any list the loop reads**: edgecache got one pass over its whole input for a single
  unchecked sum per request, 47.8M to 50.0M instructions. A pass is now made only for proofs in a
  loop inside the loop it stands before.
- **Counting proofs in a loop that the pool's chunks replace**: classify's pass over its input bought
  nothing, 424.7M to 427.4M instructions. Such a loop is compiled again without the pass.
- **Counting a value read in the loop's own passes** as a reason: transit's `for i in 0..a[1]` got a
  pass that proved what the inner loop's own test already had, 166.27M to 166.40M. Only elements
  read in a loop inside count now, and only proofs the loop didn't have.
- **Marking a running minimum's update as rarely taken** (`if e < best: best = e`), so the C
  compiler keeps a branch instead of selecting. dispatch on ARM64 went from 260.7M instructions to
  242.2M with it. On CI (run 51600773500, `ci/2-hint-*.json`; the same compiler without the hint is
  its variant `norare`), dispatch's CPU time against main, 15 trials each:

  | runner | with the hint | without |
  |---|---:|---:|
  | Linux x86-64 | -5.0% (44.0 to 48.5 ms) | -12.6% (40.8 to 44.7 ms) |
  | Linux ARM64 | -0.1% (42.0 to 42.4 ms) | +2.9% (43.3 to 43.9 ms) |
  | macOS | -5.6% | -7.0% (the trials overlap) |

  Three points gained on one machine, seven lost on another, with 7% fewer instructions on both:
  dropped. (arena, with 48 such updates, also read worse with the hint on all three, but its
  trials on x86-64 spread as wide as the difference.) What it shows about dispatch on ARM64: main's
  compiler kept the branch only because the overflow checks stood in the way of the select, and
  that runner is faster with the branch.
- **`-mtune=neoverse-n1` for dispatch on ARM64**: clang still selects instead of branching in the
  nearest-courier loop (253.8M instructions against 260.7M).
- **Callgrind counts with the pool's threads running** vary by tens of percent between runs
  (classify: 435M to 719M for the same binary). All counts here are with `VU_THREADS=1`.

## Not solved

- sheet: its weights come from the input, so `(cells[l] * w + cells[h] * (100 - w)) / 100` keeps
  three of its four checks; 555.9M instructions against Rust's 456.9M.
- transit: `legs[u] + 1` grows by one a store; no range bounds it without counting the stores.
- dispatch on Linux ARM64: 1.08 of Rust's CPU time, and 2.7% slower than with main there (see the
  hint above). The next experiment is to read that runner's own branch-miss and cycle counters for
  the two shapes of the loop (it exposes them: the instruction counts in these tables come from
  it), and learn whether the cost is the select's dependency through `best` or something a third
  shape avoids. Rust's loop there keeps the branch and puts the `continue` on the fall-through.
- A list of lists (`grid[c].push(i)`, then `balls[j]` for `j` from a row) keeps its index checks.

## Attack

`attack/elem_box_gen.py` writes 213 programs and 60 inputs with values at the ranges' edges;
`attack/elem_box_run.sh` builds each with this compiler and with the baseline of the input round
(`04b73c31d`), and compares output, exit code and panic on every input: 213 the same, 0 different,
77 of them with fewer overflow checks (by `vu check --checks`) than the baseline compiler reports.
`attack/len_field_*`: 27 the same, 0 different (9 differ with main's compiler). The rounds and what
each found are in CHANGELOG.md, "What a list holds".
