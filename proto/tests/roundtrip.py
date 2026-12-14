#!/usr/bin/env python3
"""Round-trips random messages of all.proto between protoc and vuprotoc's Vu code, byte for byte.

For each random message this writes it twice: in protobuf text format (protoc --encode turns that
into the reference bytes) and as a Vu expression that builds the same value. The Vu program then
  - encodes the value it built (vu_N.bin), which must equal protoc's bytes,
  - decodes protoc's bytes and checks the result == the value it built,
  - encodes what it decoded again (re_N.bin), which must equal protoc's bytes too.
When a message has a map with two or more entries, the byte order of map entries is the encoder's
choice, so those are compared with protoc --decode (text) instead, and counted apart.

No protobuf Python package is needed: protoc is the reference.

usage: roundtrip.py N SEED WORKDIR
"""
import os, random, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

INT_TYPES = {
    "int32": (-2**31, 2**31 - 1), "int64": (-2**63, 2**63 - 1), "uint32": (0, 2**32 - 1),
    "uint64": (0, 2**64 - 1), "sint32": (-2**31, 2**31 - 1), "sint64": (-2**63, 2**63 - 1),
    "fixed32": (0, 2**32 - 1), "fixed64": (0, 2**64 - 1), "sfixed32": (-2**31, 2**31 - 1),
    "sfixed64": (-2**63, 2**63 - 1),
}
SCALARS = list(INT_TYPES) + ["float", "double", "bool", "string", "bytes"]
ENUMS = {"Color": ["RED", "GREEN", "BLUE", "NEG"], "Tree_Leaf_Kind": ["NONE", "SMALL", "BIG"]}
ENUM_VARIANT = {"Color": {n: n for n in ENUMS["Color"]},
                "Tree_Leaf_Kind": {n: n for n in ENUMS["Tree_Leaf_Kind"]}}

def F(name, num, ty, label="", key=None, oneof=None):
    return dict(name=name, num=num, ty=ty, label=label, key=key, oneof=oneof)

S16 = ["int32", "int64", "uint32", "uint64", "sint32", "sint64", "fixed32", "fixed64",
       "sfixed32", "sfixed64", "float", "double", "bool", "string", "bytes"]
SHORT = ["i32", "i64", "u32", "u64", "s32", "s64", "f32", "f64", "sf32", "sf64", "fl", "db", "b", "s", "by"]

MSGS = {
    "Scalars": [F(SHORT[i], i + 1, S16[i]) for i in range(15)] + [F("c", 16, "Color")],
    "Repeats": [F(SHORT[i], i + 1, S16[i], "repeated") for i in range(15)] +
               [F("c", 16, "Color", "repeated"), F("unpacked", 17, "int32", "repeated"),
                F("msgs", 18, "Scalars", "repeated")],
    "Optionals": [F("i32", 1, "int32", "optional"), F("s", 2, "string", "optional"),
                  F("db", 3, "double", "optional"), F("c", 4, "Color", "optional"),
                  F("b", 5, "bool", "optional"), F("s64", 6, "sint64", "optional")],
    "Tree_Node": [F("name", 1, "string"), F("kids", 2, "Tree_Node", "repeated"),
                  F("kind", 3, "Tree_Leaf_Kind")],
    "Tree_Leaf": [F("kind", 1, "Tree_Leaf_Kind"), F("data", 2, "bytes")],
    "Tree": [F("root", 1, "Tree_Node"), F("leaves", 2, "Tree_Leaf", "repeated"),
             F("where", 3, "Point")],
    "Point": [F("x", 1, "sint32"), F("y", 2, "sint32"), F("label", 3, "string")],
    "Maps": [F("si", 1, "int32", key="string"), F("is", 2, "string", key="int64"),
             F("bd", 3, "double", key="bool"), F("um", 4, "Scalars", key="uint32"),
             F("sc", 5, "Color", key="sint64"), F("fb", 6, "bytes", key="fixed64"),
             F("isf", 7, "sfixed32", key="int32")],
    "Choice": [F("before", 1, "int32"), F("num", 2, "int32", oneof="pick"),
               F("text", 3, "string", oneof="pick"), F("msg", 4, "Scalars", oneof="pick"),
               F("color", 6, "Color", oneof="pick"), F("middle", 5, "string"),
               F("d", 7, "double", oneof="other"), F("raw", 8, "bytes", oneof="other"),
               F("flag", 20, "bool", oneof="late")],
    "All": [F("sc", 1, "Scalars"), F("rp", 2, "Repeats"), F("op", 3, "Optionals"),
            F("tree", 4, "Tree"), F("maps", 5, "Maps"), F("choice", 6, "Choice"),
            F("choices", 7, "Choice", "repeated"), F("pt", 8, "Point"),
            F("big_field_number", 536870911, "int64")],
}
VU_KEYWORDS = {"fn", "type", "let", "var", "const", "if", "elif", "else", "while", "for", "in", "by",
    "return", "break", "continue", "and", "or", "not", "true", "false", "nil", "match", "fail", "throws",
    "interface", "impl", "import", "from", "extern", "own", "par", "spawn", "as", "link", "pass", "self",
    "test", "ok", "err", "wire"}

