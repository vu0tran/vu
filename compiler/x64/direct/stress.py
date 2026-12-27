"""Tool-level differential stress of two vknip builds, and a memory stabilization check.

    python3 stress.py NATIVE REFERENCE [--seed N] [--mutants N] [--part K/N] [--memory 200,1000,4000]

Every scan runs on a disposable project in a fresh temporary directory, never with --fix; exit
code, stdout and stderr must match exactly. A project that shows a difference is copied into a new
directory (its path is printed) and nothing outside the script's own temporary directories is ever
removed. --part 0/8 runs every eighth comparison, so a shared machine is held only briefly.

--memory runs only the memory check: growing projects of similar files that report nothing, peak
resident memory from wait4. It fails when the native build keeps clearly more per added file than
the reference, that is, when scratch memory isn't being reused.
"""
import argparse, json, os, random, shutil, subprocess, sys, tempfile
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("native")
ap.add_argument("reference")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--mutants", type=int, default=60)
ap.add_argument("--part", default="0/1")
ap.add_argument("--only", default="", help="only the comparisons whose name contains this")
ap.add_argument("--memory", default="")
A = ap.parse_args()
BIN = [Path(A.native).resolve(), Path(A.reference).resolve()]
PART, PARTS = map(int, A.part.split("/"))
JSON = ("--reporter", "json")
runs = bad = 0

def env(root):
    return dict(PATH="/usr/bin:/bin", LANG="C", LC_ALL="C", HOME=str(root), VKNIP_COMPAT="6.44",
                VU_REQUIRE_UPSTREAM="0")

def scan(binary, root, flags):
    try:
        r = subprocess.run([binary, *flags], cwd=root, env=env(root), capture_output=True, timeout=15)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return "timeout", b"", b""

def check(name, root, flags, a, b):
    global runs, bad
    runs += 1
    if a == b: return
    bad += 1
    kept = Path(tempfile.mkdtemp(prefix="vknip-diff-")) / "p"
    shutil.copytree(root, kept)
    print(f"MISMATCH {name} {' '.join(flags)}: native {a[0]}, reference {b[0]}; project {kept}")
    for x, y, what in ((a[1], b[1], "stdout"), (a[2], b[2], "stderr")):
        if x != y:
            i = next((i for i in range(min(len(x), len(y))) if x[i] != y[i]), min(len(x), len(y)))
            print(f"  {what} at byte {i}: native {x[max(0,i-40):i+80]!r}, reference {y[max(0,i-40):i+80]!r}")

SAMPLE = r'''import def, { a as b, type T } from "./m1";
import * as ns from './m2';
import type { Foo } from "@scope/pkg/sub";
import side = require("fs");
export * from "./m3";
export * as all from "./m1";
export { b as renamed, ns };
/** @public kept */
export enum Color { Red = 1, Green = Red << 2, Blue = "blue".length }
export const enum E2 { A, B }
export namespace N { export const inner = 1; export namespace M { export type Q = string } }
export interface I<K extends keyof T, V = K[]> { readonly x?: number; [k: string]: unknown; m(a: number): void }
export type Cond<X> = X extends infer U ? U : never;
export abstract class C<T> extends (class {}) implements I<any, any> {
  #p = 1; static { this.x = 2; } @dec() private readonly q: string = `t${1 + `n${2}`}x`;
  get z() { return this.#p } async *gen<T>(this: C<T>, ...r: T[]) { yield* r }
}
const re = /[/\]](?<n>a|b)+/giu, d = 1 / 2 / 3;
export const fn = async <T,>(x: T, { y = 1, ...rest }: any = {}) => { await import("./m2"); return x! as unknown as T };
export default function main(a?: number) { for (const k of ns.list) { if (k) continue; else break } }
const { join } = require("path"); module.exports.q = require("lodash").map;
Color.Red; ns.used; ns["dyn"]; type G = typeof import("./m3");
export let u1 = 0b1010n, u2 = 1_000.5e-3, u3 = "\u{1F600}\x41";
try { require.resolve("maybe") } catch { }
export { default as again, x as "string name" } from "./m1";
declare module "aug" { export interface Z {} }
let v = a ?? b?.c?.[0] satisfies any;
'''
JSX = '''import React from "react"; import {Comp} from "./m1";
export const V = () => <><Comp a={1} {...{}} b="x">text {/* c */} &amp; <b.c/></Comp></>;
'''
MANIFEST = dict(name="p", version="1.0.0", main="src/index.ts", devDependencies={"dev-x": "1"},
                dependencies={"lodash": "1", "unused-dep": "1", "@scope/pkg": "1", "react": "1"},
                scripts={"build": "tsc -p . && node src/run.js"})

