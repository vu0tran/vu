# List literals read once: looped over and scanned in place (branch idea-fusion)

`VUC_MAIN=/path/to/origin-main/vuc ./build.sh` builds each program four ways into out/ (origin/main's
compiler, this checkout's, `rustc --edition 2021 -O`, Go 1.22's `go build`); `python3 bench.py 5 NAME
[ARGS]` runs them alternating and prints median wall time, instructions retired and max RSS
(`/usr/bin/time -l`), and whether the outputs are identical.

| program | what it does | Rust twin | Go twin |
|---|---|---|---|
| grid.vu | `for d in [-1, 1, -w, w, ...]`: a cell's eight neighbors, 1000 x 1000, 30 passes | array `.iter().filter().count()` | `range []int{...}` |
| walk.vu | `for ch in [a[x], b[x], c[x], d[x]]`: a 4-ary tree of 1M nodes walked 20 times with a stack | `stack.extend([..].into_iter().filter())` | `range []int{...}` |
| kw.vu | `for k in ["if", "else", ...]: if w == k`: 5M words | `[..].iter().find()` | `range []string{...}` |
| inset.vu | `k in [N_IF, N_FOR, ...]` and `w in ["if", ...]`: 5M of each | `[..].contains()` | `slices.Contains([]T{...}, x)` |

The small runs (`grid 4 1`, `walk 10 1`, `kw 10`, `inset 20`) are startup only: they check that the
in-place forms cost nothing when there's almost nothing to do.

Tools: scratch `toolbench.py` (vtsc over the 25 largest ts/vtests cases with `--jobs 1`, vlint
`--threads 1` on the 10,118-file corpus, vgolint `run --no-cache` on golang.org/x/text), 5 alternating
runs, outputs identical. The CHANGELOG has the numbers.
