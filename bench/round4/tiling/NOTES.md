# Loop nests reordered and tiled (branch idea-tiling)

A nest of two or three range loops around one assignment to an element of a list of lists or a flat
list is generated, after one test before it, with no checks on any pass, in the order that walks
memory along rows; a two-deep nest that has no such order (a transpose) is walked in 32 x 32 tiles.
A nest whose order can't change (it reads other elements of the list it assigns: Floyd-Warshall, an
in-place swap, a wavefront) or is already right still gets the unchecked copy, in its own order. A
matmul written with the sum in a variable (`var s = 0.0; for k: s += a[i][k] * b[k][j]; c[i][j] = s`)
keeps a row of sums, one per j, and runs k outside j. Source: `compiler/c4c_tile.vu`.

Why Vu can and C, Rust and Go compilers don't: two Vu list variables never share elements and the
rows of a `[[Float]]` are distinct lists, so the compiler knows the only memory the nest changes is
the element assigned. Rust's `Vec<Vec<f64>>` gives LLVM the same rows only through pointers it can't
prove distinct (and the bounds checks of every access); LLVM's Polly is off by default, and neither
rustc 1.85 nor Go 1.22 reorders these nests (their times below show it). Each element's operations stay the same operations in the same order (tiling and
interchange only reorder whole passes that touch different elements, and keep the one counter outside
the assigned element's index in order), so Float results are bit-identical; the outputs below are
equal to the last printed digit (10 decimals of a weighted sum) between origin/main and the branch.

## Tile size

Measured with a C prototype on the M1 Max (`[[f64]]` rows as separate allocations, as Vu and Rust
have them), transposes of n x n, time for 4 x 4096^2 elements:

| tile | n = 4096 | 2000 | 1000 | 300 |
|---|---|---|---|---|
| none (i, j) | 0.485 s | 0.440 s | 0.349 s | 0.184 s |
| 8 | 0.143-0.251 | 0.103-0.161 | 0.070-0.079 | 0.032-0.043 |
| 16 | 0.147-0.378 | 0.164-0.467 | 0.070-0.102 | 0.030-0.036 |
| 32 | **0.112** | **0.102** | 0.096 | 0.034-0.037 |
| 64 | 0.150-0.448 | 0.140-0.975 | 0.097-0.482 | 0.040-0.145 |

(ranges: the point loops in the three orders tried; bold: the order the compiler uses, the assigned
element's row along the inner loop). 32 x 32 x 8 bytes is 8 KB a list, 16 KB for a transpose's two,
inside every L1 the compiler targets (128 KB on the M1's performance cores, 64 KB on its efficiency
cores, 32-48 KB on x86). Matmul (i, k, j after the interchange) gained nothing from tiling k and j on
top on this machine (n = 1024: 0.193 s interchanged, 0.227-0.236 s tiled 64-256; n = 2048: 1.55 s
against 1.97-2.30 s): the M1's L2 holds the b rows the inner loops sweep. So only two-deep nests with
no row-walking order are tiled.

## What was measured

M1 Max, macOS, Apple clang 21 (Vu's flags: `-O3 -mcpu=native`), rustc 1.85 (`-C opt-level=3 -C
target-cpu=native -C codegen-units=1`), Go 1.22.5 (`go build`). The machine was shared with about ten
other sessions (load 8-15 during these runs; one earlier run at load 60-90 gave the same ratios). Every
variant ran 5 times, round-robin; the tables give the median time of the timed loop (each program times
only its kernel calls, to stderr) and the median instructions retired of the whole run (`/usr/bin/time
-l`, so including building the matrices). `main` is origin/main's compiler (ab424acb, built from its
seed). bench.py checks that main and the branch printed the same thing (they did, every row); Rust
printed the same too. Go printed different last digits on the multiply-adds (mm, mms, tr's checksum,
addt, the stencils): Go fuses `x * y + z` into one instruction on ARM64, which Vu and Rust don't.
Reproduce: `sh build.sh`, then `python3 bench.py 5 PROG` and `sh small.sh`.

The programs (`[[Float]]` of N x N from an LCG; the Rust twins use `Vec<Vec<f64>>` with checked
indexing, the Go twins `[][]float64`, each written as the loops are in Vu):

- mm: `c[i][j] += a[i][k] * b[k][j]` in i, j, k order, N = 1024 (run as i, k, j).
- mms: the same with the sum in a variable (`var s = 0.0; for k: s += ...; c[i][j] = s`), N = 1024
  (a row of 1024 sums, k outside j).
- tr: `t[j][i] = a[i][j]`, N = 2000, 10 times (32 x 32 tiles, i along the inner loop).
- addt: `a[i][j] += b[j][i]`, N = 2000, 10 times (tiles, j inner).
- stc: a 5-point blur written column by column (`for j: for i:`), N = 2000, 20 sweeps (run row by row).
- str: the same blur written row by row: already in order (the copy with no checks only).
- fw: Floyd-Warshall, `d[i][j] = min(d[i][j], d[i][k] + d[k][j])`, N = 500: can't be reordered (it
  reads d[i][k] and d[k][j], which other passes of the same k write); the copy with no checks only.

### Big inputs

| program | main | branch | Rust | Go | vs main | vs Rust | instructions main / branch / Rust / Go |
|---|---|---|---|---|---|---|---|
| mm 1024 | 4.841 s | 0.191 s | 4.845 s | 4.239 s | **25.3x** | **25.4x** | 22.6 / 2.25 / 25.9 / 33.5 G |
| mms 1024 | 2.679 s | 0.210 s | 3.367 s | 1.732 s | **12.8x** | **16.0x** | 16.2 / 2.24 / 19.5 / 23.9 G |
| tr 2000 x 10 | 0.262 s | 0.054 s | 0.265 s | 0.180 s | **4.85x** | **4.9x** | 0.73 / 0.42 / 0.94 / 1.40 G |
| addt 2000 x 10 | 0.192 s | 0.062 s | 0.198 s | 0.150 s | **3.10x** | **3.2x** | 0.84 / 0.50 / 1.06 / 1.48 G |
| stc 2000 x 20 | 1.004 s | 0.054 s | 1.028 s | 1.040 s | **18.6x** | **19.0x** | 2.85 / 0.58 / 3.66 / 5.04 G |
| str 2000 x 20 | 0.151 s | 0.052 s | 0.149 s | 0.198 s | **2.90x** | **2.9x** | 3.08 / 0.57 / 3.25 / 5.03 G |
| fw 500 | 0.108 s | 0.061 s | 0.089 s | 0.152 s | **1.77x** | **1.46x** | 2.15 / 1.07 / 1.91 / 3.42 G |

Where it comes from: mm and stc walk a column on every pass of the inner loop as written (b[k][j] with
k inner, a[i][j] with i inner): a cache miss a pass at these sizes, and no vectorizing. In the order
the compiler picks, the inner loop walks rows, with no checks, so clang vectorizes it (each element's
adds still in order: only different elements are done side by side). The transposes can't avoid a
column on one side; tiles keep the 32 rows of a tile in L1 across 32 passes. str and fw are already in
order: they gain from dropping the checks of the inner rows only (main checks `a[i][j]`'s j on every
pass; it hoists only the outer index).