def base(root):
    s = root / "src"
    s.mkdir(parents=True)
    (root / "package.json").write_text(json.dumps(MANIFEST))
    (s / "index.ts").write_text('import {fn} from "./target";\nimport "./view";\nimport {x} from "./m1";\nfn(x);\n')
    (s / "target.ts").write_text(SAMPLE)
    (s / "view.tsx").write_text(JSX)
    (s / "m1.ts").write_text("export const a = 1, x = 2;\nexport type T = {p: 1};\nexport default a;\n")
    (s / "m2.ts").write_text("export const list = [], used = 1, notused = 2;\n")
    (s / "m3.js").write_text("exports.z = 1;\nexport function gone() {}\n")

def one(name, text, ext="ts", flags=JSON, manifest=None):
    with tempfile.TemporaryDirectory(prefix="vknip-stress-") as t:
        root = Path(t) / "p"
        base(root)
        if ext != "ts": (root / "src/target.ts").rename(root / f"src/target.{ext}")
        (root / f"src/target.{ext}").write_bytes(text if isinstance(text, bytes) else text.encode())
        if manifest is not None: (root / "package.json").write_text(manifest, encoding="utf-8")
        check(name, root, flags, *(scan(b, root, flags) for b in BIN))

def shapes():
    yield "empty", ""
    yield "newline", "\n"
    yield "bom", "\ufeff" + SAMPLE
    yield "crlf", SAMPLE.replace("\n", "\r\n")
    yield "cr", SAMPLE.replace("\n", "\r")
    yield "ls", SAMPLE.replace("\n", "\u2028")
    yield "hashbang", "#!/usr/bin/env node\n" + SAMPLE
    yield "nul", b"\0" * 100
    yield "nul-mid", SAMPLE.encode()[:700] + b"\0" + SAMPLE.encode()[700:]
    yield "bad-utf8", b"export const a = '\xff\xfe\x80\xc3'; export const \xc3 = 1;\n\xf0\x9f"
    yield "nonascii", "export const \u00e9 = 1, \u53d8 = '\u00fc', \U0001d49c = 2; export const after = 3; // \U0001f600\nexport const \u6f22 = `\U0001f600${1}`, tail = 1;\n"
    yield "nonascii-sample", "/* \U0001f600\u00e9 */ " + SAMPLE.replace("Red", "R\u00f6d").replace("fn =", "f\u00f1 = 1, fn =")
    yield "escapes", r'export const \u0061bc = 1; export const x = "\u{110000}", y = "\ud83d";'
    for k in (1, 1000, 20000): yield f"exports-{k}", "".join(f"export const e{i} = {i};\n" for i in range(k))
    yield "exports-one-line", "export const " + ", ".join(f"e{i} = {i}" for i in range(8000)) + ";"
    yield "export-list", "".join(f"const q{i}={i};" for i in range(4000)) + "export {" + ",".join(f"q{i} as w{i}" for i in range(4000)) + "};"
    yield "imports-many", "".join(f'import {{x as x{i}}} from "./m{i % 5}"; import p{i} from "pkg-{i}";\n' for i in range(3000)) + "export const fn = 1;"
    yield "enum-big", "export enum B {" + ",".join(f"k{i}" for i in range(5000)) + "}\nB.k1; B.k77;"
    yield "class-big", "export class B {" + "".join(f"m{i}() {{ return this.m{i+1}() }}\n" for i in range(3000)) + "}"
    yield "long-line", "export const s = '" + "x" * 3_000_000 + "', fn = 1;"
    yield "long-ident", "export const " + "a" * 400_000 + " = 1;"
    yield "long-comment", "/*" + "* x\n" * 400_000 + "*/ export const fn = 1;"
    yield "long-template", "export const s = `" + "y${1}" * 60_000 + "`;"
    yield "big-file", SAMPLE * 1500
    yield "blank-lines", "\n" * 1_000_000 + "export const far = 1;"
    yield "tabs", "\t" * 500_000 + "export const far = 1;"
    for name, l, m, r in (("parens", "(", "1", ")"), ("arrays", "[", "", "]"), ("blocks", "{", "", "}"),
                          ("objects", "{a:", "1", "}"), ("arrows", "()=>", "1", ""), ("unary", "!", "1", ""),
                          ("calls", "f(", "1", ")"), ("generics", "A<", "1", ">"), ("ternary", "a?", "1", ":2"),
                          ("templates", "`${", "1", "}`"), ("ifs", "if(1){", "", "}"), ("jsx", "<a>", "x", "</a>"),
                          ("functions", "function f(){", "", "}"), ("namespaces", "namespace n{", "export const q=1", "}")):
        for k in (50, 1500):
            body = l * k + m + r * k
            if name in ("blocks", "ifs", "functions", "namespaces"): text = body + "\nexport const fn = 1;"
            elif name == "generics": text = f"export type X = {body}; export const fn = 1;"
            else: text = f"export const fn = {body}; export const z = 2;"
            yield f"deep-{name}-{k}", text
        yield f"open-{name}", "export const fn = " + l * 300
    yield "chain", "export const fn = a" + ".b(1)" * 20000 + ";"
    yield "binary-chain", "export const fn = 1" + "+1" * 30000 + ";"
    yield "else-if", "if(a){}" + "else if(b){}" * 3000 + "export const fn=1;"

