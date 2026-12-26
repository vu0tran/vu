# Handoff for the direct Vu x86-64 backend

## State

Both targets are met: 87.2% of stock LLVM throughput on pdf-lib and 104.1% on the 1,002-file
project (target 80%), with a cold vknip build of 5.1 s (target 7.5 s). [RESULTS.md](RESULTS.md) has
the numbers, what each step gave, and what was tried and dropped. The backend is in Vu and the
application build has no generated C or LLVM IR. Stock vuc is unchanged.

## Reproduce from the repository root

Use Linux x86-64, GCC, GNU binutils, Python 3, Clang 19 and an unpacked copy
of the published pdf-lib 1.17.1 npm package. Set PDF_LIB to that package root,
including es, cjs, src, declarations and package.json. Do not use an empty
fixture or the upstream source checkout. Use a fresh shell with no tuning
flags. The original VM reported 9 CPUs and an AMD EPYC 9V74.

```sh
set -eu
d=compiler/x64/direct
work=$(mktemp -d)
sh "$d/front.sh"
sh "$d/smoke.sh"
CC=clang-19 python3 "$d/measure.py" llvm -o "$work/llvm" > "$work/llvm.jsonl"
python3 "$d/measure.py" native --runs 5 -o "$work/native" > "$work/cold.jsonl"
python3 "$d/check.py" "$work/native" "$work/llvm"
python3 "$d/bench.py" "$work/native" "$work/llvm" --runs 21 --pdf-lib "${PDF_LIB:?Set PDF_LIB}" > "$work/runtime.jsonl"
cat "$work/cold.jsonl" "$work/runtime.jsonl"
```

After editing emit.vu or regalloc.vu, rebuild the emitter from the repo root with
`compiler/vuc build "$d/emit.vu" -o "$d/emit"` (`vuc run -o` is quicker to build, but its emitter
takes about four times as long).
Changes to support.vu are compiled on each build. Changes to front.vu or
the checker require rerunning front.sh. The cold metric includes every
application-specific step, including handwritten runtime and FFI compilation,
assembly and linking. Only compiler bootstrap is excluded. Do not prebuild
the libraries or serve cached results. The OS page cache stays warm.

The loop is [dev.py](dev.py), which keeps everything that doesn't depend on the backend:

    dev.py test                   every edit, about 25 s: cases/ and the bench programs' output
    dev.py bench [NAME...]        speed and memory against LLVM
    PDF_LIB=... dev.py vknip      vknip: check.py and paired.py. It must stay above 80%
    fuzz.py --seed N --known      a batch of edits; a new seed each time
    stress.py NATIVE REFERENCE    the same

Compare speeds only between runs taken side by side, as dev.py and paired.py do: a shared machine's
speed moves by 20% within minutes. This backend writes x86-64: it needs an Intel or AMD machine.

## Where to work

1. Memory per file on very large projects (stress.py --memory). A text stored in two places is marked
   shared (give_up) and then never freed. More moves on a last use (given) would leave fewer of them.
2. Parser speed. Lists of structs hold pointers to separately allocated structs. Storing structs of
   plain values inline would save a load and an allocation each, and needs changes in push_record,
   element, dxclone, dxdrop, dxsort and slices together.
3. Programs other than vknip: a median of 48% of LLVM (dev.py bench). Next, in the order they seem
   worth it: keep Floats in xmm registers (rays, stc, addt); store
   structs of plain values and bytes inline in lists (sum, recs, csvroll); fewer cache misses in map
   lookups (sessions, dict: Vdxfind's first touch of the entry and of the key).
4. Optimization levels for the emitter itself. VU_RT_OPT covers only the C runtime.
5. The language gaps in [README.md](README.md), Limits.

## Next: ARM64

The main targets are Apple silicon and Graviton. Nothing of an ARM64 code generator exists yet. What
was checked: runtime.sh's C cross-compiles with aarch64-linux-gnu-gcc, and qemu-aarch64 runs the
results on an x86 machine (correctness only: its timings mean nothing).

What carries over as it is: everything in emit.vu that rests on Vu's rules (path, kill, enter_loop,
find_cell, expand, give_up, dropvalue), support.vu, and in regalloc.vu the liveness, the interference
graph, the coloring and the jump tables. What is x86: the instruction text, the calls, the prelude
(about 950 lines of assembly) and the peepholes.

A plan, in steps that can each be tested with dev.py's cases under qemu:

1. Let regalloc.run take the target. The emitter's text uses about 45 operations on slots, so it can
   serve as the intermediate form: lower each to ARM64 before allocation, with loads and stores split
   out and three-operand forms made from mov + op.
2. Registers: arguments in x0 to x7, x19 to x27 kept across calls, x28 the thread's state (the
   allocator's bump pointer and free lists), which also avoids macOS's slow thread-local lookups. x18
   is the system's on macOS. A returned status goes in x1.
3. Calls into C differ in two ways that the emitter hides today: a struct result's address goes in x8
   (sret), and a struct argument over 16 bytes is passed by address (vu_arg_str).
4. Write the prelude for ARM64: allocator, region, dxhash, dxfind, dxequal, dxwide, the thunks.
5. macOS after Linux: Mach-O names and relocations (@PAGE, @PAGEOFF), no --wrap (interpose malloc with
   macros in runtime.sh instead), no MADV_POPULATE_WRITE, 16 KiB pages, signing by the linker.

Things that cost time to find:

* A locked add that crosses two cache lines stalls every core. dxnext is aligned for that reason.
* Moving a register's last use later must update the liveness forward() works from.
* `x.f = [v] * n` refills x.f's list in place, so the old value must not be freed (in_place).
* Only a path without an index may be loaded before a loop: a[i].b's bounds check can't run early.
* An operand that is a variable's own slot is read when it is used, not when it is evaluated (early).

Use disposable projects. Avoid --fix on real workspaces. This is a subset
compiler with known gaps in ownership and checked arithmetic. See
[README.md](README.md) for the compiler architecture and limitations.
