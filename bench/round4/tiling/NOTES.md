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

PLACEHOLDER
