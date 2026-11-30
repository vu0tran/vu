"""Writes a benchmark input to stdout, the same for every run (seeded).
  python3 gen.py rows R D     R lines "KEY<TAB>AMOUNT", KEY one of D distinct names (6 to 24 bytes,
                              drawn with a skew: a few keys are frequent, most are rare)
  python3 gen.py words W D    W words on lines of 12, each one of D distinct words
  python3 gen.py kw W D       the same, with every fifth word one of keywords.vu's 16 keywords
"""
import random, sys

kind, n, d = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rng = random.Random(1234)
letters = "abcdefghijklmnopqrstuvwxyz"
prefixes = ["user", "acct", "sku", "region", "item", "host", "svc", "team"]
names, seen = [], set()
while len(names) < d:
    if kind == "rows":
        w = rng.choice(prefixes) + "_" + "".join(rng.choice(letters) for _ in range(rng.randint(1, 16)))
    else:
        w = "".join(rng.choice(letters) for _ in range(rng.randint(2, 12)))
    if w not in seen:
        seen.add(w)
        names.append(w)
out = []
if kind == "rows":
    for _ in range(n):
        k = names[min(int(rng.paretovariate(1.2)) - 1, d - 1) if rng.random() < 0.5 else rng.randrange(d)]
        out.append(f"{k}\t{rng.randrange(1, 10000)}\n")
else:
    kws = ["if", "else", "for", "while", "fn", "let", "var", "return", "match", "type", "in", "and", "or", "not", "break", "continue"]
    line = []
    for i in range(n):
        line.append(names[min(int(rng.paretovariate(1.1)) - 1, d - 1) if rng.random() < 0.6 else rng.randrange(d)])
        if kind == "kw" and i % 5 == 4: line[-1] = kws[(i // 5) % len(kws)]
        if len(line) == 12:
            out.append(" ".join(line) + "\n")
            line = []
    if line:
        out.append(" ".join(line) + "\n")
sys.stdout.write("".join(out))
