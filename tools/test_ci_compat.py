"""Run against a directory of built tools. An optional second argument selects the release archive."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

bins = Path(sys.argv[1]).resolve()
repo = Path(__file__).resolve().parents[1]


def run(cwd, command, *args, status=0, **env):
    result = subprocess.run(
        [bins / command, *args], cwd=cwd, text=True, capture_output=True, timeout=60,
        env={**os.environ, "CI": "true", "PWD": str(cwd), **env},
    )
    assert result.returncode == status, (command, args, result.returncode, result.stdout, result.stderr)
    return result


def knip(d, reference):
    (d / "package.json").write_text(json.dumps({
        "name": "example", "type": "module", "devDependencies": {"vite": "*"},
        "scripts": {"check": "scripts/check.sh"},
        "knip": {"entry": ["index.ts", "vite.config.ts"], "includeEntryExports": True,
                 "ignoreBinaries": ["scripts/check.sh"]},
    }))
    (d / "vite.config.ts").write_text("export default {}")
    (d / "index.ts").write_text("import 'vite'; import('./plugin').then(mod => console.log(mod))")
    (d / "plugin.ts").write_text("export const action = 42")
    args = ["--reporter", "json", "--treat-config-hints-as-errors", "--treat-tag-hints-as-errors"]

    def check(**kw):
        return json.loads(run(d, "vknip", *args, **kw).stdout)["issues"]

    run(d, "vknip", *args, status=2, VU_REQUIRE_UPSTREAM="1")
    result = run(d, "vknip", *args, status=17, VKNIP_KNIP=reference)
    assert result.stdout.splitlines() == args
    assert not check(VKNIP_COMPAT="6.16")
    assert check(VKNIP_COMPAT="6.44", status=1)
    pin = d / "node_modules/knip"
    pin.mkdir(parents=True)
    (pin / "package.json").write_text('{"version":"6.16.1"}')
    assert not check()
    # A file above the project contributes imports to a different workspace.
    (d.parent / "outside.ts").write_text("import 'outside-dependency'")
    with (d / "index.ts").open("a") as f:
        f.write("; import '../outside';")
    assert not check()
    manifest = d / "package.json"
    original = manifest.read_text()
    cfg = json.loads(original)
    cfg["knip"]["ignoreDependencies"] = ["stale-ignore"]
    manifest.write_text(json.dumps(cfg))
    assert not check(status=1)  # a hint alone must still fail
    manifest.write_text(original)
    (d / "unused.ts").write_text("export const neverUsed = 1")
    assert any(i["file"] == "unused.ts" for i in check(status=1))


def golint(d, reference):
    (d / "go.mod").write_text("module example.org/check\ngo 1.22\n")
    (d / ".golangci.yml").write_text('version: "2"\nrun:\n  build-tags: [integration]\n')
    (d / "check.go").write_text("package check\n")
    (d / "bad_test.go").write_text('//go:build integration\n\npackage check\nfunc f() int { return "bad" }\n')
    result = run(d, "vgolint", "run", "./...", status=1, VGOLINT_REQUIRE_ALL="1")
    assert "cannot use" in result.stderr
    run(d, "vgolint", "run", "--tests=false", "./...")
    run(d, "vgolint", "run", "--tests=false", "./...", status=2, VU_REQUIRE_UPSTREAM="1")
    run(d, "vgolint", "run", "--tests=false", "./...", status=17, VGOLINT_GOLANGCI_LINT=reference)
    run(d, "vgolint", "run", "--fix", status=1)
    with (d / ".golangci.yml").open("a") as f:
        f.write("issues:\n  fix: true\n")
    run(d, "vgolint", "run", status=1)
    run(d, "vgolint", "run", "--fix=false", "--tests=false", "./...")
    with (d / ".golangci.yml").open("a") as f:
        f.write("""formatters:
  enable: [gofmt, goimports]
  settings:
    gofmt:
      rewrite-rules:
        - pattern: interface{}
          replacement: any
  exclusions:
    paths: [ignored.go]
