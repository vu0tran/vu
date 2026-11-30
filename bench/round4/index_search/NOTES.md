# Searches of a list a loop doesn't change, through an index (lix_loop)

`x in xs`, a hand-written search (`for j in 0..xs.len: if xs[j] == x: ...; break`, or
`for v in xs: if v == x: ...`) and a call of a search function (`fn index_of(xs, x)` written that
way) inside a loop that doesn't change `xs` scan the list each time: n searches of an m-element
list cost n*m. The compiler (lix_loop and the functions after it in compiler/c4_stmt.vu; the runtime is
`vu_lix_*` in compiler/rt/runtime.c) gives such a loop a `vu_lix` for each list it searches: the
searches scan as before and count the elements they looked at, and once that count passes 24 times
the list's length (6 times for Strs), the list's positions go into a hash table that the loop's
later searches look in. The table is freed when the loop ends. Lists shorter than 48 (12 Strs) never
get one, and their loop is the C compiler's as before: the loop is in two copies, chosen when it
starts.

Programs (each has a Rust and a Go twin written the way a Rust or Go programmer would):

| program | what | Rust twin | Go twin |
|---|---|---|---|
| in_int | `if k in xs` (100,000 Ints, 100,000 searches) | `xs.contains(&k)` | `slices.Contains` |
| find_str | a first-position search loop over Strs (50,000 x 50,000) | `iter().position` | `slices.Index` |
| fn_str | the same search in `fn index_of` | (find_str's) | (find_str's) |
| any_float | `for v in xs: if v == key: found = true; break` (100,000 x 100,000) | `iter().any` | a range loop |

`./build.sh` builds every variant into out/ (origin/main's compiler from its seed at ab424acb), then
`./all.sh` runs every table below: `bench.py RUNS PROG [N=.. Q=..]` runs the variants round-robin and
prints medians of the loop time (each program times its loop), of the whole run's wall time and of
instructions retired (`/usr/bin/time -l`), and whether the outputs are identical.

## Measured (M1 Max, shared with other sessions, load 10-23)

Medians of 5 alternating runs; "loop" is the searching loop's time (the programs print it to 3
decimals, so anything under 10 ms is coarse: lean on the instructions there), "instr" the whole run's
instructions retired. Every row's outputs are identical across the four.

| program | origin/main | this branch | Rust | Go |
|---|---|---|---|---|
| in_int, 100,000 Ints x 100,000 `in` | 0.982 s, 14.54 G | 0.002 s, 0.024 G | 0.828 s, 14.79 G | 3.929 s, 47.31 G |
| find_str, 50,000 Strs x 50,000 searches | 3.270 s, 28.19 G | 0.004 s, 0.060 G | 5.424 s, 53.87 G | 4.804 s, 56.23 G |
| fn_str, the same in `fn index_of` | 2.524 s, 28.18 G | 0.004 s, 0.059 G | 4.943 s, 53.86 G | 4.767 s, 56.21 G |
| any_float, 100,000 Floats x 100,000 | 3.140 s, 39.40 G | 0.004 s, 0.027 G | 2.599 s, 39.40 G | 2.651 s, 47.30 G |

Small inputs (no index, or one that pays early):

| program | origin/main | this branch | Rust | Go |
|---|---|---|---|---|
| in_int N=20 Q=20M (too short) | 0.255 s, 2.372 G | 0.259 s, 2.372 G | 0.209 s, 1.038 G | 0.238 s, 2.342 G |
| in_int N=64 Q=10M (indexed) | 0.167 s, 1.296 G | 0.088 s, 0.372 G | 0.132 s, 1.118 G | 0.244 s, 3.315 G |
| in_int N=1M Q=10 (too few searches) | 0.004 s, 0.039 G | 0.002 s, 0.039 G | 0.001 s, 0.046 G | 0.008 s, 0.137 G |
| in_int N=100,000 Q=40 (built, then the loop ends) | 0.001 s, 0.020 G | 0.002 s, 0.020 G | 0.001 s, 0.022 G | 0.003 s, 0.044 G |
| find_str N=8 Q=5M (too short) | 0.118 s, 1.263 G | 0.115 s, 1.296 G | 0.350 s, 4.811 G | 0.392 s, 5.135 G |
| find_str N=40 Q=2M (indexed) | 0.080 s, 1.233 G | 0.055 s, 0.585 G | 0.274 s, 3.429 G | 0.247 s, 3.738 G |
| fn_str N=8 Q=5M (too short) | 0.122 s, 1.256 G | 0.121 s, 1.251 G | 0.394 s, 4.811 G | 0.428 s, 5.060 G |
| find_str N=1M Q=4 (too few searches) | 0.010 s, 0.504 G | 0.010 s, 0.507 G | 0.013 s, 1.326 G | 0.014 s, 2.131 G |
| any_float N=30 Q=10M (too short) | 0.144 s, 1.305 G | 0.145 s, 1.305 G | 0.145 s, 1.293 G | 0.160 s, 1.666 G |
| any_float N=100 Q=5M (indexed) | 0.190 s, 2.016 G | 0.085 s, 0.273 G | 0.186 s, 2.012 G | 0.179 s, 2.471 G |

