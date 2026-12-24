# Field CPU profiles

I profiled the 15 frozen development programs at `f452710d9` on an M1 Max.
All 607 profiled runs matched the expected output. The profiles contain 7,485
CPU samples. No holdout was opened. The [default performance comparison](../collections/README.md)
uses uninstrumented builds.

## Where the samples landed

Vu's sampling profiler records the most recent source location in each stack
frame. Each percentage below counts samples in the innermost frame and uses
all samples for that program as the denominator. The links open the two
most frequent lines. A sample can include work in a runtime helper, an
inlined operation or adjacent loop control. It cannot distinguish the two
reads in a condition. Profiling can also change the code the C compiler
generates. Treat these as leads for experiments.

| Program | Samples | Leading line | Second line | Leading source |
| --- | ---: | --- | --- | --- |
| arena | 504 | [4](../../../bench/field/cases/arena/app.vu#L4) 47.6% | [2](../../../bench/field/cases/arena/app.vu#L2) 35.7% | `for s in text.split(): a.push(int(s)?)` |
| billiards | 518 | [34](../../../bench/field/cases/billiards/app.vu#L34) 36.7% | [33](../../../bench/field/cases/billiards/app.vu#L33) 30.3% | `if j <= i: continue` |
| buildplan | 510 | [26](../../../bench/field/cases/buildplan/app.vu#L26) 47.5% | [27](../../../bench/field/cases/buildplan/app.vu#L27) 17.5% | `finish[j] = max(finish[j], done + a[2 + j])` |
| classify | 510 | [2](../../../bench/field/cases/classify/app.vu#L2) 26.9% | [4](../../../bench/field/cases/classify/app.vu#L4) 26.9% | `let text = os.read_stdin()?` |
| dispatch | 501 | [23](../../../bench/field/cases/dispatch/app.vu#L23) 42.1% | [2](../../../bench/field/cases/dispatch/app.vu#L2) 17.4% | `if ready >= best: continue` |
| edgecache | 503 | [15](../../../bench/field/cases/edgecache/app.vu#L15) 48.9% | [17](../../../bench/field/cases/edgecache/app.vu#L17) 40.4% | `let text = os.read_stdin()?` |
| editor | 371 | [8](../../../bench/field/cases/editor/app.vu#L8) 32.3% | [16](../../../bench/field/cases/editor/app.vu#L16) 30.5% | `let text = os.read_stdin()?` |
| inventory | 504 | [16](../../../bench/field/cases/inventory/app.vu#L16) 53.6% | [6](../../../bench/field/cases/inventory/app.vu#L6) 32.9% | `if dir not in dirs: dirs[dir] = Entry(dir, 0, 0)` |
| motion | 505 | [2](../../../bench/field/cases/motion/app.vu#L2) 57.0% | [4](../../../bench/field/cases/motion/app.vu#L4) 23.8% | `let text = os.read_stdin()?` |
| pack | 519 | [10](../../../bench/field/cases/pack/app.vu#L10) 31.0% | [15](../../../bench/field/cases/pack/app.vu#L15) 26.6% | `if k in dict: code = dict[k]` |
| picker | 511 | [26](../../../bench/field/cases/picker/app.vu#L26) 67.7% | [24](../../../bench/field/cases/picker/app.vu#L24) 13.7% | `if a[2 + next] != 0 or seen[next] == rev: continue` |
| segments | 501 | [2](../../../bench/field/cases/segments/app.vu#L2) 37.1% | [4](../../../bench/field/cases/segments/app.vu#L4) 20.6% | `let text = os.read_stdin()?` |
| sheet | 513 | [21](../../../bench/field/cases/sheet/app.vu#L21) 41.9% | [28](../../../bench/field/cases/sheet/app.vu#L28) 16.2% | `if dirty[l] != i + 1 and dirty[h] != i + 1: continue` |
| track | 513 | [2](../../../bench/field/cases/track/app.vu#L2) 40.7% | [4](../../../bench/field/cases/track/app.vu#L4) 23.4% | `let text = os.read_stdin()?` |
| transit | 502 | [20](../../../bench/field/cases/transit/app.vu#L20) 44.0% | [18](../../../bench/field/cases/transit/app.vu#L18) 22.7% | `if eta[u] < 0 or eta[u] > t: continue` |

The rejection tests in picker, sheet and transit all read lists through
indices drawn from other data. In picker, the test on line 26 alone received
346 of 511 samples. The generated C checks the addition and index into the
grid, then conditionally reads the visited list. In specialized copies of
the loop, `vu_ngetk` also handles changes to the list's element width.

There is a separate opportunity in input processing. The combined samples
on `read_stdin()` and the integer conversion loop account for more than
half of the profile in arena, classify, edgecache, motion, segments and
track. Those lines include input transfer, tokenization and list growth.
Measure them separately before attributing the cost to the parser.
Inventory's most frequent line tests directory membership and inserts
missing entries. CPU samples alone do not explain its peak RSS.

## Diagnostic comparisons

These experiments use the field runner's input and output verification,
timing wrapper and macOS counters, separately from official default builds.
Each configuration passed the example, smoke and work inputs before timing.
Each of two batches used 24 timed work runs per configuration. The order
was shuffled in pairs, reversing it for the second run of each pair.
The table shows medians. Each pair of columns compares the same batch.

- **Default** uses an unmodified optimized build.
- **Wide** disables variable-width integer lists. This changes cache
  footprint, allocation, code generation and width checks together.
- **No gather** sets the minimum byte count for indexed prefetch to
  `UINT64_MAX`. **Both** combines this with wide lists. These are diagnostic
  controls only. The actual picker arrays have 3,800 elements, far below
  the usual 4 MiB threshold. Removing this code can still affect layout.
  An initial experiment using `VU_PF=0` produced identical picker machine
  code, so I discarded that comparison. With the gather control,
  `otool -tv` showed zero `prfm` instructions versus 14 in the default build.

| Program | Build | ms A | ms B | M instructions A | M instructions B | Peak MB A | Peak MB B |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| picker | Default | 45.58 | 45.09 | 529.88 | 529.80 | 2.00 | 2.00 |
| picker | Wide | 46.85 | 46.71 | 502.67 | 502.55 | 1.95 | 1.93 |
| picker | No gather | 45.48 | 45.37 | 522.61 | 522.60 | 1.97 | 2.00 |
| picker | Both | 45.71 | 45.07 | 502.48 | 502.33 | 1.98 | 1.95 |
| sheet | Default | 60.88 | 59.11 | 569.58 | 569.36 | 1.98 | 1.99 |
| sheet | Wide | 60.30 | 58.59 | 560.89 | 560.84 | 2.02 | 2.02 |
| transit | Default | 24.82 | 23.08 | 194.99 | 195.07 | 2.16 | 2.16 |
| transit | Wide | 24.37 | 23.62 | 180.65 | 180.59 | 2.16 | 2.16 |

## Decision

Keep current defaults. Wide lists reduced retired instructions in picker by
5.1% but increased elapsed time by 2.8% and 3.6%. In sheet they saved about
0.9% elapsed time in each batch. In transit they saved about 7.4% of
instructions while elapsed time moved in opposite directions. Removing
gather prefetch alone in picker changed elapsed time by −0.2% and +0.6%.

For picker, the next experiment should keep compact storage and specialize
the inner loop for the current visited-list width. Check whether the width
can be proved stable for an entire traversal given that the stored revision
is invariant. Preserve the first widening store, short circuiting and all
bounds and overflow diagnostics. For a broader opportunity, profile the
read and parse stages separately across the six input-heavy programs.

## Reproduce

From the repository root with Python 3.12 on macOS, use a compiler built
from the matching seed. Each script writes its results to the supplied path.

```sh
p=docs/field-v1/profiles
python3 "$p/profile_field.py" /tmp/profile.json
python3 "$p/isolate.py" /tmp/isolate.json 71
python3 "$p/isolate.py" /tmp/repeat.json 99
```

The [profile counts](profile.json) pool samples across fresh processes
until 500 samples or 100 runs per application, whichever comes first.
Editor reached 100 runs with 371 samples. [Batch A](isolate.json) and
[batch B](repeat.json) contain the raw diagnostic measurements.
