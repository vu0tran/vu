# Field index round: indexes read from a list

After the facts round Vu ran more instructions than Rust on one development application, sheet (1.22
of Rust's), and was close on transit (1.05). Both spend their time in a loop that indexes one list
with values read from another: `dirty[a[p]]`, `eta[a[j + 1]]`. Every such index was checked on every
pass, as it is in Rust. This round tests the values once before the loop instead. Nothing is a flag
or a hint: every program gets it from a plain `vu build`.

Baseline `8ab95ecbb` (main after the facts round). Branch `codex/field-r4`. The five holdouts were not
opened and `evaluate.py` was not run. Benchmark sources, fixtures, flags, runner and split are
unchanged.

## What changed

Before a range loop that is inside no other loop and has a loop inside it, one pass (`vu_ixscan`,
`vu_ixrows` in the runtime) tests that the values the loop will index with are at least 0 and below
the indexed list's length. The loop's fast copy then indexes with them unchecked. What is tested:

- **the elements at positions that are the same on every pass**: `a[2 + e * 3]`, `e` the counter of
  a loop inside whose bounds the loop around leaves alone. A list that holds records of several
  kinds is tested only where the indexes are;
- **the elements at positions that step with the loop's own counter**: `a[end + 3 * k]`, only
  beside other values (see picker below);
- **a whole `[Int]`** the loop reads only for indexes (`idx[e]` anywhere, `for w in idx`);
- **every row of a `[[Int]]`** (`for w in adj[u]`, `adj[u][k]`).

The indexed list is one the loop doesn't resize, or one its body makes as `[x] * m`; the use may be
`xs[v + c]` with `c` a literal.

How it stays sound. The list the values are read from is a local that the loop's body only reads:
no store into it or into an element, no `&`, no method call, no `for var` over it or a row; so the
values tested are the values read. A value is followed from the read to the index only through the
body's own `let`s (never `var`) and for-in loops, scope by scope; a loop counter gets a name of its
own where it is bound, so a later loop using the same name changes nothing; a name bound by anything
else (`if x = ...`, a comprehension, a tuple let, `for i, x in`) is never followed. Positions and
lengths are computed in 128 bits with each step tested to be within 2^62. Vu forbids passing a
variable with `&` and in another argument of the same call, and has no closures or globals that
change what they capture, so nothing outside the body can change the list during the loop. When the
test finds a value out of range the loop runs as it did before this round: the copy with its other
proofs (a third copy) or the checked one, which stops at the same index with the same message.

## Instructions (Linux ARM64, clang 18, callgrind, one thread)

`instructions_arm64.txt`: each case's instructions and conditional branches for main's compiler, this
one's, and Rust's; every output the same as Rust's.

| case | main | this round | change | Rust | Vu / Rust |
|---|---:|---:|---:|---:|---:|
| sheet | 555.9M | 433.9M | -21.9% | 456.9M | 0.95 |
| transit | 166.3M | 135.9M | -18.2% | 157.7M | 0.86 |
| buildplan | 288.1M | 253.0M | -12.2% | 304.5M | 0.83 |
| the other twelve | | | within 0.05% | | |

By instructions Vu is now behind Rust on one, classify (1.01).

## What the test costs when it never pays

`attack/cost`, the same measure (`cost_arm64.txt`). The test reads about 2.5 instructions an 8-byte
element; a list kept at 1, 2 or 4 bytes an element is read by a loop of that width, which the C
compiler vectorizes.

| program | main | this round | |
|---|---:|---:|---:|
| w1: 20,000 calls, each builds a 1,000-element list; the index is behind a test that is never true | 570.0M | 620.3M | +8.8% |
| w3: 20,000 calls, each builds 50 rows of 20; two rows are read | 1106.4M | 1177.1M | +6.4% |
| w4: a list of 4,000,000 built once; 120,000 of its elements are used as indexes | 49.9M | 59.7M | +19.5% |

The test is made once for each run of a loop that is inside no other, on a list the function holds
itself, so its cost stays a fraction of what building the list cost (12 instructions a push in w4).
That is why lists that are parameters are left out for now: there the test would be made on every
call, on a list the function didn't build.

## Attack

`attack/ixv_gen.py` writes 91 programs and 293 inputs; `attack/ixv_run.sh OUT` builds each with a
reference compiler (`BASE_VU`, main's) and the one under test (`NEW_VU`) and requires the same output,
exit code and panic on every input. The inputs put an index at the list's length, one below, one
above, -1, twice the length, 2^62, and the lowest and highest Int, each in the first, a middle and
the last record of either field; plus inputs that are too short, declare one record too many, or
have other words after the records.

| round | programs | same | findings |
|---|---:|---:|---|
| 1 | 70 | 65 | none: the 5 others were my mistakes (they shadowed a local, which Vu refuses to compile) |
| 2 | 80 | 80 | none (names bound by forms whose scope the walk doesn't track are now never followed) |
| 3 | 91 | 91 | none (with positions on the outer counter and lists read for more than indexes) |
| 4 | 91 | 91 | none; the test ran in 53 of them |
| 5 | 91 | 91 | none, on the final compiler, after picker's rule; the test ran in 52 |

Two problems were found by the instruction counts, not by the attack, since neither changes what a
program prints:

- transit's count did not move at first. `eta[src]`, with `src` read from the input list at a
  position the pass couldn't follow, asked for the whole input to be tested; that always failed and
  took the strided tests with it. A list is now tested whole only when the loop reads it for nothing
  but indexes.
- buildplan fell from -12.2% to -4.0% in one build: the names a parser-written parallel form lists as
  written (`finish` among them) were taken for names it binds. `tests/run_cli.sh` now checks through
  `vu check --checks` that the new targeted tests' loops get the test, and that the loop storing
  into its list doesn't.

- picker's C grew by 20% and its binary by 42% for 0.002% fewer instructions: its only values were
  `goal = a[rev]`, one a pass of the loop tested, whose checks the C compiler already moves out of
  the loop inside. Values read once a pass are now tested only when the loop has others; picker's
  loop is compiled as on main.

Code size, the 15 cases' C and binaries (clang 18, ARM64): twelve the same but for the runtime's two
new functions (46 lines of C); sheet's binary 3.7% smaller, transit's 11.3% larger and buildplan's
14.8% larger (the third copy of the loop, for when the test fails). The compiler's own C: 511,242
lines to 512,857.

`vu_ixscan` against a model that reads one element at a time: 3,000,000 random cases agree under ASan
and UBSan (four widths, limits at each width's edges, strides from -1 to 4, counts and first
positions inside and outside the list, and 2^70 for both).

Targeted tests `tests/targeted/7015` to `7027`; `attack/targeted_models.py` writes them with the
expected line a Python model of each program computes.

## On CI (GitHub's hosted runners, 15 trials a case, medians)

Run 51645553433: this compiler (`43c129173`) against main (`8ab95ecbb`) and Rust, each built on the
runner. Raw trials: `ci/1-final-*.json`; `tools/report_tables.py 1-final` prints these tables. The
macOS job was cancelled before it got a runner.

### Change against the baseline

| case | aarch64 instructions | aarch64 CPU | aarch64 wall | x86_64 CPU | x86_64 wall |
|---|---:|---:|---:|---:|---:|
| arena | +0.0% | +3.1% | +1.5% | +3.0% | -0.3% |
| billiards | +0.0% | +0.1% | +0.1% | -1.4% | -0.6% |
| buildplan | -12.1% | -5.7% | -5.7% | -7.2% | -7.1% |
| classify | -0.1% | +0.3% | +0.2% | -0.2% | +1.1% |
| dispatch | +0.0% | -0.0% | +0.1% | +2.8% | +2.7% |
| edgecache | +0.1% | +0.7% | +4.7% | +3.2% | +2.5% |
| editor | -0.0% | -2.4% | -5.3% | -8.7% | -8.7% |
| inventory | -0.1% | +0.4% | -0.0% | -11.5% | -12.3% |
| motion | -0.0% | +0.4% | +0.5% | +0.8% | +1.4% |
| pack | -0.0% | -0.1% | +0.0% | -0.3% | +0.5% |
| picker | +0.0% | -0.1% | +0.2% | -0.2% | -0.1% |
| segments | +0.1% | -1.0% | -0.1% | +3.3% | +6.0% |
| sheet | -20.3% | +1.4% | +1.3% | -9.0% | -9.0% |
| track | -0.1% | -0.7% | -0.7% | +5.1% | +4.4% |
| transit | -18.0% | -0.8% | -0.5% | -1.3% | +0.2% |
| **geometric mean** | **-3.6%** | **-0.3%** | **-0.3%** | **-1.6%** | **-1.4%** |

Peak RSS, geometric mean: aarch64 +0.4%, x86_64 -0.1%.

### Vu's time over Rust's (below 1: Vu is faster)

| case | aarch64 wall | aarch64 CPU | x86_64 wall | x86_64 CPU | behind on |
|---|---:|---:|---:|---:|---|
| arena | 0.75 | 0.78 | 0.76 | 0.78 |  |
| billiards | 0.98 | 0.98 | 0.99 | 0.99 |  |
| buildplan | 0.64 | 0.64 | 0.80 | 0.80 |  |
| classify | 1.15 | 1.19 | 0.66 | 0.65 | aarch64 |
| dispatch | 0.88 | 0.89 | 1.03 | 1.04 | x86_64 |
| edgecache | 0.69 | 0.70 | 0.75 | 0.75 |  |
| editor | 0.32 | 0.31 | 0.30 | 0.29 |  |
| inventory | 0.83 | 0.82 | 1.07 | 1.08 | x86_64 |
| motion | 0.73 | 0.81 | 0.74 | 0.78 |  |
| pack | 0.68 | 0.67 | 0.84 | 0.82 |  |
| picker | 0.82 | 0.82 | 0.96 | 0.96 |  |
| segments | 0.70 | 0.69 | 0.70 | 0.67 |  |
| sheet | 0.84 | 0.84 | 0.80 | 0.80 |  |
| track | 0.61 | 0.64 | 0.68 | 0.70 |  |
| transit | 0.75 | 0.75 | 0.61 | 0.59 |  |
| **geometric mean** | **0.734** | **0.742** | **0.752** | **0.751** | |
| before this round | 0.737 | 0.744 | 0.763 | 0.763 | |

What the time says, which the instruction counts don't:

- **buildplan** is faster on both runners (-5.7% and -7.2% CPU time), as its count said, by half as
  much.
- **sheet** is faster on x86-64 (-9.0%: 50 ms to 45, every trial of one below every trial of the
  other) and no faster on ARM64 (44 ms before and after, trials 43-46 and 44-45) with a fifth fewer
  instructions. Its loop waits on `dirty[a[p]]`, a read at a place the loop can't predict; on that
  core the checks ran beside the wait for nothing.
- **transit** is the same on both (-0.8%, -1.3%), with 18% fewer instructions, for the same reason:
  the checks that went were not what its passes wait on.
- The twelve programs whose code didn't change move by up to 11% on the x86-64 runner (inventory
  -11.5%, editor -8.7%, track +5.1%) and by under 1% on ARM64 but for arena (+3.1%, 3 ms of 20) and
  editor: read the x86-64 column for sheet and buildplan, whose trials don't overlap.

So the change is worth two programs' time on one or both machines and costs none; it is not worth
what its instruction counts say. Checks the processor predicts and runs beside a slow read are
nearly free already. The time is in the reads: which is where the next round looks (elements kept
at the size their values need, read many at a time).
