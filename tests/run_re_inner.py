"""std/re against Python's re (re.ASCII) on patterns with a literal inside, which std/re searches for
first (the "inner literal": find it with memmem, then run the DFAs backwards and forwards from it).
Patterns are a part before the literal, the literal and a part after it, some with anchors, groups,
| and the literal again; texts are full of the literal's characters (near misses, overlapping and
repeated literals, the literal at the very start and end). Compares search, match (prefix),
fullmatch, every finditer span, findall, sub and split, and says how many patterns used the
literal (it must be most of them, or the test isn't testing it)."""
import os
import random
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
VU = os.environ.get('VU', f'{HERE}/../vu').split()
N = int(os.environ.get('N', '3000'))
rng = random.Random(int(os.environ.get('SEED', '11')))

# (the literal as written in the pattern, as text)
LITS = [('@', '@'), ('@@', '@@'), ('ab', 'ab'), ('a', 'a'), (r'\.c', '.c'), (' m', ' m'), ('aa', 'aa'),
        ('@a@', '@a@'), (r'\.', '.'), ('é@', 'é@'), ('a@', 'a@'), ('ba', 'ba'), (r'\n', '\n'), ('b@b', 'b@b')]
ATOMS = [r'\w', r'\d', '[a-c]', '[^@]', '[^a]', '.', 'b', 'x', r'\s', '[b1]', r'\W', '(?:x|b)', 'é',
         '[^.@]', r'[\d_]', 'm', '[^ ]', '(?:b|1x)']
REPS = ['', '', '+', '*', '?', '{1,3}', '+?', '*?', '{2}']
CHARS = 'ab@.@ m1_x\né'


def atom(avoid=''):
    # mostly one that can't match avoid (the literal's first character), so the literal is usable
    pool = ATOMS
    if avoid and rng.random() < 0.85:
        pool = [a for a in ATOMS if not re.search(a, avoid, re.ASCII)]
    a = rng.choice(pool)
    r = rng.choice(REPS)
    if rng.random() < 0.15:
        a = '(' + a + r + ')'
        r = rng.choice(['', '', '+', '?'])
    return a + r


def part(lo, hi, avoid=''):
    return ''.join(atom(avoid) for _ in range(rng.randint(lo, hi)))


def pattern():
    lit, t = rng.choice(LITS)
    pre = part(1, 3, t[0])
    if rng.random() < 0.1: pre = '^' + pre
    elif rng.random() < 0.15: pre = r'\b' + pre
    elif rng.random() < 0.05: pre = r'\A' + pre
    post = part(0, 2)
    k = rng.random()
    if k < 0.1: post += lit + part(0, 1)          # the literal again after it
    elif k < 0.15: post += r'\b'
    elif k < 0.22: post += '$'
    elif k < 0.25: post += r'\Z'
    if rng.random() < 0.1: lit = r'\b' + lit       # (an assertion between: not a run of literals)
    p = pre + lit + post
    k = rng.random()
    if k < 0.15: p = '(' + p + ')'
    elif k < 0.2: p = '(?:' + p + ')' + rng.choice(['', '+', '{2}'])
    elif k < 0.27: p = p + '|' + part(1, 2) + rng.choice(LITS)[0]
    elif k < 0.3: p = '(' + pre + ')(' + lit + post + ')'
    return p


def text(lit):
    n = rng.randint(0, 30)
    s = ''.join(rng.choice(CHARS) for _ in range(n))
    for _ in range(rng.randint(0, 4)):
        at = rng.choice([0, len(s), rng.randint(0, len(s))])
        s = s[:at] + lit + s[at:]
    return s


def bspan(s, a, b):
    if a < 0: return '-1:-1'
    return f'{len(s[:a].encode())}:{len(s[:b].encode())}'


def spans(s, m):
    parts = [bspan(s, m.start(), m.end())]
    for k in range(1, len(m.groups()) + 1):
        parts.append(bspan(s, m.start(k), m.end(k)) if m.start(k) >= 0 else '-1:-1')
    return ','.join(parts)


def py(p, s):
    try:
        r = re.compile(p, re.ASCII)
    except re.error:
        return 'error'
    a = spans(s, m) if (m := r.search(s)) else '-'
    b = spans(s, m) if (m := r.match(s)) else '-'
    c = spans(s, m) if (m := r.fullmatch(s)) else '-'
    it = ';'.join(spans(s, m) for m in r.finditer(s))
    fa = []
    for x in r.findall(s):
        fa.append('\t'.join(x) if isinstance(x, tuple) else x)
    repl = r'<\1>' if r.groups >= 1 else '<>'
    sb = r.sub(repl, s)
    sp = [x if x is not None else '' for x in r.split(s)]
    return ' '.join([a, b, c, it, '\n'.join(fa).encode().hex(), sb.encode().hex(), '\n'.join(sp).encode().hex()])


def main():
    work = tempfile.mkdtemp()
    flags = sys.argv[1:]
    prog = os.path.join(work, 'inner')
    r = subprocess.run(VU + ['build', f'{HERE}/re/inner.vu', '-o', prog] + flags, capture_output=True, text=True)
    if r.returncode:
        print('FAIL  build', r.stderr[:500]); sys.exit(1)
    cases = []
    for _ in range(N):
        p = pattern()
        lits = [t for w, t in LITS if w in p] or ['@']
        cases.append((p, text(rng.choice(lits))))
    # long texts: many candidates, most of them near misses
    for p in [r'\w+@\w+\.com', r'[0-9]+ ms', r'(\w+)@(\w+)\.com', r'\b[a-z]+\d*@', r'[^@ ]*@@', r'\d*\.\d+']:
        s = ''.join(rng.choice(['a', 'b1', '@', '.com', ' ', '7 ms', ' ms', '@@', '\n', '.5']) for _ in range(3000))
        cases.append((p, s))
    inp = os.path.join(work, 'in.txt')
    with open(inp, 'w') as f:
        for p, s in cases:
            f.write(p.encode().hex() + ' ' + s.encode().hex() + '\n')
    r = subprocess.run([prog, inp], capture_output=True, text=True, timeout=600)
    if r.returncode or 'ERROR' in r.stderr or 'runtime error' in r.stderr:
        print('FAIL  run', r.returncode, r.stderr[:800]); sys.exit(1)
    bad = 0
    used = 0
    lines = r.stdout.split('\n')
    for (p, s), got in zip(cases, lines):
        if got != 'error':
            lit, _, got = got.partition(' ')
            if lit != '-':
                used += 1
                # every match contains it
                lt = bytes.fromhex(lit).decode()
                for m in re.finditer(p, s, re.ASCII):
                    if lt not in m.group():
                        bad += 1; print(f'FAIL  pattern {p!r} text {s!r}: inner literal {lt!r} not in match {m.group()!r}')
                        break
        want = py(p, s)
        if got != want:
            bad += 1
            if bad <= 8: print(f'FAIL  pattern {p!r} text {s!r}\n      got  {got}\n      want {want}')
    if len(lines) < len(cases):
        bad += 1; print(f'FAIL  {len(lines)} lines for {len(cases)} cases')
    if used < len(cases) // 2:
        bad += 1; print(f'FAIL  only {used} of {len(cases)} patterns used an inner literal')
    print(f'{len(cases) - bad} of {len(cases)} agree with Python ({" ".join(flags) or "optimized"}; {used} used an inner literal)')
    sys.exit(1 if bad else 0)


main()