def vu_field(name):
    return name + "_" if name in VU_KEYWORDS else name

def camel(s):
    return "".join(p[:1].upper() + p[1:] for p in s.split("_"))

class Gen:
    def __init__(self, rng):
        self.r = rng
        self.multi_map = False

    def intval(self, ty):
        lo, hi = INT_TYPES[ty]
        r = self.r.random()
        if r < 0.15: return 0
        if r < 0.3: return self.r.choice([lo, hi, 1, -1 if lo < 0 else 1, 127, 128, 300])
        if r < 0.6: return self.r.randint(max(lo, -1000), min(hi, 1000))
        bits = self.r.randint(1, 64)
        v = self.r.randint(-2**bits, 2**bits)
        return min(hi, max(lo, v))

    def value(self, ty, depth):
        r = self.r
        if ty in INT_TYPES: return self.intval(ty)
        if ty == "bool": return r.random() < 0.5
        if ty == "float":
            c = r.random()
            if c < 0.1: return 0.0
            if c < 0.15: return struct.unpack("<f", struct.pack("<f", r.choice([-0.0, float("inf"), float("-inf"), 1.5, 3.4028234663852886e38, 1e-45, 1.17549435e-38])))[0]
            while True:
                f = struct.unpack("<f", struct.pack("<I", r.getrandbits(32)))[0]
                if f == f: return f
        if ty == "double":
            c = r.random()
            if c < 0.1: return 0.0
            if c < 0.15: return r.choice([-0.0, float("inf"), float("-inf"), 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308, 0.1])
            if c < 0.4: return r.uniform(-1e6, 1e6)
            while True:
                f = struct.unpack("<d", struct.pack("<Q", r.getrandbits(64)))[0]
                if f == f: return f
        if ty == "string":
            if r.random() < 0.15: return ""
            alphabet = "abcXYZ019 {}\"\\'\n\t" + "é中😀ß" + "\x00\x01\x7f"
            return "".join(r.choice(alphabet) for _ in range(r.randint(0, 12)))
        if ty == "bytes":
            if r.random() < 0.15: return b""
            n = r.choice([r.randint(0, 10), r.randint(100, 300)]) if r.random() < 0.2 else r.randint(0, 10)
            return bytes(r.getrandbits(8) for _ in range(n))
        if ty in ENUMS: return r.choice(ENUMS[ty])
        return self.message(ty, depth + 1)

    def message(self, name, depth):
        r = self.r
        m = {}
        oneofs_done = set()
        for f in MSGS[name]:
            ty = f["ty"]
            is_msg = ty in MSGS
            if is_msg and depth > 4: continue
            if f["oneof"]:
                if f["oneof"] in oneofs_done or r.random() < 0.4: continue
                if r.random() < 0.6:
                    oneofs_done.add(f["oneof"])
                    m[f["name"]] = self.value(ty, depth)
                continue
            if f["key"]:
                if r.random() < 0.4: continue
                d = {}
                n = r.choice([0, 1, 1, 2, 3]) if not is_msg else r.choice([0, 1, 2])
                for _ in range(n):
                    d[self.value(f["key"], depth)] = self.value(ty, depth)
                if len(d) > 1: self.multi_map = True
                m[f["name"]] = d
                continue
            if f["label"] == "repeated":
                if r.random() < 0.3: continue
                n = r.choice([0, 1, 2, 3, 5, 20]) if not is_msg else r.choice([0, 1, 2, 3])
                if is_msg and name == "Tree_Node": n = r.choice([0, 0, 1, 2])
                if ty in ("int32", "fixed32") and r.random() < 0.1: n = 200
                m[f["name"]] = [self.value(ty, depth) for _ in range(n)]
                continue
            if f["label"] == "optional":
                if r.random() < 0.5: m[f["name"]] = self.value(ty, depth)
                continue
            if is_msg:
                if r.random() < 0.6: m[f["name"]] = self.value(ty, depth)
                continue
            if r.random() < 0.7: m[f["name"]] = self.value(ty, depth)
        return m

