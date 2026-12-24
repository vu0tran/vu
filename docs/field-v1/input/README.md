# Field input round: reading standard input

Two runtime changes to `os.read_stdin()` survived, and what they are worth depends on the
platform, because the gain is in how piped input arrives and not in computing:

- **macOS**, where the field runner's writer (Python's `subprocess`) sends 512 bytes at a time into
  a 16 KB pipe: across the 15 development applications Vu retires **8.2% fewer instructions**
  (10 improve by 5% to 26%, 5 don't move), measured on a loaded machine; 11.0% in an earlier
  form on the same machine when it was calmer. On a hosted macOS runner (3 virtual CPUs, no
  instruction counts): **wall time −8.4%**, CPU time −3.7%, no application more than 4.7% slower.
  Wall time on the Mac itself went the same way in every run, but none was on a quiet machine.
- **Linux**, where the same writer sends 4 KB at a time into a 64 KB pipe: close to nothing.
  On hosted runners, wall time −1.0% (x86-64) and −3.0% (ARM64), CPU time −0.7% on both,
  instructions −0.0% and −0.4%. No application is slower beyond what repeats of the same build show.
- With standard input from a file, nothing changes on either (macOS: +0.07% instructions).

No evidence here supports a 10× suite-wide gain; this round is a few percent where the input
arrives in small pieces.

Baseline `8d74cf4d80db99ac78d9ff49df187ac91a81e7d2`. The branch is `codex/field-input`; the
measured final code is its input commits without main merged in (`d63c633fa`, branch
`bench-field-final`), since the baseline predates 55 commits of main. The branch's two commits
after it change a test's retries and silence two compiler warnings, not what the runtime does. Peak RSS is unchanged
everywhere. The five holdouts were not opened and `evaluate.py` was not run.

## Results

Change against the baseline, medians of 15 alternating trials with every output checked. macOS: an
Apple M1 Max at load average 52 to 112 from other work ([raw](mac/final.json),
`tools/repeat.py`). Linux: GitHub's hosted runners, 4 CPUs, gcc 13.3, rustc 1.100.1
([x86-64](ci/6-final-x86_64.json), [ARM64](ci/6-final-aarch64.json), `tools/ci_repeat.py`,
workflow `bench-field`). The last two rows are Vu against the Rust references.

| Application | macOS instructions | x86-64 instructions | x86-64 CPU | x86-64 wall | ARM64 instructions | ARM64 CPU | ARM64 wall |
|---|---:|---:|---:|---:|---:|---:|---:|
| arena | -13.4% | +1.1% | -0.1% | +0.4% | -0.8% | +1.8% | -3.0% |
| billiards | -0.2% | -0.0% | -2.7% | -2.8% | -0.0% | -0.1% | -0.1% |
| buildplan | -0.0% | -1.8% | +2.8% | +2.6% | +0.0% | +0.4% | +0.2% |
| classify | -5.4% | +0.3% | +0.6% | -0.2% | -0.3% | -1.1% | -4.0% |
| dispatch | -5.0% | -0.2% | +1.8% | +1.4% | -0.3% | -0.7% | -2.0% |
| edgecache | -26.0% | -0.0% | +2.1% | -0.3% | -3.0% | +0.7% | -8.8% |
| editor | -13.3% | -0.0% | -6.8% | -4.3% | -0.2% | -2.0% | -3.2% |
| inventory | -13.3% | -0.1% | -0.3% | -0.0% | -0.1% | -3.6% | -3.2% |
| motion | -7.2% | +0.4% | -4.2% | -8.9% | -0.9% | -1.8% | -10.5% |
| pack | -13.1% | +0.0% | -0.5% | -0.8% | +0.1% | +0.1% | -0.9% |
| picker | -0.0% | -0.0% | -1.8% | -1.7% | +0.0% | +1.7% | +1.8% |
| segments | -14.5% | -0.0% | +1.4% | +2.6% | +0.0% | +0.1% | +1.6% |
| sheet | -0.1% | -0.0% | +0.0% | +0.0% | -0.0% | +1.5% | +1.4% |
| track | -6.2% | +0.1% | -3.1% | -3.9% | -0.5% | -0.5% | -6.7% |
| transit | -0.6% | -0.0% | +0.7% | +0.8% | -0.0% | -7.1% | -6.9% |
| **Geometric mean** | **-8.2%** | **-0.0%** | **-0.7%** | **-1.0%** | **-0.4%** | **-0.7%** | **-3.0%** |
| Vu / Rust, before | 0.751 | 0.737 | 0.784 | 0.788 | 0.789 | 0.803 | 0.816 |
| Vu / Rust, after | 0.689 | 0.737 | 0.779 | 0.780 | 0.786 | 0.797 | 0.791 |

Reading it:

- Instruction counts through a pipe depend on how many reads the input arrives in, so on how busy
  the machine is: the starved reader of a loaded machine finds several pieces waiting by itself.
  Inventory's and motion's baselines retired 13% fewer instructions at load 100 than at load 8, and
  the measured gain shrank with it: −11.0% at load 8 (the first form, [raw](mac/first-form.json)), −8.2%
  here. The 4% to 10% differences in wall time on this page that come with equal instruction counts
  (buildplan, transit) are the kind that moving the baseline's own code by a few bytes produces
  (below).
- On Linux the instructions hardly move because there was little to save: the baseline blocked in
  a read 30 to 930 times an application there, against 640 to 6,700 on the hosted macOS runner. What the early
  decode still buys is wall time in the applications with the largest inputs (motion −9% and −11%,
  track −4% and −7%, edgecache −9% on ARM64).
- Hosted x86-64 runners are two kinds of machine (an AMD one that counts no instructions and an
  Intel one that does), and gcc compiles for the machine it runs on: compare within a run.

### The hosted macOS runner

Two runs reached a macOS runner (3 virtual CPUs, no instruction counts; four other attempts got
no runner, "capacity constraints"). Medians of 15 alternating trials, change against the baseline:

| | Before the full-pipe rule ([raw](ci/5-before-full-rule-macos.json)) | Final code ([raw](ci/6-final-macos.json)) |
|---|---:|---:|
| Wall time, geometric mean | −3.3% | **−8.4%** |
| CPU time | −13.8% | −3.7% |
| System time | −40.1% | −14.4% |
| Voluntary context switches | −96.8% | −62.7% |
| inventory, wall | +17.4% | −6.0% |
| pack, wall | +14.5% | −3.0% |
| track, wall | +10.5% | −14.2% |
| segments, wall | +9.2% | +0.2% |
| arena, classify, motion, edgecache, wall | −16%, −24%, +1%, −32% | −33%, −21%, −20%, −17% |
| Slowest application | inventory +17.4% | buildplan +4.7% |
| Vu / Rust, wall | 0.805 to 0.778 | 0.809 to 0.740 |

A sleep lasts much longer than asked on that machine: the 16 KB pipe filled during each pause and
the writer waited, so the pauses saved CPU time and cost wall time. With the full-pipe rule the
reader stops pausing there within a few reads (inventory's context switches are the baseline's to
5%), and what is left is the early decode's gain. One run each: the direction of the four
applications is the evidence, not the second decimal. On the M1 Max the rule leaves the pauses on
while they work and ends them when sleeps overshoot (at load 120, partway through the input in 4
of 9 runs).

### Standard input from a file

Instructions retired on the M1 Max with the work input redirected from a file, minimum of 3 runs
([raw](mac/final-file-instructions.txt), `tools/file_instructions.sh`): geometric mean +0.07%,
every application within 1.3% except edgecache (+2.7%, the by-value hand-over; +0.2% to +1.8% in
the first form's runs). The baseline's own minimum moved by up to 0.9% between sessions.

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

1. **Integers decoded while the input arrives** (`vu_os_read_stdin_ints`, `vu_sints_take` in
   `compiler/rt/runtime.c`; `sints_shape` in `compiler/c4_stmt.vu`). `let text = os.read_stdin()?`
   followed by `for w in text.split(): xs.push(int(w)?)` (an empty list's `let` may stand between
   them) converts the complete words between the reads. The loop's empty list takes that buffer and
   reads on from where the early decode stopped, so an unusual word, a missing final separator and
   every error are still the loop's own. It starts once 64 KB are in, with a 1 MiB buffer that grows
   in place. Only for a list of 8-byte elements: arena, billiards, buildplan, classify, dispatch,
   edgecache, motion, picker and track. `scan.ints` in the standard library is written in this
   shape. A list the compiler keeps narrow (segments, sheet, transit) takes nothing and its C is
   the baseline's but for a comment.
2. **Pauses between small reads of a pipe, on macOS** (`vu_rnap_after`). After a read of less than
   8 KB from a pipe or socket, the reader sleeps 10 to 100 microseconds before the next read, so
   several pieces are waiting. The pause is halved after a read of 8 KB or more, doubled after one
   that gathered less than two pieces, and given up for the rest of the input after 8 of those in a
   row at 100 µs (a slow writer) or after 4 pauses in a row that came back to 16 KB or more (a full
   pipe: the writer waited). Nothing pauses before 4 KB are in, for a file, a terminal or
   `/dev/null`, or on any other system. Arena's 2 MB went from about 4,000 reads to about 300.

Emitted C for edgecache (each application's C was checked for the decoding read and the take):

```c
vu_sints _t1 = {0}; (void)_t1;
R_Str _t3 = ({ R_Str _t2 = {0}; _t2.bad = !vu_os_read_stdin_ints((VU_RLON_L_Int) ? NULL : &_t1, v_os, &_t2.val, &_t2.err); _t2; });
int64_t _t7 = 0; VU_SINTS_TAKE(_t1, v_a, VU_RLON_L_Int, _t7);
if (!v_a.cap) VU_PRESIZE_L_Int(v_a, vu_word_hint(&(v_text), VU_L(17)));
int64_t _t6 = vu_fill_words_from(&(v_text), _t7, v_a.data, &v_a.len, v_a.cap);
```

## What CI changed

The first candidate (`9b6bf79da`: pauses everywhere, the buffer handed over through the list's
address, narrow lists included) passed the full Linux gate and looked like −11% instructions and
−10% wall on the Mac. Running the 15 applications on hosted runners found three things the Mac had
not shown, each fixed and measured again:

| Found on | What | Evidence | Fix |
|---|---|---|---|
| Linux x86-64 | transit ran 6.8% more instructions and 6% to 8% more CPU time; buildplan took 5.6% and 8.0% more CPU time at the same instruction count, on both kinds of runner; sheet ran 6.0% more instructions on one kind and 7.1% fewer on the other | [run 1](ci/1-first-form-x86_64.json), [run 2](ci/2-first-form-x86_64.json) | The hand-over: five forms measured side by side ([x86-64](ci/3-forms-x86_64.json), [ARM64](ci/3-forms-aarch64.json)). An 8-byte list's fields are now passed and returned by value, so its address never leaves the function. For a narrow list no form was clean (transit +6.8% by address, +20% and +47% by value; clang ran sheet 1.7% more by value): it takes nothing |
| Linux, both | With the pauses, the applications that only read took longer in every run: inventory +4% to +10% wall, pack +2% to +7%, segments up to +6%, for about 1% fewer instructions | The candidate beside itself with the pauses out of reach ([x86-64](ci/4-pauses-x86_64.json), [ARM64](ci/4-pauses-aarch64.json)): wall −2.8% and −3.6% without them, −1.8% and −1.7% with | Pauses only on macOS |
| macOS runner | CPU time −13.8%, but inventory, pack, track and segments 9% to 17% longer | [raw](ci/5-before-full-rule-macos.json) | The full-pipe rule: wall −8.4% there afterwards, those four −6%, −3%, −14% and +0.2% ([raw](ci/6-final-macos.json)) |

After the fixes, on Linux: transit and sheet retire the baseline's instructions to 0.0%, and
buildplan's CPU time is +2.8% on x86-64 with 1.8% fewer instructions, +0.4% on ARM64.

## Experiments, kept and dropped

| # | Experiment | Result | Decision |
|---:|---|---|---|
| 1 | Decode 1 to 7 digit tokens 8 bytes at a time without branches ([microbenchmark](tools/swar_microbench.c), never in the compiler) | 46–47 instructions and about 23 cycles a token on every input, against 37–53 instructions and 8.3–21.8 cycles for the scalar loop: slower, the next position depends on the load before it | Drop |
| 2 | Decode integers between reads | macOS, alone: wall −3% to −22% on the seven large inputs, instructions ±1% ([raw](mac/decode-only/)). Linux, alone: wall −2.8% and −3.6% | Keep |
| 3 | Start the early decode's buffer at 8 KB and double it | 0.75 MiB of abandoned buffers: peak RSS +3% to +11% | Drop: start at 1 MiB (grows in place), and only after 64 KB of input |
| 4 | Hand the buffer over with inline assignments; inline the decode into the read loop | Loops elsewhere in `main` compiled differently: billiards −2.6%, sheet +1.65% instructions on input they never decode early | Drop |
| 5 | Hand it over through the list's address, in a call that isn't inlined | Clean with clang; with gcc on x86-64 the list lived in memory afterwards (table above) | Drop, after CI |
| 6 | Append early-decoded words to a list that already has elements | Past 64 MB of words the list can't take them and the text is decoded twice: +52% instructions on a 43 MB input | Drop: the read doesn't decode for a list that has a buffer |
| 7 | Early decode for a list kept narrow | segments −6% wall on macOS; but every hand-over changed how gcc compiled the list's other loops on x86-64 | Drop, after CI |
| 8 | `scan.ints` as a read and a loop instead of a list built in one expression | Same output; 4 MB through a pipe 36.9 to 32.0 ms, instructions −3.8% (before the pauses) | Keep |
| 9 | Pause 50 to 200 µs after a read under 4 KB | Instructions −10% to −27%, but wall +2% to +3% on arena, edgecache and track: the 16 KB pipe filled and the writer stalled | Drop |
| 10 | Pause 10 to 100 µs after a read under 8 KB while it gathers at least two pieces | macOS: instructions −7% to −26% on eleven applications. Linux: slower (table above) | Keep, on macOS only, with the full-pipe rule |

Two things looked like regressions on the Mac and were not the change's doing:

- **Code placement.** With equal instruction counts, sheet took 1.6% longer and buildplan 3.3%
  longer on file input, and picker 4.9% less. Shifting the *baseline's own* code by 12 to 116 bytes
  (a padding function before `main`, [placement_pad.py](tools/placement_pad.py)) moved buildplan by
  +0.1% to +5.2%, sheet by +0.8% to +3.5% and picker by +0.1% to +4.1%.
- **Load.** In the first form's 9-run protocol ([before](mac/decode-only/before.json),
  [after](mac/decode-only/after.json)) pack's baseline median was 111 ms against a 40 ms minimum and
  the Rust references' geometric mean moved by −6.7%; that run is kept as raw data, not as a result.

## Tests and attack rounds

`tests/run_stdin_ints.py` (run by `tests/run_cli.sh`) builds eight programs as shipped and with
the early decode starting at the first byte into a 4-element buffer and the pauses on from the
first byte, and compares every run's exit code, stdout and stderr with a Python model of the
program (the split on ASCII whitespace, `int`'s rules, its two error messages, the first bad word
winning): 4,422 runs, sizes around 64 KB, words cut by a read, signs, every separator, the limits,
18 and 19 digits, overflow, malformed words, a 200,000-digit word, no final separator, 40 seeded
random texts, each at once, in pieces and from a file; a read that fails; that the two narrow-list
programs' reads decode nothing; and how the pauses went for a file, a few bytes, `/dev/null`, a
writer 3 ms apart (given up), a pipe that fills during every pause (given up within 4), and, as
shipped off macOS, none at all. The model was checked against the baseline compiler first: every
output matched.

- **Rounds 1–2** (the first form): 5 program pairs, 3,800 inputs (19,000 runs), 0 mismatches. A
  batch of 97 "mismatches" on large inputs was my harness (buffered and unbuffered writes
  interleaved), fixed.
- **Round 3**: found the +52% double decode (experiment 6): a cost, not a wrong result.
- **Rounds 4–5**: 10 programs against the baseline compiler's builds of the same sources, 50,700
  runs (low thresholds, ASan+UBSan, large inputs) plus 2,388 hand-picked: 0 mismatches.
  ThreadSanitizer on the two task programs: no reports.
- **Round 6** (the by-value hand-over): 5,500 runs plus 1,194 hand-picked: 0 mismatches.
- **CI, the first form** (`cf3963421`): the full Linux gate passed, all 16 parts. `ci` failed in
  one macOS job, `split3`, on three programs that call C (`ffi/102`, `106`, `115`), which fails the
  same way on main's own last two runs.
- **CI, the full-pipe rule**: the gate failed in the differential suite's audit of the C, on every
  program: a warning of mine (`vu_rnap`'s initializer lacked the new field; an `if` with an empty
  body beside it). Fixed; the outputs were identical across builds and every other suite passed.
- **Linux in Docker**, the code before the full-pipe rule (Ubuntu 24.04 ARM64, gcc 13.3,
  [log](linux-check.log)): the same fixed point; the regression suite as shipped, under ASan+UBSan+LeakSanitizer (which macOS on
  arm64 lacks) and with the pool sanitizer build, 4,421 runs each, 0 failed; `run_scan.sh` 9 of 9;
  no new GCC warnings (a program with channels has 3 `-Warray-bounds` warnings with the baseline
  compiler too).
- One of the checks of how the pauses went failed once in six runs at load average 100; those
  checks now get three tries (the output must be right on every try).

Not tested: a read error after the early decode has started (only a read that fails at once, on a
directory); the WebAssembly build (no toolchain here; the pauses are compiled out there).

## Tradeoffs and what is left

- On macOS the end of the input is noticed up to 100 µs later, and a program reading a pipe sleeps
  instead of blocking: a writer of small pieces sees the reader take them in batches.
- The pauses' wall-time effect on macOS rests on runs on a loaded M1 Max (better in every one) and
  one run on a hosted runner, where the rule turns them off. If a quiet-machine run of the
  handoff's 9-run protocol shows no wall gain from them, the pauses should go and the early decode
  stay: that is what Linux runs today.
- The early decode needs the exact shape (a read, then the loop) and an 8-byte list. A statement
  between them turns it off. Edgecache retires 2.7% more instructions with input from a file.
- buildplan on x86-64: +2.8% CPU time with 1.8% fewer instructions in the final run. Its time moved
  by up to 5% on the Mac from padding alone.
- **Not done**: the handoff's 9-run protocol on a quiet machine, and any measurement of the five
  holdouts.

**Next experiment.** Picker: its neighbor rejection test is 67.7% of its samples and it retires
12% (macOS) to 20% (Linux ARM64) more instructions than Rust; then sheet (+15% and +19%), which this round left exactly
as it was. For input, `fs.read` of a pipe and `stdio`'s line reads have the same piece-by-piece
wake-ups on macOS and were left alone.

## Reproduce

```
git worktree add --detach ../vu-input-base 8d74cf4d80db99ac78d9ff49df187ac91a81e7d2
(cd ../vu-input-base && compiler/build.sh && python3 bench/field/test_protocol.py)
compiler/build.sh && python3 bench/field/test_protocol.py && python3 tests/run_stdin_ints.py
FIELD_BASE=$PWD/../vu-input-base FIELD_NEXT=$PWD python3 docs/field-v1/input/tools/ci_repeat.py /tmp/field.json 15
```

On CI: Actions, `bench-field`, Run workflow (or a push to a `bench-field-*` branch); the tables are
in each job's summary and the raw samples in its artifact. `tools/ci_table.py` and
`tools/ci_variants.py` print the files in [ci/](ci/). `FIELD_VARIANTS` puts more builds of the
candidate (words for `VU_CDEFS`) in the same rotation, which is how the forms and the pauses were
compared. The handoff's protocol, one application at a time from each checkout in alternating
order, is [run_all.sh](tools/run_all.sh) and [summary.py](tools/summary.py). The other tools take a
scratch folder in `FIELD_WORK` (`in/CASE.work` the fixtures, `diag/` binaries and C).
