# Incremental computation in Vu: a research log

The aim: the cost of a computation in proportion to what changed, for ordinary code, with nothing
written for it. This file says what was tried, what it did and didn't do, and what to try next.
How the pass works is at the top of `compiler/c4e_keep.vu`; the language's side is in `SPEC.md`,
"Scans kept between calls".

## Why Vu can do this and C++, Rust and LLVM can't easily

Every system for incremental computation has to know what changed. Self-adjusting computation and
Adapton ask the program to put its inputs in special cells and record a graph as it runs. Salsa asks
for its inputs and queries to be declared. DBSP and Differential Dataflow take programs in a language
of their own. DITTO (Shankar and Bodik, PLDI 2007) is the nearest to this: ordinary Java, write
barriers, no declarations, but only for side-effect-free invariant checks.

A C++ compiler can't put a barrier beside every store that may reach a list: any pointer may. In Vu
no two names reach one value, and a reference can't be stored. So whatever changes `w.items` names
`items`: it assigns to it, passes `&` of it, calls a method on it, or binds it with `for var`, `if var`
or `match var`. A walk over the program finds every such place, exactly, with no alias analysis.

## 1. What real programs repeat (a count, before building anything)

Loops over a whole list whose body is one statement, by shape, counted by text over the browser,
vtsc/vlint, vgolint and the compiler (about 16,600 loops over a whole list):

- `if TEST: ...` is by far the most common: over 1,000 with a test that calls nothing, over a list in
  a field.
- Sums, counts, minimums and maximums are rare, and most of the sums are strings being built.
- The list is mostly in a struct's field, written in one function and read in another.

So a pass over one loop nest, as the heap for a repeated minimum (`ixh_loop`) is, would find little.
State has to go with the struct, across functions, and it has to serve `if TEST` with any body.

## 2. Scans kept between calls (built: `compiler/c4e_keep.vu`)

For each block of 64 elements: does any pass the test, or the block's sum, or its best value. A store
marks its block. The next scan computes the marked blocks and skips those where nothing passes; what
runs over the others is the loop as written, so its body can do anything.

**ARM64** (c8g.4xlarge, Graviton4, clang 18, idle; the same compiler with `VU_KEEP=off` and as usual;
`bench/kept/run.py`; the median round of the median of three runs; one round is some stores, then one
scan):

| scan, one element changed | 1,000 | 10,000 | 100,000 | 1,000,000 | 4,000,000 |
|---|---:|---:|---:|---:|---:|
| sum | 1.0x | 44x | 247x | 650x | 767x |
| sum where a test passes | 1.0x | 30x | 196x | 706x | 1,259x |
| count | 1.0x | 14x | 98x | 304x | 565x |
| greatest, and where | 1.0x | 39x | 298x | 1,217x | 1,575x |
| act on the few that pass | 1.0x | 14x | 35x | 82x | 41x |
| first match | 1.0x | 62x | 448x | 1,593x | 2,013x |

| 1,000,000 elements, changed at random | 0.01% | 0.1% | 1% | 10% | 50% | 100% |
|---|---:|---:|---:|---:|---:|---:|
| sum | 47x | 6.8x | 1.0x | 1.0x | 1.0x | 1.0x |
| act on the few that pass | 19x | 3.6x | 1.6x | 1.0x | 1.0x | 1.0x |
| the stores themselves take | 2.0x | 2.6x | 1.4x | 1.1x | 1.1x | 1.1x |

1,000 changes in a row, in one place, or appended: 419x to 454x for the sum, 32x to 36x for the act.
Memory: at most 0.6% more. The first scans cost what they did. Worst rounds: an append that makes the
table grow took 54 us (p99) where the median was 0.9.

**The unfavorable part.** Break-even is about 1% of elements changed at random between scans, as each
one marks 64. The stores cost up to 2.6 times as much while a table is in use (4.3x for 1,000 stores
to the same few blocks): about a nanosecond or two each. A program that stores much and scans little
pays that for nothing until the marks reach a sixteenth of the list.

Whole programs, small ones written for this (`bench/kept`):

| | 1,000 | 100,000 | 1,000,000 |
|---|---:|---:|---:|
| `sheet.vu`: five figures over a table of orders after each edit | 1.0x | 4.3x | 4.3x |
| `world.vu`: a game's systems over mostly sleeping entities | 1.0x | 15.6x | 11.8x |

