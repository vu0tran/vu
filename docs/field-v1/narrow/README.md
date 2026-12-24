# Field narrow round: lists read in runs, kept at the size their values need

After the index round Vu was behind Rust on one development application by time: classify, 1.15 to
1.19 of Rust's on the ARM64 runner. It spends its time in sums of products over an `[Int]`
(`sum += w[j * d + i] * x[row * d + i]`), whose values all fit in a byte, read 8 bytes each. Rust
reads the same 8 bytes: an `i64` is what the program asked for. Vu already keeps a big `[Int]` at
1, 2 or 4 bytes an element when its values fit, but not one a loop whose passes go to threads
reads: such a loop's chunks take the list by value, at a width that must not change under them.
This round keeps those lists narrow too when the loop reads them in runs, and gives sums of
products over them a kernel that reads 16 or 8 elements a step. Nothing is a flag or a hint: every
program gets it from a plain `vu build`.

Baseline `97b2b1530` (the index round, `codex/field-r4`). Branch `codex/field-r5`. The five holdouts
were not opened and `evaluate.py` was not run. Benchmark sources, fixtures, flags, runner and split
are unchanged.

## What changed

**Which lists.** A `var a: [Int] = []` that a loop worth threads reads only as `a[c]`, `a[x + c]` or
`a[c + x]`, for `c` the counter of a step-1 range loop inside it and `x` computed without `c`
(`nl_run_form` in `compiler/c4_stmt.vu`), and that nothing in the block makes unsafe to keep narrow:
every parallel form that names it only reads it, no loop that writes it holds one, and it isn't
passed to a function (`nl_run_steady`). A list read once a pass (`b[j]` for the parallel loop's own
counter) gains nothing and stays at 8 bytes.

