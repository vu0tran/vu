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

Measured 2026-11-30 on the M1 Max at load 8-9 (other sessions running): medians of 5 alternating
runs (9 for the small inputs), identical output. An earlier round at load 14-43 gave the same
instruction counts and noisier times.

| program | origin/main | branch | Rust | Go |
|---|---|---|---|---|
| outlier | 1.183 s, 2,818 M instr | 0.006 s, 13.7 M | 1.191 s, 4,819 M | 1.319 s, 6,425 M |
| heavy | 0.151 s, 1,891 M | 0.143 s, 1,732 M | 0.147 s, 2,193 M | 0.249 s, 4,043 M |
| rows | 1.125 s, 19,178 M | 0.043 s, 195 M | 0.863 s, 5,912 M | 0.778 s, 6,109 M |
| worst | 0.149 s, 1,733.3 M | 0.151 s, 1,742.5 M | 0.140 s, 2,042 M | 0.249 s, 3,876 M |

- outlier and rows change complexity: mean and stdev are O(n) and were called on each of n passes;
  steps(r) was called on each of the row's 2000 cells. Neither rustc (LLVM) nor Go moved the calls:
  the loops push to a Vec/slice (outlier) or call a function that may not terminate (rows), so they
  can't prove the call may run early or once. Vu knows the function is pure and `xs` is not written.
- heavy: 8.4% fewer instructions and 5% less time (the second weight call of passes whose weight
  passes the bar, two thirds of them); most of the run is building the 2M words.
- worst: +9.2 M instructions over 2M passes, about 4.6 a pass (+0.5% of the run, 1% of the time): the
  flag's reset, test and set where no pass ever reuses the value. Calls in different branches of one
  if or match are recognized and get no slot; two separate ifs are not.

Small inputs (9 runs, load 8; time / instructions, which at these sizes are the process's start):
outlier N=50: main 5.5 ms / 12.7 M, branch 5.8 ms / 12.7 M; heavy N=50: 5.7 / 12.8 against 5.6 / 12.7;
rows 3 x 3: 5.7 / 12.8 against 5.4 / 12.6; worst N=50: 5.7 / 12.7 against 5.6 / 12.7 (Rust 5.7 ms /
14.2 M, Go 6.1-6.3 ms / 16.8 M in each). The loops' own work is under 0.01 M there; a kept call costs
one flag test per pass.

Realistic code (`vu check --checks`, counting the notes): vlint 17 calls kept (10 for the whole loop,
7 once a pass), vgolint 14 (10 / 4), vtsc 5 (4 / 1), the compiler itself 5 (4 / 1). Most loops in these
programs either change what the call reads (a parser's position, a context passed with `&`) or call
short accessors that the C compiler inlines and that the pass leaves alone. Measured, nothing moved:
vgolint over Go's go/..., strings and bytes packages (`--no-cache --concurrency 1`, 3 runs each):
4.096-4.103 G instructions on main, 4.083-4.096 G on the branch; vlint over npm's lib and pnpm's dist
(563 files, `--jobs 1`): 2.77-2.84 G on main, 2.74-2.79 G on the branch, the same within noise; the
compiler built by each compiler, generating vlint's C: 22.49-22.50 G against 22.50-22.56 G. Outputs
identical in each case.
