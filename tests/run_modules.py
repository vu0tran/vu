"""Modules: each tests/modules/<case>/ is a program (main.vu plus the files it imports). main.vu's
header says what must happen, as in the targeted attacks:
  reject MSG   compilation fails with MSG
  output TEXT  the program prints TEXT, with no AddressSanitizer/LeakSanitizer/UBSan report
  panic MSG    the program stops with exit code 101 and MSG
Then some generated cases: the module limit, and reports that name files."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
VU = os.environ.get('VU', f'{HERE}/../vu').split()
work = tempfile.mkdtemp()
passed = failed = 0


def check(name, ok, detail=''):
    global passed, failed
    if ok:
        passed += 1
        print(f'ok    {name}')
    else:
        failed += 1
        print(f'FAIL  {name}\n      {detail[:600]}')


def run(args, cwd=None, env=None, timeout=300):
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run(args, cwd=cwd, capture_output=True, env=e, timeout=timeout)
    return r.returncode, r.stdout.decode('utf-8', 'replace'), r.stderr.decode('utf-8', 'replace')


for case in sorted(os.listdir(os.path.join(HERE, 'modules'))):
    d = os.path.join(HERE, 'modules', case)
    head = open(os.path.join(d, 'main.vu')).read().split('\n')
    attack = head[0].removeprefix('# attack: ')
    kind, _, want = head[1].removeprefix('# expect: ').partition(' ')
    exe = os.path.join(work, case)
    rc, out, err = run(VU + ['build', '--san', 'main.vu', '-o', exe], cwd=d)
    name = f'{case}: {attack}'
    if kind == 'reject':
        check(name, rc == 1 and want in err, f'exit {rc}: {err}')
        continue
    if rc != 0:
        check(name, False, f'failed to compile: {err}')
        continue
    rc, out, err = run([exe], cwd=d, env={'ASAN_OPTIONS': 'detect_leaks=1'})
    if kind == 'panic':
        check(name, rc == 101 and want in err, f'exit {rc}: {err}')
    else:
        check(name, rc == 0 and out.rstrip('\n') == want and 'ERROR' not in err and 'runtime error' not in err,
              f'exit {rc}, output [{out}], {err[:300]}')

# A panic inside a module: the report names the module's file and function.
rc, out, err = run(VU + ['run', '--json', 'main.vu'], cwd=os.path.join(HERE, 'modules', '12_panic_in_module'))
try:
    j = json.loads(err.strip())
except ValueError:
    j = None
check('JSON panic inside a module names its file and function', rc == 101 and j and j['file'] == 'util.vu'
      and j['backtrace'][0] == {'function': 'util.pick', 'file': 'util.vu', 'line': 2}
      and j['backtrace'][1]['file'] == 'main.vu', err)
rc, out, err = run(VU + ['check', '--json', 'main.vu'], cwd=os.path.join(HERE, 'modules', '13_syntax_error_in_module'))
try:
    j = json.loads(err.strip())
except ValueError:
    j = None
check('JSON compile error inside a module names its file', rc == 1 and j and j['file'] == 'util.vu' and j['line'] == 2, err)

# gdb: breakpoints by module file and line; frames in the module show its file.
if shutil.which('gdb'):
    exe = os.path.join(work, 'gdbmod')
    d = os.path.join(HERE, 'modules', '12_panic_in_module')
    run(VU + ['build', '--debug', 'main.vu', '-o', exe], cwd=d)
    rc, out, err = run(['gdb', '-batch', '-ex', 'break util.vu:2', '-ex', 'run', '-ex', 'bt', exe], cwd=d)
    bt = [l for l in out.splitlines() if l.startswith('#')]
    check('gdb: a breakpoint in a module file; the backtrace shows the module and the main file',
          len(bt) >= 2 and bt[0].endswith('util.vu:2') and bt[1].endswith('main.vu:7'), out[-500:])

# Paths: a program in a folder, compiled from elsewhere, finds its modules next to it.
sub = os.path.join(work, 'proj')
os.makedirs(sub)
with open(os.path.join(sub, 'app.vu'), 'w') as f:
    f.write('import helper\n\nfn main():\n  print("{helper.two()}")\n')
with open(os.path.join(sub, 'helper.vu'), 'w') as f:
    f.write('fn two() -> Int:\n  return 2\n')
rc, out, err = run(VU + ['run', os.path.join('proj', 'app.vu')], cwd=work)
check('modules are found next to the importing file, not the current folder', rc == 0 and out == '2\n', err)

# Modules parsed and resolved on the par pool (load_program's waves, parse_mods, res_mods): five big
# modules found by main (one wave) and one found by m1 (the next), each a few thousand lines. Errors in
# several files: the one reported is the first a walk in order (each file parsed when it's found,
# then each file's imports checked and its names resolved, in order) stops at, whatever thread found
# what. Each case checked as built (the pool for big waves), with every wave on the pool (VU_PARSE=par)
# and on one thread (VU_THREADS=1).
def wave_prog(name, edits=None, main_imports=None):
    d = os.path.join(work, name)
    os.makedirs(d)
    mods = {f'm{k}': k for k in range(1, 6)}
    mods['w1'] = 6
    files = {}
    expect = 0
    for m, k in mods.items():
        ls = []
        if m == 'm1': ls.append('import w1')
        ls.append('')
        for i in range(1, 221):
            ls += [f'fn f{i}(x: Int) -> Int:', f'  var y = x * {i}', '  if y > 1000: y = y % 997', f'  return y + {k}', '']
        ls.append('fn total() -> Int:')
        ls.append('  var t = 0')
        for i in range(1, 221):
            ls.append(f'  t += f{i}({i + k})')
            y = (i + k) * i
            if y > 1000: y = y % 997
            if m != 'w1': expect += y + k
        if m == 'm1':
            ls.append('  t += w1.total()')
        ls.append('  return t')
        files[m] = ls
    w = sum(((i + 6) * i % 997 if (i + 6) * i > 1000 else (i + 6) * i) + 6 for i in range(1, 221))
    expect += w
    imps = main_imports or [f'm{k}' for k in range(1, 6)]
    files['main'] = [f'import {m}' for m in imps] + ['', 'fn main():', '  var t = 0'] + [f'  t += {m}.total()' for m in imps if m in mods] + ['  print("{t}")']
    for (m, line, text) in (edits or []):
        if line == 0: files[m].insert(0, text)
        else: files[m][line - 1] = text
    for m, ls in files.items():
        with open(os.path.join(d, m + '.vu'), 'w') as f:
            f.write('\n'.join(ls) + '\n')
    return d, expect

def wave_case(title, want, edits=None, main_imports=None):
    d, expect = wave_prog(f'wave{len(os.listdir(work))}', edits, main_imports)
    outs = []
    for env in [{}, {'VU_PARSE': 'par'}, {'VU_THREADS': '1'}]:
        if want is None:
            rc, out, err = run(VU + ['run', 'main.vu'], cwd=d, env=env)
            outs.append((rc, out, err))
        else:
            rc, out, err = run(VU + ['check', 'main.vu'], cwd=d, env=env)
            outs.append((rc, out, err))
    if want is None:
        check(title, all(o == (0, f'{expect}\n', '') for o in outs), str(outs)[:500])
    else:
        check(title, all(o == outs[0] for o in outs) and outs[0][0] == 1 and want in outs[0][2], str(outs)[:500])

wave_case('big modules on the pool: the program runs as in order', None)
wave_case('parse errors in two modules: the first found is reported', 'm2.vu:700: error:',
          [('m2', 700, '  return y +'), ('m4', 30, '  return y +')])
wave_case('a lexer error in a later module, a parse error in an earlier one', 'm2.vu:800: error:',
          [('m3', 50, '\tvar y = 1'), ('m2', 800, 'fn ()')])
wave_case('a parse error in the first wave before a bad import in the second', 'm4.vu:10: error:',
          [('m4', 10, '  return y +'), ('m1', 0, 'import nothere_mod')])
wave_case('a bad import in main before a module with a parse error', "main.vu:3: error: module 'nothere_mod'",
          [('m3', 10, '  return y +')], ['m1', 'm2', 'nothere_mod', 'm3', 'm4', 'm5'])
wave_case('a parse error in a module before a bad import in main', 'm2.vu:13: error:',
          [('m2', 13, '  var y = x *')], ['m1', 'm2', 'nothere_mod', 'm3', 'm4', 'm5'])
wave_case("names resolved on the pool: two modules' errors, the first file's reported", "m2.vu:604: error: module 'm1' isn't imported",
          [('m3', 504, '  return m1.f1(y)'), ('m2', 604, '  return m1.f2(y)')])
wave_case("a resolution error before a later file's import error", "m2.vu:604: error: module 'm1' isn't imported",
          [('m4', 0, 'from m1 import nothere'), ('m2', 604, '  return m1.f2(y)')])
wave_case("an import error before a later file's resolution error", "m2.vu:1: error: module 'm1' has no 'nothere'",
          [('m2', 0, 'from m1 import nothere'), ('m4', 604, '  return m1.f2(y)')])

# Big files lexed and parsed in parts on the pool (Round 22P: lex_parts, parse_split): a file of 4,800
# lines is cut before the lines starting with "fn " at lines 1501 and 3001 (parts of 1,500 lines at
# least). Errors at and around the cuts: the one reported is the lexer's and parser's in order. Each case
# checked as built, split at every fn and checked against the parse in order (VU_PARSE=split), with
# every wave on the pool (VU_PARSE=par) and on one thread (VU_THREADS=1).
def big_lines(n=800, add=1):
    ls = []
    for i in range(1, n + 1):
        ls += [f'fn f{i}(x: Int) -> Int:', f'  var y = x * {i}', '  if y > 1000: y = y % 997', f'  return y + {add}', '']
    ls += ['fn total() -> Int:', '  var t = 0'] + [f'  t += f{i}({i})' for i in range(1, n + 1)] + ['  return t']
    return ls

def big_total(n=800, add=1):
    return sum((i * i % 997 if i * i > 1000 else i * i) + add for i in range(1, n + 1))

def split_case(title, want, edits=None, mods=None):
    d = os.path.join(work, f'split{len(os.listdir(work))}')
    os.makedirs(d)
    files = {'big': big_lines()}
    for m in (mods or []): files[m] = big_lines(800, 2)
    files['big'] = [f'import {m}' for m in (mods or [])] + files['big']
    files['big'] += ['', 'fn main():', '  print("{total()' + ''.join(f' + {m}.total()' for m in (mods or [])) + '}")']
    for (m, line, text) in (edits or []):
        files[m][line - 1] = text
    for m, ls in files.items():
        with open(os.path.join(d, m + '.vu'), 'w') as f:
            f.write('\n'.join(ls) + '\n')
    outs = []
    for env in [{}, {'VU_PARSE': 'split'}, {'VU_PARSE': 'par'}, {'VU_THREADS': '1'}]:
        outs.append(run(VU + (['run', 'big.vu'] if want is None else ['check', 'big.vu']), cwd=d, env=env))
    if want is None:
        expect = big_total() + sum(big_total(800, 2) for m in (mods or []))
        check(title, all(o == (0, f'{expect}\n', '') for o in outs), str(outs)[:500])
    else:
        check(title, all(o == outs[0] for o in outs) and outs[0][0] == 1 and want in outs[0][2], str(outs)[:500])

split_case('a big file in parts: the program runs as in order', None)
split_case('a big file and two big modules in parts: the program runs as in order', None, mods=['m1', 'm2'])
split_case('a parse error on the last line before a cut', "big.vu:1499: error: expected an expression, found end of line",
           [('big', 1499, '  return y +')])
split_case('parse errors on a cut line and in a later part: the first reported', "big.vu:1501: error: expected ')', found '->'",
           [('big', 1501, 'fn f301(x: Int -> Int:'), ('big', 3004, '  return y +')])
split_case('a bracket open over a cut: the parts are lexed again in order', "big.vu:1501: error: expected '(', found 'f301'",
           [('big', 1499, '  return max(y,')])
split_case('a bracket open over a cut, closed after it', "big.vu:1501: error: expected '(', found 'f301'",
           [('big', 1499, '  return y + (1 +'), ('big', 1502, '  )')])
split_case('a lexer error in a later part before a parse error in an earlier one', "big.vu:3002: error: indent with spaces, not tabs",
           [('big', 1499, '  return y +'), ('big', 3002, '\tvar y = x')])
split_case('top-level code just before a cut', "big.vu:1500: error: expected 'fn', 'type', 'const', 'interface', 'impl', 'import', 'extern' or 'export fn' at top level",
           [('big', 1500, 'print(1)')])
split_case('a parse error in a big module in parts before one in a later module', "m1.vu:3004: error: expected an expression, found end of line",
           [('m1', 3004, '  return y +'), ('m2', 4, '  return y +')], mods=['m1', 'm2'])
split_case('a tuple type error in a later part after a parse error in an earlier one', "big.vu:1499: error: expected an expression, found end of line",
           [('big', 1499, '  return y +'), ('big', 3002, '  var y: (Int,) = x')])
split_case("a tuple type error in a later module after a parse error in a big module's last part", "m1.vu:3004: error: expected an expression, found end of line",
           [('m1', 3004, '  return y +'), ('m2', 2, '  var y: (Int,) = x')], mods=['m1', 'm2'])
split_case('an unclosed """ string before a cut', 'big.vu:1498: error: this """ string isn\'t closed',
           [('big', 1498, '  let s = """')])

