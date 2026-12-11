# Extracts every backquoted Go source that starts with "package " from x/tools' fix_test.go and
# mod_test.go (test inputs and expected outputs both: each is a file goimports formats), writing
# OUT/caseNNN/x.go (one package per folder). usage: extract_fixtests.py SRC.go... OUT
import re, sys, os
out = sys.argv[-1]
n = 0
seen = set()
for src in sys.argv[1:-1]:
    s = open(src).read()
    for m in re.finditer(r'`(package [^`]*)`', s):
        body = m.group(1)
        if body in seen: continue
        seen.add(body)
        d = os.path.join(out, "case%03d" % n)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "x.go"), "w").write(body)
        n += 1
print(n)
