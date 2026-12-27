#!/usr/bin/env python3
"""fuzz_skip.py [PROGRAMS] [SEED]: random loops that look for a byte in texts of every length and make-up, some
of which the emitter lets jump ahead, through this backend and through stock vuc: the output must match."""
import random, sys
import dev, fuzz_search

def program(r):
    fns, calls = [], []
    for k in range(6):
        c = r.choice(["','", "'a'", "'é'" if False else "'z'", "c", "44"])
        i0 = r.choice(["0", "from", "n / 2", "s.len - 1"])
        to = r.choice(["s.len", "s.len", "n", "s.len - 1"])
        safe = to if to != "n" else "min(n, s.len)"
        eq = r.choice([f"s[i] == {c}", f"{c} == s[i]"])
        ne = eq.replace("==", "!=")
        act = r.choice(["h = (h * 31 + i) % 1000003", "h += 1", "return h + i", "c = s[s.len - 1 - i]", 's = s + ",a"', "h = (h * 7 + i) % 1009"])
        form = r.randrange(5)
        head = [f"fn f{k}(s0: Str, c0: Byte, from, n: Int) -> Int:", "  var s = s0 + \"\"", "  var c = c0", "  var h = 5",
                f"  let to = {safe}", f"  let at = max(0, {i0})"]
        if "s = s" in act: act = r.choice([act, "h += i"]); act = act if form != 4 else "h += i"
        if form < 2:
            body = [f"  for i in at..{r.choice(['to', 's.len'])}:", f"    if {eq}: {act}"]
        elif form == 2:
            body = ["  var i = at", f"  while i < {r.choice(['to', 's.len'])} and {ne}: i += 1", "  h = h * 3 + i"]
        elif form == 3:
            body = ["  var i = at", "  while i < to:", f"    if {eq}: {act}", "    i += 1", "  h += i"]
            if "s = s" in act: body[2] = f"    if {eq}: h += i * 3"
        else:
            body = ["  var i = at", "  while i < s.len:", "    let b = i", f"    while i < s.len and {ne}: i += 1", "    h = (h * 31 + i - b) % 1000003", f"    i += {r.randint(1, 3)}"]
        fns += head + body + ["  return h"]
        calls.append(f"f{k}(s, s[(z * 7) % s.len], z % {r.choice([3, 40, 300])}, z * {r.choice([1, 5, 9])})")
    pool = r.choice(['",a"', '"ab,z"', '"aaaaaaaaaaaaaaaaaaaaaaaaz,"', '"bcdefghijklmnopqrstuvwxy" + "{x % 91}"', '"é,za"'])
    out = fns + ["fn main():", "  var x = 7", "  for z in 0..160:", '    var s = "a"',
                 f"    while s.len < z * {r.choice([1, 2, 7])}:", "      x = (x * 7919 + 13) % 100003",
                 f"      if x % {r.choice([2, 9, 40, 400])} == 0: s += {pool}", '      else: s += "q"',
                 "    var t = 0"] + [f"    t = (t * 31 + {c}) % 1000003" for c in calls] + ['    print("{t}")']
    return "\n".join(out) + "\n"

if __name__ == "__main__":
    fuzz_search.program = program
    fuzz_search.main()
