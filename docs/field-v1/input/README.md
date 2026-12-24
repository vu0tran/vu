# Field input round: reading standard input

Two runtime changes survived, both in `os.read_stdin()`. On the 15 development applications, fed
through a pipe as the field runner feeds them, Vu retired **11.0% fewer instructions** and took
**10.3% less wall time** by geometric mean, with peak RSS unchanged. Ten applications improved
(edgecache −28.4%, inventory −25.3%, motion −21.2%, arena −20.4%, pack −14.5%, track −14.1%,
editor −13.4%, segments −8.4%, classify −6.6%, dispatch −4.3% in instructions) and five did not
move (billiards, buildplan, picker, sheet, transit: within 0.6%). Against the unchanged Rust
references, Vu went from 0.750 to 0.667 of Rust's instructions and from 0.844 to 0.757 of its wall
time.

The gain is in how input arrives, not in computing: with standard input from a file instead of a
pipe, the instruction counts are unchanged (+0.02% by geometric mean, every application within
1.6%). No evidence here supports a 10× suite-wide gain.

Baseline `8d74cf4d80db99ac78d9ff49df187ac91a81e7d2`, candidate `9b6bf79da2e8` on the local branch
`codex/field-input` (three commits: `c0e63b2a1` the early decode, `28065da47` a test option,
`9b6bf79da` the pauses). Nothing was pushed. The five holdouts were not opened and `evaluate.py`
was not run.

**What these numbers are not.** The machine was under heavy load from other work for the whole
session (load average 7 to 43, a process at 90–98% of a core for days). Instruction counts hold up
under that; wall times are medians of alternating trials and agree across runs, but they were not
taken on a quiet machine, and the handoff's 9-run protocol was run only for the first commit (and
was disturbed, see below). A quiet machine or CI should confirm the wall times. The full Linux
gate was not run either: only a short Linux check (below).

## Where the instructions went

Each stage of seven applications was measured in place: the emitted C got a counter read
(`proc_pid_rusage`) before the read, after it and after the parse loop
([stage_instrument.py](tools/stage_instrument.py)), with the work input fed through a pipe the way
the runner does and again from a file. Medians of 7 runs, baseline compiler, millions of
instructions and milliseconds ([all of it](stage-costs.txt)):

| Application | Input | Start-up | Read (pipe) | Read (file) | Parse | Rest |
|---|---:|---:|---:|---:|---:|---:|
| edgecache | 3.15 MB | 12.9 | 41.1 / 17.5 ms | — | 41.6 / 5.3 ms | 9.8 / 1.9 ms |
| arena | 2.06 MB | 12.9 | 25.7 / 11.8 ms | 1.5 | 34.4 / 5.4 ms | 34.1 / 2.8 ms |
| motion | 4.49 MB | 12.9 | 59.4 / 25.4 ms | 4.4 / 0.8 ms | 67.0 / 5.0 ms | 128.5 / 6.1 ms |
| track | 8.80 MB | 13.0 | 127.9 / 53.2 ms | 7.4 / 1.3 ms | 118.0 / 11.5 ms | 479.8 / 37.6 ms |
| classify | 2.96 MB | 13.5 | 55.9 / 16.5 ms | 3.5 / 0.6 ms | 44.1 / 6.8 ms | 375.1 / 22.2 ms |
| segments | 0.95 MB | 13.7 | 15.3 / 5.9 ms | 0.8 / 0.1 ms | 13.6 / 1.5 ms | 48.0 / 4.3 ms |
| dispatch | 1.45 MB | 13.1 | 21.4 / 10.2 ms | 1.1 / 0.2 ms | 21.5 / 2.0 ms | 266.6 / 39.4 ms |

- **Reading.** The runner sends input with Python's `subprocess.run(input=...)`, which on macOS
  writes 512 bytes at a time. The reader was woken for nearly every piece: 1,700 to 14,300 reads an
  application, most of 512 bytes or less, at about 10,900 instructions a read (kernel work counted
  to the process), and it was blocked for about 60% of the read's wall time. The same bytes from a
  file took 15 to 135 reads and 0.8 to 7.4 million instructions. Reading was 7% to 39% of all
  instructions in these applications (17% or more in five), as much as parsing or more in all seven
  but arena and motion.
- **Parsing integers.** 41 to 58 instructions and 8 to 24 cycles a token (tokens average 1.5 to 3.4
  digits). Every token of the applications with 8-byte lists already went through the bulk fill of
  the earlier rounds (`fill_tokens` = all, `fallback_tokens` = 0).
