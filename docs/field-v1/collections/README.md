# Field results after the collection and checker changes

The **15 development programs showed no meaningful speedup**. The geometric
mean of Vu's per-program median wall times fell 0.05%, retired instructions
rose 0.11% and peak RSS fell 0.13%. The unchanged Rust references moved
+0.36%, +0.21% and +0.38% respectively. Vu took 84.2% of Rust's time
and used 74.9% of its instructions and 97.4% of its peak RSS after the changes.

For each program, a separate pair of default builds from the same source
path produced **identical machine code** in the Mach-O text section. The
compiler's `check --checks` reports also matched. No program triggered the
composite index or the new wide-row layout decision. None calls
`data.top_sums`. The persistent checker affects editing only. The
[collection examples](../../../bench/collection_paths/README.md)
exercise different code and should be reported separately.

## Method

The baseline was `aaf3e71792e66098ece62dbce72ff711920f99ce` and the candidate
was `33a8e559f23b013866c87c53573633efee3584ca`. Both reached a compiler
fixed point. The same M1 Max on macOS 26.6.2 ran the unmodified
`python3 bench/field/run.py bench --runs 9 --case NAME --output FILE` for
each case and checkout. Checkout order alternated by case. The runner
alternated Vu and Rust within each run and validated every result.
All 15 passed. The holdout was not used. The [baseline](before.json) and
[candidate](after.json) retain all raw trials, combined by case across
the individual output files. For the separate code comparison, both
compilers built the same absolute input path into the same executable
path in turn. [Text hashes](text.tsv) are SHA-256 of `otool -t` output
after the two heading lines. Timings include launch, pipes and the macOS
measurement wrapper. Small differences with identical code can reflect
scheduling and other host activity.

## Per-program Vu medians

Changes are relative to the baseline. Lower is better for all three metrics.

| Program | Wall ms | Retired instructions | Peak RSS MB |
| --- | ---: | ---: | ---: |
| arena | 25.40 → 26.10 (+2.77%) | 105,832,505 → 104,150,065 (-1.59%) | 10.37 → 10.39 (+0.16%) |
| billiards | 60.79 → 60.78 (-0.01%) | 195,223,828 → 195,284,377 (+0.03%) | 1.88 → 1.90 (+0.87%) |
| buildplan | 34.71 → 34.72 (+0.02%) | 328,485,910 → 328,303,582 (-0.06%) | 2.29 → 2.29 (+0.00%) |
| classify | 52.78 → 52.64 (-0.27%) | 474,722,795 → 475,498,903 (+0.16%) | 13.98 → 14.01 (+0.23%) |
| dispatch | 55.72 → 55.29 (-0.78%) | 313,263,073 → 314,314,056 (+0.34%) | 6.65 → 6.64 (-0.25%) |
| edgecache | 32.09 → 32.21 (+0.37%) | 103,614,473 → 105,102,081 (+1.44%) | 12.73 → 12.71 (-0.13%) |
| editor | 12.50 → 12.71 (+1.73%) | 49,360,798 → 49,144,867 (-0.44%) | 2.57 → 2.57 (+0.00%) |
| inventory | 60.05 → 59.50 (-0.91%) | 272,782,404 → 274,318,968 (+0.56%) | 20.81 → 20.79 (-0.08%) |
| motion | 44.35 → 43.21 (-2.57%) | 265,019,056 → 262,765,416 (-0.85%) | 20.17 → 20.07 (-0.49%) |
| pack | 40.16 → 39.40 (-1.88%) | 172,210,643 → 173,110,198 (+0.52%) | 4.93 → 4.96 (+0.66%) |
| picker | 43.33 → 43.32 (-0.03%) | 529,836,737 → 529,726,789 (-0.02%) | 2.00 → 1.97 (-1.64%) |
| segments | 16.61 → 16.67 (+0.34%) | 86,175,184 → 86,933,119 (+0.88%) | 4.80 → 4.78 (-0.34%) |
| sheet | 57.30 → 57.32 (+0.03%) | 569,633,968 → 569,588,686 (-0.01%) | 2.00 → 1.98 (-0.82%) |
| track | 105.01 → 105.42 (+0.39%) | 711,477,121 → 716,740,793 (+0.74%) | 30.23 → 30.21 (-0.05%) |
| transit | 22.43 → 22.48 (+0.21%) | 195,079,496 → 195,155,682 (+0.04%) | 2.16 → 2.16 (+0.00%) |