""")
    source = d / "check.go"
    source.write_text("package check;func Demo(x interface{})interface{}{return x}\n")
    source.chmod(0o640)
    ignored = d / "ignored.go"
    ignored.write_text("package check;var Other=1\n")
    for _ in range(2):
        run(d, "vgolint", "run", "--tests=false", "./...")
        assert source.read_text() == "package check\n\nfunc Demo(x any) any { return x }\n"
        assert source.stat().st_mode & 0o777 == 0o640
        assert ignored.read_text() == "package check;var Other=1\n"
    result = run(d, "vgolint", "run", "--fix", "--issues-exit-code=0", "./...",
                 status=17, VGOLINT_GOLANGCI_LINT=reference)
    assert result.stdout.splitlines() == ["run", "--fix", "--issues-exit-code=0", "./..."]

    (d / ".golangci.yml").write_text('version: "2"\nlinters:\n  default: none\n  enable: [govet]\n')
    for package in ("inner", "outer", "app"):
        (d / package).mkdir()
    inner = d / "inner" / "say.go"
    (d / "outer" / "report.go").write_text(
        'package outer; import "example.org/check/inner"; func Report(f string, a ...any) { inner.Say(f, a...) }\n'
    )
    (d / "app" / "main.go").write_text(
        'package app; import "example.org/check/outer"; func Demo() { outer.Report("%d", "wrong") }\n'
    )
    for forward in (False, True, False):
        inner.write_text('package inner; import "fmt"; func Say(f string, a ...any) { fmt.Printf(f, a...) }\n'
                         if forward else 'package inner; func Say(f string, a ...any) {}\n')
        result = run(d, "vgolint", "run", "./app", status=int(forward))
        if forward:
            assert "wrong type string" in result.stdout


def lint(d, reference):
    (d / ".oxlintrc.json").write_text(json.dumps({
        "plugins": ["react"], "rules": {"react/preserve-manual-memoization": "error"},
    }))
    (d / "example.ts").write_text("export const x = 1")
    run(d, "vlint", "--quiet", "example.ts", status=2, VU_REQUIRE_UPSTREAM="1")
    result = run(d, "vlint", "--quiet", "example.ts", status=2)
    assert "preserve-manual-memoization" in result.stderr
    result = run(d, "vlint", "--type-aware", "--quiet", "a b.ts", status=17, VLINT_OXLINT=reference)
    assert result.stdout.splitlines() == ["--type-aware", "--quiet", "a b.ts"]
    run(d, "vlint", "--type-aware", status=2, VLINT_OXLINT=str(bins / "vlint"))

    rules = {
        "import/consistent-type-specifier-style": ["error", "prefer-top-level-if-only-type-imports"],
        "typescript/no-import-type-side-effects": "error",
        "typescript/explicit-function-return-type": ["error", {"allowedNames": ["load"]}],
        "react/jsx-boolean-value": ["error", "never", {"always": ["active"]}],
        "react/jsx-fragments": "error",
        "react/jsx-curly-brace-presence": "error",
        "react/forbid-component-props": ["error", {"forbid": [
            {"propNamePattern": "data-*", "allowedFor": ["Box"]},
        ]}],
    }
    (d / ".oxlintrc.json").write_text(json.dumps({
        "categories": {"correctness": "off"}, "plugins": ["react", "import", "typescript"], "rules": rules,
    }))
    view = d / "view.tsx"
    view.write_text('import {type A, B} from "a"; const load = () => 1; const x = <><Box active={true} data-x="a"/></>;')
    run(d, "vlint", "--quiet", "view.tsx")
    view.write_text('import {type A} from "a"; const x = function() { return; }; const y = <React.Fragment><UI.Box active data-x={"a"}/></React.Fragment>;')
    result = run(d, "vlint", "--quiet", "-f", "stylish", "view.tsx", status=1)
    for rule in rules:
        assert rule.split("/")[1] in result.stdout, result.stdout
    (d / ".oxlintrc.json").write_text(json.dumps({
        "plugins": ["import"], "rules": {"import/consistent-type-specifier-style": ["error", "prefer-inline"]},
    }))
    view.write_text('import type {Foo} from "./app.d.css.ts"; export type X = Foo;')
    run(d, "vlint", "--quiet", "view.tsx")
    view.write_text('import {type Foo} from "./app.d.css.ts"; export type X = Foo;')
    run(d, "vlint", "--quiet", "view.tsx", status=1)
    view.unlink()

    (d / "tsconfig.json").write_text('{"compilerOptions":{"strict":true}}')
    (d / ".oxlintrc.json").write_text(json.dumps({
        "plugins": ["typescript"], "rules": {"typescript/no-floating-promises": "error"},
    }))
    (d / "example.ts").write_text((repo / "ts/vtests/labeled-jumps/b.ts").read_text())
    result = run(d, "vlint", "--type-aware", "--quiet", "example.ts", status=1)
    assert "incomplete type-aware analysis" in result.stdout


def tsc(d, reference):
    (d / "tsconfig.json").write_text('{"compilerOptions":{"strict":true,"types":[]}}')
    source = d / "example.ts"
    source.write_text("""