def text_str(b):
    out = []
    for c in b:
        ch = chr(c)
        if ch == '"' or ch == "\\": out.append("\\" + ch)
        elif 32 <= c < 127: out.append(ch)
        else: out.append("\\%03o" % c)
    return '"' + "".join(out) + '"'

def text_float(f):
    if f != f: return "nan"
    if f == float("inf"): return "inf"
    if f == float("-inf"): return "-inf"
    return repr(f)

def text_scalar(ty, v):
    if ty == "bool": return "true" if v else "false"
    if ty in ("float", "double"): return text_float(v)
    if ty == "string": return text_str(v.encode())
    if ty == "bytes": return text_str(v)
    if ty in ENUMS: return v
    return str(v)

def to_text(name, m, ind=""):
    out = []
    for f in MSGS[name]:
        if f["name"] not in m: continue
        v = m[f["name"]]
        ty = f["ty"]
        if f["key"]:
            for k, x in v.items():
                kt = text_scalar(f["key"], k)
                if ty in MSGS:
                    out.append(f"{ind}{f['name']} {{ key: {kt} value {{\n{to_text(ty, x, ind + '  ')}{ind}}} }}\n")
                else:
                    out.append(f"{ind}{f['name']} {{ key: {kt} value: {text_scalar(ty, x)} }}\n")
        elif f["label"] == "repeated":
            for x in v:
                if ty in MSGS: out.append(f"{ind}{f['name']} {{\n{to_text(ty, x, ind + '  ')}{ind}}}\n")
                else: out.append(f"{ind}{f['name']}: {text_scalar(ty, x)}\n")
        elif ty in MSGS:
            out.append(f"{ind}{f['name']} {{\n{to_text(ty, v, ind + '  ')}{ind}}}\n")
        else:
            out.append(f"{ind}{f['name']}: {text_scalar(ty, v)}\n")
    return "".join(out)

def vu_str_lit(s):
    out = []
    for ch in s:
        if ch == "\\": out.append("\\\\")
        elif ch == '"': out.append('\\"')
        elif ch == "{": out.append("{{")
        elif ch == "}": out.append("}}")
        elif ch == "\n": out.append("\\n")
        elif ch == "\t": out.append("\\t")
        elif ch == "\r": out.append("\\r")
        elif ch == "\x00": out.append("\\0")
        elif ord(ch) < 32 or ord(ch) == 127: return None
        else: out.append(ch)
    return '"' + "".join(out) + '"'

def vu_float(f):
    if f == float("inf"): return "(1e308 * 10.0)"
    if f == float("-inf"): return "(-1e308 * 10.0)"
    s = repr(f)
    if s.startswith("-"): return "(" + s + ")"
    return s

def vu_int(ty, v):
    if ty in ("uint64", "fixed64") and v >= 2**63: v -= 2**64
    if v == -2**63: return "(-9223372036854775807 - 1)"
    if v < 0: return f"({v})"
    return str(v)

def vu_scalar(ty, v):
    if ty == "bool": return "true" if v else "false"
    if ty in ("float", "double"): return vu_float(v)
    if ty == "string":
        lit = vu_str_lit(v)
        if lit is None: return f'(from_hex("{v.encode().hex()}") else "")'
        return lit
    if ty == "bytes": return f'(from_hex("{v.hex()}") else "")'
    if ty in ENUMS: return "all_pb." + ENUM_VARIANT[ty][v]
    return vu_int(ty, v)

VU_TYPE = {"float": "Float", "double": "Float", "bool": "Bool", "string": "Str", "bytes": "Str"}

def vu_elem_type(ty):
    if ty in INT_TYPES: return "Int"
    if ty in VU_TYPE: return VU_TYPE[ty]
    return ty