### The browser: no gain

`tools/count_layout.vu`'s page (vu-browser 7b5f4a6, its sources unchanged), with 100, 1,000 and 5,000
items, one toggled at each step, on x86-64: 44 scans are kept, the output is the same, and every
difference (-12% to +7%) is about as large as the same binary's against itself (up to 10%). It hasn't
been measured on ARM64, nor in the real browser, which builds only on macOS.

Why, by callgrind: one changed item costs time in proportion to the page (26 ms at 1,000 items in an
unoptimized build, 120 to 180 at 5,000), and that is 79% `scene_boxes.prepare_cached`, which makes the
plan of all boxes anew on each pass, and 47% `boxes.solve` over it (some of it counted in both).
`kept_layout.vu` then finds out, row by row, that nearly all is as it was. These aren't scans of a
list that changed a little: the list is new every time.

`engine.mutate()` and its `page.items[i].y += delta` aren't on that path. They serve pages laid out
in the app's own process (`browser.vu`, `scripts.vu`), not those a worker draws. A lazy range update
there would not show in the browser's own benchmarks, so none was made.

### What it costs elsewhere

- A program with no kept scan: its C is the same, byte for byte. Of the 2,728 targeted tests, 77 differ
  from main's (4 are new).
- Compiling: a program with kept scans is checked and generated twice, as one with split lists already
  is. Front end only, on two x86-64 cores: vtsc 4.3 to 4.8 s, vlint 7.8 to 9.1, vgolint 6.4 to 12.0.
- vknip on pdf-lib (ARM64, 60 runs each, taking turns): 38.7 ms before, 38.6 after, the same output.
  vlint and vtsc weren't timed: main's C for them didn't compile then (fixed since, #256).

### Correctness

Random programs (`tests/kept_gen.py`: structs, five to nine scans of every kind, and up to six of some
45 ways to change the lists) must print the same with `VU_KEEP=off`: on ARM64 3,500
in plain builds and 900 under the address and leak sanitizers, on x86-64 about 700, none different
since the third fix below. Of 24, all used a table,
and 10 printed something else when one kind of mark was taken out of their C, so the comparison sees
missed marks, though not in every program.

What was wrong on the way, all fixed:

1. Stores in a kept loop's own body weren't marked, as the copy of the body had new node ids and so no
   types. Wrong answers. Now a field that turns out unprovable during the rewrite undoes the rewrite.
2. A program got this rewrite or the list-per-field one, not both: scans that didn't pay were 3 to 5
   times slower than main's. Now this one runs first and the other on its result.
3. Node ids ran into the other rewrite's in programs of 128 modules and more, and vgolint didn't
   compile.
4. A table made inside a `par for` chunk leaked: the chunk has its structs as copies of their words.

Passing tests isn't a proof. The argument is the one above (every change names the field), with these
left out altogether: fields named in generic functions, structs in JSON or given to C, changes inside
closures, and any change whose struct isn't a plain path of names.

## 3. Tried or weighed, and not built

- **Fenwick and segment trees** for sums and prefix sums: O(log n) instead of about n/4096 + 128
  steps, but 8 to 16 bytes an element against an eighth of one, and a slower first scan. At a million
  elements the scan is 0.6 us, most of it the two partial blocks.
- **Keeping the values of a function's calls** (what `amemo.c` does) can't help: the list is the key.
- **Comparing the list with a copy** instead of marking stores: needs no analysis, costs as much memory
  again, and is still O(n).

## 4. The direct backend

`compiler/x64/direct` reads the checked tree and never makes C, so this pass isn't in it. It builds
`sheet.vu` and `world.vu` in 0.1 s against 0.4 to 0.7. It can't build vuc. As a second opinion on the
random programs (its own revision, both sides without this pass): of 60, 45 print the same, 9 are
refused (`copy`), and 6 print something else. One cause found: `for var c in w.xs: c += 1` over a list
of Ints doesn't change the list.

### Under load: an in-memory web server

