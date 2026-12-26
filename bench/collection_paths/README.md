# Collection and checker measurements

These small synthetic programs exercise specific compiler and library changes.
They do not use the field suite or its holdout. The baseline is `490e97917`
with field selectors. It already indexes supported single-field searches.

On macOS, build both compilers with `compiler/build.sh` in their respective
checkouts. Run the following from the new checkout, substituting the path to
the baseline checkout.

```sh
python3 bench/collection_paths/compare.py /path/to/baseline --scale 1
python3 bench/collection_paths/compare.py /path/to/baseline --scale 10
python3 bench/collection_paths/check.py
```

## Compiled programs

Apple M1 Max, macOS 26.6.2. Both checkouts use default optimized builds.
One warmup per executable precedes nine timed pairs in alternating order.
Every output must equal the baseline warmup. The tables give medians, baseline
then candidate. Instructions and peak RSS come from macOS `/usr/bin/time -l`.
Elapsed time includes process and measurement startup, so small differences
on short runs can be noise. Raw samples are in [scale1.json](scale1.json) and
[scale10.json](scale10.json).

| Case | Scale | Million instructions | Wall ms | Speedup | Peak RSS MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| join | 1 | 2,197.62 → 46.37 | 48.39 → 15.16 | 3.19× | 4.73 → 7.21 |
| layout | 1 | 587.69 → 588.87 | 151.23 → 52.31 | 2.89× | 40.86 → 41.75 |
| reduction | 1 | 883.64 → 883.26 | 73.92 → 76.40 | 0.97× | 41.21 → 41.21 |
| rank | 1 | 44.90 → 43.12 | 9.24 → 9.21 | 1.00× | 16.43 → 14.52 |
| join | 10 | 21,819.18 → 83.35 | 356.63 → 13.82 | 25.81× | 4.75 → 7.24 |
| layout | 10 | 5,456.21 → 5,454.44 | 1,232.95 → 719.96 | 1.71× | 40.86 → 41.75 |
| reduction | 10 | 5,101.36 → 5,091.68 | 391.90 → 352.02 | 1.11× | 41.21 → 41.22 |
| rank | 10 | 383.79 → 375.95 | 40.58 → 37.79 | 1.07× | 254.95 → 243.78 |

- **Join** runs 3,000 or 30,000 two-field queries against 120,000 rows.
  Both compilers get the same source. Building the index costs about 2.5 MB.
  First matches and duplicates retain their original order.
- **Layout** reads two of twelve integers in each of 400,000 rows for 150
  or 1,500 passes. The loop carries a value from one row to the next.
  Splitting out the two fields reads fewer bytes with similar instruction counts.
- **Reduction** changes the loop to permit parallel addition and subtraction.
  This is a control for losing parallelism. Both builds retained the original
  layout. Wall time moved in opposite directions at the two sizes, with little
  change in instructions. There is no clear speedup here.
- **Rank** selects ten stores from 500,000 or 5 million sales. This case
  compares two APIs. [rank_base.vu](rank_base.vu) materializes a filtered
  list and calls `sum_by` and `top_k`. [rank.vu](rank.vu) uses `top_sums`.
  The new call avoids the filtered list and sorting every group, but still
  stores one total per distinct accepted key.

## Checking edits

[check.py](check.py) changes the body of one of 5,000 small functions on
disk, alternating the order of ordinary `vu check` and a `vu check --server`
request on the same new compiler. Both see each edit once. After warming
each once, nine edits took a median of 33.05 ms for a separate command and
23.67 ms in a session (1.40×). File writes and starting the server are
excluded. Worker launch, reading the program and waiting for a reply are
included. Every reply reported 4,999 reused function bodies. The server still
starts an isolated worker for each request. These numbers measure latency
for this edit pattern only. See [check.json](check.json).