# The module limit: a location is (file index << 20) | line in a 32-bit int (lnum in c1_front.vu), so
# 2047 modules at most. At the limit, a panic in the last module (index 2047, every file bit set) and
# its caller in main.vu are reported at their files and lines.
for n, ok in [(2047, True), (2048, False)]:
    big = os.path.join(work, f'many{n}')
    os.makedirs(big)
    with open(os.path.join(big, 'main.vu'), 'w') as f:
        f.write(''.join(f'import m{i}\n' for i in range(n)) + '\nfn main():\n  var t = 0\n'
                + ''.join(f'  t += m{i}.v()\n' for i in range(n)) + '  print("{t}")\n'
                + f'  print("{{m{n - 1}.pick(t)}}")\n')
    for i in range(n):
        with open(os.path.join(big, f'm{i}.vu'), 'w') as f:
            f.write(f'fn v() -> Int:\n  return {i}\n\nfn pick(t: Int) -> Int:\n  let xs = [t]\n  return xs[t]\n')
    rc, out, err = run(VU + ['run'] + (['--json'] if ok else []) + ['main.vu'], cwd=big, timeout=900)
    if ok:
        try:
            j = json.loads(err.strip().split('\n')[-1])
        except ValueError:
            j = None
        main_line = n + 3 + n + 2    # the imports, a blank line, fn main, var t, the sums, print(t), then pick
        check(f'{n} modules: allowed; a panic in module {n} is at m{n - 1}.vu:6, called from main.vu:{main_line}',
              rc == 101 and out == f'{n * (n - 1) // 2}\n' and j
              and j['backtrace'][0] == {'function': f'm{n - 1}.pick', 'file': f'm{n - 1}.vu', 'line': 6}
              and j['backtrace'][1] == {'function': 'main', 'file': 'main.vu', 'line': main_line}, err[:300])
    else:
        check(f'{n} modules: a clear error', rc == 1 and f'main.vu:{n}: error: a program can have at most 2047 modules' in err, err[:300])