- **Growing lists.** Nothing to gain for 8-byte lists: the capacity estimate from the first 4 KiB
  meant no growth at all (`list_grows` = 0). Page faults were about 12% of the parse time. Narrow
  lists (segments) grew 1,452 times, in place.
- **Start-up** is about 12–13 million instructions and belongs to the system: an empty C program
  takes 10.8 million, an empty Vu program 11.8, an empty Rust program 14.3.

So the first target was the read, not the conversion.

## What changed

1. **Pauses between small reads of a pipe** (`vu_rnap_after` in `compiler/rt/runtime.c`). After a
   read of less than 8 KB from a pipe or socket, `os.read_stdin()` sleeps 10 to 100 microseconds
   before the next read, so several pieces are waiting. The pause adapts: halved after a read of
   8 KB or more (half the 16 KB a macOS pipe starts with, so the writer doesn't find the pipe full
   because of the pause), doubled after one that gathered less than two pieces, and given up for
   the rest of the input after 8 of those in a row at 100 µs (a slow writer). Nothing pauses before
   4 KB are in, for a file, a terminal or `/dev/null`. Arena's 2 MB went from about 4,000 reads to
   256 (170 pauses); track's 8.8 MB from 14,300 to 1,590.
2. **Integers decoded while the input arrives** (`vu_os_read_stdin_ints`, `sints_shape` in
   `compiler/c4_stmt.vu`). `let text = os.read_stdin()?` followed by
   `for w in text.split(): xs.push(int(w)?)` (an empty list's `let` may stand between them) converts
   the complete words between the reads. The loop's empty list takes that buffer and reads on from
   where the early decode stopped, so an unusual word, a missing final separator and every error
   are still the loop's own. It starts once 64 KB are in, with a 1 MiB buffer that grows in place.
   Twelve of the 15 applications have this shape (9 with 8-byte lists, 3 with narrow ones); editor,
   inventory and pack do not. `scan.ints` in the standard library is now written in this shape.

The first is where the instructions went. The second moves work into time the reader spent
waiting: on its own it changed instructions by +0.2% and wall time by about −5%
([decode-only](decode-only/)).

Emitted C for edgecache. Each application's C was checked for `!vu_os_read_stdin_ints(` and a
`VU_SINTS_TAKE`: arena, billiards, buildplan, classify, dispatch, edgecache, motion, picker and
track have the 8-byte form below, segments, sheet and transit the narrow one (`VU_SINTS_TAKE_N`, in
each of the loop's four copies), and editor, inventory and pack neither:

```c
vu_sints _t1 = {0}; (void)_t1;
R_Str _t3 = ({ R_Str _t2 = {0}; _t2.bad = !vu_os_read_stdin_ints((VU_RLON_L_Int) ? NULL : &_t1, v_os, &_t2.val, &_t2.err); _t2; });
int64_t _t7 = 0; VU_SINTS_TAKE(_t1, v_a, VU_RLON_L_Int, _t7);
if (!v_a.cap) VU_PRESIZE_L_Int(v_a, vu_word_hint(&(v_text), VU_L(17)));
int64_t _t6 = vu_fill_words_from(&(v_text), _t7, v_a.data, &v_a.len, v_a.cap);
```

## Measurements

`python3 tools/repeat.py repeat.json 15` with `FIELD_BASE` and `FIELD_NEXT` naming the two
checkouts: for each application the baseline's Vu build, the candidate's Vu build and the Rust
reference are built once with the field runner's own `build`, checked on the example, smoke and
work inputs, and timed 15 times on the work input with the runner's own `execute` (so: a pipe,
`/usr/bin/time -l`, the output's digest checked on every trial), the three programs taking turns in
a rotating order. macOS 26.6.2 arm64, rustc 1.85.0. [Raw samples](repeat.json);
[repeat_tables.py](tools/repeat_tables.py) prints these tables from them.

### Retired instructions in millions

| Application | Vu before | Vu after | Change | Rust | Vu before / Rust | Vu after / Rust |
|---|---:|---:|---:|---:|---:|---:|
| arena | 106.83 | 84.98 | -20.4% | 177.21 | 0.603 | 0.480 |
| billiards | 194.79 | 194.24 | -0.3% | 202.75 | 0.961 | 0.958 |
| buildplan | 328.19 | 327.96 | -0.1% | 376.70 | 0.871 | 0.871 |
| classify | 477.21 | 445.54 | -6.6% | 552.00 | 0.865 | 0.807 |
| dispatch | 313.35 | 299.83 | -4.3% | 380.30 | 0.824 | 0.788 |
| edgecache | 103.87 | 74.35 | -28.4% | 191.13 | 0.543 | 0.389 |
| editor | 48.87 | 42.33 | -13.4% | 133.91 | 0.365 | 0.316 |
| inventory | 302.87 | 226.30 | -25.3% | 431.53 | 0.702 | 0.524 |
| motion | 285.65 | 225.19 | -21.2% | 389.96 | 0.733 | 0.577 |
| pack | 181.29 | 155.09 | -14.5% | 290.03 | 0.625 | 0.535 |
| picker | 529.43 | 529.38 | -0.0% | 473.02 | 1.119 | 1.119 |
| segments | 83.80 | 76.73 | -8.4% | 129.38 | 0.648 | 0.593 |
| sheet | 569.28 | 569.55 | +0.0% | 496.96 | 1.146 | 1.146 |
| track | 742.91 | 637.99 | -14.1% | 1114.32 | 0.667 | 0.573 |
| transit | 195.31 | 194.05 | -0.6% | 186.98 | 1.045 | 1.038 |
| **Geometric mean** | | | **-11.0%** | | **0.750** | **0.667** |

### Wall time in ms

| Application | Vu before | Vu after | Change | Rust | Vu before / Rust | Vu after / Rust |
|---|---:|---:|---:|---:|---:|---:|
| arena | 25.19 | 18.65 | -26.0% | 29.04 | 0.867 | 0.642 |
| billiards | 58.63 | 58.65 | +0.0% | 57.58 | 1.018 | 1.019 |
| buildplan | 33.61 | 34.10 | +1.4% | 39.34 | 0.854 | 0.867 |
| classify | 50.79 | 41.76 | -17.8% | 65.21 | 0.779 | 0.640 |
| dispatch | 53.33 | 50.66 | -5.0% | 55.13 | 0.967 | 0.919 |
| edgecache | 31.96 | 24.18 | -24.4% | 37.04 | 0.863 | 0.653 |
| editor | 11.50 | 11.08 | -3.6% | 21.05 | 0.546 | 0.526 |
| inventory | 59.78 | 55.26 | -7.6% | 67.19 | 0.890 | 0.822 |
| motion | 47.02 | 36.35 | -22.7% | 51.95 | 0.905 | 0.700 |
| pack | 40.14 | 38.54 | -4.0% | 61.71 | 0.650 | 0.625 |
| picker | 43.75 | 43.43 | -0.7% | 42.36 | 1.033 | 1.025 |
| segments | 19.43 | 16.26 | -16.3% | 23.32 | 0.833 | 0.697 |
| sheet | 59.88 | 58.39 | -2.5% | 67.35 | 0.889 | 0.867 |
| track | 109.54 | 89.23 | -18.5% | 134.67 | 0.813 | 0.663 |
| transit | 23.25 | 23.32 | +0.3% | 25.77 | 0.902 | 0.905 |
| **Geometric mean** | | | **-10.3%** | | **0.844** | **0.757** |

### Peak RSS in MiB

| Application | Vu before | Vu after | Change | Rust | Vu before / Rust | Vu after / Rust |
|---|---:|---:|---:|---:|---:|---:|
| arena | 9.89 | 9.89 | +0.0% | 12.05 | 0.821 | 0.821 |
| billiards | 1.81 | 1.81 | +0.0% | 1.73 | 1.045 | 1.045 |
| buildplan | 2.19 | 2.20 | +0.7% | 2.33 | 0.940 | 0.946 |
| classify | 13.12 | 13.14 | +0.1% | 13.19 | 0.995 | 0.996 |
| dispatch | 6.33 | 6.33 | +0.0% | 8.41 | 0.753 | 0.753 |
| edgecache | 12.12 | 12.12 | +0.0% | 12.25 | 0.990 | 0.990 |
| editor | 2.45 | 2.44 | -0.6% | 2.33 | 1.054 | 1.047 |
| inventory | 19.56 | 19.56 | +0.0% | 12.84 | 1.523 | 1.523 |
| motion | 19.16 | 19.16 | +0.0% | 19.31 | 0.992 | 0.992 |
| pack | 4.45 | 4.42 | -0.7% | 4.30 | 1.036 | 1.029 |
| picker | 1.89 | 1.89 | +0.0% | 1.84 | 1.025 | 1.025 |
| segments | 4.56 | 4.56 | +0.0% | 4.64 | 0.983 | 0.983 |
| sheet | 1.91 | 1.91 | +0.0% | 2.05 | 0.931 | 0.931 |
| track | 29.08 | 29.08 | +0.0% | 34.64 | 0.839 | 0.839 |
| transit | 2.06 | 2.08 | +0.8% | 2.25 | 0.917 | 0.924 |
| **Geometric mean** | | | **+0.0%** | | **0.978** | **0.978** |


Instruction counts through a pipe depend on how many reads the input arrives in, which depends on
scheduling: the baseline's own medians moved by up to 10% between runs (inventory 272 to 303
million, motion 247 to 286). The candidate's moved by 1% or less (inventory 226.3 and 226.4,
motion 224.3 and 225.2 in two runs), because it no longer follows the writer piece by piece.

