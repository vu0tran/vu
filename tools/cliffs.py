#!/usr/bin/env python3
"""cliffs.py [--json OUT.json] [--confirm] [GROUP|FILE.vu ...]: does saying the same thing another way
lose an optimization?

Each program is rewritten in ways that keep its meaning (the rewrites below), one kind of rewrite at
a time, and the compiler is asked about the original and about each rewritten copy: the C it writes
(no C compiler run) and its loop report, as tools/hitrate.py reads them. A rewrite that makes an
optimization's marks or notes go away, or leaves more checks on each pass of the loops, is a cliff:
a program that means the same and runs slower for how it was spelled.

  same     nothing the tools can see changed, or the C is the same apart from source line numbers
  LOST     an optimization applied to the original is not applied to the copy (named)
  CHECKS   the copy's loops make more checks on each pass (how many more)
  gained   the copy gets something the original did not (also a difference between two spellings)
  -        the rewrite has nowhere to apply in this program
  invalid  the copy does not compile (the rewrite was wrong for this program: not a finding)

--confirm builds and runs the original and every LOST or CHECKS copy (programs that read no input, or
bench/field's with their work input) and compares output and instructions (macOS: /usr/bin/time -l).
Without it nothing is built or run, and a row is what the compiler says it did, not a measurement.

Rewrites are made on the text, by line and indentation, with no parser: each copy is checked by the
compiler, and with --confirm by its output. GROUPs are hitrate.py's (default: general, field).
"""
import collections, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hitrate

IND = re.compile(r"^( *)")
ind = lambda l: len(IND.match(l).group(1))
NAME = r"[A-Za-z_][A-Za-z_0-9]*"

def block_end(lines, i):
    """The index after the block that line i opens (its lines are indented deeper than it)."""
    j = i + 1
    while j < len(lines) and (lines[j].strip() == "" or ind(lines[j]) > ind(lines[i])): j += 1
    while j > i + 1 and lines[j - 1].strip() == "": j -= 1
    return j

def code(l): return l.strip() != "" and not l.lstrip().startswith("#")

def rw_two_lines(L):
    """A one-line loop or if written as a block: only the layout changes (the control: must be 'same')."""
    out, n = [], 0
    for l in L:
        m = re.match(r"^( *)((?:for|while|if) [^#\"']*?): (\S.*)$", l)
        if m and not m.group(3).startswith("#") and " else " not in m.group(3) and m.group(2).count("(") == m.group(2).count(")") and m.group(2).count("[") == m.group(2).count("]"):
            out += [f"{m.group(1)}{m.group(2)}:", f"{m.group(1)}  {m.group(3)}"]; n += 1
        else: out.append(l)
    return out, n

def rw_comprehension(L):
    """var xs: [T] = [] and a loop that only pushes  ->  one list comprehension."""
    out, n, i = [], 0, 0
    while i < len(L):
        m = re.match(rf"^( *)var ({NAME}): (\[.*\]) = \[\]$", L[i])
        if m and i + 1 < len(L):
            sp, xs = m.group(1), m.group(2)
            one = re.match(rf"^{sp}for ({NAME}) in (.+): {xs}\.push\((.*)\)$", L[i + 1])
            two = re.match(rf"^{sp}for ({NAME}) in (.+):$", L[i + 1])
            if two and i + 2 < len(L) and block_end(L, i + 1) == i + 3:
                b = re.match(rf"^{sp}  {xs}\.push\((.*)\)$", L[i + 2])
                if b: one = (two.group(1), two.group(2), b.group(1)); skip = 3
                else: one = None
            elif one: one = one.groups(); skip = 2
            if one and xs not in one[1]:
                out.append(f"{sp}var {xs}: {m.group(3)} = [{one[2]} for {one[0]} in {one[1]}]"); n += 1; i += skip; continue
        out.append(L[i]); i += 1
    return out, n

def rw_push_loop(L):
    """let xs = [int(s)? for s in e]  ->  an empty list and a loop that pushes."""
    out, n = [], 0
    for l in L:
        m = re.match(rf"^( *)(?:let|var) ({NAME})(?:: (\[\w+\]))? = \[(.+) for ({NAME}) in (.+)\]$", l)
        ty = m and (m.group(3) or ("[Int]" if re.match(r"^int\(.*\)\??$", m.group(4)) else "[Float]" if re.match(r"^float\(.*\)\??$", m.group(4)) else None))
        if m and ty and " if " not in m.group(6) and " for " not in m.group(6):
            out += [f"{m.group(1)}var {m.group(2)}: {ty} = []", f"{m.group(1)}for {m.group(5)} in {m.group(6)}: {m.group(2)}.push({m.group(4)})"]; n += 1
        else: out.append(l)
    return out, n