BITS = [b"{", b"}", b"(", b")", b"`", b"'", b'"', b"/*", b"//", b"<", b">", b"${", b"@", b"#", b"export ",
        b"import ", b"=>", b"\\", b"\xc3\xa9", b"\0", b"async ", b"type "]

def mutate(rng, text):
    b = bytearray(text.encode())
    if rng.random() < .3: return bytes(b[:rng.randrange(len(b))])
    for _ in range(rng.randint(1, 6)):
        i, o = rng.randrange(len(b)), rng.random()
        if o < .3: b[i:i + rng.randint(1, 30)] = b""
        elif o < .6: b[i:i] = rng.choice(BITS)
        elif o < .8: b[i] = rng.randrange(256)
        else:
            j = rng.randrange(len(b))
            b[i:i] = b[j:j + rng.randint(1, 120)]
        if not b: b = bytearray(b" ")
    return bytes(b)

def caches(order, seed):
    """Repeated --cache runs by both builds over one cache, with edits between them."""
    rng = random.Random(seed)
    with tempfile.TemporaryDirectory(prefix="vknip-stress-") as t:
        root = Path(t) / "p"
        base(root)
        target = root / "src/target.ts"
        for step in range(5):
            if step == 2: target.write_bytes(mutate(rng, SAMPLE))
            if step == 3: target.write_text(SAMPLE + "export const \u00e9 = 1, more = 2;\n", encoding="utf-8")
            if step == 4: (root / "src/m2.ts").write_text("export const list = 1;\n")
            want = scan(BIN[1], root, JSON)
            for which in order:
                check(f"cache-{order}-{step}-{which}", root, JSON, scan(BIN[which], root, ("--cache", *JSON)), want)

