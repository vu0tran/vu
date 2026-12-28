#!/usr/bin/env python3
"""What tree new saves: seconds and megabytes, from nothing to the first finished build.

    tests/bench.py PROGRAM [KIND ...]     c rust js go python    (macOS: on an APFS disk image of its own,
                                                             so that nobody else's writes count)

For each kind of project a repository is made and built once. Then in turn, three times each: `git worktree add` and a build,
and `tree new` and a build. Shown are the best of three for git, the first of tree, and the better of its other two
(for many files those take a prepared clone); the seconds until the folder is handed over and until the build is
done, and the space the disk lost by then. The making of a prepared clone is waited for, and counts as space.
"""
import os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

TREE = str(Path(sys.argv[1]).resolve()); KINDS = sys.argv[2:]
TOP = Path(tempfile.mkdtemp(prefix='tree-bench-')).resolve(); DISK = TOP / 'disk'; DISK.mkdir()
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith('GIT_')}, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.org', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@example.org', 'CARGO_NET_OFFLINE': 'true', 'GOFLAGS': '-mod=mod', 'GOTOOLCHAIN': 'local'}


def run(at, *a): return subprocess.run([str(x) for x in a], cwd=at, env=ENV, check=True, capture_output=True, text=True).stdout
def put(f, t): f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t)
def free(): os.sync(); s = os.statvfs(DISK); return s.f_bfree * s.f_frsize


def c(r):
    n = 200
    for i in range(n): put(r / f'src/f{i}.c', '#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n' + ''.join(f'int f{i}_{k}(int x){{char b[64];snprintf(b,64,"%d",x+{k});return atoi(b)*{i}+(int)strlen(b);}}\n' for k in range(60)))
    put(r / 'src/main.c', ''.join(f'int f{i}_0(int);' for i in range(n)) + 'int main(void){return (' + '+'.join(f'f{i}_0(1)' for i in range(n)) + ')&1;}\n')
    put(r / 'CMakeLists.txt', 'cmake_minimum_required(VERSION 3.10)\nproject(big C)\nfile(GLOB S src/*.c)\nadd_executable(big ${S})\n'); put(r / '.gitignore', 'build/\n')
    return ['sh', '-c', 'test -f build/Makefile || cmake -S . -B build >/dev/null; make -s -j6 -C build']


def rust(r):
    n = 24
    put(r / 'Cargo.toml', '[workspace]\nresolver="2"\nmembers=["crates/*"]\n'); put(r / '.gitignore', 'target/\n')
    for i in range(n):
        deps = ''.join(f'c{j}={{path="../c{j}"}}\n' for j in range(max(0, i - 2), i))
        put(r / f'crates/c{i}/Cargo.toml', f'[package]\nname="c{i}"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n{deps}')
        put(r / f'crates/c{i}/src/lib.rs', ''.join(f'#[derive(Debug,Clone,PartialEq,Eq,Hash,PartialOrd,Ord)] pub struct S{k}{{pub a:u32,pub b:String,pub c:Vec<u8>}}\npub fn f{k}(x:u32)->String{{format!("{{:?}}",S{k}{{a:x,b:x.to_string(),c:vec![1;3]}})}}\n' for k in range(40)))
    return ['cargo', 'build', '-q']


def js(r):
    for i in range(30000): put(r / f'node_modules/p{i // 300}/lib{i // 30}/{i}.js', f'module.exports={i};' + '/*' + 'x' * (i % 5000) + '*/')
    put(r / '.gitignore', 'node_modules/\ndist/\n'); put(r / 'src/app.js', 'console.log(1)\n')
    # No download here, so a build without node_modules stands for the install: the files are unpacked from an archive.
    run(r, 'tar', 'cf', DISK / 'packages.tar', 'node_modules')
    put(r / 'build.js', "const fs=require('fs');let s='';for(let i=0;i<30000;i+=7)s+=require(`./node_modules/p${Math.floor(i/300)}/lib${Math.floor(i/30)}/${i}.js`);fs.mkdirSync('dist',{recursive:true});fs.writeFileSync('dist/app.js',s)\n")
    return ['sh', '-c', f'test -d node_modules || tar xf "{DISK}/packages.tar"; node build.js']


def go(r):
    put(r / 'go.mod', 'module big\n\ngo 1.22\n'); put(r / '.gitignore', 'bin/\n')
    for i in range(60): put(r / f'p{i}/p.go', f'package p{i}\nimport ("fmt";"net/http")\n' + ''.join(f'func F{k}(r *http.Request) string {{ return fmt.Sprint(r.URL, {k}) }}\n' for k in range(50)))
    put(r / 'main.go', 'package main\nimport (' + ';'.join(f'"big/p{i}"' for i in range(60)) + ';"net/http")\nfunc main() { r, _ := http.NewRequest("GET", "/", nil)\n' + ''.join(f'println(p{i}.F0(r))\n' for i in range(60)) + '}\n')
    return ['go', 'build', '-o', 'bin/big', '.']


def python(r):
    put(r / '.gitignore', '.venv/\n__pycache__/\n'); put(r / 'app.py', 'import venv, json, email, asyncio; print(len(venv.__doc__))\n')
    return ['sh', '-c', f'test -d .venv || {sys.executable} -m venv .venv; .venv/bin/python app.py']


def main():
    image = TOP / 'disk.sparseimage'
    if sys.platform == 'darwin':
        run(TOP, 'hdiutil', 'create', '-size', '20g', '-type', 'SPARSE', '-fs', 'APFS', '-volname', 'treebench2', image); run(TOP, 'hdiutil', 'attach', image, '-nobrowse', '-mountpoint', DISK)
    try:
        print(f'load {os.getloadavg()[0]:.0f}\n{"":8}{"files":>7}  {"way":<11}{"handed over":>12}{"space":>10}{"built":>10}{"space":>10}')
        for kind in (c, rust, js, go, python):
            if KINDS and kind.__name__ not in KINDS: continue
            r = DISK / kind.__name__ / 'app'; r.mkdir(parents=True); run(r, 'git', 'init', '-q', '-b', 'main'); build = kind(r)
            run(r, 'git', 'add', '-A'); time.sleep(1.1); run(r, 'git', 'commit', '-qm', 'x'); run(r, 'git', 'status'); run(r, *build)
            files = sum(len(n) for d, _, n in os.walk(r) if '.git' not in Path(d).parts); rows = {}
            for i in range(3):
                for way in ('git', 'tree'):
                    f = free(); t = time.time(); w = r.parent / f'app-{way}{i}'
                    run(r, 'git', 'worktree', 'add', '-q', '-b', f'{way}{i}', w) if way == 'git' else run(r, TREE, 'new', f'{way}{i}')
                    t1 = time.time() - t; time.sleep(.3)
                    while any(n.startswith('.app-ready.') for n in os.listdir(r.parent)): time.sleep(.05)
                    f1 = f - free(); t = time.time(); run(w, *build); t2 = t1 + time.time() - t; f2 = f - free()
                    rows.setdefault(way, []).append((t2, t1, f2, f1))
            for name, x in (('git', min(rows['git'])), ('tree, first', rows['tree'][0]), ('tree, next', min(rows['tree'][1:]))):
                print(f'{kind.__name__:8}{files:7}  {name:<11}{x[1]:10.2f} s{x[3] / 1e6:7.1f} MB{x[0]:8.2f} s{x[2] / 1e6:7.1f} MB', flush=True)
    finally:
        if sys.platform == 'darwin': subprocess.run(['hdiutil', 'detach', str(DISK), '-force'], capture_output=True)
        shutil.rmtree(TOP, ignore_errors=True)


main()
