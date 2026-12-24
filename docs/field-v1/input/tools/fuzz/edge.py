#!/usr/bin/env python3
"""edge.py: hand-picked inputs and ways of delivering them; every build of every program against the
baseline compiler's build of the same source (rc, stdout, stderr)."""
import os, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__))
PROGS = ["a", "a2", "b", "c", "c2", "c3", "c4", "d", "e", "e3", "h"]
FLAVORS = sys.argv[1:] or ["def", "low", "sanlow"]
def run(binary, data=None, pieces=None, delay=0.0, stdin=None):
    if stdin is not None:
        p = subprocess.run([binary], stdin=stdin, capture_output=True); return p.returncode, p.stdout, p.stderr
    p = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    fd = p.stdin.fileno()
    try:
        for c in (pieces if pieces is not None else [data]):
            v = memoryview(c)
            while len(v): v = v[os.write(fd, v):]
            if delay: time.sleep(delay)
    except BrokenPipeError: pass
    try: p.stdin.close()
    except BrokenPipeError: pass
    out = p.stdout.read(); err = p.stderr.read(); p.wait()
    return p.returncode, out, err
def split_at(d, *cuts):
    out, last = [], 0
    for c in list(cuts) + [len(d)]:
        out.append(d[last:c]); last = c
    return [x for x in out if x]
K = 65536
def digits(n, sep=b" "):   # n bytes of "7 7 7 ..."
    return (b"7" + sep) * (n // 2) + (b"7" if n % 2 else b"")
CASES = []
for n in (K - 2, K - 1, K, K + 1, K + 2, 2 * K - 1, 2 * K, 2 * K + 1):
    d = digits(n); CASES.append((f"{n} bytes at once", d, [d], 0))
    CASES.append((f"{n} bytes in 64 KB pieces", d, split_at(d, *range(K, n, K)), 0.001))
d = digits(K - 3) + b"123456789012345678 5 6\n"
CASES.append(("word across the 64 KB mark, cut inside it", d, split_at(d, K), 0.002))
CASES.append(("word across the 64 KB mark, cut after its sign", digits(K - 2) + b" -42 1\n", split_at(digits(K - 2) + b" -42 1\n", K), 0.002))
d = digits(K + 10) + b" -"; CASES.append(("lone minus at the end", d, split_at(d, K, len(d) - 1), 0.002))
d = digits(K + 10) + b" -\n"; CASES.append(("lone minus then newline", d, split_at(d, K, len(d) - 2), 0.002))
d = b"9" * 200000; CASES.append(("one 200,000-digit word", d, split_at(d, K, 2 * K, 3 * K), 0.001))
d = b"9" * 200000 + b"\n"; CASES.append(("one 200,000-digit word and a newline", d, split_at(d, K, 2 * K, 3 * K), 0.001))
d = b" \n\t" * 70000; CASES.append(("210,000 bytes of whitespace", d, split_at(d, K, 2 * K, 3 * K), 0.001))
d = b" " * 70000 + b"5"; CASES.append(("whitespace then one digit, no newline", d, split_at(d, K, 70000), 0.001))
d = digits(70000) + b" x12 " + digits(70000); CASES.append(("bad word after 70,000 bytes", d, split_at(d, K, 2 * K), 0.001))
d = digits(70000) + b" 9223372036854775807 9223372036854775808 1"; CASES.append(("overflow after 70,000 bytes", d, split_at(d, K, 70010), 0.001))
d = digits(70000) + b" 9223372036854775807 -9223372036854775808 0000000000000000000000000000000000012 -0 +0 1"; CASES.append(("limits and long zeros after 70,000 bytes", d, split_at(d, K, 70020, 70045), 0.001))
d = digits(70000) + b" +5 1"; CASES.append(("plus sign after 70,000 bytes", d, split_at(d, K), 0.001))
d = digits(70000) + b"\x00 1 2"; CASES.append(("NUL after 70,000 bytes", d, split_at(d, K), 0.001))
d = digits(70000) + b" 1\xc2\xa02 3"; CASES.append(("no-break space after 70,000 bytes", d, split_at(d, K), 0.001))
d = digits(70000) + b" 12\r\n13\x0b14\x0c15\r16"; CASES.append(("every ASCII space kind", d, split_at(d, K, 70005, 70009), 0.001))
d = digits(K, b"\n"); CASES.append(("65,536 bytes by 512", d, [d[i:i + 512] for i in range(0, len(d), 512)], 0))
d = digits(3 * K) ; CASES.append(("196,608 bytes by 1", d, None, 0))
d = (b"123456789 " * 30000); CASES.append(("300,000 bytes by 4,093", d, [d[i:i + 4093] for i in range(0, len(d), 4093)], 0.0002))
fails = 0; runs = 0
for p in PROGS:
    for name, data, pieces, delay in CASES:
        if pieces is None:
            if p not in ("a", "c2"): continue
            pieces = [data[i:i + 1] for i in range(len(data))]
        want = run(f"{H}/{p}.ref", data)
        for fl in FLAVORS:
            got = run(f"{H}/{p}.{fl}", pieces=pieces, delay=delay); runs += 1
            if got != want:
                fails += 1
                print(f"MISMATCH {p}.{fl} [{name}]: {got[0]} {got[1][:80]!r} {got[2][:200]!r} != {want[0]} {want[1][:80]!r} {want[2][:200]!r}", flush=True)
    # not a pipe: a directory (the read fails), /dev/null, a closed descriptor, a regular file
    for name, opener in (("a directory", lambda: os.open("/", os.O_RDONLY)), ("/dev/null", lambda: os.open("/dev/null", os.O_RDONLY)), ("a file", lambda: os.open(f"{H}/in_big.txt", os.O_RDONLY))):
        fd = opener(); want = run(f"{H}/{p}.ref", stdin=fd); os.close(fd)
        for fl in FLAVORS:
            fd = opener(); got = run(f"{H}/{p}.{fl}", stdin=fd); os.close(fd); runs += 1
            if got != want:
                fails += 1
                print(f"MISMATCH {p}.{fl} [stdin is {name}]: {got[0]} {got[1][:80]!r} {got[2][:200]!r} != {want[0]} {want[1][:80]!r} {want[2][:200]!r}", flush=True)
        if name == "a directory" and p == "a": print("  (a directory gives:", want[0], want[2][:100], ")")
print(f"edge: {runs} runs, {fails} mismatches")
