# Field development rounds 16–30

Nine of the 15 changes survived the full comparison. Against the previous candidate, Vu retired **5.0% fewer instructions**, used **4.4% less wall time** and reduced peak RSS by **0.3%** in the five-trial field runner. The unchanged Rust references moved by −0.5%, −1.4% and −1.2% respectively. The alternating 15-trial comparison found **4.3% fewer instructions, 2.4% less wall time and 0.1% less peak RSS**. Memory was effectively unchanged.

Classify improved most, with 22.5% fewer instructions in the runner and 21.4% fewer in the repeat. In the repeat, edgecache, arena and motion retired 11.1%, 10.2% and 8.5% fewer instructions. Editor retired 1.3% more instructions in both comparisons. Its time fell 5.4% in the runner and rose 1.8% in the repeat. Pack's 1.4% increase in instructions did not repeat. Transit took 4.1% longer in the runner and 1.5% less time in the repeat after the rollback. Timing estimates for individual short runs are sensitive to host load.

Vu used 74.7% of Rust's instructions, 84.1% of its wall time and 97.7% of its peak RSS by geometric mean. Picker, sheet and transit still retired more instructions than Rust. Inventory used 52% more peak memory than Rust.

## Methods and tuning decisions

I compared `43fef13204c33f25389ec5b1d827b30da874d919` with `1bdc8833d0a8dc3bb9a8ef621802e18c594aba60` on macOS 26.6.2 arm64. Both ran the same 15 development applications through `python3 bench/field/run.py bench --runs 5 --case NAME --output FILE`. I alternated the order of the checkouts between applications and merged the [before](before.json) and [after](after.json) files by case. Measurements use macOS retired instructions, elapsed time and peak resident bytes. The tables use medians and give each application equal weight in the geometric mean. The runner, fixtures, flags, applications and split are unchanged. The five holdout programs remain unseen.

For the [exploratory measurements](rounds.json), I used the field runner's verification, inputs and measurement functions on default builds. Each round compared against the most recent retained version. The raw samples use `base30` for the starting compiler and `xN` for round N. Each pair of binaries passed the example, smoke and work inputs before timing. Execution order alternated between trials. Counters include process startup. I focused on instruction counts and used elapsed time, memory and code size to assess tradeoffs.

| Round | Samples per build | Change | Median instruction change | Decision |
|---|---:|---|---|---|
| 16 | 15 | Combine two checked absolute differences | dispatch -2.24%, track +0.79% | Drop |
| 17 | 15 | Use a guarded dot product for contiguous offsets | classify -7.92% | Keep |
| 18 | 15 | Process eight dot-product elements with two accumulators | classify -6.45% | Keep |
| 19 | 17 | Include direct counter indexing in the dot product | classify -3.27% | Keep |
| 20 | 15 | Guard paired equality or inequality tests on one list | sheet -1.76% | Keep |
| 21 | 11 | Recognize a leading minus before scanning extra space | arena -0.05%, classify -1.41%, edgecache -1.58%, motion -4.18% | Keep |
| 22 | 9 | Release split input earlier | buildplan +0.08%, edgecache +2.13%, inventory +5.84%, motion -4.44%, track -3.36% | Drop |
| 23 | 17 | Combine checks for the sum of two squares | arena -0.25% | Drop |
| 24 | 11 | Use the terminating byte from the decimal scan | arena -10.64%, dispatch -3.81%, edgecache +0.66%, motion -6.32%, track -2.71% | Keep |
| 25 | 11 | Fill spare capacity with common integer tokens | arena -1.47%, edgecache -2.77%, motion -6.21%, track -2.18% | Keep |
| 26 | 11 | Extend filling to lists proven to use eight-byte elements | segments -2.06%, sheet -0.02%, transit -0.04% | Drop after repeat |
| 27 | 11 | Use monotonicity to simplify two endpoint checks | classify -0.61%, motion +0.84%, picker +0.01%, track -0.74% | Keep |
| 28 | 19 | Keep the final zero to seven dot-product terms scalar | classify -0.46% | Keep |
| 29 | 11 | Request four-way unrolling over immutable stack lists | picker -1.31%, sheet -0.03% | Drop |
| 30 | 11 | Estimate word count from two separated samples | arena +5.79%, buildplan +0.05%, classify -1.07%, dispatch -0.56%, edgecache -3.16%, motion +2.35%, track +2.42% | Drop |

Round 16 missed the intended expression on dispatch, and track retired more instructions. In round 22 the first attempt copied input and raised peak memory by up to 30%. Moving the buffer instead fixed the extra copy. The table reports that second attempt (`x22b`). It still raised inventory's instructions by 5.8%. Round 28 cut the number of widening multiply-add sites in the classify disassembly from 56 to 28, with little timing change. Round 29 made picker 3.0% slower. Round 30 traded lower counts on edgecache for larger increases elsewhere.

