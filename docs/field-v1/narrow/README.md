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
the other width pairs 8 a step into 64-bit lanes. Written with vector types on ARM64 with clang and
on x86-64, and as loops the C compiler vectorizes elsewhere. `vu check --checks` notes it ("a sum of
products of elements: read 16 or 8 at a time where they are kept at 1 or 2 bytes").

On x86-64 the kernel is built on `pmaddwd`, which multiplies 16-bit elements and adds each pair of
products into a 32-bit lane: 16 elements a step with AVX2 and 8 without, at either width (bytes are
widened to 16 bits first). One pair of products doesn't fit 32 signed bits (four elements of -32768:
2^31), so for 2-byte elements each lane is biased to an unsigned value, added in 64-bit lanes, and
the bias taken off the total. The first build of this round had only the portable loops there, and
they gained nothing: see "On CI".

**8 bytes times narrow.** A second layer multiplies the first's sums, an ordinary 8-byte list, by
weights kept at a byte: `sum += hidden[i] * a[q + i]`. That sum already had a vectorized form for two
8-byte lists (`vu_vf_dot`: it adds the products of the low 32 bits and keeps a bound on every
operand's magnitude; if the bound shows a product or the sum could have left an Int, the loop runs
again as written). `vu_vf_dotn` is the same with one side read at 1 or 2 bytes and widened, 8
elements a step. Without it this round made such a loop slower than it had been: the narrow side
was read one checked product at a time.

Also: the loop copy for 8 bytes of a list that may be narrow uses the same vectorized sum of
products that a plain list's loop does (`dot_ptr`); it had fallen to one element at a time.

**Filled as a plain list is.** Until its loop looks at it such a list is 8 bytes an element, so
`for s in text.split(): a.push(int(s)?)` fills it the way it fills a plain list (`vu_fill_words`),
and after `os.read_stdin()` it takes the Ints the read decoded while the input was arriving
(`VU_SINTS_TAKE_NL`). The first build pushed the words one at a time after the whole input was in,
as every list kept narrow does, and a program reading from a pipe waited for its input and then
parsed it, where the round before it had done both at once.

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
- The 8-bytes-times-narrow kernel returns a sum that is right whenever every 8-byte operand is
  within 32 bits, and a bound that is no less than any operand's magnitude; the caller uses the sum
  only when the bound is within 32 bits and the count times its square, with the sum's start, stays
  in an Int. Otherwise the loop runs as written, with its checks.
- A list takes the read's Ints only when it is empty, has no buffer, and is at 8 bytes an element
  (tested where the loop starts); what it takes is what the loop would have pushed, and the loop
  goes on from the word where the read's decoding stopped, so an unusual word and every error are
  still the loop's own.
- Whether a list is looked at, and when, is a matter of time only. A program prints the same at any
  width.

## Instructions on Linux ARM64

clang 18 `-O3`, one thread, callgrind. `instructions_arm64.txt`: every case, the baseline's
compiler, this one's, and Rust's; every output the same as Rust's.

| case | baseline | this round | change | Rust | Vu / Rust |
|---|---:|---:|---:|---:|---:|
| classify | 424.7M | 220.4M | -48.1% | 419.7M | 0.53 |
| pack | 142.6M | 142.7M | +0.07% | 233.8M | 0.61 |
| the other thirteen | | | within 0.02% | | |

classify in three steps. Its first layer (48 byte inputs times a row of 48 byte weights, 64 rows) as
the kernel: 282.4M, the round's first build. Its second layer multiplies the first's outputs, kept
as 8-byte Ints the program clamps itself, by byte weights; the first build read that one checked
product at a time (about 92M of the 282M; the round before had it in its vectorized 8-byte
loop). With the 8-bytes-times-narrow kernel: 224.5M. Filled as a plain list is,
from Ints decoded during the read: 220.4M.

By instructions Vu is ahead of Rust on all fifteen (0.43 to 0.98).

## What it costs when it doesn't pay

