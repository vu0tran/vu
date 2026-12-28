"""What a program still holds when it ends: how much, of which kind, and which function made it.

    left.py [-v] [NAME...]   cases/ whose path has a NAME in it, or a .vu file; -v: every place, not only the largest

Each program is linked with left.c, which keeps an account of the allocator's blocks. A case may leave as much as
cases/left.txt gives it (its name, bytes for each memory layout, and why), others USUAL bytes. Beyond that it's a
leak: exit status 1. Tasks run on one thread, so that a busy machine counts the same. On ARM64, macOS or Linux."""
import bisect, collections, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import dev

USUAL = 4096
LIBS = ["-lz", "-framework", "Security", "-framework", "CoreFoundation"] if dev.MAC else ["-lm", "-pthread"]
CC = "cc" if dev.MAC else dev.CLANG   # (left.c has functions without a frame of their own)
HELD = {"a text": "strclone strnew bytes str cat catint put putint view part piece header dup join chr lower upper replace repeat strip int float says hex",
        "a list": "push slice slicew own ownw reserve bytelist split chars list newlist fill extend copyw within",
        "a map": "store new rehash load add setop"}
KIND = {n: k for k, ns in HELD.items() for n in ns.split()}

def counted(s):
    def r(a, b):
        nonlocal s
        assert s.count(a) == 1, a
        s = s.replace(a, b)
    # (what a region holds goes with the region)
    say = lambda f: " cmpq $0,%fs:dxdepth@tpoff\n jne 77f\n call " + f + "\n77:\n"
    r("\ndxsmall:\n", "\ndxsmall:\n push %rdi\n call dxsmall0\n pop %rdi\n" + say("left_took") + " ret\ndxsmall0:\n")
    r("\ndxalloc:\n", "\ndxalloc:\n imul %rsi,%rdi\n jo .Lbounds\n mov $1,%esi\n push %rdi\n call dxalloc0\n pop %rdi\n" + say("left_took") + " ret\ndxalloc0:\n")
    # (a block that realloc moves would count as two: a new one, then)
    r("\nVdxregrow:\n", "\nVdxregrow:\n xor %eax,%eax\n ret\n")
    r("\nVdxfree:\n", "\nVdxfree:\n" + say("left_gave"))
    r("\n__wrap_malloc:\n", "\n__wrap_malloc:\n push %rdi\n call dxmalloc0\n pop %rdi\n" + say("left_tookc") + " ret\ndxmalloc0:\n")
    r("\n__wrap_calloc:\n", "\n__wrap_calloc:\n imul %rsi,%rdi\n jo .Lbounds\n mov $1,%esi\n push %rdi\n call dxcalloc0\n pop %rdi\n" + say("left_tookc") + " ret\ndxcalloc0:\n")
    r("\n__wrap_free:\n", "\n__wrap_free:\n mov $-1,%rsi\n call left_gave\n")
    r("\n__wrap_realloc:\n", "\n__wrap_realloc:\n push %rdi\n push %rsi\n sub $8,%rsp\n call dxrealloc0\n add $8,%rsp\n pop %rsi\n pop %rdi\n" + say("left_moved") + " ret\ndxrealloc0:\n")
    if "\ndxstrnew:\n" in s: r(" mov %rdi,16(%rax)\n mov %r8,24(%rax)\n ret\n", " mov %rdi,16(%rax)\n mov %r8,24(%rax)\n" + say("left_tooktext") + " ret\n")
    # (the ways past the allocator)
    if "\nVdxpiece:\n" in s: r("\nVdxpiece:\n", "\nVdxpiece:\n jmp Vdxpieceslow\n")
    if "\nVdxraw:\n" in s: r("\nVdxraw:\n", "\nVdxraw:\n jmp dxsmall\n")
    r(" mov %rcx,(%rax)\n mov %rax,(%rdx)\n1:\n mov $24,%esi\n jmp Vdxfree\n",
      " mov %rcx,(%rax)\n mov %rax,(%rdx)\n push %rdi\n mov %rax,%rdi\n mov $-1,%rsi\n call left_gave\n pop %rdi\n1:\n mov $24,%esi\n jmp Vdxfree\n")
    return s