def cut_cache(which):
    """Each build reads the same cache files cut short."""
    with tempfile.TemporaryDirectory(prefix="vknip-stress-") as t:
        root = Path(t) / "p"
        base(root)
        scan(BIN[which], root, ("--cache", *JSON))
        for f in [f for f in (root / "node_modules/.cache/knip").glob("*") if f.is_file()]:
            data = f.read_bytes()
            for cut in (0, 1, len(data) // 2, len(data) - 1):
                got = []
                for b in BIN:
                    f.write_bytes(data[:cut])
                    got.append(scan(b, root, ("--cache", *JSON)))
                check(f"cut-cache-{which}-{cut}", root, ("--cache",), *got)

FLAGS = [[], ["--production"], ["--strict"], ["--include", "exports,types,enumMembers,nsExports"],
         ["--reporter", "markdown"], ["--reporter", "codeowners"], ["--exclude", "files"], ["--dependencies"],
         ["--exports"], ["--files"], ["--max-issues", "3"], ["--no-exit-code"], ["--reporter", "nope"],
         ["--workspace", "x"], ["--trace"], ["--directory", "missing"], ["--include-entry-exports", *JSON],
         ["--trace-export", "a"], ["--no-progress"], ["--config", "none.json"]]
MANIFESTS = ["", "{", "[]", "null", '{"name": 1}', '{"main": "src/index.ts", "dependencies": []}', '{"main":"src/index.ts",}',
             '{"name":"p","main":"src/index.ts","knip":{"entry":["src/*.ts"],"ignore":["src/m1.ts"]}}',
             '{"name":"p","main":"src/index.ts","knip":{"entry":5}}', '{"name":"p","workspaces":["src/*","!x"]}',
             '\ufeff{"name":"p","main":"src/index.ts"}']

def jobs():
    for name, text in shapes():
        yield name, one, (name, text, "tsx" if "jsx" in name else "ts")
        if name in ("empty", "nonascii", "nul", "bad-utf8", "crlf"):
            yield name + "-js", one, (name + "-js", text, "js")
            yield name + "-compact", one, (name + "-compact", text, "ts", ("--reporter", "compact"))
    for i in range(0, len(SAMPLE), 41): yield f"truncated-{i}", one, (f"truncated-{i}", SAMPLE[:i])
    for i in range(A.mutants):
        rng = random.Random(A.seed * 100000 + i)
        name = f"mutant-{A.seed}-{i}"
        yield name, one, (name, mutate(rng, rng.choice([SAMPLE, SAMPLE, JSX])), rng.choice(["ts", "tsx", "js", "mts", "jsx"]))
    for f in FLAGS: yield "flags", one, ("flags", SAMPLE, "ts", tuple(f))
    for i, m in enumerate(MANIFESTS): yield f"manifest-{i}", one, (f"manifest-{i}", SAMPLE, "ts", JSON, m)
    for order in ((0, 1), (1, 0)):
        for s in range(3): yield "cache", caches, (order, A.seed + s)
    for which in (0, 1): yield "cut-cache", cut_cache, (which,)

def peak(binary, root):
    p = subprocess.Popen([binary, *JSON], cwd=root, env=env(root), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, status, ru = os.wait4(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    return p.returncode, ru.ru_maxrss / 1024

def memory(counts):
    global bad
    text = "".join(f"function local{j}(a: number, b = [a, {{k: a}}]) {{ const s = `v${{a}}`; return b.map(x => x) && s + {j}; }}\nlocal{j}({j});\n" for j in range(40))
    rows = []
    for n in counts:
        with tempfile.TemporaryDirectory(prefix="vknip-stress-") as t:
            s = Path(t) / "src"
            s.mkdir()
            (Path(t) / "package.json").write_text('{"name":"p","version":"1.0.0","main":"src/index.ts"}')
            for i in range(n): (s / f"f{i}.ts").write_text(text)
            (s / "index.ts").write_text("".join(f'import "./f{i}";\n' for i in range(n)))
            r = [min(peak(b, t) for _ in range(3)) for b in BIN]
        rows.append((n, r[0][1], r[1][1]))
        bad += r[0][0] != r[1][0]
        print(f"{n} files: native exit {r[0][0]} peak {r[0][1]:.1f} MiB, reference exit {r[1][0]} peak {r[1][1]:.1f} MiB", flush=True)
    if len(rows) < 2: return
    (n0, *p0), (n1, *p1) = rows[-2:]
    grow = [(y - x) * 1024 / (n1 - n0) for x, y in zip(p0, p1)]
    print(f"growth per added file ({len(text)} bytes of source): native {grow[0]:.2f} KiB, reference {grow[1]:.2f} KiB")
    if grow[0] > grow[1] * 2 + 1:
        bad += 1
        print("MISMATCH memory: the native build keeps more per file than the reference")

if A.memory: memory([int(x) for x in A.memory.split(",")])
else:
    for i, (name, f, args) in enumerate(jobs()):
        if i % PARTS == PART and A.only in name: f(*args)
    print(f"part {A.part}: {runs} comparisons, {bad} differ")
sys.exit(bad > 0)
