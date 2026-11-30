# Str-key map lookups fetched ahead in stages (branch idea-strmap-pf)

A lookup in a big `{Str: V}` misses the cache three times, one after the other: the index slot (4
bytes, at the key's hash), the entry it names (40 bytes for `{Str: Int}`: the key's pointer and
length, the value, the hash), and the stored key's bytes (in the map's key chunks, or the key's own
buffer past 256 bytes), which the compare reads. Each address is known only when the miss before
it is back, so prefetching the first one (what bench/interleave did for Int keys) leaves two
misses in a row on every pass. The compiler now pipelines them.

## What the compiler does

`for k in ks:` over a `[Str]` variable whose body uses a Str-key map variable m only as `m[k]`,
`k in m`, `m.get(k, d)`, or as the target of `m[k] = v` / `m[k] op= v` (so `m[k] = m.get(k, 0) + 1`, a
word count, qualifies), in a loop not inside another loop of its function, with no closure, nested
function or spawn in the body: each_str_pf in compiler/c4_stmt.vu. At most two maps.

- Two copies of the loop, chosen before it by `vu_mpf_big` (index and entries at least
  VU_PF_BYTES, 8 MB, about 190,000 entries of `{Str: Int}`). When the body adds to a map, the plain
  copy runs 4,096 passes at a time and, between chunks, hands over to the other copy from the pass
  where the map has grown big (a word count's map starts empty).
- The other copy, at pass i (rt/map_sc.c and map_so.c, `vu_spf`): for the key 3D ahead (D = 8),
  its hash, into a ring of 64, and its slot prefetched (stage A); for the key 2D ahead, the slot
  read and the probe's first 4 slots searched for the key's tag, that entry prefetched (B); for the
  key D ahead, the entry read and its key's first and last bytes prefetched (C). A also prefetches
  the bytes of the list's key 4D ahead (the probe key's own buffer).
- Its lookups are twins (`vu_mgetorp_`, `vu_mslotp_`, `vu_msetp_`...) that take A's hash, when it
  is the hash of their key under the map's current function: the key is the pass's element itself
  (pointer equality with `&ks[i]`) and the map hasn't switched to SipHash since A ran
  (`vu_spfh`). Otherwise they hash again. So the flood check is untouched: an insert that probes far
  still switches the map to SipHash in `vu_madd`, and the next lookups see `m->sip` changed.

Why it's safe for any such body: the passes run in order with the same lookups. The stages read
m's header again on every pass, read only the index within its mask and entries below `nents` (an
entry number kept in the ring from before an insert reindexed the map is checked, not trusted),
and prefetch, which never faults. A wrong guess costs a wasted prefetch. Tested by building every
test with `VU_CDEFS="VU_PF_BYTES=0"` (the fetching copy for every size, empty maps included) and
with `VU_MPROBE=1 VU_MPROBE_FULL=1` (maps switch to SipHash at their first collision, mid-loop) under
ASan/UBSan, against the usual build: the same output everywhere. With `VU_SPF_D=100` (the ring too
short, so a hash is overwritten before its lookup), 1200 stops with "key not found": the ring's size
is load-bearing, and a `_Static_assert` keeps D at 21 or less.

What costs nothing in the plain copy, and why (each found in the assembly, M1, clang):
- the copy is reached through laundered pointers, as each_as_range does (bench/interleave/NOTES.md);
- the pass the fetching copy starts from is laundered too: otherwise clang computed that copy's
  st + 8, st + 16, st + 24 incrementally in every pass of the plain copy, and spilled them (16
  instructions a pass in a small word count);
- the plain copy checks the map's size between 4,096-pass chunks, not on every pass (a test on
  the counter cost 3 instructions a pass); a break shows as the pass stopping short of the chunk's end;
- the twins call bodies of `vu_mfindh` and `vu_madd` marked always_inline, so the originals keep
  their callers and clang inlines them where it did before (with the twins as more callers it had
  stopped inlining `vu_mfindh`, `vu_mfind` and `vu_madd` into the plain loop).