### Standard input from a file

Instructions retired with the work input redirected from a file (no pipe, so no pauses and one
early decode per 64 KB read), minimum of 3 runs, millions ([file_instructions.sh](tools/file_instructions.sh),
[raw](file-instructions.txt)). The baseline's own minimum moved by up to 0.9% between sessions
(arena 81.46 to 82.19), so differences under 1% are not findings:

| Application | Before | After | Change |
|---|---:|---:|---:|
| arena | 81.46 | 82.63 | +1.44% |
| billiards | 194.78 | 194.26 | -0.26% |
| buildplan | 326.64 | 327.74 | +0.34% |
| classify | 441.57 | 442.08 | +0.12% |
| dispatch | 296.23 | 296.23 | +0.00% |
| edgecache | 67.05 | 67.39 | +0.51% |
| editor | 40.19 | 40.33 | +0.37% |
| inventory | 206.77 | 206.81 | +0.02% |
| motion | 212.17 | 212.29 | +0.06% |
| pack | 150.54 | 148.93 | -1.07% |
| picker | 529.16 | 529.27 | +0.02% |
| segments | 75.53 | 74.33 | -1.58% |
| sheet | 568.00 | 569.08 | +0.19% |
| track | 612.68 | 612.89 | +0.04% |
| transit | 193.43 | 193.69 | +0.13% |
| **Geometric mean** | | | **+0.02%** |

