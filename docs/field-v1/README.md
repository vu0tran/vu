# Field v1 development measurements

Across the 15 development applications, Vu retired **7.2% fewer instructions** in the paired repeat. The three clearest reductions were transit (33.7%), classify (29.6%) and sheet (20.3%). All three also ran faster in both comparisons. Peak RSS changed by +0.2% overall. These are equally weighted geometric means of per-case ratios.

**The wall-time results do not establish an overall speedup.** Vu wall time fell 10.9% while the same Rust references fell 12.5%. Relative to Rust, Vu took 1.8% longer than before. The original full sweeps also showed a 1.9% increase in relative time. Timing includes launch, input and output pipes, and the macOS timing wrapper. In the paired run Rust's arena median alone went from 192 to 75 ms. Load varied substantially even between adjacent builds.

## Reading the comparison

- The paired repeat compares `838332429d7abf80108aa2f89398ba03056c6b08` with `809e920113708e9496c62f7568253955c89113e0`. Both ran on the same arm64 Mac running macOS 26.6.2 with Python 3.12.3, Apple clang 21.0.0 and Rust 1.85.0. The candidate used the compiler installed by the fixed-point build.
- Both checkouts ran the [frozen runner](../../bench/field/run.py) with `bench --runs 5 --case NAME`, one case at a time in alphabetical order. The baseline ran first for the first case, then the candidate ran first for the next, alternating throughout. Within each invocation the runner alternated Vu and Rust. It used default `vu build` and `rustc --edition=2021 -O`. The runner verified the inventory, inputs and complete outputs, including every trial. Each cell is the median of five runs. Percentages and ratios use unrounded values. Smaller is better.
- [Before](before.json) and [after](after.json) contain the combined per-case runner records, including every raw sample. The earlier full-sweep [baseline](base.json) and [trial](trial.json) used the same command without a case filter. The trial was taken before committing the compiler edits. Its instruction changes for classify, sheet and transit were −27.6%, −20.2% and −33.7%. Its geometric mean changes were −4.4% in instructions, −27.8% in time and −0.4% in RSS. Rust changed by +3.5%, −29.2% and −0.7% respectively.
- `/usr/bin/time -l` supplied retired instructions and maximum resident set size. The sandbox blocked these counters and the compiler cache during an incomplete first attempt. All reported measurements are from complete runs outside that sandbox. The five reserved applications have not been opened or measured.

## What changed

The compiler now follows an immutable local into a list subscript when its initializer is affine in the loop counter. The loop guard checks both endpoints and intermediate arithmetic in 128 bits. A failed guard uses the original checked loop. This covers strided records in sheet and transit.

In speculative integer sums of two multiplied array elements, the compiler combines the unsigned magnitudes of all factors with bitwise OR. The result bounds every magnitude. The runtime can use a widening 32-bit multiply and accept the result only when the factors fit and the starting magnitude plus the iteration count times the squared bound fits in Int. Otherwise the checked loop runs from its original state, including for overflow followed by cancellation. A tracing marker in automatic worker chunks now passes the same eligibility check as its serial counterpart. Conservative bounds can cause a replay even when the sum fits.

When a whitespace loop immediately parses each immutable word as an integer, the iterator accumulates digits as it finds the word boundary. It keeps the original string view and uses the regular parser for invalid or long tokens. This avoids a second pass on short decimal words. The measurements cover the changes together and do not isolate this optimization.

## Regressions and remaining gaps

The largest paired instruction increase was editor (+2.5%). Edgecache (+19.6%) and inventory (+14.6%) had the largest wall-time increases. Both had lower wall times in the original sweeps, so the direction did not repeat. Track had the largest RSS increase (+0.42 MiB). Inventory still used 1.50 times Rust's peak RSS. Dispatch and track took 1.46 and 1.42 times Rust's wall time, respectively, despite lower instruction counts. Classify, picker, sheet and transit still retired more instructions than Rust.

### Retired instructions in millions