export function narrow(value?: {time: Date}) {
  if (value?.time instanceof Date) return value.time;
}
export class Box {
  value: number;
  constructor() { try { this.value = 1; } catch { throw new Error(); } }
}
export function make() {
  let state: 'open' | 'closed' = 'open';
  return { set: (next: typeof state) => { state = next; } };
}
make().set('closed');
""")
    run(d, "vtsc", "--noEmit", "-p", "tsconfig.json")
    run(d, "vtsc", "--noEmit", status=2, VU_REQUIRE_UPSTREAM="1")
    run(d, "vtsc", "--noEmit", status=17, VTSC_TSC=reference)
    source.write_text("""
export class Box {
  value: number;
  constructor() { try { this.value = 1; } catch {} }
}
export function unsafe(value?: {time: Date}) {
  if (!(value?.time instanceof Date)) return value.time;
}
""")
    result = run(d, "vtsc", "--noEmit", status=2)
    assert "TS2564" in result.stdout and "TS18048" in result.stdout
    (d / "first.d.ts").write_text("interface Chain<T> { value: T }")
    (d / "second.d.ts").write_text("interface Chain<T> { fill(): this }")
    source.write_text("""
const stored = {items: [{id: 1, extra: true}]};
stored satisfies {items: {id: number}[]};
declare const chain: Chain<number>;
export const value: {fill(): {value: number}} = chain;
declare const f: () => number | Promise<number>;
export const p: Promise<number> = Promise.resolve().then(f);
export const commit: () => Promise<{kind: 'a', result: 'x' | 'y'} | {kind: 'b'}> =
  () => Promise.resolve({kind: 'a', result: Math.random() ? 'x' : 'y'});
declare const parts: string[];
new Map(parts.map(x => [`key/${x}`, x])).get('key');
type Call = (...args: [string, string?, ((x: number) => void)?]) => void;
export const call: Call = (first, ...rest) => rest.find(x => typeof x === 'function')?.(1);
type Handlers<T> = { [K in keyof T]: () => Promise<T[K]> | T[K] };
declare function register<T>(spec: T, handlers: Partial<Handlers<T>>): void;
register({read: 1}, {read: () => new Promise(() => {})});
""")
    run(d, "vtsc", "--noEmit")
    source.write_text(source.read_text().replace("value: number", "value: string")
                      .replace("p: Promise<number>", "p: Promise<string>")
                      .replace("?.(1)", "?.('bad')").replace("? 'x' : 'y'", "? 'x' : 'z'"))
    result = run(d, "vtsc", "--noEmit", status=2)
    assert result.stdout.count("TS2322") >= 3 and "TS2345" in result.stdout, result.stdout
    source.write_text("export const direct: {items: {id: number}[]} = {items: [{id: 1, extra: true}]};")
    assert "TS2353" in run(d, "vtsc", "--noEmit", status=2).stdout
    source.write_text((repo / "ts/vtests/labeled-jumps/b.ts").read_text())
    assert "not checked" in run(d, "vtsc", "--noEmit", status=2).stderr
    result = run(d, "vtsc", "--jobs", "2", "-p", "tsconfig.json", status=17, VTSC_TSC=reference)
    assert result.stdout.splitlines() == ["--noEmit", "-p", "tsconfig.json"]
    assert not (d / "example.js").exists()


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    reference = root / "upstream tool"
    reference.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit 17\n')
    reference.chmod(0o755)
    suites = {"vknip": [knip], "vgolint": [golint], "vlint": [lint, tsc]}
    checks = suites[sys.argv[2]] if len(sys.argv) > 2 else [knip, golint, lint, tsc]
    for check in checks:
        folder = root / check.__name__
        folder.mkdir()
        check(folder, str(reference))
        print(check.__name__, "passed")
