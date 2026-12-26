#!/usr/bin/env python3
"""report.py FILE.vu [--all]: what the compiler did with one program, line by line, and what it did not.

Three things, none of them timed:

  applied   for each line of the program, the optimizations applied there: the runtime names in the C
            written for that line (the C says which line each of its lines is for), looked up in
            tools/hitrate_catalog.json, and the notes of the loop report (vu check --checks).
  checks    for each loop, the checks left on each of its passes (from the same report).
  spelling  the program rewritten in ways that keep its meaning (tools/cliffs.py's rewrites, one place
            at a time): a rewrite after which the compiler applies an optimization it did not, or
            leaves fewer checks in the loops, is printed with the line it changed. That line is where
            an optimization was missed for how the program was written, not for what it does.

--all also lists the catalogue's optimizations that are applied nowhere in the program.
The C is written with no C compiler run (CC=true); nothing is built or run. VU= picks the compiler.
The loop report turns a few transformations off (the compiler does, to report each loop once), so a
loop's checks can differ a little from the built program's; the applied list is from the real C.
"""
import collections, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hitrate, cliffs

LINE = re.compile(r'^\s*#line (\d+) "([^"]*)"')

def applied_by_line(path, work, cat):
    """{(file, line): {optimization names}} from the C, and the set of all names."""
    c = os.path.join(work, "r.c")
    subprocess.run([hitrate.VU, "build", path, "--emit-c", c, "-o", os.path.join(work, "r.bin")], cwd=os.path.dirname(path) or ".",
                   env={**os.environ, "CC": "true"}, capture_output=True, text=True, timeout=600)
    if not os.path.exists(c): return None
    src = open(c, errors="replace").read()
    at = src.find("/* vu-parts */")
    by, cur = collections.defaultdict(set), None
    names = {}
    def opt_of(mark):
        if mark not in names:
            names[mark] = [x["name"] for x in cat if any(re.fullmatch(r, mark) for r in x.get("marks", []))]
        return names[mark]
    for l in (src[at:] if at >= 0 else "").split("\n"):
        m = LINE.match(l)
        if m: cur = (m.group(2), int(m.group(1))); continue
        if cur is None: continue
        for mark in hitrate.rt_marks(l):
            for o in opt_of(mark): by[cur].add(o)
    return by

def loop_report(path):
    r = subprocess.run([hitrate.VU, "check", "--checks", path], cwd=os.path.dirname(path) or ".", capture_output=True, text=True, timeout=600)
    loops, cur = [], None
    for l in (r.stdout + r.stderr).split("\n"):
        m = re.match(r"^(\S+?):(\d+): (.*): (no|\d+) checks? on each pass$", l)
        if m: cur = {"file": m.group(1), "line": int(m.group(2)), "what": m.group(3), "checks": [], "notes": []}; loops.append(cur); continue
        n = hitrate.NOTE.match(l)
        if n and cur: cur["notes"].append(n.group(1)); continue
        k = re.match(r"^  line (\d+): (.*)$", l)
        if k and cur: cur["checks"].append((int(k.group(1)), k.group(2)))
    return loops

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    show_all = "--all" in sys.argv
    if len(args) != 1: sys.exit(__doc__)
    path = os.path.abspath(args[0]); base = os.path.basename(path)
    cat = [c for c in json.load(open(hitrate.CATALOG)) if c.get("kind") == "optimization"]
    what = {c["name"]: c["what"] for c in cat}
    src = open(path).read().split("\n")
    with tempfile.TemporaryDirectory() as work:
        by = applied_by_line(path, work, cat)
        if by is None: sys.exit(f"{path}: does not compile")
        loops = loop_report(path)
        mine = {ln: opts for (f, ln), opts in by.items() if os.path.basename(f) == base}
        elsewhere = set().union(*[o for (f, ln), o in by.items() if os.path.basename(f) != base] or [set()])
        used = set().union(*mine.values()) if mine else set()
        print(f"{base}: {len(used)} of the catalogue's {len(cat)} optimizations applied in this file" + (f", {len(elsewhere - used)} more in the modules it uses" if elsewhere - used else ""))
        print("\napplied, by line")
        for ln in sorted(mine):
            text = src[ln - 1].strip() if 0 < ln <= len(src) else ""
            print(f"  {ln:>4}  {text[:70]}")
            for o in sorted(mine[ln]): print(f"          {o}")
        print("\nloops: checks left on each pass, and the report's notes")
        for lp in loops:
            if os.path.basename(lp["file"]) != base: continue
            print(f"  {lp['line']:>4}  {lp['what']}: {len(lp['checks'])} on each pass" + ("" if not lp["checks"] else ": " + "; ".join(f"{w} (line {l})" for l, w in lp["checks"][:6]) + (" ..." if len(lp["checks"]) > 6 else "")))
            for n in lp["notes"]: print(f"          ({n})")
        # spelling: each rewrite, one place at a time
        print("\nspelling: one place rewritten at a time, meaning kept")
        base_f = cliffs.facts(path, work, cat)
        vdir = os.path.join(work, "v"); os.makedirs(vdir, exist_ok=True)
        found = 0
        for name, fn in cliffs.REWRITES:
            if name in ("layout", "wrap-main"): whole, n = fn(src); places = [None] if n else []
            else: places = [i for i in range(len(src)) if fn([src[i]] if name not in ("comprehension", "while") else src[i:i + 1])[1]]
            if name in ("comprehension", "while"):
                # (these read several lines: find the places by rewriting the whole text from each line on)
                places = []
                for i in range(len(src)):
                    new, n = fn(src[i:cliffs.block_end(src, i) + 1] if name == "while" else src[i:i + 3])
                    if n and (name == "while" and re.match(r"^ *for ", src[i]) or name == "comprehension" and re.match(r"^ *var ", src[i])): places.append(i)
            for i in places:
                if i is None: new = whole
                elif name == "while": e = cliffs.block_end(src, i); part, _ = fn(src[i:e]); new = src[:i] + part + src[e:]
                elif name == "comprehension": part, _ = fn(src[i:i + 3]); new = src[:i] + part + src[i + 3:]
                else: part, _ = fn([src[i]]); new = src[:i] + part + src[i + 1:]
                vp = os.path.join(vdir, base); open(vp, "w").write("\n".join(new))
                got = cliffs.facts(vp, work, cat)
                if got is None or got["checks"] is None: continue
                gained = sorted(got["opts"] - base_f["opts"]); lost = sorted(base_f["opts"] - got["opts"])
                dc = got["checks"] - (base_f["checks"] or 0)
                if not gained and not lost and dc == 0: continue
                found += 1
                where = "the whole file" if i is None else f"line {i + 1}: {src[i].strip()[:60]}"
                print(f"  [{name}] {where}")
                if gained: print("          written the other way it gets: " + "; ".join(gained))
                if lost: print("          written the other way it loses: " + "; ".join(lost))
                if dc: print(f"          written the other way the loops make {abs(dc)} {'fewer' if dc < 0 else 'more'} check{'s' if abs(dc) != 1 else ''} on each pass")
        if not found: print("  nothing changes: no rewrite gains or loses an optimization or a check")
        if show_all:
            print("\nnot applied anywhere in this file")
            for c in cat:
                if c["name"] not in used: print(f"  {c['name']}: {c['what'][:110]}")

if __name__ == "__main__":
    main()