def place(row):
    """(kind, function, bytes, blocks, the callers) of a line of left.c's."""
    w = row.split(" ")
    size, n, least, most = map(int, w[:4])
    names = [re.sub(r"\+\d+$", "", x) for x in w[4:]]
    mine = next((i for i, x in enumerate(names) if x.startswith("V") and not x.startswith("Vdx")), len(names))
    kind = next((KIND[x] for n in names[:mine] for x in [re.sub("^V?dx", "", n)] if x in KIND), "")
    if not kind: kind = "a value" if mine <= 1 and names else "of the C runtime"
    where = names[mine][1:].replace("__", ".") if mine < len(names) else "(outside the program)"
    return kind + (" of %d bytes" % least if least == most else " of %d to %d bytes" % (least, most)), where, size, n, " < ".join(w[4:12])

def called(tree):
    """The program with its main called by another, so that main's variables go too when it's through (they'd be left to the end of the process)."""
    if not re.search(r"^2 fn \d+ \d+ nmain r~void\n0 params", tree, re.M): return tree
    tree = re.sub(r"^(2 fn \d+ \d+ nmain)( r~void)$", r"\1_\2", tree, flags=re.M)
    return tree.rstrip("\n") + "\n" + "\n".join("%d %s %d %d%s" % (n, k, 9999990 + i, 9999990 + i, x) for i, (n, k, x) in enumerate(
        [(2, "fn", " nmain r~void"), (0, "params", ""), (1, "block", " i4"), (1, "exprstmt", ""), (1, "call", " y~void"), (0, "name", " nmain_")])) + "\n"