### Other writers

Arena's work input (2 MB) sent by writers of different piece sizes and speeds, baseline against
candidate, 3 alternating trials each ([writers.py](tools/writers.py)):

```
pieces of        1 bytes,      0 us apart: instructions  3636.72 ->  2951.66 M ( -18.8%)   wall   2822.1 ->   2816.2 ms (  -0.2%)
pieces of       64 bytes,      0 us apart: instructions   137.72 ->    88.63 M ( -35.6%)   wall     59.5 ->     38.0 ms ( -36.1%)
pieces of      512 bytes,      0 us apart: instructions    90.68 ->    82.88 M (  -8.6%)   wall     24.7 ->     17.0 ms ( -30.9%)
pieces of     2048 bytes,      0 us apart: instructions    83.48 ->    82.18 M (  -1.5%)   wall     17.5 ->     15.5 ms ( -11.4%)
pieces of     4096 bytes,      0 us apart: instructions    82.96 ->    82.21 M (  -0.9%)   wall     17.6 ->     15.7 ms ( -11.3%)
pieces of     8192 bytes,      0 us apart: instructions    82.51 ->    82.26 M (  -0.3%)   wall     18.0 ->     15.9 ms ( -11.5%)
pieces of    16384 bytes,      0 us apart: instructions    82.00 ->    82.34 M (  +0.4%)   wall     17.5 ->     15.9 ms (  -8.9%)
pieces of    65536 bytes,      0 us apart: instructions    81.60 ->    82.30 M (  +0.9%)   wall     16.5 ->     15.3 ms (  -6.9%)
pieces of  2056929 bytes,      0 us apart: instructions    81.74 ->    82.57 M (  +1.0%)   wall     17.3 ->     15.9 ms (  -7.9%)
pieces of      512 bytes,     50 us apart: instructions   128.81 ->   118.75 M (  -7.8%)   wall    997.1 ->    790.9 ms ( -20.7%)
pieces of     4096 bytes,    200 us apart: instructions    87.74 ->    88.96 M (  +1.4%)   wall    181.4 ->    178.6 ms (  -1.6%)
pieces of    16384 bytes,   1000 us apart: instructions    83.62 ->    84.72 M (  +1.3%)   wall    199.3 ->    193.7 ms (  -2.8%)
pieces of    65536 bytes,   3000 us apart: instructions    81.85 ->    82.70 M (  +1.0%)   wall    150.4 ->    143.9 ms (  -4.3%)
```