`bench/kept/server/server.vu` on the branch `claude/kept-server`: orders in a list, one task that owns them,
plain loops for every answer. I wrote it for this, so it shows what kept scans can do for a server that
keeps its data in memory, not what servers in general gain: of 319 existing programs 14 hold a kept scan,
and the servers' are over headers and streams too short to switch on. Requests a second, `VU_KEEP=off` and
on, median of 4 (c8g.2xlarge, server on cores 0 to 3, wrk with 32 connections on 4 to 7):

| orders | requests | off | on | |
|---|---|---|---|---|
| 1,000 | every kind | | | 0.95x to 1.02x |
| 10,000 | one order / pay | 418,019 / 436,178 | 435,355 / 392,000 | 1.04x / **0.90x** |
| 10,000 | dashboard, 10% / 50% writes | 25,414 / 29,575 | 397,712 / 375,694 | 15.7x / 12.7x |
| 10,000 | late orders, 10% writes | 127,233 | 238,602 | 1.88x |
| 10,000 | a customer / by region | 69,644 / 18,371 | 68,609 / 17,496 | 0.99x / 0.95x |
| 10,000 | all mixed | 45,661 | 175,798 | 3.85x |
| 100,000 | one order / pay | 395,717 / 453,774 | 412,766 / 397,210 | 1.04x / **0.88x** |
| 100,000 | dashboard, 10% / 50% writes | 1,467 / 2,708 | 354,566 / 381,193 | 242x / 141x |
| 100,000 | late orders, 10% writes | 7,182 | 91,962 | 12.8x |
| 100,000 | a customer / by region | 5,895 / 2,018 | 5,783 / 1,791 | 0.98x / **0.89x** |
| 100,000 | all mixed | 3,403 | 19,520 | 5.74x |

Slower: writes by 10 to 12% (each marks its block), and the by-region map, a scan that isn't kept, by up to
11%. 5,000 random requests got the same replies from both builds.

**The latency isn't settled.** The 99th percentile passed 50 ms in 9 of 10 mixed runs at 100,000 orders with
kept scans, and in none without; at 3,000 orders it was the other way round (none of 5, and 5 of 5). The
cause was Vu's scheduler: a thread that always has a task ready never looked at its connections. PR #263
fixes that; the same load with the fix hasn't been read yet.

## 5. Next, by expected worth

1. **Structs rebuilt each pass** (the browser's plan, any batch program's intermediate lists): a
   function `T -> [U]` that makes one output element, or run of them, for each input element, kept with
   which inputs each run came from. It's what the browser needs, and the largest step.
2. **Lookups by key** (`if m.bones[i].name == name: return i`): built, see "Searches by key" below.
3. **More than one list** in a scan (`g.on[i] and g.cost[i] < c`), and lists in local variables.
4. **Any fold**, by keeping its state every so many elements and going on from the first change until
   the state is what it was: lexers, running balances, Float sums.
5. The same rewrite for the direct backend, which could take it before its own passes.

Not looked at yet: reuse between runs of a program, sorting, grouping and joins kept up to date,
trees and graphs, the comparison with Rust or an existing incremental framework, held-out programs
written by someone else.

## 6. Searches by key

The table of a test is of use for one value of its variables. For a key that is another each time each block
keeps 1024 bits, three set by each element's hash, so a searched key's three bits rule out nearly every
block without it: of 64 elements at most 192 of 1024 bits are set, 0.5% of the blocks pass by chance
(computed for random keys, not measured). The bits of 64 blocks with one number share a word, so a search reads three words for 4,096
elements. A block that isn't ruled out runs the loop as written.

Why not a hash table from the key to its positions: it would be faster for a single match in a long list,
but it needs an update for each store instead of a mark, must keep the positions in order (the first
match is the loop's answer, and a body may act on every match), and takes 8 to 16 bytes an element
against 2. With the bits a search stays O(n), with a much smaller constant.

It turns itself off, as the others do, where more than a quarter of the blocks changed between two
searches, and also where half of the blocks or more had to be looked at: a key such as one of five states.
A function given the list (`find(b.rows, name)`) is copied for the struct and field it is called with, as
what is kept hangs from the struct. The copy takes the whole struct, so a call that also passes another part
of it by `&`, or calls something with it, keeps the function as written.

Blocks computed for the first time don't count as changed: a search that returns at its match leaves the
rest of the list to later ones.
