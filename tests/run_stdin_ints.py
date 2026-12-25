#!/usr/bin/env python3
"""os.read_stdin() followed by a loop that pushes its words as Ints (tests/stdin_ints/*.vu): the read
decodes the complete words between its reads (vu_os_read_stdin_ints in the runtime), and the result
must be what decoding the whole text afterwards gives, whatever the input and however it arrives.

Each program is built twice: as shipped, and with the early decode starting at the first byte into a
4-element buffer and reporting what it handed over (VU_CDEFS="VU_SINTS_MIN=1 VU_SINTS_CAP0=4
VU_SINTS_STAT"). Every run's exit code, stdout and stderr are compared with a Python model of the
program: the split on ASCII whitespace, int()'s rules and its two error messages, the first bad
word winning. The inputs: sizes around the 64 KB where the early decode starts, words cut by a
read, signs, every kind of whitespace, limits, overflow, malformed words, no final separator, and
seeded random texts; each delivered at once, in pieces with pauses, and from a file. A read that
fails (standard input is a directory) is checked too.

The read also pauses for a few microseconds between small reads from a pipe, so that a writer of
small pieces doesn't wake it for each (vu_rnap_after in the runtime). The second build pauses from
the first byte on (VU_RNAP_FROM=1) and reports its reads and pauses (VU_RNAP_STAT); one more build
reports them with the shipped settings. Checked: no pause for a file, for a few bytes or for /dev/null;
pauses given up for a writer whose pieces come 3 ms apart; and the same results throughout.

run_stdin_ints.py [--keep DIR]: prints a line per failure and a summary; exit 1 on any failure.
VU_STDIN_INTS_FLAGS="--san": more options for every build (a sanitizer's report then fails the run it
is in, its text being no part of what the model expects).

When the loop is the text's only reader, the read lets go of the text it has decoded (vu_sints_drop):
the drop programs, and the library's scan.ints. Checked: which programs' C asks for it (not one whose
text is read again later, drop_later, or any of the programs above, which print the text's length);
that the second build reports bytes let go whenever it reports words handed over, and only for those
programs; the same results as the model for every input and delivery; and that a 48 MB input then
peaks at least 32 MB lower than in the program that keeps its text."""
import os, random, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
VU = os.environ.get("VU", os.path.join(HERE, "..", "vu"))
# program: (does the early decode hand words to its loop, the take its C must contain)
# (a list kept narrow, vu_nl, takes nothing: narrow and twice are here for what the read and the loop
# do without it, and their C must not have the decoding read)
PROGS = {"narrow": (False, None), "wide": (True, "VU_SINTS_TAKE("), "before": (True, "VU_SINTS_TAKE("),
         "filled": (False, "VU_SINTS_TAKE("), "twice": (False, None), "param": (False, None), "tasks": (True, None), "library": (True, None),
         # (a list that a loop worth threads reads in runs is a vu_nl at 8 bytes an element until that
         # loop looks at it: it takes the words. Not once it has a buffer (runs_popped, by then at a
         # byte an element too); replaced by an empty list it is a plain list (runs_reset))
         "runs": (True, "VU_SINTS_TAKE_NL("), "runs_before": (True, "VU_SINTS_TAKE_NL("), "runs_popped": (False, "VU_SINTS_TAKE_NL("),
         "runs_reset": (True, "VU_SINTS_TAKE("),
         # (the loop is the text's only reader: DROPS)
         "drop": (True, "VU_SINTS_TAKE("), "drop_before": (True, "VU_SINTS_TAKE("), "drop_filled": (False, "VU_SINTS_TAKE("),
         "drop_literal": (False, "VU_SINTS_TAKE("), "drop_twice": (True, "VU_SINTS_TAKE("), "drop_later": (True, "VU_SINTS_TAKE(")}
# (the programs whose read lets go of the text it has decoded; the two whose list isn't empty at the
# read ask for it too, and decode nothing)
DROPS = ("drop", "drop_before", "drop_twice", "library")
DROP_ASKS = DROPS + ("drop_filled", "drop_literal")
LOW = "VU_SINTS_MIN=1 VU_SINTS_CAP0=4 VU_SINTS_STAT VU_RNAP_FROM=1 VU_RNAP_ON=1 VU_RNAP_STAT"
WS = b" \t\n\r\x0b\x0c"
I64 = 1 << 63


