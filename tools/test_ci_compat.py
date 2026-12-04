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
    run(d, "vgolint", "run", "--fix", status=3)
    with (d / ".golangci.yml").open("a") as f:
        f.write("issues:\n  fix: true\n")
    run(d, "vgolint", "run", status=3)
    run(d, "vgolint", "run", "--fix=false", "--tests=false", "./...")
    result = run(d, "vgolint", "run", "--fix", "--issues-exit-code=0", "./...",
                 status=17, VGOLINT_GOLANGCI_LINT=reference)
    assert result.stdout.splitlines() == ["run", "--fix", "--issues-exit-code=0", "./..."]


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
