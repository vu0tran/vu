# perr_mutate.py SEED N OUT: N mutated copies of random .go files of the module cache (read only) into
# OUT/fNNNNN.go
# (1..4 mutations each: a token, line or byte deleted, a token or junk inserted, a line duplicated,
# two lines swapped, a bracket removed or added).
import os, random, re, sys
seed, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
rnd = random.Random(seed)
root = os.path.expanduser("~/go/pkg/mod")
files = []
for top in sorted(os.listdir(root)):
    if top == "cache": continue
    for dp, dn, fn in os.walk(os.path.join(root, top)):
        dn.sort()
        for f in sorted(fn):
            if f.endswith(".go"): files.append(os.path.join(dp, f))
        if len(files) > 400000: break
rnd.shuffle(files)
tokre = re.compile(rb'[A-Za-z_][A-Za-z0-9_]*|\d+|"(?:[^"\\\n]|\\.)*"|\S')
junk = [b"(", b")", b"{", b"}", b"[", b"]", b",", b";", b":", b":=", b"=", b".", b"...", b"<-", b"*", b"&", b"|", b"~",
        b"func", b"if", b"else", b"for", b"range", b"switch", b"case", b"default", b"select", b"go", b"defer", b"return",
        b"type", b"var", b"const", b"import", b"package", b"struct", b"interface", b"map", b"chan", b"x", b"1", b"\"s\"",
        b"'c'", b"`r`", b"@", b"#", b"$", b"?", b"\\", b"\n", b"/*", b"//", b"\x00", b"\xff", b"0x", b"1e", b"'", b"\"", b"`"]
junk += ["é".encode(), "…".encode(), "“".encode(), "\u00a0".encode(), "\ufeff".encode(), "١".encode(), "\u0301".encode(),
         b"//line x.go:3\n", b"/*line y.go:4:5*/", b"\r", b"\\x", b"\\u12", b"0b2", b"1_", b"[]", b"T[int]", b"interface{",
         b"struct{", b"~", b"| ", b"..."]
os.makedirs(out, exist_ok=True)
k = 0
for path in files:
    if k >= n: break
    try: src = open(path, "rb").read()
    except Exception: continue
    if len(src) > 60000 or len(src) < 50: continue
    for _ in range(rnd.randint(1, 4)):
        r = rnd.random()
        toks = [m for m in tokre.finditer(src)]
        if not toks: break
        if r < 0.3:
            m = rnd.choice(toks); src = src[:m.start()] + src[m.end():]
        elif r < 0.55:
            m = rnd.choice(toks); src = src[:m.start()] + rnd.choice(junk) + b" " + src[m.start():]
        elif r < 0.65:
            lines = src.split(b"\n"); i = rnd.randrange(len(lines)); del lines[i]; src = b"\n".join(lines)
        elif r < 0.72:
            lines = src.split(b"\n"); i = rnd.randrange(len(lines)); lines.insert(i, lines[i]); src = b"\n".join(lines)
        elif r < 0.8:
            lines = src.split(b"\n"); i = rnd.randrange(len(lines)); j = rnd.randrange(len(lines)); lines[i], lines[j] = lines[j], lines[i]; src = b"\n".join(lines)
        elif r < 0.9:
            i = rnd.randrange(len(src)); src = src[:i] + src[i+1:]
        else:
            m = rnd.choice(toks); src = src[:m.end()] + rnd.choice(junk) + src[m.end():]
    open(os.path.join(out, "f%05d.go" % k), "wb").write(src)
    k += 1
print(k)
