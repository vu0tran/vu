# Fifteen more rounds on the field development set

The comparison is between `5e534c24414b3513a8b691a08cd4db087a3119b8` and `627f7c205b534230f7e5ef41d074cbd3f2660bf2` on macOS 26.6.2 arm64. These measurements cover the 15 development programs only. The five holdout programs remain unseen.

The frozen field runner measured **6.3% fewer instructions, 8.4% less wall time and 3.5% lower peak RSS** across the 15 development programs. The unchanged Rust references shifted by −0.6%, −1.5% and +0.2%. A separate comparison alternating the two Vu binaries over 15 trials each found reductions of **5.5%, 7.9% and 3.9%** respectively.

Track, edgecache and inventory had the largest instruction declines in the field runner at 17.5%, 13.9% and 13.2%. Pack rose 1.8% there and fell 0.6% in the direct repeat. The largest time gains were concentrated in track and dispatch, which both fell by about 40% in the direct repeat. Classify took about 5% longer in both comparisons, despite a small instruction reduction. Inventory took 7% longer in the runner and 6% less time in the repeat. Small timing differences deserve caution given the variability of the machine.

Vu used 78.4% of Rust's instructions, 86.1% of its wall time and 97.4% of its peak RSS by geometric mean in the final runner comparison. Picker, sheet, classify and transit still retired more instructions than Rust. Inventory used about 40% more peak memory than Rust.

## Decisions during tuning

The [exploratory samples](rounds.json) compare default Vu builds. The runner checked the frozen inventory, the example, smoke and work fixtures, and every timed result. I alternated the two binaries on the work input and used the median of each set of samples. I used retired instructions to decide what to keep because elapsed time varied with machine load.

| Round | Trials per build | Change | Median instruction change | Decision |
|---|---:|---|---|---|
| 1 | 7 | Checked absolute difference | dispatch −3.9%, motion −4.5%, track −10.3% | Keep |
| 2 | 7 | Stable prefix for field comparisons | inventory −6.5% | Keep |
| 3 | 9 | Bounded split on the stack | inventory −3.4% | Keep |
| 4 | 7 | Four decimal digits per bounds check | arena +2.0%, segments +0.6%, edgecache −1.8%, track +0.1%, motion −1.3% | Drop |
| 5 | 13 | Positive literal scale in the distance check | track −4.6% | Keep |
| 6 | 9 | Read stdin into available string capacity | arena −5.3%, edgecache −5.0%, inventory −2.2%, motion −3.8%, pack −1.0% | Keep |
| 7 | 13 | Start the decimal parser with a leading digit | arena −3.8%, edgecache −7.0%, motion −6.0% | Keep |
| 8 | 11 | Count all words to size the destination list | arena +0.5%, edgecache +2.2%, motion +0.5% | Drop |
| 9 | 11 | Estimate capacity from a sample | arena −0.8%, edgecache −2.6%, motion −3.7% | Keep |
| 10 | 17 | Transfer a suffix between lists in reverse | editor −10.6% | Keep |
| 11 | 17 | Complement negative factors for a product bound | classify +10.8% | Drop |
| 12 | 13 | Combine checked addition and list bounds | picker −4.8%, transit −0.2%, sheet within 0.1% | Keep |
| 13 | 13 | Compare against input limits for constant multiplication | arena −0.3%, motion +1.3%, pack −0.9% | Drop |
| 14 | 15 | Extend sampled capacity estimates to lists that can change integer width | segments +2.5%, sheet −1.5%, transit −0.2% | Keep for RSS |
| 15 | 11 | Return early on single-digit words | arena −6.2%, classify +0.4%, edgecache +2.9%, motion +3.4%, segments −0.1% | Drop |

Each trial used the last retained version as its reference, with two exceptions. Round 2 compared with the starting compiler because the first change does not apply to inventory. Round 10 compared with the round 5 compiler, so its figure also includes the input change in round 6. The raw data uses `start` for the initial compiler and `repeat` for round 5. Round 14 reduced peak RSS by 10.1% on segments, 8.9% on sheet and 8.3% on transit.

## Safety and tradeoffs

- `abs(a - b)` uses an unsigned magnitude so even opposite endpoints of the Int range are representable during the check. A positive literal multiplier permits one check against the integer quotient of the maximum Int by that multiplier. The combined operations must have the same diagnostic location. Zero, negative and dynamic multipliers keep the separate multiply.
- The compiler recognizes strict lexicographic comparisons of Int, Byte and Str fields. It can maintain up to 64 visible sorted rows when it proves that only a prefix matters. Each incoming row goes after earlier equal rows. Displaced rows stay in the suffix for cleanup. Small inputs use the original full sort. Many insertions into the prefix can cost more on adversarial orderings, so the limit bounds the amount of copying.
- An immutable whitespace split used only at small literal indices can stop after its last observable word. The temporary array fits within the existing stack budget. Missing words still fail at the subscript, and a change to the source still copies any live views. Reading the whole list or its length requires a complete split.
- Standard input can go straight into available string capacity. The buffered path still handles growth and EOF. The integer iterator consumes a leading decimal digit immediately. Extra whitespace, signs, invalid words and long values retain the previous handling.
- For a single checked integer push per split word, Vu can estimate the initial capacity of an empty local list from the first 4 KiB of a 16 KiB to 16 MiB input. Uneven word lengths can lead to excess space or additional growth. The existing capacity checks and integer widening still apply.
- A loop transferring plain elements with a pop followed by a push can copy the suffix in reverse after one length check. The original loop handles short inputs. A checked list index formed by adding a nonnegative literal can use an unsigned sum for the bounds test. Positive overflow also fails that test. On failure the compiler runs the checked addition to distinguish overflow from a bad subscript.

