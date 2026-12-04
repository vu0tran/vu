Loops that store into an `[Int]` kept narrow element by element (`zs[i] = ...`), on each pass of an
outer loop, with values that widen it on the first pass (CHANGELOG, "Narrow lists stored element by
element"). Each prints one line; measure with `/usr/bin/time -l` built `--release`:

- three.vu: a dot product and `zs[i] = xs[i] * 3 + ys[i]` over three lists of 4M, 50 passes
- store.vu: the store loop alone, with the same three lists
- alone.vu: one list, `zs[i] = (i * 3 + r) % 4000`
- outer.vu: `us[i]` stored from a two-pass inner loop at the outer loop's counter