std/data's Str operations (`sum_by_str`, `count_by_str`, `count_distinct_str`) took a row at a time
through a key closure, which no loop over a [Str] reaches. Once the table holds 131,072 keys they
now take rows in blocks of 4,096: the block's keys and values into two lists, then a loop over the
keys (its own function, add_block / mark_block) that each_str_pf transforms. Below that, rows go one
at a time as before, in a function of its own (in the same function as the block path, clang
stopped inlining the map's calls into it: 25% slower on small tables). `to_map_str` loops over the
keys. The values of a block are computed before its rows are added, so a value function that panics
and a sum that overflows earlier in the same block now stop in the other order; the doc already said
the functions are called once per pass and should be pure.

## Measured

M1 Max (10 cores, 32 GB), macOS, Apple clang 21 (`vu build`: -O3 -mcpu=native), rustc 1.85 (`-C
opt-level=3 -C target-cpu=native -C codegen-units=1`). The machine was shared with other sessions
(load 5-8 during these runs). Every variant ran 5 times, round-robin; the tables give the median of
the timed loop (each program times its loop to stderr), the median wall time, and the median
instructions retired by the whole run (`/usr/bin/time -l`); bench.py checks that every variant
printed the same thing (all did). main is origin/main (02414397) built from its seed, with its own
std/data.vu. Rust: `HashMap<String, _>` with std's default hasher (SipHash 1-3) and with FNV-1a (the
`fnv` crate, the only fast hasher in ~/.cargo; FxHash isn't there and nothing was downloaded).
Reproduce: `sh build.sh && sh run_all.sh`.

### dict.vu: N keys "key0".."key{N-1}" in a {Str: Int}, 8M lookups from a list (half hits)

| N | main | this branch | x main | Rust SipHash | Rust FNV | vs Rust FNV | instr main / branch |
|---|---|---|---|---|---|---|---|
| 1M | 0.492 s | 0.272 s | 1.81 | 0.611 s | 0.420 s | 1.54 | 5.37 / 5.86 G |
| 4M | 0.659 s | 0.288 s | 2.29 | 0.806 s | 0.581 s | 2.02 | 7.42 / 7.92 G |
| 10M | 0.889 s | 0.354 s | 2.51 | 1.055 s | 0.694 s | 1.96 | 11.27 / 11.78 G |

(The 0.5 G more instructions: the stages, about 60 a lookup for the 8M lookups.) Rust's whole runs
take 13.6-29.9 G instructions, nearly all outside the timed loop (building the keys; not profiled).

### join.vu: a {Str: Int} from key to build row (N rows), 8M probe rows, amount[row] * qty summed

| N | main | this branch | x main | Rust SipHash | Rust FNV | vs Rust FNV |
|---|---|---|---|---|---|---|
| 1M | 0.508 s | 0.323 s | 1.57 | 0.637 s | 0.406 s | 1.26 |
| 4M | 0.644 s | 0.363 s | 1.77 | 0.781 s | 0.502 s | 1.38 |
| 10M | 0.854 s | 0.406 s | 2.10 | 0.922 s | 0.576 s | 1.42 |

Less gain than dict: `amount[rows[k]]` is a fourth miss, at a random row, that nothing fetches.

### wc.vu: 2D words from D distinct, counted into a map that starts empty

| D | main | this branch | x main | Rust SipHash | Rust FNV | vs Rust FNV | instr main / branch |
|---|---|---|---|---|---|---|---|
| 1M | 0.113 s | 0.082 s | 1.38 | 0.218 s | 0.141 s | 1.72 | 1.37 / 1.53 G |
| 4M | 0.651 s | 0.395 s | 1.65 | 1.191 s | 0.866 s | 2.19 | 5.45 / 6.16 G |
| 10M | 1.893 s | 0.996 s | 1.90 | 3.906 s | 2.532 s | 2.54 | 13.84 / 15.67 G |

Rust inserts a `String` copy per new word (`get_mut`, then `insert(w.clone(), 1)`), as idiomatic code
does; Vu copies a new key into its map's chunks.

### groups.vu: data.count_by_str then data.count_distinct_str, 2D rows of D distinct keys

| D | main | this branch | x main | instr main / branch |
|---|---|---|---|---|
| 1M | 0.588 s | 0.280 s | 2.10 | 3.33 / 3.53 G |
| 4M | 3.189 s | 1.195 s | 2.67 | 12.92 / 13.62 G |
| 10M | 8.915 s | 2.933 s | 3.04 | 31.50 / 33.19 G |

(The final `for k in keys: vals.push(t[k])` over the sorted keys is fetched ahead too.)

### Against Go (branch bench-go)

dict_go.go, join_go.go and wc_go.go: `map[string]int` with Go's own hash (aeshash on arm64), keys
made with `strconv.Itoa`, `c[w]++` for the count (a new key stores the slice's string header: no
copy of the bytes, unlike Rust's `w.clone()`). The same data (every row's output identical). Go
1.22.5, `go build` defaults (GOGC 100); Vu from origin/main (ab424acb); Rust 1.85. Medians of 5
alternating runs (`python3 bench.py 5 PROG ... --only vu,rs,rsfnv,go`), instructions and max RSS of
the whole run. The machine was very loaded: dict and join 1M/4M at load 9-15; join 10M, wc 1M and
wc 4M are from a second pass (load 12-31) because the first ran at load 70-90; wc 10M ran at 89 the
first time and 31 the second, and both are given.

| program | Vu | Rust SipHash | Rust FNV | Go | Rust FNV / Vu | Go / Vu | instructions Vu / FNV / Go | max RSS Vu / FNV / Go |
|---|---|---|---|---|---|---|---|---|
| dict N=1M | 0.275 s | 0.664 s | 0.444 s | 0.587 s | 1.61 | 2.13 | 5.86 / 12.59 / 14.99 G | 394 / 440 / 532 MB |
| dict N=4M | 0.280 s | 0.875 s | 0.627 s | 0.761 s | 2.24 | 2.72 | 7.90 / 17.54 / 19.78 G | 584 / 809 / 1051 MB |
| dict N=10M | 0.374 s | 1.014 s | 0.802 s | 0.823 s | 2.14 | 2.20 | 11.79 / 26.73 / 29.00 G | 1247 / 1246 / 1673 MB |
| join N=1M | 0.353 s | 0.736 s | 0.460 s | 0.821 s | 1.30 | 2.33 | 6.35 / 12.72 / 16.46 G | 532 / 507 / 589 MB |
| join N=4M | 0.385 s | 0.851 s | 0.561 s | 0.944 s | 1.46 | 2.45 | 9.24 / 17.42 / 20.31 G | 776 / 732 / 909 MB |
| join N=10M | 0.404 s | 0.908 s | 0.609 s | 0.835 s | 1.51 | 2.07 | 14.28 / 27.28 / 29.90 G | 1444 / 1549 / 1746 MB |
| wc D=1M | 0.083 s | 0.208 s | 0.146 s | 0.252 s | 1.76 | 3.04 | 1.52 / 3.33 / 5.16 G | 149 / 158 / 188 MB |
| wc D=4M | 0.408 s | 2.345 s | 1.119 s | 1.951 s | 2.74 | 4.78 | 6.15 / 13.38 / 19.41 G | 536 / 626 / 730 MB |
| wc D=10M (load 89) | 1.085 s | 4.407 s | 2.880 s | 3.310 s | 2.65 | 3.05 | 15.63 / 34.16 / 48.99 G | 1588 / 1955 / 1672 MB |
| wc D=10M (load 31) | 2.271 s | 8.422 s | 6.741 s | 6.576 s | 2.97 | 2.90 | 15.70 / 34.31 / 46.70 G | 1588 / 1956 / 1576 MB |

Go's string map sits between Rust's two hashers on dict (faster than SipHash at every size, near FNV
at 10M), and is the slowest of the three on join 1M/4M and wc 1M. wc's 4M and 10M rows swung by up to
3x between runs under this load (see the runs in the output); the instructions held steady.

### Small maps (the plain copy)

| program | main | this branch | instr main / branch |
|---|---|---|---|
| dict N=1,000 | 0.144 s | 0.145 s | 4.464 / 4.451 G |
| dict N=50,000 | 0.184 s | 0.187 s | 4.601 / 4.593 G |
| dict N=150,000 (under 8 MB) | 0.241 s | 0.246 s | 4.758 / 4.748 G |
| wc D=1,000, 8M words | 0.090 s | 0.092 s | 4.341 / 4.348 G |
| wc D=50,000, 8M words | 0.110 s | 0.112 s | 4.485 / 4.494 G |
| groups D=1,000, 4M rows | 0.177 s | 0.172 s | 4.030 / 4.142 G |
| groups D=50,000, 4M rows | 0.413 s | 0.338 s | 4.194 / 4.312 G |

Times within the runs' spread. groups' +0.11 G (about 14 instructions a row and call) is the
row-at-a-time path now being a function of its own over a slice of the rows; not found further.
Before that change it was 0.218 s against 0.169 s (blocks for every table size).

### What each stage is worth (hand-edited C of dict.vu, 2 runs each, before the hash was reused)

| | 1M keys | 10M keys |
|---|---|---|
| plain | 0.56-0.70 s | 0.99-1.02 s |
| stage A only (hash and slot: what Int keys get) | 0.56 s | 0.68-0.70 s |
| A and B (the entry) | 0.40-0.41 s | 0.47-0.67 s |
| A, B and C (the key's bytes) | 0.31-0.33 s | 0.36-0.41 s |
| the same, D = 4 / 12 / 16 | 0.32-0.36 / 0.29-0.32 / 0.32-0.34 s | 0.40-0.46 / 0.37-0.41 / 0.37-0.41 s |
| and the lookup reusing A's hash (3 runs) | 0.23 s | 0.33 s |

So one stage gets little for Str keys (1.0-1.45x), each further stage about as much again, and the
hash computed once saves a quarter at 1M keys (hashing the key again was on each lookup's critical
path). D = 8 kept (12 was no better at 10M).

## A finding on the way

FxHash: a hand copy of rustc-hash 1.1's FxHasher (in a first version of these twins) made Rust's
word count 8.96 s against SipHash's 0.31 s at 1M words (one run each), and the join 15-18 s. The
likely cause (not checked further): a multiply's low bits depend only on its operands' low bits,
and hashbrown takes the bucket from the hash's low bits, so short keys like "w123456" crowd a few
buckets. So FNV, which is in ~/.cargo, is the fast hasher measured instead.

## Not done

- `for w in text.split():` (each_split, the pieces found one at a time): the keys ahead aren't
  known without splitting ahead; a word count over a file's words must split into a list first.
- Keys computed in the body (`m[r.name]`, `m[f(x)]`), lists of structs, lists that aren't variables
  (a field, a call's result): only `for k in ks:` with ks a variable and k itself the key.
- A map named any other way in the body (m.len, m.remove(k), passed on) keeps the loop plain.
- Loops inside loops (as for Int keys).
- SharedMap and the Int-key maps' own second and third misses: Int keys sit in the entry, so their
  probe is one or two misses, which the 16-ahead prefetch already covers.
- Linux not measured here.
