"""The zero-overhead check of adaptive memoization: the C of a memo build (memo.c) must be the C of the
plain build (plain.c) with only the cached functions wrapped. For each cached function f, fn_f's
definition becomes fn_f__mb (the same text otherwise) and a wrapper named fn_f is added after the
program's functions (with its lookup vu_amw_f and its miss vu_amm_f); the runtime part (from "/* -- Adaptive memoization" to "/* end of adaptive
memoization */") and the wrappers' declarations are added. Everything else must be byte-identical.
A cached function doesn't fork its recursion (fj_find): what the plain build has for that (fn_f's
trampolines vu_fjf_f_N, its copy without sites fn_f__fjs, and the sites in fn_f's body) is dropped
from the plain build, and fn_f__mb's body isn't compared. A recursion cached within each outer call
(memo_inv_find) has a third part, fn_f__mi (the cache's entry, which its body's own calls of f reach),
with fn_f the outer call: fn_f__mb's calls of fn_f__mi are read as calls of fn_f.
  python3 memo_ccheck.py plain.c memo.c CACHED...   (prints what differs; exit 1 if anything does)"""
import re
import sys


def parts(text):
    head, sep, rest = text.partition("\n/* vu-parts */\n")
    if not sep:
        sys.exit("no /* vu-parts */ marker")
    return head, rest.split("/* vu-part */\n")


def main():
    plain = open(sys.argv[1], encoding="utf8").read()
    memo = open(sys.argv[2], encoding="utf8").read()
    # (a cached function's body is marked to be inlined into its wrapper)
    memo = "\n".join(l.replace(" __attribute__((always_inline)) inline ", " ").replace(" __attribute__((always_inline)) ", " ") if "__mb(" in l else l for l in memo.split("\n"))
    cached = sys.argv[3:]
    ph, pp = parts(plain)
    mh, mp = parts(memo)
    forked = set()
    for f in cached:
        fj = re.compile(r"\bvu_fjf_%s_\w*\(|\bfn_%s__fjs\(" % (re.escape(f), re.escape(f)))
        if any(fj.search(l) for l in ph.split("\n")):
            forked.add(f)
            ph = "\n".join(l for l in ph.split("\n") if not (fj.search(l) and l.endswith(");")))
            pp = [part for part in pp if not re.match(r"^VU_FNI? [^\n]*?(\bvu_fjf_%s_\w*|\bfn_%s__fjs)\(" % (re.escape(f), re.escape(f)), part)]
    bad = []
    # the head: the runtime part out, each wrapper's declaration out, fn_f__mb's back to fn_f
    a = mh.find("/* -- Adaptive memoization")
    b = mh.find("/* end of adaptive memoization */\n")
    if cached:
        if a < 0 or b < 0:
            bad.append("the memo build has no runtime part")
        else:
            mh = mh[:a] + mh[b + len("/* end of adaptive memoization */\n"):]
    elif a >= 0:
        bad.append("nothing is cached, but the memo build has the runtime part")
    # (the caches whose result is a struct or enum: after the program's types, in a part of their own)
    a = mh.find("/* -- Adaptive memoization: the caches of struct and enum results */\n")
    b = mh.find("/* end of the caches of struct and enum results */\n")
    if a >= 0 and b > a:
        mh = mh[:a] + mh[b + len("/* end of the caches of struct and enum results */\n"):]
    lines = mh.split("\n")
    for f in cached:
        decl = [i for i, l in enumerate(lines) if re.match(r"^VU_FNI? .*\bfn_%s\(" % re.escape(f), l) and l.endswith(");")]
        if not decl:
            bad.append("no declaration of the wrapper fn_%s" % f)
            continue
        del lines[decl[-1]]
        lines = [l for l in lines if not (re.match(r"^VU_FNI? .*\bfn_%s__mi\(" % re.escape(f), l) and l.endswith(");"))]
        lines = [l for l in lines if not re.match(r"^VU_FN __attribute__\(\(noinline\)\) .*\bvu_am[wm]_%s\(.*\);$" % re.escape(f), l)]
        lines = [l.replace(" fn_%s__mb(" % f, " fn_%s(" % f) if l.endswith(");") else l for l in lines]
    mh = "\n".join(lines)
    if mh != ph:
        pl, ml = ph.split("\n"), mh.split("\n")
        for i in range(min(len(pl), len(ml))):
            if pl[i] != ml[i]:
                bad.append("the head differs at line %d: %r vs %r" % (i + 1, pl[i][:120], ml[i][:120]))
                break
        else:
            bad.append("the head differs in length: %d vs %d lines" % (len(pl), len(ml)))
    # the functions: each plain one unchanged (a cached one renamed), and one wrapper per cached function
    scoped = [f for f in cached if ("fn_%s__mi(" % f) in memo]
    rest = list(mp)
    for f in scoped:
        rest = [r.replace("fn_%s__mi(" % f, "fn_%s(" % f) if re.match(r"^VU_FNI? [^\n]*?\bfn_%s__mb\(" % re.escape(f), r) else r for r in rest]
    for part in pp:
        want = part
        for f in cached:
            m = re.match(r"^VU_FNI? [^\n]*?\bfn_%s\(" % re.escape(f), part)
            if m and f in forked:
                want = next((r for r in rest if re.match(r"^VU_FNI? [^\n]*?\bfn_%s__mb\(" % re.escape(f), r)), part)
            elif m:
                want = part.replace(" fn_%s(" % f, " fn_%s__mb(" % f, 1)
        if want in rest:
            rest.remove(want)
        else:
            first = part.split("\n", 1)[0]
            bad.append("a function's C changed: %s" % first[:160])
    if len(rest) != 3 * len(cached) + len(scoped):
        bad.append("%d parts left over, not %d (a wrapper, its lookup and its miss for each)" % (len(rest), 3 * len(cached) + len(scoped)))
    for f in cached:
        if not any(re.match(r"^VU_FNI? [^\n]*?\bfn_%s\(" % re.escape(f), r) for r in rest):
            bad.append("no wrapper for %s" % f)
        if not any(re.match(r"^VU_FN __attribute__\(\(noinline\)\) [^\n]*?\bvu_amw_%s\(" % re.escape(f), r) for r in rest):
            bad.append("no cache function for %s" % f)
        if not any(re.match(r"^VU_FN __attribute__\(\(noinline\)\) [^\n]*?\bvu_amm_%s\(" % re.escape(f), r) for r in rest):
            bad.append("no miss function for %s" % f)
    for x in bad:
        print(x)
    sys.exit(1 if bad else 0)


main()