I initially kept round 26. In the first combined candidate, `5750557413d7b9eadef0a9ae8fef5bae8d643b9a`, transit took 18.0% longer in the [field measurements](with26/after.json) than the [starting version](with26/before.json) and 17.1% longer in the [alternating repeat](with26/repeat.json). The isolated trial had shown the same slowdown at 18.4%. I removed the extension to variable-width lists and reran both comparisons on all 15 programs. Rounds 27 through 30 used the provisional compiler with round 26 present.

## What changed

- For a single integer dot product in a unit-stride loop, the compiler requires bounds proofs for both lists before forming pointers. Empty ranges skip pointer formation. The existing overflow check uses a conservative upper bound on every partial sum. If either factor is too large or the bound fails, Vu restores the initial accumulator and runs the checked loop. Little-endian arm64 Clang builds use widening products and two unsigned accumulators. Other targets use the portable loop. This adds a second traversal when replay is necessary.
- An affine subscript with an invariant offset plus the loop counter needs a lower-bound test at the start and an upper-bound test at the final iteration. The proof still checks intermediate arithmetic.
- Two independent equality tests joined by OR, or inequality tests joined by AND, can read both elements together when both indices are in bounds and the comparisons are safe. If the guard fails, the original short-circuit expression decides whether to read the second element.
- Decimal input reuses the byte that ended the digit scan and recognizes a leading minus sooner. For a single checked push per whitespace token, the generated code can fill unused slots in an ordinary local list of integers. It stops before a capacity change or an unusual word. The ordinary loop resumes at the same token for growth and exact error handling.

## Five-trial field measurements

### Retired instructions in millions

| Application | Vu before | Vu after | Change | Rust before | Rust repeat | Vu after / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 133.25 | 113.14 | -15.1% | 185.70 | 179.05 | 0.632 |
| billiards | 194.99 | 195.00 | +0.0% | 202.88 | 202.94 | 0.961 |
| buildplan | 328.70 | 328.33 | -0.1% | 378.63 | 379.06 | 0.866 |
| classify | 605.60 | 469.21 | -22.5% | 546.87 | 543.08 | 0.864 |
| dispatch | 311.48 | 311.59 | +0.0% | 377.44 | 378.41 | 0.823 |
| edgecache | 110.62 | 104.18 | -5.8% | 188.20 | 198.71 | 0.524 |
| editor | 49.13 | 49.79 | +1.3% | 130.74 | 132.05 | 0.377 |
| inventory | 270.28 | 261.18 | -3.4% | 400.96 | 390.28 | 0.669 |
| motion | 308.92 | 259.08 | -16.1% | 388.70 | 369.06 | 0.702 |
| pack | 168.76 | 171.12 | +1.4% | 275.58 | 278.56 | 0.614 |
| picker | 529.77 | 529.61 | -0.0% | 473.24 | 473.17 | 1.119 |
| segments | 88.18 | 86.00 | -2.5% | 132.33 | 128.94 | 0.667 |
| sheet | 579.82 | 569.28 | -1.8% | 497.76 | 494.64 | 1.151 |
| track | 743.05 | 696.93 | -6.2% | 1072.59 | 1068.85 | 0.652 |
| transit | 195.45 | 195.60 | +0.1% | 186.02 | 187.74 | 1.042 |

The geometric mean change was -5.0% for Vu and -0.5% for Rust. The Vu/Rust ratio went from 0.782 to 0.747.

### Wall time in milliseconds

| Application | Vu before | Vu after | Change | Rust before | Rust repeat | Vu after / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 27.58 | 25.84 | -6.3% | 30.62 | 31.68 | 0.816 |
| billiards | 58.92 | 60.13 | +2.1% | 58.77 | 58.26 | 1.032 |
| buildplan | 36.79 | 35.99 | -2.2% | 41.76 | 42.07 | 0.855 |
| classify | 62.08 | 51.18 | -17.6% | 67.90 | 66.83 | 0.766 |
| dispatch | 53.87 | 54.01 | +0.3% | 55.93 | 57.14 | 0.945 |
| edgecache | 34.04 | 31.95 | -6.1% | 37.48 | 37.26 | 0.857 |
| editor | 13.06 | 12.36 | -5.4% | 22.42 | 21.83 | 0.566 |
| inventory | 59.00 | 58.20 | -1.4% | 66.85 | 65.39 | 0.890 |
| motion | 47.44 | 43.33 | -8.6% | 50.58 | 48.63 | 0.891 |
| pack | 39.00 | 39.68 | +1.7% | 59.81 | 60.77 | 0.653 |
| picker | 44.43 | 41.93 | -5.6% | 41.86 | 40.12 | 1.045 |
| segments | 17.84 | 15.98 | -10.4% | 22.80 | 20.27 | 0.788 |
| sheet | 60.44 | 56.92 | -5.8% | 63.66 | 62.06 | 0.917 |
| track | 108.14 | 105.11 | -2.8% | 125.66 | 124.58 | 0.844 |
| transit | 22.35 | 23.26 | +4.1% | 25.51 | 26.23 | 0.887 |

The geometric mean change was -4.4% for Vu and -1.4% for Rust. The Vu/Rust ratio went from 0.868 to 0.841.

### Peak RSS in MiB