def left(emit, count, src, soa, tmp):
    """The places, or why there are none."""
    exe = Path(tmp) / ("%s-%s" % (src.stem, soa))
    env = dict(os.environ, VU_X64_SOA=soa)
    r = subprocess.run([dev.checker(), src], env=dict(dev.ENV, VU_X64_SOA=soa), capture_output=True)
    if r.returncode: return "front: " + r.stderr.decode()[:100]
    Path(str(exe) + ".tree").write_text(called(r.stdout.decode()))
    r = subprocess.run([emit, dev.tree_of(dev.D / "support.vu"), str(exe) + ".tree", "--macos" if dev.MAC else "--arm64"], env=env, capture_output=True)
    if r.returncode: return "refused: " + r.stderr.decode()[:100]
    Path(str(exe) + ".s").write_text(counted(r.stdout.decode()))
    own, libs = dev.glue_of(src)
    if dev.MAC: subprocess.run([dev.lowering(), str(exe) + ".s", "--macos", "--object", str(exe) + ".o"], check=True)
    else:
        with open(str(exe) + ".arm.s", "w") as f: subprocess.run([dev.lowering(), str(exe) + ".s"], stdout=f, check=True)
        subprocess.run(["as", str(exe) + ".arm.s", "-o", str(exe) + ".o"], check=True)
    subprocess.run(["cc", "-w", *([] if dev.MAC else ["-no-pie", dev.WRAP]), str(exe) + ".o", count, dev.runtime(True, own), *libs, *LIBS, "-o", exe], check=True)
    with tempfile.TemporaryDirectory() as cwd:
        try: r = subprocess.run([exe, *ARGS], env=dict(env, VU_LEFT=str(exe) + ".left", VU_THREADS="1"), cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        except subprocess.TimeoutExpired: return "over 120 s"
    want = src.with_suffix(".out")
    if want.exists() and not want.read_text().startswith("stops") and "exit %d\n%s" % (r.returncode, r.stdout.decode(errors="replace")) != want.read_text(errors="replace"):
        return "WRONG with the count: exit %d %r" % (r.returncode, r.stdout[:60])
    if r.returncode: return "stops with %d: %s" % (r.returncode, r.stderr.decode(errors="replace")[-160:].strip())   # (nothing is let go then)
    said = Path(str(exe) + ".left").read_text()
    if not dev.MAC: said = named(said, exe)
    return [place(l) for l in said.split("\n") if l and "vu_thread_guard" not in l]   # (the guard pages of a thread)

def named(said, exe):
    """Its addresses as names: Linux's loader knows only what a program exports."""
    syms = sorted((int(w[0], 16), w[2]) for w in (l.split() for l in subprocess.run(["nm", exe], capture_output=True, text=True).stdout.split("\n")) if len(w) == 3 and w[1] in "tT" and w[2][0] != "$")
    def name(m):
        at = int(m[1], 16); i = bisect.bisect_right(syms, (at, "~")) - 1
        return "%s+%d" % (syms[i][1], at - syms[i][0]) if i >= 0 else "?"
    return re.sub(r"@([0-9a-f]+)", name, said)

def main():
    global ARGS
    every = "-v" in sys.argv
    names = [x for x in sys.argv[1:] if x != "-v"]
    ARGS = []
    if "--" in names: ARGS, names = names[names.index("--") + 1:], names[:names.index("--")]
    files = [Path(x) for x in names if x.endswith(".vu")]
    cases = sorted((dev.D / "cases").glob("*.vu"))
    if not files or len(files) < len(names): files += [c for c in cases if not names or any(n in c.stem for n in names if not n.endswith(".vu"))]
    may = {}
    if (dev.D / "cases/left.txt").exists():
        for l in (dev.D / "cases/left.txt").read_text().split("\n"):
            if l and l[0] != "#": w = l.split(); may[w[0]] = (int(w[1]), int(w[2]))
    tmp = tempfile.TemporaryDirectory()
    if os.environ.get("KEEP"): tmp.cleanup(); tmp.name = os.environ["KEEP"]; os.makedirs(tmp.name, exist_ok=True)
    count = Path(tmp.name) / "left.o"
    subprocess.run([CC, "-O1", "-c", dev.D / "left.c", "-o", count], check=True)
    emit, _, _ = dev.emitter(True), dev.runtime(), dev.lowering()
    dev.tree_of(dev.D / "support.vu"); dev.checker()
    jobs = [(f, i) for f in files for i in (0, 1)]
    def one(job):
        try: return left(emit, count, job[0], str(job[1]), tmp.name)
        except (subprocess.CalledProcessError, AssertionError) as e: return "not built: " + str(e)[:200]
    bad = said = 0
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 0)) or len(dev.CORES)) as pool:
        for (f, soa), got in zip(jobs, pool.map(one, jobs)):
            if isinstance(got, str):
                fine = got[:5] == "stops" or soa and got[:5] == "front"   # (compile.sh takes the other layout then)
                bad += not fine
                if every or not fine: print(f.stem, soa, got)
                continue
            said += 1
            total, bound = sum(x[2] for x in got), may.get(f.stem, (USUAL, USUAL))[soa]
            if total <= bound and not every: continue
            bad += total > bound
            print("%s, layout %d: %d bytes in %d blocks left, %d allowed" % (f.stem, soa, total, sum(x[3] for x in got), bound))
            sums = collections.OrderedDict()
            for kind, where, size, n, who in got:
                x = sums.setdefault((kind, where), [0, 0, who]); x[0] += size; x[1] += n
            for (kind, where), (size, n, who) in sorted(sums.items(), key=lambda x: -x[1][0])[:None if every else 6]:
                print("  %9d bytes %7d x %s, made in %s%s" % (size, n, kind, where, "  [" + who + "]" if every else ""))
    print("%d programs counted, %d with too much left or not counted" % (said, bad))
    sys.exit(bad > 0)

if __name__ == "__main__": main()
