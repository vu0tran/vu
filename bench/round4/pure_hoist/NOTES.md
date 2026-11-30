# Pure calls kept by a loop (branch idea-pure-hoist)

`ph_enter` in compiler/c4_stmt.vu (see CHANGELOG.md, "Pure calls computed once"). `./build.sh` builds
each program four ways into out/: `_main` (origin/main's compiler, from the seed of ab424acb), `_vu`
(this branch), `_rs` (rustc -C opt-level=3 -C target-cpu=native -C codegen-units=1), `_go` (Go 1.22).
`python3 bench.py RUNS PROG [N=...]` runs them round-robin and prints median wall time and
instructions retired (`/usr/bin/time -l`), and checks the outputs are identical.

The twins are written the way the Vu programs are, with the call in the loop: nothing hoisted by
hand.

| program | what it does |
|---|---|
| outlier.vu | readings more than 2 standard deviations from the mean: `if abs(xs[i] - mean(xs)) > 2.0 * stdev(xs): out.push(i)` (N=20000) |
| heavy.vu | `for w in words: if weight(w) > 300: total += weight(w)`, weight a loop over the word (N=2M) |
| rows.vu | `for r: for c: grid.push((c * steps(r + 1000001)) % 1009)`, steps a Collatz count (3000 x 2000) |
| worst.vu | the cost case: weight(w) in two ifs that never both run (`w.len % 2 == 0`, `== 1`), so a pass never reuses it (N=2M) |

Measured 2026-11-30 on the M1 Max with about ten other sessions running (load 14 to 43 during the
runs): medians of 5 runs; wall times at this load are noisy, instruction counts are not.

| program | origin/main | branch | Rust | Go |
|---|---|---|---|---|
| outlier | 1.19-2.47 s, 2817 M instr | 0.008 s, 13.8 M | 1.19-2.48 s, 4819 M | 1.35 s, 6430 M |
| heavy | 0.28 s, 1902 M | 0.27 s, 1744 M | 0.25 s, 2206 M | 0.69 s, 4035 M |
| rows | 2.98 s, 19188 M | 0.063 s, 201 M | 1.76 s, 5924 M | 1.75 s, 6139 M |
| worst | 0.26 s, 1746.3 M | 0.27 s, 1754.2 M | 0.26 s, 2055 M | 0.72 s, 3826 M |

(outlier's first round ran at load 14-19 too: main 1.236 s, branch 0.009 s, Rust 1.295 s, Go 1.399 s.)

- outlier and rows change complexity: mean and stdev are O(n) and were called on each of n passes;
  steps(r) was called on each of the row's 2000 cells. Neither rustc (LLVM) nor Go moved the calls:
  the loops push to a Vec/slice (outlier) or call a function that may not terminate (rows), so they
  can't prove the call may run early or once. Vu knows the function is pure and `xs` is not written.
- heavy: 8.3% fewer instructions (the second weight call of passes whose weight passes the bar, two
  thirds of them); most of the run is building the 2M words.
- worst: +7.9 M instructions over 2M passes, about 4 a pass (+0.45% of the run): the flag's reset,
  test and set where no pass ever reuses the value. Calls in different branches of one if or match are
  recognized and get no slot; two separate ifs are not.

Small inputs (11 runs, main vs branch, instructions in millions, which at these sizes are the
process's start): outlier N=50 13.0 / 12.9, worst N=50 12.9 / 12.9, heavy N=50 13.4 / 12.9, rows 3 x 3
13.1 / 12.9. The loops' own work is under 0.01 M there; a kept call costs one flag test per pass.

Realistic code (`vu check --checks`, counting the notes): vlint 17 calls kept (10 for the whole loop,
7 once a pass), vgolint 13 (9 / 4), vtsc 5 (4 / 1), the compiler itself 5 (4 / 1). Most loops in these
programs either change what the call reads (a parser's position, a context passed with `&`) or call
short accessors that the C compiler inlines and that the pass leaves alone. Measured, nothing moved:
vgolint over Go's go/..., strings and bytes packages (`--no-cache --concurrency 1`, 3 runs each):
4.096-4.103 G instructions on main, 4.083-4.096 G on the branch; vlint over npm's lib and pnpm's dist
(563 files, `--jobs 1`): 2.77-2.84 G on main, 2.74-2.79 G on the branch, the same within noise; the
compiler built by each compiler, generating vlint's C: 22.49-22.50 G against 22.50-22.56 G. Outputs
identical in each case.