def parse(word):
    """int(word): (value, None) or (None, the error's text as bytes)."""
    body = word[1:] if word[:1] in (b"+", b"-") else word
    shown = word[:100].split(b"\x00")[0]          # the message shows 100 bytes at most, and stops at a NUL
    if not body or not all(48 <= c <= 57 for c in body):
        return None, b"not an Int: '" + shown + b"'"
    digits = body.lstrip(b"0") or b"0"
    v = int(digits) * (-1 if word[:1] == b"-" else 1) if len(digits) <= 19 else I64
    if not -I64 <= v < I64:
        return None, b"'" + shown + b"' is too large for an Int"
    return v, None


def words(data):
    out, cur = [], bytearray()
    for c in data:
        if c in WS:
            if cur: out.append(bytes(cur)); cur = bytearray()
        else: cur.append(c)
    if cur: out.append(bytes(cur))
    return out


def model(prog, data):
    """(exit code, stdout, stderr) the program must give."""
    a = []
    for w in words(data):
        v, err = parse(w)
        if err is not None: return 1, b"", b"error: " + err + b"\n"
        a.append(v)
    h = 0
    for x in a:
        m = abs(x) % 1000003                      # Vu's % keeps the dividend's sign
        h = (h * 31 + (-m if x < 0 else m) + 1000003) % 1000000007
    first, last = (a[0], a[-1]) if a else (0, 0)
    line = f"{len(a)} {h} {first} {last} {len(data)}"
    if prog == "library" or (prog.startswith("drop") and prog != "drop_later"): line = f"{len(a)} {h} {first} {last}"
    if prog in ("filled", "drop_filled", "drop_literal"): line += " 7 -8"
    if prog.startswith("runs"):
        # (the loop that reads the list in runs; Vu's % keeps the dividend's sign)
        vmod = lambda x, m: -(-x % m) if x < 0 else x % m
        r = 0
        for j in range(3):
            s = 0
            for x in a: s = vmod(s + vmod(x, 1000) * (j + 1), 1000003)
            r = (r * 31 + s + 1000003) % 1000000007
        line += f" {r}"
    if prog in ("runs_popped", "runs_reset"):
        # (the list's first contents, read by its loop before the read)
        b = [k * 37 % 200 - 100 for k in range(40)]
        q = 0
        for j in range(3): q = (q * 31 + vmod(sum(b[j + i] * b[i] for i in range(38)), 1000003) + 1000003) % 1000000007
        line += f" {q}"
    if prog == "tasks": line += " 1225"
    return 0, (line + "\n").encode(), b""


def run(binary, pieces=None, delay=0.0, stdin=None):
    if stdin is not None:
        p = subprocess.run([binary], stdin=stdin, capture_output=True, timeout=120)
        return p.returncode, p.stdout, p.stderr
    p = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    fd = p.stdin.fileno()
    try:
        for c in pieces:
            view = memoryview(c)                  # (straight to the pipe, every byte in order)
            while len(view): view = view[os.write(fd, view):]
            if delay: time.sleep(delay)
    except BrokenPipeError:
        pass
    try: p.stdin.close()
    except BrokenPipeError: pass
    out, err = p.stdout.read(), p.stderr.read()
    p.wait(120)
    return p.returncode, out, err


def cut(data, *at):
    out, last = [], 0
    for c in list(at) + [len(data)]:
        if c > last: out.append(data[last:c]); last = c
    return out


