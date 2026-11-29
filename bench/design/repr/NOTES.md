# The compiler owns a collection's representation: dense Int maps

Vu never exposes how a `{K: V}` is laid out, and iteration order over a map is "any order", so
the compiler and runtime may pick the layout from use. Of the candidates (dense Int maps,
build-then-read maps as sorted vectors or perfect hashes, inline small Strs, interned Str keys),
this one picks **dense `{Int: V}`**: intmap is the only lib benchmark where Vu loses to Rust
FxHash (0.45G vs 0.35G instructions), and its keys are `0..n/2` then `n..n+n/4`.

## Representation

`{ V *val; uint64_t *bits; cap, live }`: `val[k]` holds key k's value, one presence bit per key.
Lookup is a bounds check plus a bit test; insert sets a bit; remove clears one; iteration walks
the bitmap (keys come out in key order, which "any order" permits). No hashing, no probing, no
tombstones, 8 bytes + 1 bit per slot instead of 16 bytes of entry + control bytes + index.

## Choosing it

Mostly at run time, not by proof (the keys here come from `% (n / 2)` and `n + i`: bounded by
expressions in `n`, not by constants):

1. Every `{Int: V}` starts as today's SwissTable (or as dense with a small cap).
2. At each growth (rehash) the table knows `min`, `max` and `live`. If `0 <= min` and
   `max - min < 4 * live` (dense enough that the array is no bigger than the table), convert to
   dense; offset by `min` if it isn't near 0.
3. A dense map whose insert lands far past `cap` (more than ~4x live) or below 0 converts back to
   the SwissTable, once (a flag stops it flip-flopping).

The compiler's part: a static pass can skip step 1 when value ranges (the field-range work in
c43a4be8 already bounds Int expressions) prove keys are in `[0, bound)`, and can drop the
switch-back code when every insert site is proven in range. Generated C changes only through the
template calls (`vu_mslot_`, `vu_mfind_`, `vu_mgetor_`, `vu_mremove_`, `vu_ment_`), so a tagged
representation behind the same `M3_IntInt` API works without touching codegen; the bigger win
comes when codegen can branch once per loop on "is dense" and inline the dense ops.

## Measurement (hand-edited C, macOS ARM64, shared machine, median of 7, `intmap 2000000`)

`dense.py` rewrites `vu build --emit-c` output's `vu_main` to the dense layout (`dm_*` functions,
the switch-to-hash check kept but its target not written: it aborts). Both C files built with
`cc -O3 -fno-stack-protector -mcpu=native`. `meas.py` runs them against bench.py's cached Rust
binaries. All four print the same line.

| build | instructions | wall | max RSS |
|---|---|---|---|
| Vu today (SwissTable) | 0.451G | 116.9 ms | 58 MB |
| Vu dense (hand-edited) | 0.145G | 41.5 ms | 16 MB |
| Rust FxHash | 0.349G | 107.2 ms | 73 MB |
| Rust SipHash | 0.922G | 260.1 ms | 73 MB |

Dense is 0.42x FxHash in instructions, 0.39x in wall time, a quarter of the memory.

Caveats, honestly: the prototype's growth rule (`k <= 4 * live + 2^21`) is generous on purpose so
the random first keys of phase 1 don't trip it; the real rule (convert at rehash, step 2 above)
would run the first ~25% of phase-1 inserts in the SwissTable and pay one conversion, so the real
number lies between these. The switch-back path isn't written, so the cost of a mispredicted
choice isn't measured. Rust can do the same by hand (a `Vec<Option<i64>>`), so this beats Rust's
*program*, not what Rust can express. Not tried: wordfreq or knucleotide (Str keys; interning and
inline small Strs are the candidates there).

## Next steps

1. Add a dense mode to `compiler/rt/map_ic.c` (the Int-key template) behind the same API, with the
   rehash-time conversion and the one-way switch-back; measure intmap through `vu build`.
2. Attack it: negative keys, `i << 32` keys (the case that made earlier hashes quadratic), a map
   that starts dense then gets one huge key, remove-everything then reinsert, iteration while the
   rep changes (iteration already freezes the map), and memory tests in `tests/memory/` for a
   sparse map that must not go dense.
3. Codegen: hoist an "is dense" test out of loops over a map that isn't resized in the loop.
4. Static: use value ranges to start dense and drop the checks when keys are proven in range.