def to_vu(name, m):
    args = []
    for f in MSGS[name]:
        if f["name"] not in m: continue
        v = m[f["name"]]
        ty = f["ty"]
        fname = vu_field(f["name"])
        if f["oneof"]:
            inner = to_vu(ty, v) if ty in MSGS else vu_scalar(ty, v)
            args.append(f"{f['oneof']}: all_pb.{name}_{camel(f['name'])}({inner})")
        elif f["key"]:
            items = []
            for k, x in v.items():
                items.append(f"{vu_scalar(f['key'], k)}: " + (to_vu(ty, x) if ty in MSGS else vu_scalar(ty, x)))
            if items: args.append(f"{fname}: {{" + ", ".join(items) + "}")
        elif f["label"] == "repeated":
            items = [to_vu(ty, x) if ty in MSGS else vu_scalar(ty, x) for x in v]
            if items: args.append(f"{fname}: [" + ", ".join(items) + "]")
        else:
            args.append(f"{fname}: " + (to_vu(ty, v) if ty in MSGS else vu_scalar(ty, v)))
    return f"all_pb.{name}(" + ", ".join(args) + ")"

def main():
    n = int(sys.argv[1]); seed = int(sys.argv[2]); work = sys.argv[3]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    vu = ROOT + "/vu"
    subprocess.run([vu, "run", ROOT + "/proto/vuprotoc.vu", "--out", work, HERE + "/all.proto"],
                   check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["cp", ROOT + "/proto/wire.vu", work], check=True)
    multi = []
    fns = []
    for i in range(n):
        g = Gen(rng)
        m = g.message("All", 0)
        multi.append(g.multi_map)
        text = to_text("All", m)
        with open(f"{work}/case_{i}.txt", "w") as fh: fh.write(text)
        with open(f"{work}/case_{i}.txt") as fh:
            ref = subprocess.run(["protoc", "-I" + HERE, "--encode=vutest.All", "all.proto"],
                                 stdin=fh, capture_output=True, cwd=HERE)
        if ref.returncode != 0:
            print("protoc failed on case", i, ref.stderr.decode()); sys.exit(1)
        with open(f"{work}/ref_{i}.bin", "wb") as fh: fh.write(ref.stdout)
        fns.append(f"fn case_{i}() -> all_pb.All:\n  return {to_vu('All', m)}\n")
    prog = ["import all_pb", ""]
    prog += fns
    prog.append(f"""
fn main(fs: Fs) throws:
  let dir = args()[1]
  var bad = 0
  for i in 0..{n}:
    let want = cases(i)
    let mine = all_pb.All_encode(want)
    fs.write("{{dir}}/vu_{{i}}.bin", mine)?
    let ref = bytes(fs.read("{{dir}}/ref_{{i}}.bin")?)
    match all_pb.All_decode(ref):
      ok(got):
        if got != want:
          print("case {{i}}: decoded value differs")
          bad += 1
        fs.write("{{dir}}/re_{{i}}.bin", all_pb.All_encode(got))?
      err(e):
        print("case {{i}}: decode failed: {{e}}")
        bad += 1
  print("vu: {{bad}} bad")
""")
    prog.append("fn cases(i: Int) -> all_pb.All:\n  match i:\n" +
                "".join(f"    {i}: return case_{i}()\n" for i in range(n)) +
                "    _: return all_pb.All()\n")
    with open(f"{work}/rt.vu", "w") as fh: fh.write("\n".join(prog))
    out = subprocess.run([vu, "run", f"{work}/rt.vu", work], capture_output=True, text=True)
    sys.stdout.write(out.stdout); sys.stderr.write(out.stderr[-3000:])
    if out.returncode != 0: sys.exit(1)
    exact = text_eq = fail = 0
    for i in range(n):
        ref = open(f"{work}/ref_{i}.bin", "rb").read()
        for kind in ("vu", "re"):
            mine = open(f"{work}/{kind}_{i}.bin", "rb").read()
            if mine == ref:
                exact += 1
                continue
            def dec(path):
                with open(path, "rb") as fh:
                    return subprocess.run(["protoc", "-I" + HERE, "--decode=vutest.All", "all.proto"],
                                          stdin=fh, capture_output=True, cwd=HERE).stdout
            if multi[i] and dec(f"{work}/{kind}_{i}.bin") == dec(f"{work}/ref_{i}.bin"):
                text_eq += 1
            else:
                fail += 1
                print(f"case {i} ({kind}): bytes differ from protoc's")
    print(f"{n} messages, {2 * n} encodings: {exact} byte-identical to protoc, "
          f"{text_eq} equal as decoded by protoc (maps of 2+ entries), {fail} wrong")
    sys.exit(1 if fail else 0)

main()
