"""vu test (on tests/tools/*_test.vu) and vu lsp (spoken to over a pipe, as an editor would): what each
reports, and that neither leaves files behind."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
VU = os.environ.get('VU', f'{HERE}/../vu').split()
counts = {'passed': 0, 'failed': 0}


def check(name, ok, detail=''):
    counts['passed' if ok else 'failed'] += 1
    print(f'ok    {name}' if ok else f'FAIL  {name}\n      {str(detail)[:700]}')


work = tempfile.mkdtemp()
shutil.copytree(os.path.join(HERE, 'tools'), os.path.join(work, 'tools'))
T = os.path.join(work, 'tools')
tmp = os.path.join(work, 'tmp')
os.makedirs(tmp)
env = dict(os.environ, TMPDIR=tmp)


def vu(*args, cwd=T, inp=None):
    return subprocess.run(VU + list(args), cwd=cwd, capture_output=True, text=True, env=env, input=inp, timeout=300)


# ---- vu test
r = vu('test', 'calc_test.vu')
lines = r.stdout.splitlines()
status = {l.split()[1]: l.split()[0] for l in lines if l.startswith(('ok ', 'FAIL '))}
check('vu test: passing tests', [status.get(t) for t in ('test_add', 'test_parse', 'test_files')] == ['ok', 'ok', 'ok'], r.stdout)
check('vu test: a failed assert, an error and a panic fail only their tests',
      [status.get(t) for t in ('test_add_wrong', 'test_parse_bad', 'test_panics')] == ['FAIL', 'FAIL', 'FAIL'], r.stdout)
check('vu test: the summary and exit status', lines[-1] == '3 passed, 3 failed' and r.returncode == 1, (lines[-1:], r.returncode))
check("vu test: an assert's message and a panic's line are shown",
      "2 + 2 isn't 5" in r.stderr and 'calc_test.vu:19' in r.stderr and "not an Int: 'x'" in r.stderr, r.stderr)
r = vu('test', 'broken_test.vu')
check("vu test: a test file that doesn't compile", "doesn't compile" in r.stderr and 'expected Int, found Str' in r.stderr and
      r.returncode == 1, r.stderr)
r = vu('test', 'none_test.vu')
check('vu test: a file with no tests', 'no tests in' in r.stderr and r.returncode == 1, r.stderr)
open(os.path.join(T, 'ok_test.vu'), 'w').write('fn test_one():\n  assert(1 + 1 == 2)\n')
r = vu('test', 'ok_test.vu')
check('vu test: all passing exits 0', r.returncode == 0 and r.stdout.endswith('1 passed, 0 failed\n'), r.stdout)
r = vu('test')
check('vu test: no files is a usage error', r.returncode == 2, r.returncode)
left = sorted(f for f in os.listdir(T) if f.startswith('vutest_'))
check('vu test: its generated file is gone', left == [], left)
# (the only folder left in TMPDIR is the one test_files made for itself)
left = [d for d in os.listdir(tmp) if not os.listdir(os.path.join(tmp, d)) == ['a.txt']]
check('vu test and vu build leave nothing in TMPDIR', left == [], left)


# Persistent checks reuse bodies after a successful request. A suggested
# edit must pass a clean check, and never replace the real source or state.
source = ('fn id(x: Int) -> Int:\n  return x\n'
          'fn value() -> Int:\n  return 7\n'
          'fn main():\n  print("{id(value())}")\n')
path = os.path.join(T, 'session.vu')
open(path, 'w').write(source)
readonly = 'fn main():\n  let xs = [1]\n  xs.push(2)\n'
ownership = 'fn give(xs: [Int]) -> [Int]:\n  return xs\nfn main():\n  print("{give([3]).len}")\n'
borrow = 'fn add(var xs: [Int]): xs.push(1)\nfn main():\n  var a = [2]\n  add(a)\n'
unsafe = ownership.replace('  print("{give([3]).len}")', '  let a = [1]\n  let b = give(a)\n  print("{a.len} {b.len}")')
buffers = [source, source.replace('return 7', 'return 9'), readonly, ownership, borrow, unsafe,
           readonly + '  print(unknown)\n', source, source.replace('x: Int', 'x: Str'), source]
requests = ['{}'] + [json.dumps({'text': s}) for s in buffers[1:]] + ['{', '{}']
r = vu('check', '--server', path, inp='\n'.join(requests))
answers = [json.loads(s) for s in r.stdout.splitlines()]
check('check server: one answer per request, including bad JSON and final unterminated line',
      r.returncode == 0 and len(answers) == len(requests) and not answers[-2]['ok'] and answers[-1]['ok'], r.stderr)
check('check server: incremental after a body edit, full check after a type change',
      answers[0]['ok'] and answers[1]['ok'] and answers[1]['skipped'] == 1 and
      answers[7]['ok'] and not answers[8]['ok'] and answers[9]['ok'], answers[:2])
for i, replacement in [(2, 'var'), (3, 'own '), (4, '&')]:
    edits = answers[i]['edits']
    valid = False
    if len(edits) == 1 and edits[0]['newText'] == replacement:
        start, end = edits[0]['range']['start'], edits[0]['range']['end']
        lines = buffers[i].splitlines(keepends=True)
        line = lines[start['line']]
        lines[start['line']] = line[:start['character']] + replacement + line[end['character']:]
        fixed = os.path.join(T, 'verify.vu')
        open(fixed, 'w').write(''.join(lines))
        valid = vu('check', fixed).returncode == 0
    check('check server: verified ' + replacement.strip() + ' edit', valid and not answers[i]['ok'], answers[i])
check('check server: no edit if moving would break a caller or another diagnostic remains',
      all(not answers[i]['ok'] and not answers[i]['edits'] for i in (5, 6)), answers[5:7])
check('check server: unchanged source and clean session directory', open(path).read() == source and
      all(os.listdir(os.path.join(tmp, d)) == ['a.txt'] for d in os.listdir(tmp)), os.listdir(tmp))

# ---- vu lsp
def lsp(messages):
    """Sends LSP messages (dicts) to one vu lsp; returns the messages it sent back and its exit status."""
    data = ''.join(f'Content-Length: {len(b)}\r\n\r\n{b}' for b in (json.dumps(m) for m in messages))
    p = subprocess.run(VU + ['lsp'], cwd=T, input=data.encode(), capture_output=True, env=env, timeout=120)
    out, msgs = p.stdout, []
    while out:
        head, _, rest = out.partition(b'\r\n\r\n')
        n = int(head.split(b':')[1])
        msgs.append(json.loads(rest[:n]))
        out = rest[n:]
    return msgs, p.returncode, p.stderr.decode()


class Session:
    """One vu lsp spoken to as an editor does: a message, then (wait_diag, wait_id) its answer."""
    def __init__(self, extra=None, stderr=None):
        self.p = subprocess.Popen(VU + ['lsp'], cwd=T, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
                                  env=dict(env, **(extra or {})))
        self.watch = threading.Timer(300, self.p.kill)   # (a server that never answers fails, not hangs)
        self.watch.start()
        self.send({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}})
        self.init = self.wait_id(1)

    def send(self, m):
        b = json.dumps(m).encode()
        self.p.stdin.write(b'Content-Length: %d\r\n\r\n' % len(b) + b)
        self.p.stdin.flush()

    def recv(self):
        head = b''
        while not head.endswith(b'\r\n\r\n'):
            c = self.p.stdout.read(1)
            if not c: raise EOFError('vu lsp ended')
            head += c
        return json.loads(self.p.stdout.read(int(head.split(b':')[1])))

    def wait_diag(self):
        while True:
            m = self.recv()
            if m.get('method') == 'textDocument/publishDiagnostics': return m['params']

    def wait_id(self, i):
        while True:
            m = self.recv()
            if m.get('id') == i: return m

    def change(self, u, text, method='textDocument/didChange'):
        if method == 'textDocument/didOpen':
            self.send({'jsonrpc': '2.0', 'method': method, 'params': {'textDocument': {'uri': u, 'languageId': 'vu', 'version': 1, 'text': text}}})
        else:
            self.send({'jsonrpc': '2.0', 'method': method, 'params': {'textDocument': {'uri': u, 'version': 2}, 'contentChanges': [{'text': text}]}})
        return self.wait_diag()

    def close(self):
        self.send({'jsonrpc': '2.0', 'id': 99, 'method': 'shutdown'})
        self.wait_id(99)
        self.send({'jsonrpc': '2.0', 'method': 'exit'})
        code = self.p.wait(timeout=60)
        self.watch.cancel()
        return code


def fresh(path, text):
    """The diagnostics a fresh `vu check --json` gives for text as the file at path (in its folder, so
    its imports resolve), in the form vu lsp publishes them: (line, message)."""
    tmpf = os.path.join(os.path.dirname(path), '.fresh_' + os.path.basename(path))
    open(tmpf, 'w').write(text)
    r = subprocess.run(VU + ['check', '--json', tmpf], cwd=T, capture_output=True, text=True, env=env, timeout=300)
    os.remove(tmpf)
    out = []
    for line in (r.stdout + r.stderr).splitlines():
        if not line.startswith('{'): continue
        c = json.loads(line)
        ln, msg, f = max(0, (c.get('line') or 1) - 1), c['message'], c.get('file') or ''
        if f not in (tmpf, ''): msg, ln = 'in ' + f + ': ' + msg, 0
        out.append((ln, msg))
    return out


def got(params): return [(d['range']['start']['line'], d['message']) for d in params['diagnostics']]


uri = 'file://' + os.path.join(T, 'edit.vu')
bad = 'fn main():\n  let x = 1\n  print(y)\n'
good = 'fn main():\n  let x = 1\n  print("{x}")\n'
messy = 'fn main( ):\n    let x=1+2\n    print( "{x}" )\n'
# (an editor waits for each answer: a change sent with others still unread is checked only as the last)
ses = Session()
caps = ses.init.get('result', {}).get('capabilities', {})
ses.send({'jsonrpc': '2.0', 'method': 'initialized', 'params': {}})
diags = [ses.change(uri, bad, 'textDocument/didOpen')['diagnostics'], ses.change(uri, good)['diagnostics']]
diags.append(ses.change(uri, messy)['diagnostics'])
for m in [
    {'jsonrpc': '2.0', 'id': 2, 'method': 'textDocument/formatting', 'params': {'textDocument': {'uri': uri}, 'options': {'tabSize': 2, 'insertSpaces': True}}},
    {'jsonrpc': '2.0', 'id': 3, 'method': 'textDocument/rename', 'params': {}},
    {'jsonrpc': '2.0', 'id': 'str', 'method': 'textDocument/rename', 'params': {}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didClose', 'params': {'textDocument': {'uri': uri}}},
    {'jsonrpc': '2.0', 'id': 4, 'method': 'shutdown'},
]: ses.send(m)
msgs = []
while not msgs or msgs[-1].get('id') != 4: msgs.append(ses.recv())
msgs.insert(0, ses.init)
ses.send({'jsonrpc': '2.0', 'method': 'exit'})
code, err = ses.p.wait(timeout=60), ''
ses.watch.cancel()
diags += [m['params']['diagnostics'] for m in msgs if m.get('method') == 'textDocument/publishDiagnostics']
by_id = {m.get('id'): m for m in msgs if 'id' in m}
check('lsp: initialize offers full sync and formatting', caps.get('textDocumentSync') == 1 and caps.get('documentFormattingProvider'), by_id.get(1))
check('lsp: an error on open, at its line', len(diags) >= 1 and len(diags[0]) == 1 and diags[0][0]['range']['start']['line'] == 2 and
      "'y'" in diags[0][0]['message'], diags[:1])
check('lsp: fixed after a change', len(diags) >= 2 and diags[1] == [], diags[1:2])
edits = by_id.get(2, {}).get('result')
check('lsp: formatting returns the formatted text', edits and edits[0]['newText'] == 'fn main():\n  let x = 1 + 2\n  print("{x}")\n', edits)
check('lsp: an unsupported request gets -32601', by_id.get(3, {}).get('error', {}).get('code') == -32601, by_id.get(3))
check('lsp: a string id gets an error, not silence', by_id.get('str', {}).get('error', {}).get('code') == -32600, by_id.get('str'))
check('lsp: closing a document clears its diagnostics', diags and diags[-1] == [], diags[-1:])
check('lsp: shutdown answered, exit ends it with status 0', 4 in by_id and code == 0, (by_id.get(4), code, err[-300:]))
left = sorted(f for f in os.listdir(T) if f.startswith('.vulsp_'))
check('lsp: its temporary copies are gone', left == [], left)

# hover, definition and completion, from the last version of the file that compiled
open(os.path.join(T, 'geo.vu'), 'w').write('type Pt:\n  x, y: Int\n\n# The distance in a grid.\nfn manhattan(a: Pt, b: Pt) -> Int:\n  return abs(a.x - b.x) + abs(a.y - b.y)\n')
src = ('import geo\n'                      # 0
       'type Stack:\n'                     # 1
       '  items: [Int]\n'                  # 2
       '# Pushes twice.\n'                 # 3
       'fn grow(var s: Stack, v: Int):\n'  # 4
       '  s.items.push(v)\n'               # 5
       'fn main():\n'                      # 6
       '  var st = Stack([])\n'            # 7
       '  st.grow(3)\n'                    # 8
       '  let p = geo.Pt(1, 2)\n'          # 9
       '  print("{geo.manhattan(p, p)} {st.items.len}")\n')  # 10
broken = src + '  print(nope)\n'
def pos(line, ch): return {'line': line, 'character': ch}
td = {'uri': uri}
ses = Session()
ses.change(uri, src, 'textDocument/didOpen')
ses.change(uri, broken)
for m in [
    {'jsonrpc': '2.0', 'id': 10, 'method': 'textDocument/hover', 'params': {'textDocument': td, 'position': pos(8, 5)}},     # st.gr|ow
    {'jsonrpc': '2.0', 'id': 11, 'method': 'textDocument/hover', 'params': {'textDocument': td, 'position': pos(8, 3)}},     # s|t
    {'jsonrpc': '2.0', 'id': 12, 'method': 'textDocument/hover', 'params': {'textDocument': td, 'position': pos(10, 15)}},   # geo.manh|attan
    {'jsonrpc': '2.0', 'id': 13, 'method': 'textDocument/definition', 'params': {'textDocument': td, 'position': pos(10, 15)}},
    {'jsonrpc': '2.0', 'id': 14, 'method': 'textDocument/definition', 'params': {'textDocument': td, 'position': pos(8, 6)}},
    {'jsonrpc': '2.0', 'id': 15, 'method': 'textDocument/completion', 'params': {'textDocument': td, 'position': pos(8, 5)}},  # st.|
    {'jsonrpc': '2.0', 'id': 16, 'method': 'textDocument/completion', 'params': {'textDocument': td, 'position': pos(10, 14)}},  # geo.|
    {'jsonrpc': '2.0', 'id': 17, 'method': 'textDocument/hover', 'params': {'textDocument': td, 'position': pos(10, 39)}},  # st.it|ems
]: ses.send(m)
by_id = {i: ses.wait_id(i) for i in range(10, 18)}
caps = ses.init.get('result', {}).get('capabilities', {})
ses.close()
def hv(i): return (((by_id.get(i) or {}).get('result') or {}).get('contents') or {}).get('value', '')
check('lsp: offers hover, definition and completion', caps.get('hoverProvider') and caps.get('definitionProvider') and caps.get('completionProvider'), caps)
check('lsp: hover on a method shows its signature and comment, with the file broken since', 'fn grow(var s: Stack, v: Int)' in hv(10) and 'Pushes twice.' in hv(10), hv(10))
check('lsp: hover on a variable shows its type', 'st: Stack' in hv(11), hv(11))
check('lsp: hover on a module function', 'fn manhattan(a: Pt, b: Pt) -> Int' in hv(12) and 'distance in a grid' in hv(12), hv(12))
d13 = by_id.get(13, {}).get('result') or {}
check('lsp: definition goes to the module file and line', d13.get('uri', '').endswith('/geo.vu') and d13.get('range', {}).get('start', {}).get('line') == 4, d13)
d14 = by_id.get(14, {}).get('result') or {}
check('lsp: definition of a method in this file', d14.get('uri') == uri and d14.get('range', {}).get('start', {}).get('line') == 4, d14)
c15 = [i['label'] for i in by_id.get(15, {}).get('result') or []]
check('lsp: completion after a variable offers its fields and methods', 'items' in c15 and 'grow' in c15, c15)
c16 = [i['label'] for i in by_id.get(16, {}).get('result') or []]
check('lsp: completion after a module offers its items', 'manhattan' in c16 and 'Pt' in c16, c16)
check('lsp: hover on a field shows it', 'items: [Int]' in hv(17), hv(17))

# the index is the front end's view of the file, as `vu check` sees it: a map-copy loop's k and v are
# listed, and none of the names the optimizer makes for its own copies of a loop (parred__..., tiles)
src = ('type P:\n'                        # 0
       '  deps: {Str: Int}\n'                # 1
       'fn count(ps: [P]) -> Int:\n'         # 2
       '  var n = 0\n'                       # 3
       '  for p in ps:\n'                    # 4
       '    var deps: {Str: Int} = {}\n'     # 5
       '    for k, v in p.deps: deps[k] = v\n'  # 6
       '    n += deps.len\n'                 # 7
       '  return n\n'                        # 8
       'fn main():\n'                        # 9
       '  let ps = [P({"a": 1})]\n'          # 10
       '  print("{count(ps)}")\n')           # 11
msgs, code, err = lsp([
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didOpen', 'params': {'textDocument': {'uri': uri, 'languageId': 'vu', 'version': 1, 'text': src}}},
    {'jsonrpc': '2.0', 'id': 20, 'method': 'textDocument/hover', 'params': {'textDocument': td, 'position': pos(6, 8)}},   # k
    {'jsonrpc': '2.0', 'id': 21, 'method': 'textDocument/hover', 'params': {'textDocument': td, 'position': pos(6, 11)}},  # v
    {'jsonrpc': '2.0', 'id': 22, 'method': 'textDocument/completion', 'params': {'textDocument': td, 'position': pos(8, 2)}},
    {'jsonrpc': '2.0', 'method': 'exit'},
])
by_id = {m.get('id'): m for m in msgs if 'id' in m}
check("lsp: hover on a map-copy loop's key and value", 'k: Str' in hv(20) and 'v: Int' in hv(21), (hv(20), hv(21)))
c22 = [i['label'] for i in by_id.get(22, {}).get('result') or []]
check("lsp: completion offers the function's variables and no compiler-made names", 'n' in c22 and 'deps' in c22 and not any('__' in c for c in c22), c22)

# A field selector has no visible parameter. Keep the separator spaces
# but attach each dot to the field that follows it.
src = ('fn read(s: Str, f: fn(Str) -> Int) -> Int: return f(s)\n'
       'fn main():\n'
       '  var words = ["vu", "a"]\n'
       '  words.sort(key:.len)\n'
       '  let n = read(words[0],.len)\n'
       '  print("{n}")\n')
ses = Session()
ses.send({'jsonrpc': '2.0', 'method': 'initialized', 'params': {}})
diag = ses.change(uri, src, 'textDocument/didOpen')['diagnostics']
ses.send({'jsonrpc': '2.0', 'id': 23, 'method': 'textDocument/completion', 'params': {'textDocument': td, 'position': pos(5, 2)}})
labels = [i['label'] for i in ses.wait_id(23).get('result') or []]
ses.send({'jsonrpc': '2.0', 'id': 24, 'method': 'textDocument/formatting', 'params': {'textDocument': td, 'options': {'tabSize': 2, 'insertSpaces': True}}})
edits = ses.wait_id(24).get('result')
ses.close()
check('lsp: selector parameters are hidden', not diag and 'words' in labels and '0item' not in labels, (diag, labels))
check('lsp: formatting field selectors', edits and edits[0]['newText'] == src.replace(':.', ': .').replace(',.', ', .'), edits)

# Request a fix only for a diagnostic on the selected line.
ses = Session()
ses.send({'jsonrpc': '2.0', 'method': 'initialized', 'params': {}})
diag = ses.change(uri, readonly, 'textDocument/didOpen')['diagnostics']
for i, line in [(25, 2), (26, 0)]:
    ses.send({'jsonrpc': '2.0', 'id': i, 'method': 'textDocument/codeAction',
              'params': {'textDocument': td, 'range': {'start': pos(line, 0), 'end': pos(line, 4)}, 'context': {'diagnostics': diag}}})
    actions = ses.wait_id(i).get('result')
    if i == 25:
        check('lsp: verified ownership quick fix', diag and actions and actions[0]['kind'] == 'quickfix'
              and actions[0]['edit']['changes'][uri][0]['newText'] == 'var', actions)
    else:
        check('lsp: no unrelated fix outside the requested range', actions == [], actions)
ses.close()

# an error in a module the open file imports is reported at the top of the file
open(os.path.join(T, 'helper.vu'), 'w').write('fn h() -> Int:\n  return "x"\n')
msgs, code, err = lsp([
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didOpen', 'params': {'textDocument': {'uri': uri, 'languageId': 'vu', 'version': 1,
                                                                                    'text': 'import helper\nfn main():\n  print(helper.h())\n'}}},
    {'jsonrpc': '2.0', 'method': 'exit'},
])
diags = [m['params']['diagnostics'] for m in msgs if m.get('method') == 'textDocument/publishDiagnostics']
check("lsp: an error in an imported module names that file", diags and diags[0] and 'helper.vu' in diags[0][0]['message'], diags)
# Changes that arrive together (typed while a check ran) are checked once, as the last of them
msgs, code, err = lsp([
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didOpen', 'params': {'textDocument': {'uri': uri, 'languageId': 'vu', 'version': 1, 'text': good}}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didChange', 'params': {'textDocument': {'uri': uri, 'version': 2}, 'contentChanges': [{'text': good + '  print(z1)\n'}]}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didChange', 'params': {'textDocument': {'uri': uri, 'version': 3}, 'contentChanges': [{'text': good + '  print(z2)\n'}]}},
    {'jsonrpc': '2.0', 'method': '$/cancelRequest', 'params': {'id': 5}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didSave', 'params': {'textDocument': {'uri': uri}}},
    {'jsonrpc': '2.0', 'method': 'exit'},
])
diags = [m['params']['diagnostics'] for m in msgs if m.get('method') == 'textDocument/publishDiagnostics']
check('lsp: changes sent together are checked once, as the last', len(diags) == 1 and len(diags[0]) == 1 and "'z2'" in diags[0][0]['message'], diags)
# ... and a request after them is answered from the last text's check (the pending check runs first)
src2 = 'fn twice(n: Int) -> Int:\n  return n * 2\nfn main():\n  print("{twice(2)}")\n'
msgs, code, err = lsp([
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didOpen', 'params': {'textDocument': {'uri': uri, 'languageId': 'vu', 'version': 1, 'text': good}}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didChange', 'params': {'textDocument': {'uri': uri, 'version': 2}, 'contentChanges': [{'text': src2}]}},
    {'jsonrpc': '2.0', 'id': 30, 'method': 'textDocument/hover', 'params': {'textDocument': td, 'position': pos(3, 12)}},
    {'jsonrpc': '2.0', 'method': 'exit'},
])
by_id = {m.get('id'): m for m in msgs if 'id' in m}
kinds = [m.get('method') or m.get('id') for m in msgs]
check('lsp: hover after unchecked changes reads the last text, after its diagnostics', 'fn twice(n: Int) -> Int' in hv(30) and
      kinds == [1, 'textDocument/publishDiagnostics', 30], (hv(30), kinds))
# closing a document whose change wasn't checked yet: no check, its diagnostics cleared
msgs, code, err = lsp([
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didOpen', 'params': {'textDocument': {'uri': uri, 'languageId': 'vu', 'version': 1, 'text': bad}}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didClose', 'params': {'textDocument': {'uri': uri}}},
    {'jsonrpc': '2.0', 'method': 'exit'},
])
diags = [m['params']['diagnostics'] for m in msgs if m.get('method') == 'textDocument/publishDiagnostics']
check('lsp: a document closed before its check is cleared, not checked', diags == [[]], diags)
# input that ends with changes unchecked: they're checked before the server ends
msgs, code, err = lsp([
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
    {'jsonrpc': '2.0', 'method': 'textDocument/didOpen', 'params': {'textDocument': {'uri': uri, 'languageId': 'vu', 'version': 1, 'text': bad}}},
])
diags = [m['params']['diagnostics'] for m in msgs if m.get('method') == 'textDocument/publishDiagnostics']
check('lsp: changes left when the input ends are checked', len(diags) == 1 and len(diags[0]) == 1 and code == 0, (diags, code))

# Every answer is the one a fresh `vu check` gives for that text, with the files around it as they are
# now: a module's exports, the imports, an error in another module, a module deleted and added again
mainp, modp, mod2p = os.path.join(T, 'app.vu'), os.path.join(T, 'part.vu'), os.path.join(T, 'part2.vu')
muri, puri = 'file://' + mainp, 'file://' + modp
open(modp, 'w').write('fn f() -> Int:\n  return 1\n')
open(mod2p, 'w').write('fn g() -> Int:\n  return 2\n')
app_f = 'import part\nfn main():\n  print("{part.f()}")\n'
app_g = 'import part\nfn main():\n  print("{part.f() + part.g()}")\n'
app_2 = 'import part2\nfn main():\n  print("{part2.g()}")\n'
ses = Session()
steps = []
def step(name, u, path, text, method='textDocument/didChange'):
    d = ses.change(u, text, method)
    want = fresh(path, text)
    steps.append(name)
    check('lsp: ' + name + ' (as a fresh check)', d['uri'] == u and got(d) == want, (got(d), want))
    return got(d)
d0 = step('a program importing a module', muri, mainp, app_f, 'textDocument/didOpen')
d1 = step('a call of a function the module lacks', muri, mainp, app_g)
open(modp, 'w').write('fn f() -> Int:\n  return 1\nfn g() -> Int:\n  return 2\n')
d2 = step('the module exporting it now (saved)', muri, mainp, app_g, 'textDocument/didSave')
check('lsp: an export appearing clears the error', d0 == [] and len(d1) == 1 and d2 == [], (d0, d1, d2))
d3 = step('an import changed to another module', muri, mainp, app_2)
d4 = step('the module open (checked alone, as vu check would), an error typed in it', puri, modp, 'fn f() -> Int:\n  return "x"\n', 'textDocument/didOpen')
open(modp, 'w').write('fn f() -> Int:\n  return "x"\nfn g() -> Int:\n  return 2\n')
d5 = step('the error saved: the program importing it', muri, mainp, app_g)
check("lsp: another module's error is named at the top", len(d5) == 1 and 'part.vu' in d5[0][1] and d5[0][0] == 0, d5)
open(modp, 'w').write('fn f() -> Int:\n  return 1\nfn g() -> Int:\n  return 2\n')
d6 = step("the module fixed: the importer's error is gone", muri, mainp, app_g, 'textDocument/didSave')
os.remove(modp)
d7 = step('the module deleted', muri, mainp, app_g)
check('lsp: a deleted module is an error', d6 == [] and len(d7) == 1, (d6, d7))
open(modp, 'w').write('fn f() -> Int:\n  return 1\nfn g() -> Int:\n  return 2\n')
d8 = step('the module added again', muri, mainp, app_g, 'textDocument/didSave')
check('lsp: a module added again clears the error', d8 == [], d8)
ses.send({'jsonrpc': '2.0', 'id': 31, 'method': 'textDocument/definition', 'params': {'textDocument': {'uri': muri}, 'position': pos(2, 27)}})
d31 = ses.wait_id(31).get('result') or {}
check('lsp: definition into the module after it came back', d31.get('uri', '').endswith('/part.vu') and d31.get('range', {}).get('start', {}).get('line') == 2, d31)
check('lsp: the session ends with status 0', ses.close() == 0)
left = sorted(f for f in os.listdir(T) if f.startswith(('.vulsp_', '.fresh_')))
check('lsp: no temporary copies left', left == [], left)

# Round 24H: a module is checked in the program of an open main file that imports it, and an edit inside
# function bodies only (after a check that found nothing) checks that file alone (vu check --state). Every
# answer of a session doing that must be the one a session checking everything every time gives.
open(os.path.join(T, 'inc_lib.vu'), 'w').write(lib0 := 'type Box:\n  v: Int\n\n# Twice the value.\nfn twice(b: Box) -> Int:\n'
                                                 '  let d = b.v * 2\n  return d\n\nfn first[T](xs: [T]) -> T:\n  return xs[0]\n')
main0 = 'import inc_lib\nfn main():\n  let b = inc_lib.Box(3)\n  let n = inc_lib.twice(b)\n  print("{n} {inc_lib.first([1, 2])}")\n'
iuri, luri = 'file://' + os.path.join(T, 'inc_main.vu'), 'file://' + os.path.join(T, 'inc_lib.vu')
open(os.path.join(T, 'inc_main.vu'), 'w').write(main0)
steps24 = [
    ('the main file opened', iuri, main0, 'textDocument/didOpen'),
    ('the module opened: checked in that program', luri, lib0, 'textDocument/didOpen'),
    ('a body edited in the module', luri, lib0.replace('b.v * 2', 'b.v * 3'), None),
    ('an error typed in its body', luri, lib0.replace('let d = b.v * 2', 'let d: Str = b.v * 2'), None),
    ('the error fixed', luri, lib0, None),
    ('a signature changed: the main file breaks', luri, lib0.replace('fn twice(b: Box)', 'fn twice(b: Box, k: Int)'), None),
    ('the signature back', luri, lib0, None),
    ("the main file's body edited", iuri, main0 + '  print("x")\n', None),
    ("a generic function's body edited", luri, lib0.replace('xs[0]', 'xs[1]'), None),
    ('an error in a body after that', luri, lib0.replace('xs[0]', 'xs[1]').replace('return d', 'return "d"'), None),
]
queries = [('textDocument/hover', luri, pos(5, 7)), ('textDocument/definition', iuri, pos(3, 18)),
           ('textDocument/hover', iuri, pos(3, 18)), ('textDocument/completion', luri, pos(5, 12))]
def session24(extra):
    errf = tempfile.TemporaryFile()
    s = Session(extra, errf)
    out = []
    for name, u, text, method in steps24:
        out.append(got(s.change(u, text, method or 'textDocument/didChange')))
        if name == 'the error fixed':
            for k, (meth, qu, qp) in enumerate(queries):
                s.send({'jsonrpc': '2.0', 'id': 40 + k, 'method': meth, 'params': {'textDocument': {'uri': qu}, 'position': qp}})
                out.append(s.wait_id(40 + k).get('result'))
    code = s.close()
    errf.seek(0)
    return out, code, errf.read().decode()
inc, inc_code, inc_err = session24({'VU_INC_TRACE': '1'})
whole, whole_code, _ = session24({'VU_LSP_INC': '0', 'VU_INC_TRACE': '1'})
modes = [l.split(' ')[2] for l in inc_err.splitlines() if l.startswith('vu lsp: ')]
check('lsp 24H: every answer equals a session checking everything', inc == whole and inc_code == whole_code == 0, (inc, whole))
check('lsp 24H: the module opened is checked in the program (no "no main")', inc[1] == [], inc[1])
check('lsp 24H: an error typed in a module body, at its line', len(inc[3]) == 1 and inc[3][0][0] == 5 and 'Str' in inc[3][0][1], inc[3])
check('lsp 24H: a signature change reports the main file that breaks', len(inc[9]) == 1 and inc[9][0][0] == 0 and 'inc_main.vu' in inc[9][0][1], inc[9])
check("lsp 24H: hover on a module's variable, definition into the module", 'd: Int' in str(inc[5]) and
      (inc[6] or {}).get('uri', '').endswith('/inc_lib.vu') and inc[6]['range']['start']['line'] == 4, inc[5:7])
check('lsp 24H: the error after a generic body edit (checked whole)', len(inc[13]) == 1 and inc[13][0][0] == 6, inc[13])
check('lsp 24H: body edits checked alone, the rest whole', modes == ['full', 'incremental', 'incremental', 'incremental', 'incremental',
      'full', 'incremental', 'incremental', 'full', 'incremental'], (modes, inc_err[-600:]))
left = [d for d in os.listdir(tmp) if not os.listdir(os.path.join(tmp, d)) == ['a.txt']]
check('lsp 24H: its folder (the buffer, the states) is gone', left == [], left)
# the replay: random and realistic edits on tests/modules' programs and on vlint, incremental against whole
r = subprocess.run([sys.executable, os.path.join(HERE, 'lsp_replay.py'), '--modules', '--scenarios'], capture_output=True, text=True, timeout=1200)
check('lsp 24H: replayed edits on tests/modules: incremental checks equal whole ones', r.returncode == 0 and ' 0 differences' in r.stdout,
      r.stdout[-1500:] + r.stderr[-500:])
r = subprocess.run([sys.executable, os.path.join(HERE, 'lsp_replay.py'), '--vlint', '--steps', '16'], capture_output=True, text=True, timeout=1200)
check('lsp 24H: replayed edits on vlint (chk, rules, scan, ast, vlint.vu): equal', r.returncode == 0 and ' 0 differences' in r.stdout and
      ' 0 incremental' not in r.stdout, r.stdout[-1500:] + r.stderr[-500:])

# a body cut short, and garbage: the server ends without hanging
p = subprocess.run(VU + ['lsp'], cwd=T, input=b'Content-Length: 500\r\n\r\n{"jsonrpc"', capture_output=True, env=env, timeout=30)
check('lsp: input that ends mid-message ends the server', p.returncode in (0, 1), p.returncode)
p = subprocess.run(VU + ['lsp'], cwd=T, input=b'Content-Length: 9\r\n\r\nnot json!' + b'Content-Length: 40\r\n\r\n{"jsonrpc":"2.0","method":"exit"}' + b' ' * 7,
                   capture_output=True, env=env, timeout=30)
check('lsp: a body that isn\'t JSON is skipped', p.returncode == 0, (p.returncode, p.stdout[:200]))

shutil.rmtree(work)
print(f'{counts["passed"]} passed, {counts["failed"]} failed')
sys.exit(1 if counts['failed'] else 0)