| Application | Vu before | Vu after | Change | Rust before | Rust repeat | Vu after / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 9.88 | 9.91 | +0.3% | 12.06 | 12.08 | 0.820 |
| billiards | 1.80 | 1.80 | +0.0% | 1.75 | 1.75 | 1.027 |
| buildplan | 2.19 | 2.19 | +0.0% | 2.31 | 2.33 | 0.940 |
| classify | 13.31 | 13.12 | -1.4% | 13.17 | 13.17 | 0.996 |
| dispatch | 6.33 | 6.33 | +0.0% | 8.39 | 8.42 | 0.751 |
| edgecache | 12.11 | 12.12 | +0.1% | 12.78 | 12.25 | 0.990 |
| editor | 2.45 | 2.45 | +0.0% | 2.33 | 2.33 | 1.054 |
| inventory | 19.53 | 19.56 | +0.2% | 14.97 | 12.84 | 1.523 |
| motion | 19.14 | 19.14 | +0.0% | 19.31 | 19.28 | 0.993 |
| pack | 4.45 | 4.45 | +0.0% | 4.28 | 4.28 | 1.040 |
| picker | 1.88 | 1.89 | +0.8% | 1.84 | 1.84 | 1.025 |
| segments | 4.58 | 4.53 | -1.0% | 4.61 | 4.59 | 0.986 |
| sheet | 1.91 | 1.89 | -0.8% | 2.03 | 2.03 | 0.931 |
| track | 29.52 | 28.83 | -2.3% | 34.39 | 34.36 | 0.839 |
| transit | 2.06 | 2.06 | +0.0% | 2.22 | 2.25 | 0.917 |

The geometric mean change was -0.3% for Vu and -1.2% for Rust. The Vu/Rust ratio went from 0.968 to 0.977.

## Paired repeat

I alternated the previous and retained Vu binaries for 15 work trials each, using the same runner functions as the exploratory trials. The [raw repeat](repeat.json) labels the old build `base30` and the final candidate `retained`. Negative changes indicate reductions.

| Application | Instructions | Wall time | Peak RSS |
|---|---:|---:|---:|
| arena | -10.2% | -1.4% | +0.0% |
| billiards | -0.0% | -0.6% | +0.0% |
| buildplan | -0.1% | -1.9% | +0.7% |
| classify | -21.4% | -16.6% | -0.1% |
| dispatch | -0.6% | +0.1% | +0.0% |
| edgecache | -11.1% | -1.0% | +0.0% |
| editor | +1.3% | +1.8% | +0.0% |
| inventory | +0.3% | -4.1% | +0.0% |
| motion | -8.5% | -2.1% | +0.0% |
| pack | -0.4% | +0.2% | +0.0% |
| picker | -0.0% | -0.5% | -1.7% |
| segments | -3.5% | -1.9% | +0.0% |
| sheet | -1.8% | -3.1% | -0.8% |
| track | -5.3% | -2.5% | +0.1% |
| transit | -0.2% | -1.5% | +0.0% |
| Geometric mean | -4.3% | -2.4% | -0.1% |

## Validation

Every experiment reached a compiler fixed point. The final build produced 477,873 lines of C. The first attack round passed 58 tests. Checking the generated C showed that some examples used a different list representation, so I added three tests and confirmed that the default compiler emitted the guarded dot product and the bulk fill in the intended cases. The revised candidate passed all 61 selected tests under sanitizers and all 11 new tests in default builds. The macOS toolchain warned about overriding the deployment target. GCC 14 accepted generated C for the 34 tests from 6890 through 6923 with the differential warning flags. The byte-stream check passed on 13 binary inputs in default and sanitizer builds, and all three field protocol tests passed.

### Linux gate and retries

The full Ubuntu 24.04 arm64 gate **failed** on an isolated archive of `1bdc8833d` with skips disallowed. The Linux seed rebuild also reached a fixed point at 477,873 lines of C. All 2,526 targeted tests passed, 1,539 differential builds matched with zero C warnings, and all 300 loop tests and 2,641 split-build checks passed. The gate reported two failing suites and one missing reference comparison.

| Suite | Result and follow-up |
|---|---|
| Self-host | The GCC build hit a stack overflow checking `r22_13_chain_20000.vu` in both parser modes. Both failed again in isolation on Linux and passed the check on macOS. This Linux failure remains unresolved. |
| ARM64 | 3,022 checks passed. The debug build of `6749_medium_churn_threads.vu` exceeded the 120-second QEMU limit. In an isolated retry it printed the expected `140676562` natively in 13.13 seconds and under QEMU in 190.43 seconds with a 600-second limit. The gate timeout was unchanged. |
| MCP filesystem | The first container lacked Node and npm and ran only a smoke test. I reran the suite alone with skips disallowed on the same compiler revision, Node 24.19.0, npm 11.17.0 and the pinned filesystem server 2.0.1. The full comparison passed. |

The [previous candidate's Linux run](../fifteen/README.md#linux-gate) recorded the same stack overflow and QEMU timeout. The tests ran locally in Docker. No hosted CI run was started.