| Case | Vu before | Vu candidate | Vu change | Rust before | Rust repeat | Candidate / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 114.12 | 112.88 | -1.1% | 155.35 | 159.80 | 0.706 |
| billiards | 193.82 | 195.65 | +0.9% | 203.21 | 203.56 | 0.961 |
| buildplan | 342.06 | 341.09 | -0.3% | 374.76 | 377.28 | 0.904 |
| classify | 829.03 | 583.51 | -29.6% | 521.17 | 520.55 | 1.121 |
| dispatch | 333.86 | 325.99 | -2.4% | 368.20 | 369.99 | 0.881 |
| edgecache | 106.94 | 107.46 | +0.5% | 162.47 | 161.66 | 0.665 |
| editor | 51.12 | 52.42 | +2.5% | 134.21 | 133.34 | 0.393 |
| inventory | 294.81 | 285.10 | -3.3% | 388.46 | 371.11 | 0.768 |
| motion | 345.46 | 348.92 | +1.0% | 378.49 | 396.46 | 0.880 |
| pack | 182.89 | 182.45 | -0.2% | 290.19 | 291.92 | 0.625 |
| picker | 555.99 | 556.52 | +0.1% | 473.21 | 475.43 | 1.171 |
| segments | 95.25 | 92.02 | -3.4% | 133.09 | 130.18 | 0.707 |
| sheet | 727.66 | 580.19 | -20.3% | 497.12 | 495.61 | 1.171 |
| track | 1007.56 | 931.86 | -7.5% | 1102.28 | 1076.19 | 0.866 |
| transit | 296.55 | 196.53 | -33.7% | 186.71 | 187.46 | 1.048 |

Across 15 cases the geometric mean change was -7.2% for Vu and less than 0.1% in magnitude for Rust. The geometric mean Vu/Rust ratio went from 0.892 to 0.828.

### Wall time in milliseconds

| Case | Vu before | Vu candidate | Vu change | Rust before | Rust repeat | Candidate / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 188.21 | 100.63 | -46.5% | 191.76 | 74.76 | 1.346 |
| billiards | 82.34 | 68.83 | -16.4% | 81.26 | 65.19 | 1.056 |
| buildplan | 72.22 | 74.14 | +2.7% | 93.90 | 85.28 | 0.869 |
| classify | 450.32 | 255.75 | -43.2% | 381.73 | 326.47 | 0.783 |
| dispatch | 219.40 | 186.07 | -15.2% | 198.20 | 127.22 | 1.463 |
| edgecache | 192.15 | 229.85 | +19.6% | 238.95 | 187.90 | 1.223 |
| editor | 30.39 | 24.35 | -19.9% | 51.76 | 48.29 | 0.504 |
| inventory | 78.65 | 90.11 | +14.6% | 91.02 | 104.72 | 0.861 |
| motion | 51.07 | 49.79 | -2.5% | 50.50 | 49.79 | 1.000 |
| pack | 39.46 | 39.27 | -0.5% | 60.89 | 61.01 | 0.644 |
| picker | 50.23 | 50.88 | +1.3% | 42.08 | 47.89 | 1.063 |
| segments | 18.22 | 18.26 | +0.2% | 23.75 | 22.42 | 0.815 |
| sheet | 66.17 | 59.97 | -9.4% | 65.15 | 63.06 | 0.951 |
| track | 184.22 | 180.47 | -2.0% | 129.42 | 127.34 | 1.417 |
| transit | 27.72 | 22.95 | -17.2% | 25.96 | 26.16 | 0.878 |

Across 15 cases the geometric mean change was -10.9% for Vu and -12.5% for Rust. The geometric mean Vu/Rust ratio went from 0.937 to 0.954.

### Peak RSS in MiB

| Case | Vu before | Vu candidate | Vu change | Rust before | Rust repeat | Candidate / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 10.55 | 10.56 | +0.1% | 12.08 | 12.09 | 0.873 |
| billiards | 1.80 | 1.81 | +0.9% | 1.73 | 1.75 | 1.036 |
| buildplan | 2.31 | 2.30 | -0.7% | 2.34 | 2.33 | 0.987 |
| classify | 13.53 | 13.53 | +0.0% | 13.22 | 15.19 | 0.891 |
| dispatch | 7.05 | 7.05 | +0.0% | 8.42 | 8.44 | 0.835 |
| edgecache | 12.80 | 12.80 | +0.0% | 12.78 | 12.77 | 1.002 |
| editor | 2.45 | 2.45 | +0.0% | 2.33 | 2.33 | 1.054 |
| inventory | 22.41 | 22.45 | +0.2% | 14.86 | 14.97 | 1.500 |
| motion | 19.33 | 19.33 | +0.0% | 19.44 | 19.28 | 1.002 |
| pack | 4.45 | 4.45 | +0.0% | 4.36 | 4.28 | 1.040 |
| picker | 1.88 | 1.89 | +0.8% | 1.89 | 1.88 | 1.008 |
| segments | 5.09 | 5.08 | -0.3% | 4.64 | 4.64 | 1.094 |
| sheet | 2.09 | 2.09 | +0.0% | 2.02 | 2.03 | 1.031 |
| track | 29.25 | 29.67 | +1.4% | 34.62 | 34.61 | 0.857 |
| transit | 2.25 | 2.27 | +0.7% | 2.25 | 2.25 | 1.007 |

Across 15 cases the geometric mean change was +0.2% for Vu and +0.8% for Rust. The geometric mean Vu/Rust ratio went from 1.011 to 1.005.