def rw_while(L):
    """for i in a..b: with a block  ->  var i = a, while i < b:, i += 1 at the block's end."""
    L, n, i, k = list(L), 0, 0, 0
    while i < len(L):
        m = re.match(rf"^( *)for ({NAME}) in ([^.\[\]]+)\.\.([^.\[\]:]+):$", L[i])
        if m:
            e = block_end(L, i); body = L[i + 1:e]; sp, v = m.group(1), m.group(2)
            if body and not any(re.search(r"\b(continue|break|return)\b", b) for b in body) and not any(re.search(rf"\b{v}\b *(=[^=]|\+=|-=)", b) for b in body):
                k += 1; w = f"{v}_w{k}"
                body = [re.sub(rf"(?<![\w.]){v}\b", w, b) for b in body]
                L[i:e] = [f"{sp}var {w} = {m.group(3)}", f"{sp}let {w}_end = {m.group(4)}", f"{sp}while {w} < {w}_end:"] + body + [f"{sp}  {w} += 1"]
                n += 1; i += 3; continue
        i += 1
    return L, n

def rw_bound_let(L):
    """for i in a..EXPR:  ->  let n = EXPR before the loop (the bound has a name)."""
    out, n = [], 0
    for l in L:
        m = re.match(rf"^( *)for ({NAME}) in ([^.\[\]]+)\.\.(.+?)(:.*)$", l)
        if m and not re.fullmatch(rf"{NAME}|\d+", m.group(4).strip()) and m.group(4).count("(") == m.group(4).count(")") and ".." not in m.group(4):
            n += 1; b = f"{m.group(2)}_hi{n}"
            out += [f"{m.group(1)}let {b} = {m.group(4)}", f"{m.group(1)}for {m.group(2)} in {m.group(3)}..{b}{m.group(5)}"]
        else: out.append(l)
    return out, n

def rw_push_temp(L):
    """xs.push(EXPR) as a statement  ->  let t = EXPR, then xs.push(t)."""
    out, n = [], 0
    for l in L:
        m = re.match(rf"^( *)({NAME})\.push\((.+)\)$", l)
        if m and not re.fullmatch(rf"{NAME}|-?\d+", m.group(3)):
            n += 1
            out += [f"{m.group(1)}let pushed{n} = {m.group(3)}", f"{m.group(1)}{m.group(2)}.push(pushed{n})"]
        else: out.append(l)
    return out, n

def rw_plus(L):
    """x += e  ->  x = x + e (and -=), for a plain variable."""
    out, n = [], 0
    for l in L:
        m = re.match(rf"^( *)({NAME}) ([+-])= (.+)$", l)
        if m:
            e = m.group(4) if re.fullmatch(rf"{NAME}|\d+", m.group(4)) else f"({m.group(4)})"
            out.append(f"{m.group(1)}{m.group(2)} = {m.group(2)} {m.group(3)} {e}"); n += 1
        else: out.append(l)
    return out, n

def rw_flip(L):
    """if a < b  ->  if b > a (and <=, >, >=, ==, !=), for names and numbers."""
    flip = {"<": ">", ">": "<", "<=": ">=", ">=": "<=", "==": "==", "!=": "!="}
    out, n = [], 0
    for l in L:
        m = re.match(rf"^( *)(if|while|elif) ({NAME}|\d+) (<=|>=|==|!=|<|>) ({NAME}|\d+):(.*)$", l)
        if m: out.append(f"{m.group(1)}{m.group(2)} {m.group(5)} {flip[m.group(4)]} {m.group(3)}:{m.group(6)}"); n += 1
        else: out.append(l)
    return out, n

def rw_commute(L):
    """xs[k + 1]  ->  xs[1 + k]: a sum of a name and a number inside an index, the other way round."""
    out, n = [], 0
    for l in L:
        new, k = re.subn(rf"\[({NAME}) \+ (\d+)\]", r"[\2 + \1]", l) if not l.lstrip().startswith("#") and '"' not in l else (l, 0)
        out.append(new); n += k
    return out, n

