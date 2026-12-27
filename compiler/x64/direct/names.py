"""Functions of a program's own that are named like what's built in: x.f(y) means them only where the
checker says so.

    python3 names.py [--keep DIR]

The names come from the checker's own source (builtin_method and the is_..._method functions, and what
define() turns away) and from emit.vu, never from a list here: a method that's new to the language and
isn't in USES below stops this with an error. A program for each kind of value has a function of every such
name, called as x.f(y) and as f(x, y). Stock vuc and this backend must print the same.
"""
import argparse, re, subprocess, sys, tempfile
from pathlib import Path

import dev

SRC = dev.D.parent.parent

def body(file, fn):
    text = (SRC / file).read_text()
    return text[text.index("\nfn " + fn + "("):].split("\n\n")[0]

def quoted(text): return re.findall(r'"([a-z_0-9]+)"', text)

def tables():
    """The built-in methods of each kind, as the checker has them."""
    at = {"str": [], "list": [], "map": []}
    for line in body("c3_expr.vu", "builtin_method").split("\n"):
        m = re.match(r'  if kd == "(\w+)": return (.*)', line)
        if m: at[m[1]] = quoted(m[2])   # (KeyError below when there's a new kind)
    for f in "is_str_method", "is_text_method", "is_class_method": at["str"] += quoted(body("c3b_calls.vu", f))
    at["float"] = quoted(body("c3b_calls.vu", "is_float_method")) + quoted(body("c3b_calls.vu", "is_float_method2"))
    if set(at) != {"str", "list", "map", "float"} or min(map(len, at.values())) < 2: sys.exit("names.py: the checker's tables have changed")
    at["set"] = at["map"][1:] + ["add"]
    return at

def reserved():
    """Names no function of a program may have."""
    return set(quoted(body("c2_types.vu", "is_builtin")) + quoted(body("c2_types.vu", "is_crypto_builtin")))

# How a built-in method is called, and what it gives ("" for nothing).
STR = {"split": ('","', "[Str]"), "join": ('["p", "q"]', "Str"), "replace": ('"b", "xy"', "Str"), "normalize": ('"NFC"', "Str"),
       "chars": ("", "[Str]"), "codes": ("", "[Int]"), "char_count": ("", "Int"), "is_utf8": ("", "Bool"), "reserve": ("40", "")}
STR.update({n: ("", "Str") for n in ("strip", "lstrip", "rstrip", "upper", "lower", "hex")})
STR.update({n: ('"b"', "Bool") for n in ("startswith", "endswith")})
STR.update({n: ('"b"', "Int") for n in ("find", "rfind", "count")})
STR.update({n: ("9", "Str") for n in ("ljust", "rjust", "center")})
STR.update({n: ("1, 2", "Int") for n in ("read_le", "read_be")})
STR.update({"is_" + n: ("", "Bool") for n in ("alpha", "digit", "space", "alnum", "upper", "lower", "decimal")})
LIST = {"push": ("7", ""), "reserve": ("20", ""), "pop": ("", "E"), "truncate": ("3", ""), "copy_within": ("0, 1, 2", ""), "sort": ("", ""),
        "swap": ("0, 2", ""), "sift_up": ("2, by: fn(a, b) => a < b", ""), "sift_down": ("0, by: fn(a, b) => a < b", "")}
BYTES = {"take_str": ("", "Str"), "read_le": ("0, 2", "Int"), "read_be": ("0, 2", "Int"), "write_le": ("513, 2", ""), "write_be": ("513, 2", ""),
         "write": ('"hi"', "")}
FLOAT = {"bits": ("", "Int"), "bits32": ("", "Int")}
USES = {"str": STR, "list": {**LIST, **BYTES}, "map": {"get": ('"a", 5', "Int"), "remove": ('"a"', "")}, "set": {"add": ('"z"', ""), "remove": ('"a"', "")},
        "float": FLOAT}