Small pieces sent quickly are where the pauses pay. For pieces of 2 KB and more the instruction
count is within 1.5% either way (the +1% is the early decode, as with a file) and the wall time is
lower. A slow writer costs at most a dozen pauses before they are given up.

## Experiments, kept and dropped

| # | Experiment | Result | Decision |
|---:|---|---|---|
| 1 | Decode 1 to 7 digit tokens 8 bytes at a time without branches ([microbenchmark](tools/swar_microbench.c), never in the compiler) | 46–47 instructions and about 23 cycles a token on every input, against 37–53 instructions and 8.3–21.8 cycles for the scalar loop: slower, the next position depends on the load before it | Drop |
| 2 | Decode integers between reads (hand-edited C, then the compiler) | Wall −3% to −22% on the seven large inputs through a pipe, instructions ±1% | Keep |
| 3 | Start the early decode's buffer at 8 KB and double it | 0.75 MiB of abandoned buffers: peak RSS +3% to +11% | Drop: start at 1 MiB (grows in place), and only after 64 KB of input |
| 4 | Hand the buffer over with inline assignments; inline the decode into the read loop | Loops elsewhere in `main` compiled differently: billiards −2.6%, sheet +1.65% instructions on input they never decode early | Drop: the hand-over and the decode are calls that aren't inlined, the list passed by address (sheet +0.2%) |
| 5 | Append early-decoded words to a list that already has elements | Past 64 MB of words the list can't take them and the text is decoded twice: +52% instructions on a 43 MB input | Drop: the read doesn't decode for a list that has a buffer |
| 6 | `scan.ints` as a read and a loop instead of a list built in one expression | Same output; 4 MB through a pipe 36.9 to 32.0 ms, instructions −3.8% (before the pauses) | Keep |
| 7 | Pause 50 to 200 µs after a read under 4 KB | Instructions −10% to −27%, but wall +2% to +3% on arena, edgecache and track: the 16 KB pipe filled and the writer stalled | Drop |
| 8 | Pause 10 to 100 µs, aiming for reads of 2 to 8 KB; then pause after any read under 8 KB while it gathers at least two pieces | Instructions −7% to −22% and wall −5% to −8% on four applications; the final form is what the tables above measure | Keep |

Two things looked like regressions and were not the change's doing:

- **Code placement.** With equal instruction counts, sheet took 1.6% longer and buildplan 3.3%
  longer on file input, and picker 4.9% less. Shifting the *baseline's own* code by 12 to 116 bytes
  (a padding function before `main`, [placement_pad.py](tools/placement_pad.py)) moved buildplan by
  +0.1% to +5.2%, sheet by +0.8% to +3.5% and picker by +0.1% to +4.1%. In the final tables
  buildplan is +1.4% and sheet −2.5% in wall time at ±0.1% instructions.
- **Load.** In the first alternating repeat buildplan showed +26.6% wall at +0.2% instructions;
  its first 8 trials had all three programs slow, the Rust reference included (60–90 ms against
  43). Alone, 21 trials: +2.1% ([raw](decode-only/repeat-buildplan.json)). In the 9-run protocol
  for the first commit ([before](decode-only/before.json), [after](decode-only/after.json)), pack's
  baseline median was 111 ms against a 40 ms minimum and the Rust references' geometric mean moved
  by −6.7%; that run is kept as raw data, not as a result.

## Tests and attack rounds

`tests/run_stdin_ints.py` (run by `tests/run_cli.sh`) builds eight programs as shipped and with
the early decode starting at the first byte into a 4-element buffer and the pauses from the first
byte, and compares every run's exit code, stdout and stderr with a Python model of the program
(the split on ASCII whitespace, `int`'s rules, its two error messages, the first bad word
winning): 4,420 runs, sizes around 64 KB, words cut by a read, signs, every separator, the limits,
18 and 19 digits, overflow, malformed words, a 200,000-digit word, no final separator, 40 seeded
random texts, each at once, in pieces and from a file; a read that fails; and the reads and pauses
reported for a file, a few bytes, `/dev/null` and a writer 3 ms apart. The model was checked
against the baseline compiler first: every output matched, and the suite failed only on "nothing
was decoded during the read".

