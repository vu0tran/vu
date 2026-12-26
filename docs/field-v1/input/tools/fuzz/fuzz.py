#!/usr/bin/env python3
"""Differential fuzz: each program built by the working compiler (SUFFIX: def, low, san, sanlow)
against the baseline compiler's build of the same source (.ref), on the same bytes fed in different pieces.
fuzz.py SUFFIX COUNT SEED [big]"""
import os, random, subprocess, sys, time, re
HERE = os.path.dirname(os.path.abspath(__file__))
suffix, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
big = len(sys.argv) > 4
rnd = random.Random(seed)
PROGS = ["a", "a2", "b", "c", "c2", "c3", "c4", "d", "e", "h"]
PAIRS = [(p, p) for p in PROGS]
WS = [b" ", b"\n", b"\t", b"\r", b"\x0b", b"\x0c"]
SPECIAL = [b"9223372036854775807", b"9223372036854775808", b"-9223372036854775808", b"-9223372036854775809",
           b"999999999999999999", b"1000000000000000000", b"-999999999999999999", b"-1000000000000000000",
           b"12345678901234567890", b"123456789012345678901234567890", b"+5", b"+", b"-", b"--1", b"1-", b"-+1", b"+-1",
           b"1e5", b"abc", b"12ab", b"0x1f", b"1.5", "１２".encode(), b"\xff\xfe", b"\x00", b"1\x002", b"1_000", b"-0", b"+0",
           b"0000000000000000000000001", b"00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000009",
           b"-00000000000000000007", b"000000000000000000", b"0000000000000000000", b"-", b"7-", b"-7-", b"1,2", b"0", b"-1"]
def token():
    r = rnd.random()
    if r < 0.45: t = str(rnd.randrange(0, 10 ** rnd.randrange(1, 4)))
    elif r < 0.75: t = str(rnd.randrange(0, 10 ** rnd.randrange(1, 19)))
    elif r < 0.85: t = "0" * rnd.randrange(1, 6) + str(rnd.randrange(0, 10 ** rnd.randrange(1, 12)))
    else: t = str(rnd.randrange(0, 10 ** 18))[: rnd.randrange(1, 19)]
    if rnd.random() < 0.3: t = "-" + t
    return t.encode()
def sep(style):
    if style == 0: return b" "
    if style == 1: return b"\n"
    if style == 2: return rnd.choice([b" ", b"\n"])
    if style == 3: return b"\r\n"
    return b"".join(rnd.choice(WS) for _ in range(rnd.randrange(1, 4)))
def make(size):
    style = rnd.randrange(5)
    parts = []
    n = 0
    bad_at = -1
    kind = rnd.random()
    if kind < 0.45: nbad = 0
    elif kind < 0.9: nbad = 1
    else: nbad = rnd.randrange(2, 5)
    if rnd.random() < 0.2: parts.append(sep(4))
    while n < size:
        t = token()
        parts.append(t); parts.append(sep(style))
        n += len(t) + 1
    toks = len(parts) // 2
    for _ in range(nbad):
        if not toks: break
        k = rnd.randrange(toks) if rnd.random() < 0.7 else rnd.choice([0, toks - 1])
        ix = [i for i, p in enumerate(parts) if p.strip()]
        if ix: parts[ix[min(k, len(ix) - 1)]] = rnd.choice(SPECIAL)
    data = b"".join(parts)
    r = rnd.random()
    if r < 0.35: data = data.rstrip()            # no final separator
    elif r < 0.45: data += sep(4)
    return data
def chunks(data):
    mode = rnd.randrange(5)
    if mode == 0 or not data: return [data], 0.0
    if mode == 1:
        out, i = [], 0
        while i < len(data):
            k = rnd.randrange(1, 65); out.append(data[i:i + k]); i += k
        return out, 0.0
    if mode == 2 and len(data) <= 300:
        return [data[i:i + 1] for i in range(len(data))], 0.0002
    cuts = sorted(rnd.sample(range(1, len(data)), min(len(data) - 1, rnd.randrange(1, 12)))) if len(data) > 1 else []
    out, last = [], 0
    for c in cuts + [len(data)]:
        out.append(data[last:c]); last = c
    return out, 0.0004
def run(binary, pieces, delay):
    p = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        fd = p.stdin.fileno()
        for c in pieces:
            # (straight to the pipe, every byte in order: a partial write goes on from where it stopped)
            view = memoryview(c)
            while len(view): view = view[os.write(fd, view):]
            if delay: time.sleep(delay)
    except BrokenPipeError:
        pass
    try: p.stdin.close()
    except BrokenPipeError: pass
    out = p.stdout.read(); err = p.stderr.read(); p.wait()
    return p.returncode, out, err
INT = re.compile(rb"-?[0-9]{1,18}\Z")
def model(data):
    toks = data.split()
    if not all(INT.match(t) for t in toks): return None
    a = [int(t) for t in toks]
    h = 0
    for x in a:
        m = abs(x) % 1000003
        h = (h * 31 + (-m if x < 0 else m)) % 1000000007   # Vu's % truncates toward zero; the sum may go negative
    return a, h
fails = 0; modeled = 0; errs = 0
for case in range(count):
    size = rnd.randrange(66000, 300000) if big else rnd.choice([0, 1, 2, 5, 17, 64, 200, 1000, 4000]) + rnd.randrange(0, 40)
    data = make(size) if size else rnd.choice([b"", b" ", b"\n", b"7", b"-", b"x"])
    pieces, delay = chunks(data)
    for t, r in PAIRS:
        got = run(f"{HERE}/{t}.{suffix}", pieces, delay)
        want = run(f"{HERE}/{r}.ref", [data], 0.0)
        if got != want:
            fails += 1
            name = f"{HERE}/fail_{suffix}_{seed}_{case}_{t}.bin"
            open(name, "wb").write(data)
            print(f"MISMATCH {t} vs {r} case {case} ({len(data)} bytes, {len(pieces)} pieces): {got[0]} {got[1][:80]!r} {got[2][:120]!r} != {want[0]} {want[1][:80]!r} {want[2][:120]!r} -> {name}", flush=True)
        if want[0] != 0: errs += 1
        if t == "a" and got[0] == 0:
            m = model(data)
            if m is not None:
                modeled += 1
                a, h = m
                # Vu's remainder keeps the dividend's sign, and h can go negative: recompute exactly as Vu does
                hv = 0
                for x in a:
                    xm = abs(x) % 1000003
                    xm = -xm if x < 0 else xm
                    v = hv * 31 + xm
                    hv = abs(v) % 1000000007
                    hv = -hv if v < 0 else hv
                exp = f"{len(a)} {hv} {a[0] if a else 0} {a[-1] if a else 0} {len(data)}\n".encode()
                if got[1] != exp:
                    fails += 1
                    print(f"MODEL MISMATCH case {case}: {got[1][:100]!r} != {exp[:100]!r}", flush=True)
print(f"{suffix} seed {seed}: {count} inputs x {len(PAIRS)} pairs, {errs} error runs, {modeled} checked against the Python model, {fails} mismatches")
sys.exit(1 if fails else 0)