def rw_wrap_main(L):
    """main's body moved into a function that main calls."""
    out, n = [], 0
    for l in L:
        m = re.match(r"^fn main\((.*)\)( throws)?:$", l)
        if m and n == 0:
            args = ", ".join(a.split(":")[0].strip() for a in m.group(1).split(",") if a.strip())
            call = f"run_all({args})" + ("?" if m.group(2) else "")
            out += [f"fn main({m.group(1)}){m.group(2) or ''}:", f"  {call}", "", f"fn run_all({m.group(1)}){m.group(2) or ''}:"]; n += 1
        else: out.append(l)
    return out, n

REWRITES = [("layout", rw_two_lines), ("comprehension", rw_comprehension), ("push-loop", rw_push_loop), ("while", rw_while),
            ("bound-let", rw_bound_let), ("push-temp", rw_push_temp), ("plus", rw_plus), ("flip", rw_flip), ("commute", rw_commute), ("wrap-main", rw_wrap_main)]

def checks_total(path):
    r = subprocess.run([hitrate.VU, "check", "--checks", path], cwd=os.path.dirname(path), capture_output=True, text=True, timeout=600)
    if r.returncode != 0: return None
    return sum(int(n) for n in re.findall(r": (\d+) checks? on each pass", r.stdout + r.stderr))

def facts(path, work, cat):
    res, err = hitrate.one(path, work)
    if res is None: return None
    opts = set()
    for c in cat:
        if any(re.fullmatch(x, m) for x in c.get("marks", []) for m in res["marks"]) or any(re.match(x, n) for x in c.get("notes", []) for n in res["notes"]):
            opts.add(c["name"])
    return {"opts": opts, "marks": set(res["marks"]), "notes": set(res["notes"]), "checks": checks_total(path), "c": res["c"]}

C_TOKEN = re.compile(r"\d+|\w+|\S")

def same_c(old_c, new_c, old_src, new_src):
    """Whether the copy's C is the original's with only source line numbers changed: token for token
    the same, or two numbers where the copy's is a line of the copy that came from that line of the
    original. Then the two programs are one program to the C compiler, whatever the loop report
    counts (it counts two identical checks on one source line once, so a one-line `if` written as a
    block can show one more check with nothing changed)."""
    import difflib
    lines = {}
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old_src, new_src, autojunk=False).get_opcodes():
        for j in range(j1, j2):
            if tag == "equal": lines[j + 1] = {i1 + (j - j1) + 1}
            else: lines[j + 1] = set(range(i1 + 1, i2 + 1))
    strip = lambda c: C_TOKEN.findall("\n".join(l for l in c.split("\n") if not l.lstrip().startswith("#line")))
    a, b = strip(old_c), strip(new_c)
    if len(a) != len(b): return False
    for x, y in zip(a, b):
        if x == y: continue
        if not (x.isdigit() and y.isdigit() and int(x) in lines.get(int(y), ())): return False
    return True

def stdin_for(path):
    """The input a program is measured with: bench/field's work input (its fixture.py, at the scale and
    seed golden.json names), and nothing for a program that reads none."""
    d = os.path.dirname(path)
    if os.path.exists(os.path.join(d, "golden.json")) and os.path.exists(os.path.join(d, "fixture.py")):
        w = json.load(open(os.path.join(d, "golden.json")))["work"]
        return subprocess.check_output([sys.executable, os.path.join(d, "fixture.py"), str(w["scale"]), str(w["seed"])], timeout=240)
    return b"" if "read_stdin" not in open(path).read() else None

def measure(src_path, data, work, tag):
    """Build with plain vu build, run once under /usr/bin/time -l: (output, instructions) or None."""
    exe = os.path.join(work, "m_" + tag)
    r = subprocess.run([hitrate.VU, "build", src_path, "-o", exe], cwd=os.path.dirname(src_path), capture_output=True, text=True, timeout=900)
    if r.returncode != 0 or not os.path.exists(exe): return None
    r = subprocess.run(["/usr/bin/time", "-l", exe], input=data, capture_output=True, timeout=600)
    m = re.search(rb"(\d+)\s+instructions retired", r.stderr)
    return (r.stdout, int(m.group(1)) if m else None, r.returncode)