- **Rounds 1–2** (the first form): 5 program pairs, 3,800 inputs (19,000 runs), 0 mismatches. A batch of 97
  "mismatches" on large inputs was my harness (buffered and unbuffered writes interleaved), fixed.
- **Round 3**: found the +52% double decode (experiment 5) on a 43 MB input: a cost, not a wrong
  result. The append path was removed.
- **Round 4** (final early decode): 10 programs against the baseline compiler's builds of the same
  sources, 28,500 runs (low thresholds, ASan+UBSan, large inputs) plus 1,194 hand-picked runs:
  0 mismatches. ThreadSanitizer on the two task programs: no reports.
- **Round 5** (with the pauses): 22,200 runs plus the 1,194: 0 mismatches.
- 179 related targeted tests pass; `run_cli.sh` 94 of 95 on macOS (`build --static`, as before);
  `run_scan.sh` 9 of 9; GCC 14 with the gate's warning flags: no new warnings (a program with
  channels has 3 `-Warray-bounds` warnings with the baseline compiler too).
- **Linux** (Ubuntu 24.04 ARM64 in Docker, gcc 13.3, [linux_check.sh](tools/linux_check.sh)): the compiler reaches the same fixed point with gcc (481,366 lines of C); the regression suite passes as shipped, under ASan+UBSan+LeakSanitizer (which macOS on arm64 lacks) and with the pool sanitizer build, 4,420 runs each; `run_scan.sh` 9 of 9; no new GCC warnings; a 2 MB text in 512-byte pieces took 86 reads and 17 pauses, in 4 KB pieces 37 reads and no pause. The 179 related targeted tests pass with the 600-second limit the baseline gate used; with the default 20 seconds one of them (`6731_split_batch_pipeline_lines`, which reads no input) was killed in the container on the loaded host ([log](linux-check.log)).

Not tested: a read error after the early decode has started (only a read that fails at once, on a
directory); the WebAssembly build (no toolchain here; the pause is compiled out there).

## Tradeoffs and what is left

- The end of the input is noticed up to 100 µs later, and a program reading a pipe sleeps instead
  of blocking: a writer of small pieces sees the reader take them in batches.
- The thresholds (4 KB before the first pause, 8 KB, 10–100 µs) were chosen on macOS, where a pipe
  starts at 16 KB. On Linux a pipe holds 64 KB and a sleep is at least about 60 µs; nothing was
  measured there beyond the reads and pauses the check prints.
- Arena retires about 1% more instructions with input from a file or in large pieces (the early
  decode's copy of the fill loop), for less wall time.
- The early decode needs the exact shape: a read, then the loop. A statement between them turns it
  off.
- **Not done**: the handoff's 9-run protocol on the final commit and the full Linux gate
  (`tests/gate.sh`, about 3.8 hours in Docker here). Both are better run in CI, which needs the
  branch pushed; this lineage (the field benchmark and 19 commits) has never been pushed and the
  repository is public, so that is the owner's call.

**Next experiment.** Picker: its neighbor rejection test is 67.7% of its samples and it retires
12% more instructions than Rust; then sheet (+15% against Rust) and transit (+4%), which this
round did not touch. For input, `fs.read` of a pipe and `stdio`'s line reads have the same
piece-by-piece wake-ups and were left alone.

## Reproduce

```
git worktree add --detach ../vu-input-base 8d74cf4d80db99ac78d9ff49df187ac91a81e7d2
(cd ../vu-input-base && compiler/build.sh && python3 bench/field/test_protocol.py)
compiler/build.sh && python3 bench/field/test_protocol.py && python3 tests/run_stdin_ints.py
FIELD_BASE=$PWD/../vu-input-base FIELD_NEXT=$PWD python3 docs/field-v1/input/tools/repeat.py /tmp/repeat.json 15
python3 docs/field-v1/input/tools/repeat_tables.py /tmp/repeat.json
```

The handoff's protocol, one application at a time from each checkout in alternating order, is
[run_all.sh](tools/run_all.sh) RESULTS 9 and [summary.py](tools/summary.py) RESULTS. The other
tools take a scratch folder in `FIELD_WORK` (`in/CASE.work` the fixtures, `diag/` binaries and C).