# The line limit in a module: 1,048,574 lines at most (a line has 20 bits, and the end of the file is
# on the line after the last). A panic on the last line is reported there, and an error at the end of
# the file on the line after it; one more line is a clear error naming the module.
big = os.path.join(work, 'longmod')
os.makedirs(big)
with open(os.path.join(big, 'main.vu'), 'w') as f:
    f.write('import long\n\nfn main():\n  print("{long.f([1])}")\n')
for lines, ok in [(1048574, True), (1048575, False)]:
    with open(os.path.join(big, 'long.vu'), 'w') as f:
        f.write('fn f(xs: [Int]) -> Int:\n' + '\n' * (lines - 2) + '  return xs[3]\n')
    rc, out, err = run(VU + ['run', '--json', 'main.vu'], cwd=big, timeout=900)
    if ok:
        try:
            j = json.loads(err.strip().split('\n')[-1])
        except ValueError:
            j = None
        check(f'a module of {lines:,} lines: a panic on its last line is reported there',
              rc == 101 and j and j['file'] == 'long.vu' and j['line'] == lines and j['backtrace'][1]['line'] == 4, err[:300])
    else:
        check(f'a module of {lines:,} lines: a clear error', rc == 1 and "module 'long' has more than 1,048,574 lines" in err, err[:300])
with open(os.path.join(big, 'long.vu'), 'w') as f:
    f.write('fn g() -> Int:\n  return 1\n' + '\n' * (1048574 - 3) + 'fn f(xs: [Int]) -> Int:\n')
rc, out, err = run(VU + ['check', 'main.vu'], cwd=big, timeout=900)
check('a module of 1,048,574 lines ending in a header: the error is at the end of the file, on line 1,048,575',
      rc == 1 and 'long.vu:1048575: error: expected an indented block, found end of file' in err, err[:300])

shutil.rmtree(work)
print(f'{passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