**One width a loop.** Before a loop nest that reads such lists, all of them are brought to one of
three widths, and the nest has a copy for each: 1 byte, 2 bytes, 8 bytes. Inside a copy the width is
a constant, so the chunk functions take the list by value as they would a list kept at a fixed
width. Three copies whatever the number of lists: a first version made four copies for each list,
and a loop reading two had 16 (a test's binary went from 90 KB to 521 KB; with three lists 802 KB).
A list whose values need 4 bytes is read at 8: a fourth width would be a fourth copy for a case that
reads half as many bytes, not an eighth.

**Looked at where the loop starts.** Such a list is filled as a plain list is (width 5 in the
runtime: 8 bytes an element, and not looked at by a push). Where the loop nest starts, the list is
looked at once (`vu_nl_look_now`): one pass finds the widest value (`vu_nl_span`, about 2.5
instructions an element), and if every value fits 1 or 2 bytes the list is narrowed in its own
buffer, 32 elements at a time. Only when the nest reads some run on more than one pass
(`nl_reuse`: an index that doesn't change with one of the loops around it, as a layer's weights read
for every row): a list whose every element is read once stays at 8 bytes. One read in sums of
products is looked at whatever its size; any other from 2^20 elements, as lists kept narrow always
were.

**The kernel.** `sum += a[p + i] * b[q + i]` (or `-=`) over two lists at 1 or 2 bytes, in the loop
copy that has already shown its indexes are in range and its sums stay in an Int, is one call of
`vu_ndot` (`compiler/rt/runtime.c`): bytes times bytes 16 elements a step, products in 16 bits,
added into two accumulators of four 32-bit lanes, in blocks short enough that no lane can overflow;
the other width pairs 8 a step into 64-bit lanes. Written with vector types on ARM64 with clang,
and as loops the C compiler vectorizes elsewhere. `vu check --checks` notes it ("a sum of products
of elements: read 16 or 8 at a time where they are kept at 1 or 2 bytes").

Also: the loop copy for 8 bytes of a list that may be narrow uses the same vectorized sum of
products that a plain list's loop does (`dot_ptr`); it had fallen to one element at a time.

## Why it is sound

- The width of a list is a local of the function that holds it, changed only by that function's own
  code (a push or store of a wider value widens the list in place and returns the new width). A
  loop copy runs only when its test of the width holds, and the lists it treats as fixed are ones
  the loop only reads, so the width can't change during it. Chunk functions receive the buffer,
  length and width by value.
- Narrowing never changes a value: a list is narrowed only when every value fits the new width
  (checked by one scan just before, on the same thread, with no other reader: the loop hasn't
  started), and reads sign-extend.
- The kernel replaces a loop copy that was already unchecked: the indexes were shown in range and
  the sum shown to stay in an Int before it (the same test the 8-byte copy makes). When that test
  fails, the checked copy runs as written and stops where the program as written would, with the
  same message.
- Whether a list is looked at, and when, is a matter of time only. A program prints the same at any
  width.

## Instructions on Linux ARM64

clang 18 `-O3`, one thread, callgrind. `instructions_arm64.txt`: every case, the baseline's
compiler, this one's, and Rust's; every output the same as Rust's.

| case | baseline | this round | change | Rust | Vu / Rust |
|---|---:|---:|---:|---:|---:|
| classify | 424.7M | 282.4M | -33.5% | 419.7M | 0.67 |
| pack | 142.6M | 142.7M | +0.09% | 233.8M | 0.61 |
| the other thirteen | | | within 0.04% | | |

classify's first layer (48 byte inputs times a row of 48 byte weights, 64 rows) is the kernel now.
Its second layer multiplies the first's outputs, kept as 8-byte Ints the program clamps itself, by
byte weights, and is not: that needs a kernel for mixed widths or the clamp's range known.

By instructions Vu is ahead of Rust on all fifteen (0.43 to 0.98).

## What it costs when it doesn't pay

`attack/cost`: 16 programs of one shape (fill a list, then a layer of sums over runs of it) made to
find where keeping the list narrow loses. Same measure (`cost_arm64.txt`). Every output is the same
under both compilers.

| program | baseline | this round | |
|---|---:|---:|---:|
| k15: 99,000 bytes, 64 rows of weights read for each of 2,000 inputs, runs of 48 (classify's shape) | 40.3M | 18.7M | -53.5% |
| k12: 300,000 bytes, runs of 1 | 78.1M | 54.9M | -29.8% |
| k05: 600,000 bytes, runs of 3 | 72.1M | 52.7M | -26.9% |
| k03: 1,102,000 bytes, plain sums (no products) | 41.1M | 34.8M | -15.4% |
| k06: 800,000 bytes, runs of 16 | 36.1M | 31.2M | -13.8% |
| k08, k09: 960,000 and 1,056,000 bytes, runs of 48 | 34.9M, 38.3M | 30.2M, 33.2M | -13.3% |
| k07: 960,000 2-byte values, runs of 48 | 34.9M | 31.4M | -10.0% |
| k01, k10: 1,101,000 and 960,000 4-byte values (the scan stops in its first block) | 30.9M, 34.9M | 29.9M, 33.9M | -3.5%, -2.7% |
| k16: k15 with 4-byte values | 40.3M | 40.2M | -0.2% |
| k04: 120,000 bytes, plain sums | 16.2M | 16.2M | 0.0% |
| k13: a list of 2,000,000 bytes beside one of 1,000 2-byte values | 54.1M | 54.1M | 0.0% |
| k14: 20,000 calls, each fills 96 bytes and reads them 1.7 times | 70.6M | 71.3M | +1.0% |
| k11: 960,000 bytes and one value of 2^40 after them, each read twice | 34.9M | 38.3M | +9.7% |
| k02: 1,101,000 bytes and one value of 2^40 after them, each read twice | 31.0M | 34.8M | +12.6% |

The two that lose are the worst case by construction: every value but the last fits a byte, so the
scan reads the whole list (2.5 instructions an element) and then finds it can't be narrowed, in a
program that reads each element only twice. One more instruction an element there is not the
scan's: clang writes the fill loop's store with a separate add when the list is one that may be
kept narrow (`str x11, [x21, x8]; add x8, x8, #8` where the plain list's loop has `str x11, [x8],
#8`), from the same C loop. The cost is bounded by one scan of the list for each time the loop
starts on a list not yet looked at; a list found too wide is never looked at again.

How it got here. The first version looked at these lists as every narrow list is, when a push takes
them past 2^20 elements, and this table found what the 15 cases could not: against the baseline, k02
ran 62% more instructions, a list of 4-byte values 54% more (narrowed to 4 bytes as it was filled,
then widened to 8 before the loop), a small list 41% more (its 8-byte loop copy summed products one
element at a time), and 20,000 small problems 33% more. Looking where the loop starts, only at lists
read more than once, a scan that ors instead of comparing (2.5 instructions an element instead of
9), stopping in the first block that holds a value too wide for the loop's copies, and narrowing 32
elements at a time took those to the figures above.

## Attack

`attack/nrun_gen.py` writes 40 programs and 208 inputs; `attack/nrun_run.sh OUT` builds each with a
reference compiler (`BASE_VU`, the baseline) and twice with the one under test (`NEW_VU`): as it is,
and with lists looked at from 16 elements on instead of 2^20 (`VU_CDEFS=VU_NL_MIN=16`). Each input is
run by the reference on four threads and by both new builds on four threads and on one: the same
output, exit code and panic all five times. The inputs put values at the edges of 1, 2, 4 and 8
bytes in the weights, the inputs or both, runs of 0 to 100 elements around the kernel's steps of 16
and 8, runs past its blocks, a value of 2^40 after the data, sums that start at the largest Int,
and counts that send the reads past the end or below 0.

| round | programs | same | findings |
|---|---:|---:|---|
| 1 | 28 | 28 | none, but see below: it tested less than it seemed to |
| 2 | 32 | 32 | none (after the three-copy group; with three runs, a run beside a plain read, the list used after the loop, two parallel forms) |
| 3 | 32 | 32 | none, now with the low-threshold builds, five runs an input |
| 4 | 32 | 32 | none, on the compiler that looks where the loop starts |
| 5 | 40 | 40 | none; eight more programs that change the list between two starts of the loop (pushed to, stored into with wider values, popped and sorted, refilled, swapped, made by a function called five times, the nest inside a `while`); the kernel is called in 19 |

**My test mistakes, not findings.** A list is first looked at when it has 2^20 elements, and rounds
1 and 2 and the first targeted tests used lists of at most 524,000: for lists of unknown width only
the 8-byte loop copies ran, and the kernel was reached only by the programs whose lists have a
fixed width. I found it when a test I expected to call the kernel didn't. The targeted tests were
rewritten with over 2^20 elements, the runner got its low-threshold build, and rounds 3 on run
both. Twice a test's list turned out to have a fixed width because I wrote its modulus as a literal
(the compiler then knows the values' range); the modulus now comes from a value read at run time.
One test's fill loop was itself a loop the compiler runs on threads, which wrote the list.

What the rounds of measuring found, none of which changes what a program prints:

- 16 loop copies for two lists, 64 for three (see "One width a loop").
- The kernel missed `a[i] * a[d + i]`: the second index is marked differently when it isn't the
  bare counter. Found by a targeted test's C having no call.
- The note in `vu check --checks` was missing, since only a loop's last copy reports.
- The costs in the section above.
- A kernel that is never inlined, tried to shrink binaries, didn't shrink them and cost classify 6%
  (304.9M against 287.6M): reverted.

**Model tests.** `attack/ndot_model.sh` takes `vu_ndot` out of the runtime as it is and compares it
with a model that multiplies and adds one element at a time in 128 bits, for both of its forms (this
machine's and the portable one): 300,000 random cases each under ASan and UBSan and 1,500,000 at
`-O3`, 0 differ; five planted defects (no block limit in either form, a tail off by one, a wrong
lane, a dropped accumulator) are each caught. `attack/look_model.sh` does the same for the scan and
the narrowing against a model that compares and copies one element at a time: 600,000 cases under
the sanitizers and 3,000,000 at `-O3`, 0 differ; eight planted defects (each width's edge off by a
bit, negatives not folded, a block's values dropped, a block written a byte short, a tail skipped,
the capacity not rescaled, 4 bytes narrowed where the loop has no copy for it) are each caught.

**Targeted tests** `tests/targeted/7028` to `7046`, written by `attack/targeted_models.py` with the
line a Python model of each program computes. All 19 give it under `tests/try.sh` (ASan, UBSan,
LeakSanitizer, and the C under gcc's warnings: none), on one thread and on four, and with the
baseline compiler. Seven of them (the ones whose chunks go to the pool) were run three times each
under ThreadSanitizer on four threads: no report, the expected line, exit 0. Instrumenting the
kernel in scratch copies of their C confirmed it runs: 66,000 calls at bytes in 7028, 85,200 at 2
bytes in 7029, none in 7030 (one wide value), 300,000 in 7041.

Code size, the text of Linux ARM64 binaries (clang 18 `-O3`): the nest's two more copies are paid in
code. classify's grows by 43% (58.0 KB to 82.9 KB); a test with one such nest by 11% (7028: 42.1 KB
to 46.8 KB), one with three lists by 44% (7041: 57.0 KB to 82.2 KB), and the most seen is a test
with two nests that already had five copies each, 53% (7045: 55.5 KB to 84.9 KB). The other fourteen
cases' C differs only by the runtime's new functions: transit and sheet gain 320 bytes, arena none.
The compiler's own C: 512,857 lines to 516,191.
