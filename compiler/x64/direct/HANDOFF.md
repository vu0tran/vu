# Handoff for the direct Vu backend (x86-64, ARM64 Linux, ARM64 macOS)

## Start here

The main targets are now ARM64: Macs (Apple silicon) and Graviton. The backend works on both and is
correct on every test, but is slower against LLVM than on x86-64. **The task: vknip on pdf-lib at 80%
of LLVM or more on ARM64, then the median of the other programs.** Every change is tested, and
benchmarked against LLVM side by side.

Measured on real machines on 2026-12-26, run 52004338402 of the direct-arm workflow
(before the last code commit, see below):

| | Neoverse V3 (GitHub's ARM runner) | Apple M1 (GitHub's macos-15) |
|---|---|---|
| dev.py test, 8 fuzz batches, check.py | all match | all match |
| vknip, pdf-lib, of LLVM | 70.7% | 76.7% |
| vknip, 1,002 files, of LLVM | 94.8% | 118.2% (noisy) |
| cold vknip build | 2.1 s | 6.7 to 7.5 s |
| 33 other programs, median of LLVM | 45% | 35% |
| memory, geometric mean, of LLVM's | 1.7x | 2.6x |

**Not measured yet:** the commit "ARM64: six more registers, compare-and-branch, pairs, three-operand
arithmetic". It passes all 69 programs and 8 fuzz batches under qemu-aarch64. Its speed is unknown, and
it hasn't been confirmed on macOS. Measure it first. Its direct-arm run, if it finished, has the
numbers in the summary, and a perf profile of vknip against LLVM in the Linux job's log.

On an ARM64 Linux machine (Graviton), everything runs natively:

    sudo dnf install gcc clang binutils python3 git perf   # or apt; dev.py wants a clang-19 command
    sh compiler/x64/direct/front.sh
    python3 compiler/x64/direct/dev.py test
    PDF_LIB=/path/to/pdf-lib-1.17.1/package python3 compiler/x64/direct/dev.py vknip
    python3 compiler/x64/direct/dev.py bench

Not tried on Amazon Linux: its clang package may have another name (CLANG in dev.py), and its glibc
and binutils differ from Ubuntu 24.04's. A t4g.nano has 512 MB, too little for LLVM's vknip build:
use 8 GB or more, and a machine that isn't burstable for timings. macOS numbers still come from the
workflow, .github/workflows/direct-arm.yml, which runs on each push to this branch that touches the
backend. A new push cancels the run in progress.

## State on x86-64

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
speed moves by 20% within minutes. `dev.py arm` tests the ARM64 output on an x86-64 machine under
qemu-aarch64 (correctness only), and fuzz.py takes --arm64.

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

## ARM64: how it works

emit.vu and regalloc.vu still write their small subset of x86-64 text, and [arm64.vu](arm64.vu) lowers
it instruction by instruction, the prelude too. Its header has the register map. The pieces:

* `emit --arm64` or `--macos`: the few places where calls or system constants differ (b.arm, mac).
* regalloc.run takes `arm`: six more registers, named r16 to r21 (x24 to x27, x6, x7).
* arm64.vu: `entry` sets x28, the thread's variables, on each way in from C. `call` handles `sret:`
  (a struct result's address goes in x8). `polish` is the peephole pass over the ARM64 text.
* macOS (runtime.sh, build.sh, dev.py): no --wrap or objcopy there, so runtime.sh edits the C
  runtime's assembly: static functions become visible, malloc's family is pointed at the prelude's.

What to try next, most promising first. None of it is measured:

1. Profile vknip against LLVM on the machine (perf) before choosing.
2. Copies: `mov x9,x19; cmp x9,x20` and the like are still everywhere (mov is over a quarter of
   vknip's instructions). forward() in regalloc.vu only looks through rax and rcx.
3. Slots further than 256 bytes under x29 take two instructions. Addressing them up from sp takes one.
4. Floats in d registers across operations, not through x registers and slots (stc 6% and rays 12% of
   LLVM on M1, 17% and 18% on V3).
5. collection_paths/join is at 2 to 3% on both: some work LLVM removes or hoists, not looked into.
6. The cold build on M1 is close to the 7.5 s limit. Which step takes the time isn't known.

Things that cost time to find:

* A failed check aborts. With core dumps going to a pipe, the kernel wrote out the whole 64 GB
  reservation: 38 s to stop, which looked like a hang. dxinit leaves it out of dumps (MADV_DONTDUMP).
* A C function that returns a struct gives its address back in rax on x86-64, but not on ARM64.
* A locked add that crosses two cache lines stalls every core. dxnext is aligned for that reason.
* Moving a register's last use later must update the liveness forward() works from.
* `x.f = [v] * n` refills x.f's list in place, so the old value must not be freed (in_place).
* Only a path without an index may be loaded before a loop: a[i].b's bounds check can't run early.
* An operand that is a variable's own slot is read when it is used, not when it is evaluated (early).

Use disposable projects. Avoid --fix on real workspaces. This is a subset
compiler with known gaps in ownership and checked arithmetic. See
[README.md](README.md) for the compiler architecture and limitations.