## Direct comparison

I compared the two Vu builds on each input in alternating order, switching which went first every trial. The [raw samples](repeat.json) use `start` for the baseline and `final15` for the candidate. The script used the field runner's inventory, input and execution functions, including the full output checks and macOS counters. Changes below compare medians of 15 trials per build.

| Application | Instructions | Wall time | Peak RSS |
|---|---:|---:|---:|
| arena | -5.0% | +5.5% | -5.8% |
| billiards | 0.0% | +1.4% | 0.0% |
| buildplan | -3.6% | -4.4% | -5.4% |
| classify | -0.9% | +5.2% | -1.0% |
| dispatch | -6.9% | -39.7% | -9.8% |
| edgecache | -7.6% | -1.1% | -5.1% |
| editor | -5.7% | -5.8% | +0.6% |
| inventory | -14.2% | -6.0% | -3.5% |
| motion | -10.4% | -5.7% | -1.5% |
| pack | -0.6% | -0.4% | +0.3% |
| picker | -4.7% | -9.5% | +0.8% |
| segments | -0.5% | -1.5% | -9.5% |
| sheet | -0.1% | +1.5% | -8.2% |
| track | -18.9% | -40.1% | -1.9% |
| transit | -0.5% | +0.1% | -7.6% |
| Geometric mean | -5.5% | -7.9% | -3.9% |

## Paired comparison with Rust

[Before](before.json) and [after](after.json) contain all raw trials and per-case medians. In alphabetical order, each application ran through the unchanged [field runner](../../bench/field/run.py) with `bench --case NAME --runs 5` in both worktrees, alternating which revision went first. The runner alternates default `vu build` and `rustc --edition=2021 -O` binaries, checks complete outputs, and uses macOS `/usr/bin/time -l` for retired instructions and maximum resident set size. Wall time includes launch, pipes and the timing wrapper. Percentages use unrounded medians. Each application contributes equally to geometric means.

### Retired instructions in millions

| Application | Vu before | Vu after | Change | Rust before | Rust repeat | Vu after / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 133.73 | 119.68 | -10.5% | 179.51 | 171.31 | 0.699 |
| billiards | 195.28 | 195.24 | 0.0% | 203.12 | 203.11 | 0.961 |
| buildplan | 340.72 | 329.13 | -3.4% | 378.74 | 379.08 | 0.868 |
| classify | 609.86 | 607.65 | -0.4% | 544.58 | 553.71 | 1.097 |
| dispatch | 345.30 | 313.49 | -9.2% | 388.86 | 379.86 | 0.825 |
| edgecache | 131.72 | 113.42 | -13.9% | 187.21 | 191.50 | 0.592 |
| editor | 53.53 | 49.39 | -7.7% | 134.22 | 134.60 | 0.367 |
| inventory | 320.44 | 278.01 | -13.2% | 397.92 | 398.43 | 0.698 |
| motion | 328.80 | 290.63 | -11.6% | 374.05 | 369.30 | 0.787 |
| pack | 176.57 | 179.83 | +1.8% | 283.67 | 279.04 | 0.644 |
| picker | 556.03 | 529.93 | -4.7% | 473.40 | 473.29 | 1.120 |
| segments | 90.83 | 90.52 | -0.3% | 135.30 | 132.13 | 0.685 |
| sheet | 580.88 | 580.18 | -0.1% | 503.64 | 500.68 | 1.159 |
| track | 915.59 | 755.70 | -17.5% | 1100.23 | 1092.74 | 0.692 |
| transit | 196.13 | 195.19 | -0.5% | 186.93 | 186.97 | 1.044 |

The geometric mean change was -6.3% for Vu and -0.6% for Rust. The Vu/Rust ratio went from 0.832 to 0.784.

### Wall time in milliseconds

