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

## On CI

Filled in from the bench-field run of this branch.
