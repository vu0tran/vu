# impcorpus.py SEED NDIRS OUT: copies NDIRS random package folders of the module cache (their
# non-test .go files) into OUT/pNNN, then mangles imports: drops the import declarations of some
# files, single specs of others, adds unused imports to others.
import os, random, re, sys
seed, ndirs, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
rnd = random.Random(seed)
root = os.path.expanduser("~/go/pkg/mod")
dirs = []
for top in sorted(os.listdir(root)):
    if top == "cache": continue
    for dp, dn, fn in os.walk(os.path.join(root, top)):
        dn[:] = [d for d in dn if d not in ("testdata", "vendor") and not d.startswith((".", "_"))]
        gos = [f for f in fn if f.endswith(".go") and not f.endswith("_test.go")]
        if gos and len(gos) <= 12: dirs.append((dp, gos))
rnd.shuffle(dirs)
imp_re = re.compile(r'^import \((?:.|\n)*?^\)\n|^import [^\n(]*\n', re.M)
extra = ['"os"', '"fmt"', 'xx "strings"', '"github.com/google/btree"', '_ "embed"', '"net/http"']
n = 0
for dp, gos in dirs[:ndirs]:
    d = os.path.join(out, "p%03d" % n); n += 1
    os.makedirs(d, exist_ok=True)
    for f in gos:
        try: s = open(os.path.join(dp, f), encoding="utf-8").read()
        except Exception: continue
        r = rnd.random()
        if r < 0.35:
            s = imp_re.sub("", s)
        elif r < 0.6:
            lines = s.split("\n")
            idx = [i for i, l in enumerate(lines) if re.match(r'^\t(\w+ )?"[^"]+"', l)]
            for i in idx:
                if rnd.random() < 0.4: lines[i] = ""
            s = "\n".join(lines)
        elif r < 0.75:
            m = re.search(r'^package \w+.*\n', s, re.M)
            if m:
                s = s[:m.end()] + "\nimport " + rnd.choice(extra) + "\n" + s[m.end():]
        open(os.path.join(d, f), "w").write(s)
print(n)