| Application | Vu before | Vu after | Change | Rust before | Rust repeat | Vu after / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 26.42 | 26.49 | +0.2% | 32.13 | 29.75 | 0.890 |
| billiards | 60.73 | 62.25 | +2.5% | 60.14 | 60.97 | 1.021 |
| buildplan | 37.94 | 37.30 | -1.7% | 42.71 | 42.83 | 0.871 |
| classify | 60.56 | 63.77 | +5.3% | 69.20 | 70.63 | 0.903 |
| dispatch | 96.38 | 56.77 | -41.1% | 59.85 | 57.32 | 0.990 |
| edgecache | 33.09 | 33.92 | +2.5% | 36.34 | 38.67 | 0.877 |
| editor | 13.74 | 13.48 | -1.9% | 23.54 | 23.90 | 0.564 |
| inventory | 61.02 | 65.31 | +7.0% | 65.39 | 72.97 | 0.895 |
| motion | 53.48 | 45.63 | -14.7% | 50.03 | 48.35 | 0.944 |
| pack | 38.84 | 40.60 | +4.5% | 60.76 | 61.80 | 0.657 |
| picker | 48.02 | 44.21 | -7.9% | 41.49 | 41.61 | 1.063 |
| segments | 19.67 | 17.85 | -9.2% | 25.46 | 21.31 | 0.838 |
| sheet | 60.37 | 61.22 | +1.4% | 71.53 | 69.89 | 0.876 |
| track | 202.49 | 106.32 | -47.5% | 144.84 | 131.09 | 0.811 |
| transit | 22.89 | 22.93 | +0.2% | 26.94 | 26.58 | 0.863 |

The geometric mean change was -8.4% for Vu and -1.5% for Rust. The Vu/Rust ratio went from 0.926 to 0.861.

### Peak RSS in MiB

| Application | Vu before | Vu after | Change | Rust before | Rust repeat | Vu after / Rust repeat |
|---|---:|---:|---:|---:|---:|---:|
| arena | 10.55 | 9.91 | -6.1% | 12.08 | 12.06 | 0.821 |
| billiards | 1.80 | 1.81 | +0.9% | 1.75 | 1.75 | 1.036 |
| buildplan | 2.30 | 2.19 | -4.8% | 2.33 | 2.33 | 0.940 |
| classify | 13.50 | 13.34 | -1.2% | 13.17 | 13.17 | 1.013 |
| dispatch | 7.03 | 6.33 | -10.0% | 8.39 | 8.42 | 0.751 |
| edgecache | 12.27 | 12.62 | +2.9% | 12.78 | 12.77 | 0.989 |
| editor | 2.47 | 2.45 | -0.6% | 2.33 | 2.33 | 1.054 |
| inventory | 20.69 | 20.88 | +0.9% | 14.44 | 14.88 | 1.403 |
| motion | 19.45 | 19.23 | -1.1% | 19.42 | 19.28 | 0.998 |
| pack | 4.70 | 4.73 | +0.7% | 4.41 | 4.44 | 1.067 |
| picker | 1.91 | 1.88 | -1.6% | 1.86 | 1.88 | 1.000 |
| segments | 5.06 | 4.58 | -9.6% | 4.77 | 4.75 | 0.964 |
| sheet | 2.11 | 1.92 | -8.9% | 2.05 | 2.05 | 0.939 |
| track | 29.94 | 28.83 | -3.7% | 34.64 | 34.38 | 0.839 |
| transit | 2.27 | 2.06 | -9.0% | 2.22 | 2.22 | 0.930 |

The geometric mean change was -3.5% for Vu and +0.2% for Rust. The Vu/Rust ratio went from 1.011 to 0.973.

## Validation

Each round reached a self-hosting fixed point. The final rebuild produced 477,127 lines of C. In the first five rounds, 13 targeted tests passed initially and 43 passed on a second run with additional cases. The combined candidate passed all 50 selected tests on macOS, including 23 new cases. The tests use ASan and UBSan. GCC 14 accepted the generated C for all 23 under the differential warning flags. The macOS toolchain warned that it was overriding the deployment target. A separate program echoed 13 binary inputs from 0 to 3,145,729 bytes exactly in both default and sanitizer builds. All three field protocol tests passed.

### Linux gate

The full gate on Ubuntu 24.04 arm64 **did not pass**. It ran on an isolated archive of the compiler revision with GCC, Python 3.13 and skips disallowed. All 2,515 targeted tests passed, 1,532 differential builds matched with no C warnings and all 300 loop tests passed. Five suites failed on the first run.

| Suite | Follow-up |
|---|---|
| Split builds | The first parallel build of `ts/vlint.vu` reported different stderr. The isolated suite passed 2,630/2,630. Two further parallel and two sequential builds produced identical C. The cause of the initial discrepancy is unknown. |
| MCP fetch | The reference server failed to render prompts. The entire suite passed in a fresh container. |
| MCP SQLite | The Python reference used SQLite 3.55.0 and Vu used 3.45.1. The suite passed with both on 3.45.1. |
| ARM64 | The debug build of `6749_medium_churn_threads.vu` exceeded the 120-second QEMU limit. With a longer timeout, the candidate and previous compiler produced the expected `140676562` in 184.61 and 185.53 seconds respectively. The same binaries ran natively in 12.95 and 12.92 seconds. The gate timeout remains unchanged. |
| Self-host | `r22_13_chain_20000.vu` hit a stack overflow in both parser modes with GCC on Linux. The previous compiler reproduced both failures. A Clang retry completed the checks but failed the output comparison. On macOS both parser modes passed the check. This Linux failure remains unresolved. |

The benchmark runner, split, flags, fixtures and programs are unchanged. The gate was run locally in Docker. No hosted CI run was requested.