# A kind of value: its type, one, how it's shown, a change to it.
KINDS = {
    "str": ("Str", '" Ab1 b "', "{x}|{x.len}", 'x += "+"'),
    "digits": ("Str", '"0123"', "{x}|{x.len}", 'x += "+"'),
    "list": ("[Int]", "[5, 3, 9, 1, 8, 2]", "{ints(x)}", "x.push(k)"),
    "bytes": ("[Byte]", "[byte(5), byte(3), byte(9), byte(1)]", "{str(x).hex()}", "x.push(byte(k))"),
    "map": ("{Str: Int}", '{"a": 1, "b": 2}', "{pairs(x)}", 'x["k"] = k'),
    "set": ("Set[Str]", '{"a", "b"}', "{items(x)}", 'x.add("k")'),
    "int": ("Int", "41", "{x}", "x += k"),
    "float": ("Float", "0.75", "{x}", "x += float(k)"),
    "byte": ("Byte", "byte(65)", "{x}", "x = byte(k)"),
    "bool": ("Bool", "true", "{x}", "x = k > 9"),
    "struct": ("Pair", 'Pair(1, "s")', "{x.n}{x.s}", "x.n += k"),
    "enum": ("Shape", "Dot(2)", "{sides(x)}", "x = Dot(k)"),
}
TOP = """type Pair:
  n: Int
  s: Str
type Shape:
  Dot(n: Int)
  Nothing
fn sides(s: Shape) -> Int:
  match s:
    Dot(n): return n
    Nothing: return 0
fn ints(xs: [Int]) -> Str:
  var s = ""
  for x in xs: s += "{x},"
  return s
fn pairs(m: {Str: Int}) -> Str:
  var s = ""
  for k, v in m: s += "{k}={v},"
  return s
fn items(xs: Set[Str]) -> Str:
  var s = ""
  for x in xs: s += "{x},"
  return s
"""
SHOWN = {"[Int]": "ints(%s)", "[Str]": "\",\".join(%s)", "Byte": "int(%s)"}
GIVES = {"Str": '"own"', "Int": "-77", "Bool": "x.len == 99", "[Str]": '["own"]', "[Int]": "[-77]", "Float": "-7.5"}

def uses(kind, name, at):
    """The arguments and the result of kind's built-in method name, or None when it has none."""
    base = {"digits": "str", "bytes": "list"}.get(kind, kind)
    if (kind == "list" and name in BYTES) or (kind == "set" and name == "get"): return False   # (only an error to call)
    if name not in at.get(base, []): return None
    if base == "float": return FLOAT.get(name, ("0.5" if name in quoted(body("c3b_calls.vu", "is_float_method2")) else "", "Float"))
    if name not in USES[base]: sys.exit("names.py: .%s() of a %s is new: say in USES how it's called" % (name, base))
    args, gives = USES[base][name]
    if kind == "bytes" and name == "push": args = "byte(7)"
    return args, {"list": "Int", "bytes": "Byte"}[kind] if gives == "E" else gives

def program(kind, names, at):
    ty, one, shown, change = KINDS[kind]
    out, main = [TOP], ["fn main():"]
    for name in names:
        how = uses(kind, name, at)
        if how is False: continue
        main += ["  if true:", "    var x: %s = %s" % (ty, one)]
        if how:
            # built in: the program's own takes and gives the same types, and is only what name(x, ...) means
            args, gives = how
            method, args = args, args.split(", by:")[0]
            kinds = ["Str" if a.strip()[0] == '"' else "[Str]" if a.strip()[0] == "[" else "Byte" if a.startswith("byte") else "Float" if "." in a else "Int"
                     for a in ([args] if "[" in args else args.split(", ") if args and args != '","' else [args] if args else [])]
            ps = "".join(", a%d: %s" % (i, t) for i, t in enumerate(kinds))
            result = {"Byte": "byte(77)", "Bool": "false"}.get(gives) or GIVES.get(gives)
            out += ["fn %s(x: %s%s)%s:" % (name, ty, ps, " -> " + gives if gives else ""), "  return " + result if gives else '  print("own %s")' % name]
            plain = "%s(x%s)" % (name, ", " + args if args else "")
            for call in ("x.%s(%s)" % (name, method), plain, "x.%s(%s)" % (name, method)):
                r = "r%d" % len(main)
                if gives: main += ["    let %s = %s" % (r, call), '    print("%s {%s} %s")' % (name, SHOWN.get(gives, "%s") % r, shown)]
                else: main += ["    " + call, '    print("%s %s")' % (name, shown)]
        else:
            # not built in: it's the program's own both ways, and may change x, in a loop too
            out += ["fn %s(var x: %s, k: Int) -> Int:" % (name, ty), "  " + change, "  return k * 3"]
            main += ["    var n = x.%s(4)" % name, '    print("%s {n} %s")' % (name, shown),
                     "    for i in 60..63:", "      n += x.%s(i)" % name, '      n += "%s".len' % shown, "    n += %s(&x, 70)" % name,
                     '    print("%s {n} %s")' % (name, shown)]
    return "\n".join(out + main) + "\n"