def sevens(n, sep=b" "):
    return (b"7" + sep) * (n // 2) + (b"7" if n % 2 else b"")


def cases():
    """(name, the bytes, [(pieces, pause)...])"""
    K = 65536
    out = []
    def add(name, data, *deliveries):
        out.append((name, data, [([data], 0.0)] + list(deliveries)))
    for d in (b"", b" ", b"\n", b"7", b"-", b"+", b"x", b"7\n", b" 7", b"-7 +8 -0 +0 007\n", b"1 2 3 -4 5\n6 7"):
        add(repr(d), d, ([d[i:i + 1] for i in range(len(d))], 0.0005))
    for n in (K - 1, K, K + 1, 2 * K, 2 * K + 1):
        d = sevens(n)
        add(f"{n} bytes", d, (cut(d, *range(K, n, K)), 0.001), ([d[i:i + 512] for i in range(0, n, 512)], 0.0))
    tail = sevens(K - 3)
    d = tail + b"123456789012345678 5 6\n"; add("a word across the 64 KB mark", d, (cut(d, K), 0.002), (cut(d, K - 3, K + 1), 0.002))
    d = sevens(K - 2) + b" -42 1\n"; add("a read ends after a sign", d, (cut(d, K), 0.002))
    d = sevens(K + 10) + b" -"; add("a lone minus at the end", d, (cut(d, K, len(d) - 1), 0.002))
    d = sevens(K + 10) + b" -\n5"; add("a lone minus, then more", d, (cut(d, K, len(d) - 3), 0.002))
    d = b"9" * 200000; add("one 200,000-digit word", d, (cut(d, K, 2 * K, 3 * K), 0.001))
    d = b" \n\t" * 70000; add("210,000 bytes of whitespace", d, (cut(d, K, 2 * K, 3 * K), 0.001))
    d = b" " * 70000 + b"5"; add("whitespace, then one digit and no separator", d, (cut(d, K, 70000), 0.001))
    d = sevens(70000) + b" x12 " + sevens(70000); add("a bad word after 70,000 bytes", d, (cut(d, K, 2 * K), 0.001))
    d = sevens(70000) + b" 12x 99999999999999999999 y"; add("three bad words: the first is reported", d, (cut(d, K, 70006), 0.001))
    d = sevens(70000) + b" 9223372036854775807 9223372036854775808 1"; add("one past the largest Int", d, (cut(d, K, 70010), 0.001))
    d = sevens(70000) + b" -9223372036854775808 -9223372036854775809 1"; add("one past the smallest Int", d, (cut(d, K, 70011), 0.001))
    d = sevens(70000) + b" 9223372036854775807 -9223372036854775808 999999999999999999 1000000000000000000 -999999999999999999 -1000000000000000000 " \
        + b"0" * 40 + b"12 -" + b"0" * 30 + b"7 -0 +0 +5 1"
    add("the limits, 18 and 19 digits, long zeros, plus signs", d, (cut(d, K, 70020, 70045, 70100), 0.001), ([d[i:i + 61] for i in range(0, len(d), 61)], 0.0))
    d = sevens(70000) + b"\x00 1 2"; add("a NUL in a word", d, (cut(d, K), 0.001))
    d = sevens(70000) + b" 1\xc2\xa02 3"; add("a no-break space is not a separator", d, (cut(d, K), 0.001))
    d = sevens(70000) + b" 12\r\n13\x0b14\x0c15\r16\t17"; add("every ASCII separator", d, (cut(d, K, 70005, 70009), 0.001))
    d = sevens(70000) + b" 1e5"; add("an exponent", d, (cut(d, K), 0.001))
    d = sevens(70000) + b" --1"; add("two signs", d, (cut(d, K, 70002), 0.001))
    d = sevens(70000) + b" 1- 2"; add("a sign after the digits", d, (cut(d, K), 0.001))
    d = b"123456789 " * 30000; add("300,000 bytes by 4,093", d, ([d[i:i + 4093] for i in range(0, len(d), 4093)], 0.0002))
    d = b"\n".join(b"%d" % (i * 7919 % 2000003 - 1000000) for i in range(150000)); add("150,000 lines", d, (cut(d, 1, K + 1, 5 * K), 0.001))
    rnd = random.Random(20261223)
    special = [b"9223372036854775808", b"-", b"+", b"1e5", b"abc", b"12ab", b"0x1f", b"1.5", b"\xff\xfe", b"1_000", b"1,2", b"--1", b"7-"]
    for k in range(40):
        size = rnd.choice([3, 20, 300, 5000, 70000, 140000])
        parts, n = [], 0
        while n < size:
            t = b"%d" % rnd.randrange(-10 ** rnd.randrange(1, 19), 10 ** rnd.randrange(1, 19))
            s = rnd.choice([b" ", b"\n", b"\r\n", b"\t", b"  ", b" \x0b", b"\x0c"])
            parts += [t, s]; n += len(t) + len(s)
        if k % 3 == 1: parts[2 * rnd.randrange(len(parts) // 2)] = rnd.choice(special)
        d = b"".join(parts)
        if k % 2: d = d.rstrip(WS)
        at = sorted(rnd.sample(range(1, len(d)), min(len(d) - 1, rnd.randrange(1, 9)))) if len(d) > 1 else []
        small = [d[i:i + 1] for i in range(len(d))] if len(d) <= 300 else [d[i:i + 997] for i in range(0, len(d), 997)]
        add(f"random text {k} ({len(d)} bytes)", d, (cut(d, *at), 0.0007), (small, 0.0))
    return out


def main():
    keep = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--keep" else None
    work = keep or tempfile.mkdtemp()
    os.makedirs(work, exist_ok=True)
    fails = []
    for p, (_, take) in PROGS.items():
        src = os.path.join(HERE, "stdin_ints", p + ".vu")
        # (the runs programs' low build also looks at their lists from 16 elements on, not 2^20)
        for flavor, env in (("def", {}), ("low", {"VU_CDEFS": LOW + (" VU_NL_MIN=16" if p.startswith("runs") else "")})):
            r = subprocess.run([VU, "build", src, *os.environ.get("VU_STDIN_INTS_FLAGS", "").split(), "-o", f"{work}/{p}.{flavor}", "--emit-c", f"{work}/{p}.{flavor}.c"],
                               env={**os.environ, **env}, capture_output=True)
            if r.returncode != 0:
                print(f"FAIL  build {p} ({flavor}): {r.stderr.decode(errors='replace')[:400]}"); return 1
        # (the C says which loops take the words, and that the read is the one that decodes them)
        c = open(f"{work}/{p}.def.c").read()
        decodes = "!vu_os_read_stdin_ints(" in c          # (the call; the runtime's definition is there in every program)
        if take and take + "_t" not in c: fails.append(f"{p}: no {take}...) in its C")
        if take and not decodes: fails.append(f"{p}: its read is not vu_os_read_stdin_ints")
        if p in ("param", "narrow", "twice") and (decodes or "vu_sints _t" in c): fails.append(f"{p}: its read decodes, with no loop to take the words")
        if ("vu_sints_drop(&_t" in c) != (p in DROP_ASKS): fails.append(f"{p}: its read {'lets go of' if p not in DROP_ASKS else 'keeps'} the text it has decoded")
    runs = handed = let_go = 0
    for name, data, deliveries in cases():
        path = f"{work}/in.bin"
        open(path, "wb").write(data)
        nwords = len(words(data))
        for p, (takes, _) in PROGS.items():
            want = model(p, data)
            for flavor in ("def", "low"):
                results = [(f"delivery {i}", run(f"{work}/{p}.{flavor}", pieces, pause)) for i, (pieces, pause) in enumerate(deliveries)]
                with open(path, "rb") as f: results.append(("a file", run(f"{work}/{p}.{flavor}", stdin=f)))
                for how, (rc, out, err) in results:
                    runs += 1
                    notes = [l for l in err.split(b"\n") if l.startswith(b"sints: ")]
                    rnap = [l for l in err.split(b"\n") if l.startswith(b"rnap: ")]
                    sdrop = [l for l in err.split(b"\n") if l.startswith(b"sdrop: ")]
                    rest = b"".join(l + b"\n" for l in err.split(b"\n") if l and not l.startswith((b"sints: ", b"rnap: ", b"sdrop: ")))
                    if len(sdrop) != (len(notes) if p in DROPS else 0):
                        fails.append(f"{p}.{flavor} [{name}, {how}]: {len(notes)} reports of words handed over, {len(sdrop)} of bytes let go")
                    if sdrop and how == "a file" and want[0] == 0 and nwords >= 2 and int(sdrop[0].split()[1]) <= 0:
                        fails.append(f"{p}.{flavor} [{name}, {how}]: {sdrop[0]!r}")
                    if sdrop: let_go += 1
                    if (rc, out, rest) != want:
                        fails.append(f"{p}.{flavor} [{name}, {how}]: {rc} {out[:80]!r} {rest[:160]!r}, want {want[0]} {want[1][:80]!r} {want[2][:160]!r}")
                    if notes and (flavor == "def" or not takes):
                        fails.append(f"{p}.{flavor} [{name}, {how}]: reported {notes[0]!r}")
                    if flavor == "low" and takes and notes: handed += 1
                    if flavor == "low" and len(rnap) != (2 if p in ("twice", "drop_twice") and want[0] == 0 else 1): fails.append(f"{p}.{flavor} [{name}, {how}]: {len(rnap)} reports of its reads")
                    if flavor == "low" and how == "a file" and any(b" 0 pauses, " not in l for l in rnap):
                        fails.append(f"{p}.{flavor} [{name}, {how}]: {rnap[0]!r} for a file")
                    # (from a file the whole text is in before the last read: every word but perhaps the last was decoded early)
                    if flavor == "low" and takes and how == "a file" and want[0] == 0 and nwords >= 2 and not notes:
                        fails.append(f"{p}.{flavor} [{name}, {how}]: nothing was decoded during the read")
    # a read that fails
    for p in PROGS:
        for flavor in ("def", "low"):
            fd = os.open("/", os.O_RDONLY)
            rc, out, err = run(f"{work}/{p}.{flavor}", stdin=fd); os.close(fd); runs += 1
            if rc != 1 or out or not err.startswith(b"error: can't read standard input: "):
                fails.append(f"{p}.{flavor} [standard input is a directory]: {rc} {out[:80]!r} {err[:160]!r}")
    # the pauses between small reads from a pipe, with the shipped thresholds (on wherever this runs:
    # shipped, only macOS pauses), and then as shipped: off macOS, no writer gets a pause
    src = os.path.join(HERE, "stdin_ints", "narrow.vu")
    r = subprocess.run([VU, "build", src, *os.environ.get("VU_STDIN_INTS_FLAGS", "").split(), "-o", f"{work}/narrow.rnap"],
                       env={**os.environ, "VU_CDEFS": "VU_RNAP_STAT VU_RNAP_ON=1"}, capture_output=True)
    r2 = subprocess.run([VU, "build", src, *os.environ.get("VU_STDIN_INTS_FLAGS", "").split(), "-o", f"{work}/narrow.shipped"],
                        env={**os.environ, "VU_CDEFS": "VU_RNAP_STAT"}, capture_output=True)
    if r.returncode != 0 or r2.returncode != 0: fails.append("build narrow (VU_RNAP_STAT): " + (r.stderr + r2.stderr).decode(errors="replace")[:300])
    else:
        def rnap_of(err): return [l for l in err.split(b"\n") if l.startswith(b"rnap: ")]
        small = b"1 2 3\n"
        big = sevens(60000)
        slow = [big[i:i + 500] for i in range(0, 30000, 500)]             # 60 pieces, 3 ms apart
        # (a check of how the pauses went depends on when the writer's pieces arrive: on a starved
        # machine it gets three tries; the output must be right every time)
        for what, go, data, ok, tries in (
                ("a few bytes", lambda: run(f"{work}/narrow.rnap", [small]), small, lambda l: l.endswith(b" 0 pauses, never looked"), 1),
                ("/dev/null", lambda: run(f"{work}/narrow.rnap", stdin=subprocess.DEVNULL), b"", lambda l: l.endswith(b" 0 pauses, never looked"), 1),
                ("a slow writer", lambda: run(f"{work}/narrow.rnap", slow, 0.003), big[:30000], lambda l: l.endswith(b" gave up") and int(l.split()[3]) <= 16, 3)):
            for attempt in range(tries):
                got = go()
                runs += 1
                lines = rnap_of(got[2])
                rest = b"".join(l + b"\n" for l in got[2].split(b"\n") if l and not l.startswith(b"rnap: "))
                if (got[0], got[1], rest) != model("narrow", data): fails.append(f"narrow.rnap [{what}]: {got[0]} {got[1][:80]!r} {rest[:160]!r}")
                if len(lines) == 1 and ok(lines[0]): break
                if attempt == tries - 1: fails.append(f"narrow.rnap [{what}]: {lines!r}")
        open(f"{work}/in.bin", "wb").write(big)
        with open(f"{work}/in.bin", "rb") as f: got = run(f"{work}/narrow.rnap", stdin=f)
        runs += 1
        if rnap_of(got[2]) != [b"rnap: 1 reads, 0 pauses, never looked"] or got[:2] != model("narrow", big)[:2]: fails.append(f"narrow.rnap [a file]: {got[0]} {got[1][:80]!r} {got[2][:160]!r}")
        # (pauses of 100 ms, pieces half a millisecond apart: each pause comes back to a full pipe, so
        # the writer waited, and the fourth ends them)
        r3 = subprocess.run([VU, "build", src, *os.environ.get("VU_STDIN_INTS_FLAGS", "").split(), "-o", f"{work}/narrow.long"],
                            env={**os.environ, "VU_CDEFS": "VU_RNAP_STAT VU_RNAP_ON=1 VU_RNAP_MIN=100000 VU_RNAP_FIRST=100000 VU_RNAP_MAX=100000"}, capture_output=True)
        if r3.returncode != 0: fails.append("build narrow (long pauses): " + r3.stderr.decode(errors="replace")[:300])
        else:
            wide = sevens(300000)
            for attempt in range(3):
                got = run(f"{work}/narrow.long", [wide[i:i + 512] for i in range(0, len(wide), 512)], 0.0005)
                runs += 1
                lines = rnap_of(got[2])
                if got[:2] != model("narrow", wide)[:2]: fails.append(f"narrow.long [a pipe that fills during every pause]: {got[0]} {got[1][:80]!r}")
                if len(lines) == 1 and lines[0].endswith(b" gave up") and int(lines[0].split()[3]) <= 4: break
                if attempt == 2: fails.append(f"narrow.long [a pipe that fills during every pause]: {lines!r}")
        # (as shipped: 120 pieces of 500 bytes with no wait between them pause on macOS and nowhere else)
        got = run(f"{work}/narrow.shipped", [big[i:i + 500] for i in range(0, 60000, 500)])
        runs += 1
        lines = rnap_of(got[2])
        if got[:2] != model("narrow", big)[:2] or len(lines) != 1 or (sys.platform != "darwin" and b" 0 pauses, " not in lines[0]):
            fails.append(f"narrow.shipped [quick small pieces]: {got[0]} {got[1][:80]!r} {lines!r}")
    # fs.read of a pipe gathers small pieces the same way (/dev/stdin, a named pipe); a file is read
    # as before, with no look at pauses at all
    src = os.path.join(HERE, "stdin_ints", "fsread.vu")
    r = subprocess.run([VU, "build", src, *os.environ.get("VU_STDIN_INTS_FLAGS", "").split(), "-o", f"{work}/fsread.rnap"],
                       env={**os.environ, "VU_CDEFS": "VU_RNAP_STAT VU_RNAP_ON=1 VU_RNAP_FROM=1"}, capture_output=True)
    if r.returncode != 0: fails.append("build fsread (VU_RNAP_STAT): " + r.stderr.decode(errors="replace")[:300])
    else:
        def hashed(data):
            h = 0
            for b in data: h = (h * 131 + b) % 1000000007
            return f"{len(data)} {h}\n".encode()
        def rnap_of(err): return [l for l in err.split(b"\n") if l.startswith(b"rnap: ")]
        rnd = random.Random(11)
        body = bytes(rnd.randrange(32, 127) for _ in range(300000))
        for what, pieces, delay, ok, tries in (
                ("nothing", [], 0.0, lambda l: l == [b"rnap: 0 reads, 0 pauses, never looked"], 1),
                ("one byte", [b"x"], 0.0, lambda l: len(l) == 1 and b" 0 pauses, " not in l[0][:0] and l[0].startswith(b"rnap: 1 reads, "), 1),
                ("quick small pieces", [body[i:i + 512] for i in range(0, len(body), 512)], 0.0,
                 lambda l: len(l) == 1 and int(l[0].split()[3]) >= 1 and int(l[0].split()[1]) < 586, 3),
                ("pieces of 64 KB", [body[i:i + 65536] for i in range(0, len(body), 65536)], 0.0, lambda l: len(l) == 1, 1),
                ("a slow writer", [body[i:i + 500] for i in range(0, 30000, 500)], 0.003,
                 lambda l: len(l) == 1 and l[0].endswith(b" gave up") and int(l[0].split()[3]) <= 16, 3)):
            data = b"".join(pieces)
            for attempt in range(tries):
                got = run(f"{work}/fsread.rnap", pieces, delay)
                runs += 1
                if (got[0], got[1]) != (0, hashed(data)): fails.append(f"fsread.rnap [{what}]: {got[0]} {got[1][:80]!r} {got[2][:160]!r}")
                if ok(rnap_of(got[2])): break
                if attempt == tries - 1: fails.append(f"fsread.rnap [{what}]: {rnap_of(got[2])!r}")
        open(f"{work}/body.bin", "wb").write(body)
        for what, argv, stdin in (("a file by its path", [f"{work}/body.bin"], subprocess.DEVNULL), ("/dev/stdin, a file", [], open(f"{work}/body.bin", "rb"))):
            g = subprocess.run([f"{work}/fsread.rnap", *argv], stdin=stdin, capture_output=True, timeout=120)
            runs += 1
            if (g.returncode, g.stdout, g.stderr) != (0, hashed(body), b""): fails.append(f"fsread.rnap [{what}]: {g.returncode} {g.stdout[:80]!r} {g.stderr[:160]!r}")
            if stdin is not subprocess.DEVNULL: stdin.close()
        fifo = f"{work}/body.fifo"
        os.mkfifo(fifo)
        g = subprocess.Popen([f"{work}/fsread.rnap", fifo], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        wfd = -1
        for _ in range(1000):                     # (the reader's open comes first: up to 10 s for it)
            try: wfd = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK); break
            except OSError: time.sleep(0.01)
        if wfd < 0: g.kill(); g.wait(); fails.append("fsread.rnap [a named pipe]: never opened for reading")
        else:
            os.set_blocking(wfd, True)
            for i in range(0, len(body), 512):
                view = memoryview(body[i:i + 512])
                while len(view): view = view[os.write(wfd, view):]
            os.close(wfd)
            out, err = g.communicate(timeout=120)
            runs += 1
            if (g.returncode, out) != (0, hashed(body)) or len(rnap_of(err)) != 1: fails.append(f"fsread.rnap [a named pipe]: {g.returncode} {out[:80]!r} {err[:160]!r}")
    # peak memory: a 48 MB input of 6,000,000 words, from a file and through a pipe. The program that
    # keeps its text holds the text and the list; the one whose loop is the text's only reader, the list
    # and a buffer. (Not under a sanitizer, which keeps freed memory.)
    if not os.environ.get("VU_STDIN_INTS_FLAGS"):
        big = b"".join(b"%07d\n" % (i * 7919 % 9999991) for i in range(6000000))
        open(f"{work}/big.bin", "wb").write(big)
        def peak(prog, piped):
            with open(f"{work}/big.bin", "rb") as f:
                feeder = subprocess.Popen(["cat"], stdin=f, stdout=subprocess.PIPE) if piped else None
                c = subprocess.Popen([f"{work}/{prog}.def"], stdin=feeder.stdout if piped else f, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                if piped: feeder.stdout.close()
                out = c.stdout.read(); c.stderr.read()
                _, status, ru = os.wait4(c.pid, 0)
                c.returncode = os.waitstatus_to_exitcode(status)
                if piped: feeder.wait()
            return c.returncode, out, ru.ru_maxrss * (1 if sys.platform == "darwin" else 1024)
        for piped in (False, True):
            how = "a pipe" if piped else "a file"
            kept, let = peak("wide", piped), peak("drop", piped)
            runs += 2
            if (kept[0], kept[1]) != model("wide", big)[:2]: fails.append(f"wide.def [48 MB, {how}]: {kept[0]} {kept[1][:80]!r}")
            if (let[0], let[1]) != model("drop", big)[:2]: fails.append(f"drop.def [48 MB, {how}]: {let[0]} {let[1][:80]!r}")
            if kept[2] - let[2] < 32 << 20: fails.append(f"drop.def [48 MB, {how}]: peak {let[2] >> 20} MB, and {kept[2] >> 20} MB keeping the text")
            print(f"peak memory, 48 MB from {how}: {kept[2] >> 20} MB keeping the text, {let[2] >> 20} MB letting it go")
    for f in fails[:25]: print("FAIL ", f)
    if os.environ.get("VU_STDIN_INTS_ALL"):
        for f in fails[25:]: print("FAIL ", f)
    print(f"stdin ints: {runs} runs of {len(PROGS)} programs, {handed} with words decoded during the read, {let_go} with text let go, {len(fails)} failed")
    if not keep:
        import shutil; shutil.rmtree(work, ignore_errors=True)
    return 1 if fails or handed == 0 or let_go == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
