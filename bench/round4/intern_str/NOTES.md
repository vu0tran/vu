# Interning repeated Strs (branch idea-intern-str)

The idea: Strs used as map keys, or compared again and again, stored once so hashing and equality
become pointer operations. What was measured first, and what of it pays.

## What a Str-key lookup already costs

- Hashing is vu_fhash (rt/runtime.c), a keyed multiply-mix: a few multiplications for a key of 16
  bytes or less. Every entry keeps its hash, and a probe compares the 32-bit tag in the index slot,
  then the stored hash, before it compares bytes: a probe calls vu_str_eq only on the key it finds.
- So an intern table can only move work: interning a Str costs a hash and a lookup in the table (a
  cache miss in a big one), to save a hash later. For a word count, every token interned is a second
  map lookup per word. Not built.
- A cached hash in the Str header: the header is 24 bytes (data, len, cap), with no room; 32 bytes
  would grow every Str, list of Strs and struct holding one by a third. Not built: the cases it would
  serve that the compiler can't see (a Str kept in a struct and looked up from many functions) were
  not found in the tools.
- A Str-key map built from literal keys turned into an enum-indexed array: the tools have no map
  built from Str literals (`= {"...": ` occurs 0 times in ts/, golint/ and compiler/; consts can't be
  maps), so nothing to turn. Not built.

## What pays, and was built

**1. One hash per Str variable, shared by every map (the hash cache).** Every Str-key map hashes with
the same per-run key (vu_sip_k0), not a key per map, so one Str's hash is the same in every map
that hasn't switched to SipHash. A Str that can't change (a let, a loop variable, a read-only
parameter) and is the key of two or more lookups in its function gets a `vu_hc` beside it
(hc_decl, c4_stmt.vu); its lookups call twins (vu_mgetc, vu_mslotc... in rt/map_sc.c and map_so.c,
picked by mfn in c3_expr.vu) that hash it on the first lookup in an indexed map and reuse it after.
Rust can't do this: each HashMap has its own SipHash keys (RandomState), and Go seeds each map
separately, so a hash from one map is no use in another. A hand edit of groupby's C measured it
first: 2300 M instructions to 1872 M (180 M of it from the twins being inlined, 255 M from the hash
not recomputed).

- Not used: in a par loop's body (its own function, on several threads), for `m[k] = m.get(k, d) + x`
  alone (one lookup already), for maps without an index (8 entries or fewer: they compare, not hash).
- The flood check is untouched: a map on SipHash hashes as before (vu_mhashc), and an insert that
  probes far still switches the map in vu_madd.

**2. `x in [literals]` builds no list.** `w in ["if", "else", ...]` built the list (an allocation,
16 stores, a scan, 16 drops, a free) on every test. A list of literal Strs (or Ints) now compiles to
`w == "if" or w == "else" ...` (in_literals, c3_expr.vu).

## Results

M1 Max shared with about ten other sessions (load 9-10 for these runs), medians of 5 alternating runs,
identical output in every row. `timed` is the work after reading stdin; instructions are the whole
run's (`/usr/bin/time -l`). Rust: std's HashMap (SipHash-1-3), `get_mut` then `insert` with
`to_string()`; Go 1.22: `map[string]int64`, `cnt[k]++`. `sh build.sh && sh run_all.sh`.

| program (input) | origin/main | branch | Rust | Go |
|---|---|---|---|---|
| groupby (3M rows, 200k keys, three maps) | 0.411 s, 2274 M | 0.349 s, 1822 M | 0.673 s, 4200 M | 0.643 s, 3749 M |
| vocab (6M words, 300k distinct, three maps) | 0.843 s, 3082 M | 0.619 s, 2296 M | 1.658 s, 7813 M | 0.990 s, 5204 M |
| wordfreq (control: one lookup a word) | 0.212 s, 1133 M | 0.193 s, 1133 M | 0.385 s, 2330 M | 0.471 s, 2901 M |
| keywords (6M words against 16 keywords) | 0.182 s, 2041 M | 0.118 s, 730 M | 0.127 s, 1177 M | 0.164 s, 1546 M |
| groupby, 2,000 rows | 14.7 M | 14.4 M | 18.2 M | 20.3 M |
| groupby, 200k rows over 6 keys (maps never indexed) | 0.008 s, 116.7 M | 0.007 s, 108.8 M | 0.015 s, 230 M | 0.016 s, 242 M |
| vocab, 3,000 words | 14.9 M | 14.4 M | 19.0 M | 20.4 M |
| wordfreq, 3,000 words | 13.6 M | 13.6 M | 15.8 M | 18.8 M |
| keywords, 3,000 words | 13.9 M | 13.2 M | 14.9 M | 18.0 M |

Instructions: groupby -19.9%, vocab -25.5%, keywords -64%, wordfreq 0.0%; no small input loses.

## The tools

Instructions retired, medians of 5 alternating runs, identical (sorted) output; origin/main's and this
branch's compiler building the same source.

| tool, corpus | origin/main | branch |
|---|---|---|
| vgolint `run --no-cache ./...`, 10 Go std packages copied into a module (30k lines) | 1608.8 M | 1603.5 M (-0.3%) |
| vlint `--threads 1`, ts/probes + ts/vtests (4,056 files) | 2793.4 M | 2792.1 M (0.0%) |
| vlint `--type-aware`, serial (VLINT_PHASE=0 VLINT_VTSC_SERIAL=1 VTSC_JOBS=1), same corpus | 42039 M | 41981 M (-0.1%) |

All within noise. vlint has 293 hash caches and vgolint 124, and the measured effect is nil: the tools' keyword
tests were already written by hand (ts/scan.vu's keyword_at by length and first letter, golint/scan.vu
compares in place), and the lookups that now share a hash are not where their time goes (not
profiled further). vlint had 3 `x in [literal Strs]` sites and vgolint 36 that no longer build a list. The compiler itself: its own generated code is the
same speed (main's compiler source built by both compilers, then `check` on it: 3468.6 / 3468.3 M), but
the analysis (a walk of each function for keys used twice) makes `vuc check` of the compiler 0.6% more
instructions (3434 to 3454 M).