def main():
    args = sys.argv[1:]
    out_json = args[args.index("--json") + 1] if "--json" in args else None
    if out_json: args = [a for a in args if a not in ("--json", out_json)]
    confirm = "--confirm" in args; args = [a for a in args if a != "--confirm"]
    cat = [c for c in json.load(open(hitrate.CATALOG)) if c.get("kind") == "optimization"] if os.path.exists(hitrate.CATALOG) else []
    want = args or ["general", "field"]
    files = []
    for w in want:
        if w.endswith(".vu"): files.append(os.path.abspath(w))
        else: files += [f for g, _, _, fs in hitrate.GROUPS if g == w for f in fs]
    results, tally = {}, collections.Counter()
    print(f"{'program':34s} " + " ".join(f"{n[:9]:>9}" for n, _ in REWRITES))
    with tempfile.TemporaryDirectory() as work:
        for f in files:
            rel = os.path.relpath(f, hitrate.ROOT)
            base = facts(f, work, cat)
            if base is None: print(f"{rel:34s} does not compile"); continue
            src = open(f).read().split("\n")
            row, cells = {}, []
            for name, fn in REWRITES:
                new, n = fn(src)
                if n == 0: cells.append("-"); row[name] = {"result": "-"}; tally[name, "-"] += 1; continue
                vdir = os.path.join(work, "v"); os.makedirs(vdir, exist_ok=True)
                vp = os.path.join(vdir, os.path.basename(f))
                open(vp, "w").write("\n".join(new))
                got = facts(vp, work, cat)
                if got is None or got["checks"] is None:
                    cells.append("invalid"); row[name] = {"result": "invalid", "sites": n}; tally[name, "invalid"] += 1; continue
                lost = sorted(base["opts"] - got["opts"]) if cat else sorted(base["marks"] - got["marks"])
                gained = sorted(got["opts"] - base["opts"]) if cat else sorted(got["marks"] - base["marks"])
                lost_notes = sorted(base["notes"] - got["notes"]); more = (got["checks"] or 0) - (base["checks"] or 0)
                res = "LOST" if lost else "CHECKS" if more > 0 else "gained" if gained or more < 0 else "same"
                if res != "same" and same_c(base["c"], got["c"], src, new): res, lost, gained, lost_notes = "same", [], [], []
                cells.append(res if res in ("same", "gained") else f"{res}" + (f"+{more}" if res == "CHECKS" else f":{len(lost)}"))
                row[name] = {"result": res, "sites": n, "lost": lost, "gained": gained, "lost_notes": lost_notes, "checks": [base["checks"], got["checks"]]}
                if res in ("LOST", "CHECKS", "gained"): row[name]["source"] = "\n".join(new)
                tally[name, res] += 1
            results[rel] = row
            print(f"{rel[-34:]:34s} " + " ".join(f"{c:>9}" for c in cells), flush=True)
            found = [n for n, r in row.items() if r["result"] in ("LOST", "CHECKS")]
            data = stdin_for(f) if confirm and found else None
            if confirm and found and data is not None:
                base_m = measure(f, data, work, "base")
                for name in found:
                    vp = os.path.join(work, "v", os.path.basename(f)); open(vp, "w").write(row[name]["source"])
                    got_m = measure(vp, data, work, "var")
                    if not base_m or not got_m or base_m[1] is None or got_m[1] is None: row[name]["confirm"] = "not measured"; continue
                    row[name]["confirm"] = {"same_output": base_m[0] == got_m[0] and base_m[2] == got_m[2], "instructions": [base_m[1], got_m[1]],
                                            "percent": round(100.0 * (got_m[1] - base_m[1]) / base_m[1], 2)}
    print("\nby rewrite: " + "; ".join(f"{n}: " + ", ".join(f"{tally[n, r]} {r}" for r in ("same", "LOST", "CHECKS", "gained", "invalid", "-") if tally[n, r]) for n, _ in REWRITES))
    for rel, row in results.items():
        for name, r in row.items():
            if r["result"] in ("LOST", "CHECKS"):
                what = "; ".join(r["lost"][:6]) or f"checks on each pass {r['checks'][0]} -> {r['checks'][1]}"
                c = r.get("confirm")
                meas = "" if c is None else f"  [{c}]" if isinstance(c, str) else (f"  [instructions {c['percent']:+.2f}%" + ("" if c["same_output"] else ", OUTPUT DIFFERS: the rewrite changed the program, not a finding") + "]")
                print(f"  {rel} [{name}, {r['sites']} places]: {what}{meas}")
    if out_json: json.dump(results, open(out_json, "w"), indent=1, sort_keys=True)

if __name__ == "__main__":
    main()
