# Idea: compile literal regexes at build time (staging, applied to std/re)

A 10-minute probe. Files here: `gen.py` (4 MB log-like text, seed 7), `b.vu` (std/re finditer on
three patterns), `staged.c` (hand-written specialized matchers), `ref.py` (Python's re, the oracle).

    python3 gen.py text.txt && ./vu build b.vu && cc -O2 -o staged staged.c
    ./b text.txt N; ./staged text.txt N; python3 ref.py text.txt N     # N = 1, 2, 3

## Measured (macOS arm64, loaded machine; instructions from `/usr/bin/time -l`, one run each)

Process floor (dyld + reading 4 MB): `staged text.txt 0` = 14.1M instructions. Wall = 10 runs, user s.

| pattern | matches (all three agree with Python) | std/re instr | staged instr | wall 10x std/re / staged |
|---|---|---|---|---|
| 1 `\w+@\w+\.com` | 3620, 62468 bytes | 283.5M | 16.7M (2.6M above floor) | 0.21 s / 0.01 s |
| 2 `ERROR [a-z]+` | 3620, 40421 | 28.3M | 38.0M (worse) | 0.02 / 0.03 |
| 3 `[0-9]+ ms`    | 18416, 108560 | 93.7M | 58.5M | 0.05 / ~0.03 |

The std/re figures include Vu's own startup and `fs.read`, so they are slightly overstated against
the C floor; I didn't measure a Vu floor.

## What this says (honestly)

- Pattern 2 starts with a literal, and std/re already searches for `lead` with the runtime's
  `s.find` (vu_memmem: memchr on the rarest byte), then runs the DFA a few bytes. That's already
  near the floor. My C used macOS libc `memmem`, which is slower than vu_memmem, so it loses.
  **Staging buys nothing for literal-prefix patterns.**
- Pattern 1 is where std/re is slow (about 67 instructions per byte): its first bytes are `\w`,
  most of the text, so the forward DFA steps through nearly every byte with table lookups, then
  the reverse DFA finds each start. The staged version is about 100x fewer instructions above the
  floor, but **most of that is algorithmic, not staging**: it uses a *required inner literal*
  (`@`) as the prefilter and scans backwards from it (Rust regex's "reverse inner" trick). That
  could be done by std/re at runtime, at compile() time, for any pattern, literal or not.
- Pattern 3 is the same trick (`" ms"` inner literal, back over digits). With libc memmem it's
  1.6x; with vu_memmem (memchr on `m`, rarer than space) it should approach pattern 1's ratio. Not
  measured.
- What staging itself adds over a runtime DFA: no table indirection (`trans[st * nsym + sym]`),
  no bounds checks, states as code labels, the byte classes as range tests the C compiler turns
  into compares. Typically 2-4x over a table DFA in the inner loop (RE2 vs. re2c-style figures);
  **not measured here** because the hand-written C also changed the algorithm.

## How the compiler would do it

1. Recognize: in `call_user_or_spawn` (`compiler/c3b_calls.vu`, about line 957), when the resolved
   `name` is std/re's `compile` and argument 0 is a string literal with no interpolation (or a
   staged constant, if that idea lands), run std/re's own parser and `build_dfas` at compile time.
   The compiler is written in Vu, so it can import std/re's parsing code directly (it would have to
   be joined into `vuc.vu` by `build.sh`, as the compiler has no modules yet); invalid patterns
   become compile errors instead of runtime `err`, a nice side effect.
2. Emit: a C function `vu_re_N_end(s, n, from)` per DFA (fwd, rev, anch) as direct-coded states
   (`sN: if (i == n) ...; c = s[i++]; if (c >= 'a' && c <= 'z') goto s3; ...`), plus the prefilter:
   `lead` -> vu_memmem; otherwise a required inner literal -> vu_memmem then the reverse DFA from
   it. Keep the `Regex` value (the VM is still needed for groups that the DFAs can't give, and for
   `re.sub` replacement), and add a function-pointer field `fast` that `dfa_end`/`dfa_start` call
   when set.
3. Fallback: if the DFA would exceed a state budget (say 64 states or 8 KB of C), emit nothing
   and use the runtime path unchanged.

## Expected speedup and next steps

- Do first, at runtime in std/re (no compiler work): inner-literal extraction plus reverse scan.
  Expected: pattern 1 from ~270M to under ~10M instructions above the floor; any pattern whose
  first bytes are a large class but which contains a literal benefits.
- Then staging for the remaining DFA loop: expected 2-4x on patterns with no usable literal
  (`[a-z]+[0-9]+`), nothing on literal-led ones. Measure a direct-coded C DFA against std/re's
  table DFA on such a pattern before committing to the compiler work.
- Tests: run_re.sh's differential against Python covers the semantics; a staged build of the same
  ops.vu (patterns as literals) would need a generator, since ops.vu reads patterns at runtime.