find_str N=8 is the one small case with more instructions (+2.6%, 1.263 to 1.296 G, the same time);
before the loop came in two copies it was +14% and 5-17% slower (with the copy that searches the
index beside it, clang compiled the 8-Str loop with 34 more instructions a search; the copy with the
index alone, as measured by editing the C, has none). Memory: the table is 4 bytes a slot and at
least 2 slots an element: in_int with N=1M (8 MB of Ints) and 200 searches had a maximum resident set
of 17.9 MB against origin/main's 9.5 MB (Rust 11.8 MB, Go 30.8 MB).

Raw output of `./all.sh` (the run above):

```
in_int    load 15.8
variant        loop med s x first wall med s instr (G)  loop runs
in_int_main        0.9820    1.00      1.372    14.544  0.9550 0.9820 0.9580 1.3540 1.3910
in_int_vu          0.0020  491.00      0.021     0.024  0.0020 0.0020 0.0020 0.0040 0.0040
in_int_rs          0.8280    1.19      0.937    14.788  0.8190 0.8270 0.8280 1.2740 0.9210
in_int_go          3.9290    0.25      3.938    47.305  2.6770 2.7140 3.9290 3.9710 4.2560
outputs identical | 39132
find_str    load 14.8
variant        loop med s x first wall med s instr (G)  loop runs
find_str_main      3.2700    1.00      3.283    28.192  3.8060 4.9370 3.2700 2.5680 2.5560
find_str_vu        0.0040  817.50      0.017     0.060  0.0090 0.0040 0.0040 0.0040 0.0030
find_str_rs        5.4240    0.60      6.023    53.869  5.4240 8.8820 6.0100 4.9480 4.9380
find_str_go        4.8040    0.68      4.817    56.232  6.4220 6.8770 4.8040 4.8030 4.7870
outputs identical | 450927383
fn_str    load 10.4
variant        loop med s x first wall med s instr (G)  loop runs
fn_str_main        2.5240    1.00      2.532    28.183  2.5280 2.5270 2.5220 2.5240 2.5210
fn_str_vu          0.0040  631.00      0.012     0.059  0.0040 0.0040 0.0030 0.0040 0.0030
fn_str_rs          4.9430    0.51      5.005    53.860  4.9380 4.9950 4.9430 4.9260 5.0210
fn_str_go          4.7670    0.53      4.805    56.210  4.7620 4.7450 4.7670 4.8340 4.9000
outputs identical | 450927383
any_float    load 12.9
variant        loop med s x first wall med s instr (G)  loop runs
any_float_main     3.1400    1.00      3.148    39.398  3.1680 3.1120 3.1370 3.1400 3.1630
any_float_vu       0.0040  785.00      0.011     0.027  0.0040 0.0040 0.0040 0.0050 0.0040
any_float_rs       2.5990    1.21      2.706    39.398  2.5610 2.5980 2.7000 2.5990 4.0590
any_float_go       2.6510    1.18      2.694    47.295  2.6510 3.0560 2.5460 2.6180 3.3130
outputs identical | 39132
in_int N=20 Q=20000000   load 15.2
variant        loop med s x first wall med s instr (G)  loop runs
in_int_main        0.2550    1.00      0.278     2.372  0.2910 0.2610 0.2550 0.2500 0.2540
in_int_vu          0.2590    0.98      0.277     2.372  0.2450 0.2590 0.2700 0.2820 0.2470
in_int_rs          0.2090    1.22      0.227     1.038  0.2020 0.2080 0.2090 0.2120 0.2100
in_int_go          0.2380    1.07      0.257     2.342  0.2540 0.2350 0.2270 0.2380 0.2450
outputs identical | 9001192
in_int N=64 Q=10000000   load 18.5
variant        loop med s x first wall med s instr (G)  loop runs
in_int_main        0.1670    1.00      0.177     1.296  0.1610 0.1670 0.1670 0.1620 0.1670
in_int_vu          0.0880    1.90      0.107     0.372  0.0880 0.0880 0.0870 0.0920 0.0930
in_int_rs          0.1320    1.27      0.152     1.118  0.1320 0.1320 0.1390 0.1360 0.1320
in_int_go          0.2440    0.68      0.267     3.315  0.2570 0.2290 0.2410 0.2590 0.2440
outputs identical | 3673293
in_int N=1000000 Q=10   load 18.5
variant        loop med s x first wall med s instr (G)  loop runs
in_int_main        0.0040    1.00      0.027     0.039  0.0020 0.0040 0.0030 0.0040 0.0040
in_int_vu          0.0020    2.00      0.023     0.039  0.0040 0.0010 0.0010 0.0040 0.0020
in_int_rs          0.0010    4.00      0.021     0.046  0.0020 0.0010 0.0010 0.0010 0.0010
in_int_go          0.0080    0.50      0.041     0.137  0.0080 0.0030 0.0080 0.0030 0.0080
outputs identical | 3
in_int N=100000 Q=40   load 18.5
variant        loop med s x first wall med s instr (G)  loop runs
in_int_main        0.0010    1.00      0.021     0.020  0.0010 0.0010 0.0010 0.0000 0.0010
in_int_vu          0.0020    0.50      0.018     0.020  0.0010 0.0020 0.0020 0.0010 0.0020
in_int_rs          0.0010    1.00      0.020     0.022  0.0010 0.0010 0.0000 0.0010 0.0010
in_int_go          0.0030    0.33      0.024     0.044  0.0030 0.0030 0.0010 0.0030 0.0030
outputs identical | 18
find_str N=8 Q=5000000   load 21.7
variant        loop med s x first wall med s instr (G)  loop runs
find_str_main      0.1180    1.00      0.134     1.263  0.1160 0.1180 0.1180 0.1310 0.1200
find_str_vu        0.1150    1.03      0.133     1.296  0.1150 0.1250 0.1140 0.1100 0.1250
find_str_rs        0.3500    0.34      0.365     4.811  0.3160 0.3470 0.3500 0.4030 0.3640
find_str_go        0.3920    0.30      0.409     5.135  0.3580 0.3870 0.3920 0.4650 0.4280
outputs identical | 3744979
find_str N=40 Q=2000000   load 21.2
variant        loop med s x first wall med s instr (G)  loop runs
find_str_main      0.0800    1.00      0.088     1.233  0.0860 0.0810 0.0800 0.0800 0.0790
find_str_vu        0.0550    1.45      0.063     0.585  0.0860 0.0530 0.0530 0.0550 0.0550
find_str_rs        0.2740    0.29      0.281     3.429  0.2880 0.2680 0.2630 0.2740 0.2770
find_str_go        0.2470    0.32      0.254     3.738  0.2700 0.2470 0.2470 0.2440 0.2460
outputs identical | 14135719
fn_str N=8 Q=5000000   load 22.9
variant        loop med s x first wall med s instr (G)  loop runs
fn_str_main        0.1220    1.00      0.140     1.256  0.1110 0.1230 0.1240 0.1220 0.1130
fn_str_vu          0.1210    1.01      0.142     1.251  0.1710 0.1210 0.1190 0.1170 0.1270
fn_str_rs          0.3940    0.31      0.406     4.811  0.5960 0.3940 0.4200 0.3660 0.3380
fn_str_go          0.4280    0.29      0.446     5.060  0.4820 0.4060 0.4430 0.3990 0.4280
outputs identical | 3744979
find_str N=1000000 Q=4   load 22.9
variant        loop med s x first wall med s instr (G)  loop runs
find_str_main      0.0100    1.00      0.067     0.504  0.0100 0.0100 0.0180 0.0100 0.0100
find_str_vu        0.0100    1.00      0.067     0.507  0.0100 0.0100 0.0100 0.0100 0.0100
find_str_rs        0.0130    0.77      0.107     1.326  0.0130 0.0130 0.0130 0.0130 0.0130
find_str_go        0.0140    0.71      0.231     2.131  0.0140 0.0140 0.0140 0.0140 0.0140
outputs identical | 867089
any_float N=30 Q=10000000   load 21.6
variant        loop med s x first wall med s instr (G)  loop runs
any_float_main     0.1440    1.00      0.152     1.305  0.1440 0.1440 0.1450 0.1430 0.1450
any_float_vu       0.1450    0.99      0.152     1.305  0.1440 0.1450 0.1450 0.1460 0.1460
any_float_rs       0.1450    0.99      0.153     1.293  0.1450 0.1450 0.1440 0.1460 0.1470
any_float_go       0.1600    0.90      0.168     1.666  0.1600 0.1590 0.1590 0.1610 0.1610
outputs identical | 4165118
any_float N=100 Q=5000000   load 20.9
variant        loop med s x first wall med s instr (G)  loop runs
any_float_main     0.1900    1.00      0.198     2.016  0.1910 0.1900 0.1930 0.1900 0.1900
any_float_vu       0.0850    2.24      0.092     0.273  0.0860 0.0830 0.0830 0.0850 0.0850
any_float_rs       0.1860    1.02      0.193     2.012  0.1850 0.1870 0.1870 0.1850 0.1860
any_float_go       0.1790    1.06      0.187     2.471  0.1770 0.1800 0.1790 0.1770 0.1800
outputs identical | 2099751
```