def generic(names, at):
    """In a generic function the same x.f() is built in for one type and the program's own for another."""
    out, main = [TOP], ["fn main():"]
    for name in names:
        how = uses("str", name, at)
        if not how or how[0] or not how[1] or how[1][0] == "[": continue
        out += ["fn %s[T](x: T) -> %s: return %s" % (name, how[1], {"Bool": "false"}.get(how[1]) or GIVES[how[1]]),
                "fn use_%s[T](x: T) -> %s: return x.%s()" % (name, how[1], name)]
        main += ['  print("%s {use_%s("A b")} {use_%s(5)} {use_%s([1])} {%s("A b")} {"12".%s()} {7.%s()}")' % ((name,) * 7)]
    return "\n".join(out + main) + "\n"

def free(taken):
    """Functions f(x) with every name emit.vu knows, called as they are and through a variable."""
    text = (dev.D / "emit.vu").read_text()
    names = set(re.findall(r'\bn==?"([a-z][a-z_0-9]*)"', text))
    for line in re.findall(r"\bn in \[([^\]]*)\]", text): names |= set(quoted(line))
    names = sorted(n for n in names if n not in taken and not n.startswith(("dx", "vu_")) and n not in KEYWORDS)
    out, main = [], ["fn main():"]
    for i, n in enumerate(names):
        out += ["fn %s(x: Int, y: Int) -> Int: return x * %d + y" % (n, i + 3)]
        # (a let, not {2.read(1)} in the text: stock vuc's C for that one, where read is the program's own, doesn't compile)
        main += ["  let a%d = 2.%s(1)" % (i, n), '  print("%s {%s(2, 1)} {a%d}")' % (n, n, i), "  let f%d = %s" % (i, n), '  print("{f%d(3, 1)}")' % i]
    return "\n".join(out + main) + "\n", names

KEYWORDS = {"main", "by", "and", "or", "not", "in", "is", "if", "else", "for", "while", "return", "let", "var", "nil", "true", "false", "own", "match", "par",
            "break", "continue", "fail", "spawn", "type", "enum", "fn", "const", "import", "extern", "throws", "try"}

def compared(name, text, tmp, emit):
    src = tmp / (name + ".vu")
    src.write_text(text)
    r = subprocess.run([dev.VUC, "build", src, "-o", tmp / (name + ".ref")], capture_output=True, text=True, env=dev.ENV)
    if r.returncode: return "stock vuc refuses it: " + (r.stdout + r.stderr)[:600]
    want = subprocess.run([tmp / (name + ".ref")], capture_output=True, text=True, timeout=60)
    why = dev.build(emit, src, tmp / (name + ".own"))
    if why: return "refused: " + str(why)[-600:]
    got = subprocess.run([tmp / (name + ".own")], capture_output=True, text=True, timeout=60)
    if want.returncode: return "stops in stock vuc: " + want.stderr[:300]
    if (want.returncode, want.stdout) == (got.returncode, got.stdout): return ""
    a, b = want.stdout.split("\n"), got.stdout.split("\n")
    return "exit %d for %d; " % (got.returncode, want.returncode) + "; ".join("want %r, got %r" % p for p in zip(a + [""] * len(b), b + [""] * len(a)) if p[0] != p[1])[:900]

def run(keep=None):
    at, taken = tables(), reserved()
    names = sorted({n for ns in at.values() for n in ns} - taken)
    skipped = sorted({n for ns in at.values() for n in ns} & taken)
    jobs = [(k, program(k, names, at)) for k in KINDS] + [("generic", generic(names, at))]
    text, more = free(taken)
    jobs.append(("free", text))
    emit = dev.emitter(True)
    bad = 0
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(keep or t)
        for name, text in jobs:
            why = compared("names_" + name, text, tmp, emit)
            if why: print("DIFFERS names_%s\n  %s" % (name, why))
            bad += bool(why)
    print("%d of %d programs match: %d method names (%s: no function may be called that), %d other names" %
          (len(jobs) - bad, len(jobs), len(names), ", ".join(skipped) or "none", len(more)))
    return bool(bad)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep")
    sys.exit(run(ap.parse_args().keep))