`attack/cost`: 19 programs of one shape (fill a list, then a layer of sums over runs of it; the last
three add a second layer that multiplies the first's 8-byte sums by the list) made to
find where keeping the list narrow loses. Same measure (`cost_arm64.txt`). Every output is the same
under both compilers.

| program | baseline | this round | |
|---|---:|---:|---:|
| k15: 99,000 bytes, 64 rows of weights read for each of 2,000 inputs, runs of 48 (classify's shape) | 40.3M | 18.7M | -53.5% |
| k17: k15 with a second layer, 8 sums of 64 clamped first-layer sums times bytes | 43.8M | 21.7M | -50.5% |
| k19: k17 with first-layer sums past 32 bits (the second layer's kernel is tried, rejected, and the loop run as written, every time) | 50.6M | 29.5M | -41.7% |
| k18: k17 with a second layer of 70 sums of 7 | 30.1M | 26.4M | -12.1% |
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

Before the 8-bytes-times-narrow kernel, k17 ran 28.1M (so that kernel is 6.4M of its gain), k18
26.3M (26.4M with it: at runs of 7 the kernel's 8-wide step never runs, and the call costs 0.5%) and
k19 29.5M (the same: a rejected try costs what it did).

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

## On CI

Three runs of `bench-field.yml`, each against the round before (`97b2b1530`), 15 trials a case,
medians; the results are in `ci/` and the tables are `tools/report_tables.py`'s. The hosted runners
are not one machine: the processor is whichever the run drew, and it changes what a ratio to Rust
means, so each run says which it had.

| run | code | macOS | Linux ARM64 | Linux x86-64 |
|---|---|---|---|---|
| 1-first | the first kernel, on ARM64 only | Apple M1 | Neoverse N2 | EPYC 7763 (AVX2) |
| 2-x86 | and the x86-64 kernel | Apple M1 | Neoverse V3 | EPYC 7763 (AVX2) |
| 3-final | and 8 bytes times narrow, and the plain fill | Apple M1 | Neoverse N2 | Xeon 6975P-C (AVX-512) |

What the first two runs showed that the instruction counts on ARM64 had not:

- **Nothing on x86-64.** The first build's kernel was written for ARM64; x86-64 got the portable
  loops, and classify there ran 0.7% more instructions and took 13.6% more CPU time than before the
  round. The `pmaddwd` kernel is the answer to that run (-17.8% CPU in the next, on the same
  processor).
- **The second layer was left behind.** With the first layer's list narrow and the hidden values 8
  bytes, the second layer's products were made one at a time through the width switch (callgrind:
  282.4M instructions with the first kernel alone, 224.5M once `vu_vf_dotn` read 8 a step). The two
  runs on the Neoverse N2 are the like-for-like: classify -37.8% instructions and -39.8% CPU with
  the first build, -45.8% and -44.1% with the final one. (The run between them drew a Neoverse V3,
  where the first build's ARM64 code stood at 0.81 of Rust's CPU time against 0.59 on the N2:
  a different processor, not a different program.)
- **Less CPU, the same wall time.** On macOS classify's CPU time fell 25.0% in the second run and its
  wall time rose 1.1%, with 2,899 context switches a run where there had been 1,324: a list read in
  runs was filled one push at a time after the whole input was in, so the program waited for input it
  used to decode as it arrived. It takes the decoded Ints now (986 switches before the round, 1,000
  after), and the wall time follows the CPU time.

The final build:

### Change against the baseline

| case | macos CPU | macos wall | aarch64 instructions | aarch64 CPU | aarch64 wall | x86_64 instructions | x86_64 CPU | x86_64 wall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| arena | -5.5% | -9.2% | +0.0% | +2.0% | +3.9% | -0.0% | -1.4% | -3.7% |
| billiards | -2.9% | +1.4% | +0.0% | +0.1% | +0.1% | +0.0% | -0.3% | -0.3% |
| buildplan | -2.6% | -5.1% | +0.0% | +0.1% | +0.1% | +0.0% | -12.7% | -12.9% |
| classify | -33.3% | -24.8% | -45.8% | -44.1% | -43.7% | -30.6% | -19.8% | -18.6% |
| dispatch | -6.8% | -8.8% | +0.0% | -3.8% | -3.8% | -0.0% | -2.8% | -2.9% |
| edgecache | -2.0% | +0.3% | +0.1% | -1.3% | +2.1% | +0.0% | +0.9% | +5.4% |
| editor | +3.6% | +6.0% | +0.1% | -1.9% | -3.5% | -0.1% | -9.8% | -10.5% |
| inventory | -4.4% | -8.7% | +0.2% | -1.8% | -1.3% | +0.0% | +2.9% | +3.0% |
| motion | +0.5% | +0.5% | +0.0% | -0.7% | -0.9% | +0.0% | -1.2% | -1.1% |
| pack | +1.0% | +1.4% | +0.0% | -0.2% | -0.0% | +0.1% | +2.6% | +2.3% |
| picker | +0.0% | +0.1% | -0.0% | +3.5% | +3.7% | +0.0% | +1.4% | +1.4% |
| segments | +0.1% | +0.5% | +0.1% | -0.8% | -0.6% | -0.0% | -2.1% | -0.3% |
| sheet | +4.5% | +4.7% | +0.0% | -1.5% | -1.4% | -0.0% | +0.8% | +1.0% |
| track | +0.0% | -4.6% | -0.0% | -2.7% | -3.3% | -0.0% | +0.3% | +0.4% |
| transit | -0.1% | +0.4% | +0.0% | +0.5% | +0.2% | +0.0% | -0.6% | -0.6% |
| **geometric mean** | **-3.6%** | **-3.4%** | **-4.0%** | **-4.4%** | **-4.1%** | **-2.4%** | **-3.0%** | **-2.7%** |

Peak RSS, geometric mean: macos +0.5%, aarch64 -0.6%, x86_64 +0.0%.

### Vu's time over Rust's (below 1: Vu is faster)

| case | macos wall | macos CPU | aarch64 wall | aarch64 CPU | x86_64 wall | x86_64 CPU | behind on |
|---|---:|---:|---:|---:|---:|---:|---|
| arena | 0.65 | 0.78 | 0.78 | 0.80 | 0.79 | 0.81 |  |
| billiards | 0.95 | 0.93 | 0.96 | 0.96 | 0.98 | 0.98 |  |
| buildplan | 0.64 | 0.68 | 0.74 | 0.74 | 0.93 | 0.93 |  |
| classify | 0.43 | 0.41 | 0.54 | 0.55 | 0.43 | 0.43 |  |
| dispatch | 0.79 | 0.81 | 1.03 | 1.04 | 0.88 | 0.89 | aarch64 |
| edgecache | 0.72 | 0.77 | 0.70 | 0.70 | 0.72 | 0.73 |  |
| editor | 0.55 | 0.36 | 0.33 | 0.31 | 0.35 | 0.33 |  |
| inventory | 0.87 | 0.81 | 0.79 | 0.78 | 0.93 | 0.93 |  |
| motion | 0.73 | 0.81 | 0.72 | 0.79 | 0.61 | 0.63 |  |
| pack | 0.68 | 0.62 | 0.75 | 0.73 | 0.80 | 0.79 |  |
| picker | 0.95 | 0.94 | 0.95 | 0.95 | 0.94 | 0.94 |  |
| segments | 0.84 | 0.66 | 0.70 | 0.69 | 0.71 | 0.68 |  |
| sheet | 0.87 | 0.86 | 0.84 | 0.84 | 0.94 | 0.94 |  |
| track | 0.54 | 0.61 | 0.57 | 0.61 | 0.57 | 0.58 |  |
| transit | 0.82 | 0.79 | 0.87 | 0.87 | 1.05 | 1.05 | x86_64 |
| **geometric mean** | **0.719** | **0.699** | **0.727** | **0.731** | **0.744** | **0.744** | |
| before this round | 0.744 | 0.725 | 0.758 | 0.764 | 0.765 | 0.767 | |

### The round's runs, in order (change against the same baseline)

| run | code | runner | instructions | CPU | wall | classify instructions | classify CPU | classify wall | classify CPU over Rust's |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1-first | `0030ab612` | aarch64 | -3.1% | -3.6% | -4.4% | -37.8% | -39.8% | -36.7% | 0.59 |
| 1-first | `0030ab612` | macos |  | -1.3% | +1.7% |  | -17.1% | -1.2% | 0.56 |
| 1-first | `0030ab612` | x86_64 |  | +1.8% | +2.8% | +0.7% | +13.6% | +17.9% | 0.63 |
| 2-x86 | `53cfcd9c1` | aarch64 | -2.5% | -2.8% | -2.3% | -31.6% | -32.2% | -29.6% | 0.81 |
| 2-x86 | `53cfcd9c1` | macos |  | -2.4% | -1.2% |  | -25.0% | +1.1% | 0.45 |
| 2-x86 | `53cfcd9c1` | x86_64 |  | -2.2% | -1.5% | -37.4% | -17.8% | -14.1% | 0.46 |
| 3-final | `bd4a8e07e` | aarch64 | -4.0% | -4.4% | -4.1% | -45.8% | -44.1% | -43.7% | 0.55 |
| 3-final | `bd4a8e07e` | macos |  | -3.6% | -3.4% |  | -33.3% | -24.8% | 0.41 |
| 3-final | `bd4a8e07e` | x86_64 | -2.4% | -3.0% | -2.7% | -30.6% | -19.8% | -18.6% | 0.43 |

Read with care:

- Only classify changed in what it executes: the other fourteen run the same instructions within
  0.2%, and their times moved by what a hosted runner moves between two runs of the same binary
  (buildplan -12.7% CPU on x86-64 and sheet +4.5% on macOS, each at +0.0% instructions). Those are
  not this round's doing, in either direction.
- Classify's gain is -33.3% CPU and -24.8% wall on the M1, -44.1% and -43.7% on the N2, -19.8% and
  -18.6% on the Xeon (-30.6% instructions there; on the EPYC 7763 of the second run -17.8% CPU). Why
  x86-64 gains less than ARM64 was not looked into; it stands at 0.43 of Rust's time there.
- Vu is not ahead of Rust in every cell. dispatch takes 1.04 of Rust's CPU time on the Neoverse N2
  (1.09 before the round; 0.91 on the V3), and transit 1.05 on the Xeon 6975P-C (1.06 before; 0.57 on
  the EPYC 7763). Neither is touched by this round. Fewer instructions than Rust on all fifteen, which
  the ARM64 counts show, is not less time on every processor.

## Tried and dropped: decoding a short decimal without a loop over its digits

Not part of this round's code; recorded because the measurement is the result. A word of up to 7
digits read as one 8-byte load, its digits tested and multiplied together in three steps, with no
branch a digit (branch `codex/field-r6`, one commit on this round's first build). Callgrind's
simulated branch predictor liked it: mispredictions in the parsing fell to about 2,400 an input, for
instructions between 5.6% fewer (edgecache) and 17% more (arena; motion 6% more) on Linux ARM64. The
runners did not (`ci/parse`, against this round's first build):

| runner | CPU, geometric mean | motion | arena | track | editor |
|---|---:|---:|---:|---:|---:|
| Linux x86-64 (EPYC 7763) | +1.6% | +24.6% | +9.1% | +2.1% | -13.1% |
| Linux ARM64 (Neoverse N2) | +4.2% | +32.4% | +20.7% | +11.8% | +0.2% |
| macOS (M1) | +2.5% | +12.8% | -2.5% | +7.3% | -3.3% |

Real predictors already follow the digit loops of numbers whose lengths repeat, so the branches it
removed were mostly free and the multiplies it added were not. Callgrind's misprediction counts are
a model of an old predictor; this round stopped using them as evidence.

## Attack

`attack/nrun_gen.py` writes 64 programs and 208 inputs; `attack/nrun_run.sh OUT` builds each with a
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
| 6 | 52 | 52 | none, with the x86-64 kernel and the 8-bytes-times-narrow kernel; twelve more programs meant for the latter, of which three reached it (see below) |
| 7 | 64 | 64 | none, on the final compiler (with the list filled as a plain one); twelve more programs with the product loop in a loop of its own; the first kernel is called in 39 and the 8-bytes-times-narrow one in 10 |

**My test mistakes, not findings.** A list is first looked at when it has 2^20 elements, and rounds
1 and 2 and the first targeted tests used lists of at most 524,000: for lists of unknown width only
the 8-byte loop copies ran, and the kernel was reached only by the programs whose lists have a
fixed width. I found it when a test I expected to call the kernel didn't. The targeted tests were
rewritten with over 2^20 elements, the runner got its low-threshold build, and rounds 3 on run
both. Twice a test's list turned out to have a fixed width because I wrote its modulus as a literal
(the compiler then knows the values' range); the modulus now comes from a value read at run time.
One test's fill loop was itself a loop the compiler runs on threads, which wrote the list.
Round 6's twelve programs for the 8-bytes-times-narrow kernel had the product loop alone in the row
loop, where the compiler defers its checks instead of trying the kernel: nine of them never called
it. I counted the programs whose C calls it (the runner prints that now) and round 7 adds twelve with
the loop in a loop of its own, as a second layer has it; ten of the 64 call that kernel. And in the
stdin suite my model of two programs' constant field took `%` as Python does, not as Vu does (the
dividend's sign): 712 runs "failed" on it, all in those two programs and all by that field.

What the rounds of measuring found, none of which changes what a program prints:

- 16 loop copies for two lists, 64 for three (see "One width a loop").
- The kernel missed `a[i] * a[d + i]`: the second index is marked differently when it isn't the
  bare counter. Found by a targeted test's C having no call.
- The note in `vu check --checks` was missing, since only a loop's last copy reports.
- The costs in the section above.
- A kernel that is never inlined, tried to shrink binaries, didn't shrink them and cost classify 6%
  (304.9M against 287.6M): reverted.
- On x86-64 with AVX2 the first build gained nothing, the second layer had got slower everywhere,
  and reading from a pipe the program waited for its whole input before parsing any of it: the
  three things CI's times and counters showed that instruction counts on ARM64 had not ("On CI").

**Model tests.** `attack/ndot_model.sh` takes `vu_ndot` out of the runtime as it is and compares it
with a model that multiplies and adds one element at a time in 128 bits, for every form this
machine can run: its own, the portable one, and on an ARM Mac the two x86-64 forms (with and without
AVX2) under Rosetta. 300,000 random cases each under ASan and UBSan and 1,500,000 at `-O3`, 0
differ; five planted defects in the first two forms (no block limit in either, a tail off by one, a
wrong lane, a dropped accumulator) and nine in the x86-64 ones (a dropped lane, a bias of 2^31, a
wrong total bias, blocks of 65,536 steps, a masked lane, a halved pair count, a signed shift, and
the bias wrong in each form alone) are each caught in the forms they touch. `attack/vfdotn_model.sh`
does the same for `vu_vf_dotn`, checking both that the sum is the model's whenever the bound it
returns is within 32 bits and that the bound is no less than any operand's magnitude and holds no
bit the operands don't: four forms, 300,000 cases each under the sanitizers and 1,500,000 at `-O3`,
0 differ. Of nine planted defects eight are caught (the bound without the narrow side's part, the
two halves of a step swapped, a byte read one element off, the narrow magnitudes dropped, a second
bound or accumulator dropped, a constant too large or too small); the ninth, a main loop that stops
one step early, is not a defect at all: the tail loop computes the same. `attack/look_model.sh` does the same for the scan and
the narrowing against a model that compares and copies one element at a time: 600,000 cases under
the sanitizers and 3,000,000 at `-O3`, 0 differ; eight planted defects (each width's edge off by a
bit, negatives not folded, a block's values dropped, a block written a byte short, a tail skipped,
the capacity not rescaled, 4 bytes narrowed where the loop has no copy for it) are each caught.

**Targeted tests** `tests/targeted/7028` to `7053`, written by `attack/targeted_models.py` with the
line a Python model of each program computes (7047 to 7053 are the 8-bytes-times-narrow kernel: a
second layer, 2-byte weights with the operands reversed, sums past 32 bits, a sum that leaves an
Int, a read past the end, runs of 5 and of 7). All 26 give it under `tests/try.sh` (ASan, UBSan,
LeakSanitizer, and the C under gcc's warnings: none), on one thread and on four, and with the
baseline compiler. Built for x86-64 with and without AVX2 and run under Rosetta, with lists looked
at from 16 elements on: the 24 that print give their line and the two that panic their panic, on
one thread and on four. The C of four programs under the gate's warning flags for x86-64 (gcc 13 at
`-O2` and `-O3`, clang 18; `-march=x86-64` and `haswell`): no warnings. Seven of them (the ones whose chunks go to the pool) were run three times each
under ThreadSanitizer on four threads, and four of 7047 to 7053: no report, the expected line, exit
0 (my first try of those four named a suppressions file that isn't there, and ThreadSanitizer stops
before the program runs: exit 134 and no output, which the check counts as a failure). Instrumenting the
kernel in scratch copies of their C confirmed it runs: 66,000 calls at bytes in 7028, 85,200 at 2
bytes in 7029, none in 7030 (one wide value), 300,000 in 7041.

**Reading standard input.** `tests/run_stdin_ints.py` has four more programs whose list is one read
in runs: fresh, made before the read, emptied after its loop narrowed it (it has a buffer and is at
a byte an element: nothing may be decoded early), and replaced by an empty list. With the suite's
76 inputs (words cut by a read, limits, malformed words, no final separator) delivered at once, in
pieces and from a file, each compared with a Python model: 6,638 runs of 12 programs, 0 failed, and
the same again with every program built under ASan and UBSan.

Code size, the text of Linux ARM64 binaries (clang 18 `-O3`): the nest's two more copies are paid in
code. classify's grows by 45% (58.0 KB to 84.0 KB); a test with one such nest by 11% (7028: 42.1 KB
to 46.8 KB), one with three lists by 44% (7041: 57.0 KB to 82.2 KB), and the most seen is a test
with two nests that already had five copies each, 53% (7045: 55.5 KB to 84.9 KB). The other fourteen
cases' C differs only by the runtime's new functions: transit and sheet gain 320 bytes, arena none.
The compiler's own C: 512,857 lines to 516,583.
