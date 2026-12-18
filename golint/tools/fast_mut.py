# fast_mut.py: seeded mutations of one Go file's function bodies (or a new function), for fast_harness.py
import random, re, sys

IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
KW = set('break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var'.split())
OPS = ['+', '-', '*', '/', '%', '==', '!=', '<', '>', '<=', '>=', '&&', '||', '&', '|', '^', '<<', '>>', '&^']
LITS = ['0', '1', '-1', '1.5', '"s"', "'c'", 'true', 'false', 'nil', '1<<70', '300', '-129', '1e3', '0x10', '"', '``', '2i', '[]int{}', 'struct{}{}', 'map[string]int{}']
STMTS = ['{a} = {b}', '{a} := {b}', '_ = {a} + {b}', '_ = {a}.{b}', '{a}({b})', '_ = {a}[{b}]', '{a}++', '_ = *{a}', '_ = &{a}',
         '_ = <-{a}', '{a} <- {b}', '_ = {a} == {b}', '_ = {a}.({b})', '_ = {b}{{}}', '_ = []{a}{{{b}}}', 'if {a} {{}}',
         'for range {a} {{}}', 'for _, x := range {a} {{ _ = x }}', 'switch {a} {{ case {b}: }}', 'defer {a}()', 'go {a}()',
         'return {a}', 'return {a}, {b}', 'return', 'break', 'continue', 'fallthrough', 'goto L', 'var {a} int', 'var v {a}',
         '{a}, {b} := {b}, {a}', '{a}, {b} = {b}, {a}', '{a} += {b}', '{a} <<= {b}', '_ = len({a})', '_ = cap({a})', '_ = append({a}, {b})',
         '_ = make({a})', '_ = new({a})', 'delete({a}, {b})', 'copy({a}, {b})', 'panic({a})', '_ = {a}[:]', '_ = {a}[1:2:3]',
         '_ = -{a}', '_ = !{a}', '_ = ^{a}', '_ = {a} {op} {b}', '{a} = {lit}', '_ = {a}({lit})', 'select {{}}', 'for {{}}',
         'x := {a}', '_ = func() {{ {a} = {b} }}', '_ = func() int {{ return {a} }}', 'L: for {{ break L }}', '_ = {a}.(type)',
         'switch x := {a}.(type) {{ case {b}: }}', 'const c = {a}', 'type T {a}', 'var _ = {a}', '{a} := 1', '_, _ = {a}, {b}',
         '_ = {a}[{lit}]', '_ = {a}{op}{lit}', '{a}.{b} = {lit}', '_ = string({a})', '_ = int({a})', '_ = []byte({a})', '_ = float64({a})',
         '_ = {a} != nil', '_ = {a} == nil', 'if {a} := {b}; {a} {{}}', 'for i := 0; i < {a}; i++ {{}}', '_ = {a}...', 'unsafe.Pointer({a})',
         '//go:noinline', '//go:embed x', '//line x.go:1', '/* {a} */', '// {a}',
         # (version gates, cmd/compile's own limits and checks, go/parser's grammar)
         'var _ any = {a}', '_ = {a} << {b}', '_ = 0b1 + 0o7 + 1_0', '_ = min({a}, {b})', '_ = max({a}, 1)', 'clear({a})',
         'for range 3 {{}}', 'for i := range {a} {{ _ = i }}', '_ = new({a})', '_ = [4]int({a})', '_ = (*[4]int)({a})',
         'var _ [70000]byte', 'var _ chan [70000]byte', '_ = make(chan [65537]byte)', 'var _ map[int][1 << 40]int64',
         '_ = func(x [1 << 28]int64) {{}}', 'var _ [1 << 20]struct{{ a, b int }}', '_ = [100000]int{{}}',
         'println({a}, struct{{}}{{}})', 'print([1]int{{}})', 'print({a})', 'println({a}, {b})',
         '{a}, {b}++', '{a}, {b}--', '{a}, {b} <- 1', 'go {a}', 'defer ({a}())', 'go ({a})()', 'x := range {a}',
         'for a, b, c := range {a} {{}}', 'for a := range {a}, {b} {{}}', 'if x := 1; {{}}', 'if {a} {{}} else if {{}}',
         'for ;; i := 0 {{}}', 'for var i = 0; i < 1; i++ {{}}', '//go:nosplit', '//go:build ignore', '//export {a}']
DIRS = ['//go:noescape', '//go:noinline', '//go:nosplit', '//go:build ignore', '//go:uintptrkeepalive', '//go:systemstack',
        '//go:nowritebarrier', '//go:yeswritebarrierrec', '//go:cgo_unsafe_args', '//go:linkname x y', '//line x.go:1', '// +build ignore', '//export vglx']

def funcs(lines):
    out = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith('func ') and l.rstrip().endswith('{'):
            j = i + 1
            while j < len(lines) and lines[j].rstrip() != '}': j += 1
            if j < len(lines) and j > i + 1: out.append((i, j))
            i = j
        i += 1
    return out

def toks(s):
    return [m for m in IDENT.finditer(s) if m.group(0) not in KW]

def mutate(src, rng):
    lines = src.split('\n')
    fs = funcs(lines)
    if not fs: return None, None
    a, b = rng.choice(fs)
    body = list(range(a + 1, b))
    names = []
    for k in body:
        for m in toks(lines[k]): names.append(m.group(0))
    if not names: names = ['x']
    op = rng.choice(['del', 'dup', 'ident', 'ident', 'ident', 'op', 'op', 'lit', 'lit', 'stmt', 'stmt', 'stmt', 'stmt', 'stmt', 'arg', 'arg', 'assign', 'star', 'star', 'newfn', 'newfn', 'newfn', 'move', 'swapargs', 'directive', 'gover', 'comment'])
    k = rng.choice(body)
    l = lines[k]
    if op == 'del': lines.pop(k)
    elif op == 'dup': lines.insert(k, l)
    elif op == 'ident':
        ms = toks(l)
        if not ms: return None, None
        m = rng.choice(ms)
        lines[k] = l[:m.start()] + rng.choice(names) + l[m.end():]
    elif op == 'op':
        occ = [m for m in re.finditer(r'&\^|<<|>>|==|!=|<=|>=|&&|\|\||[-+*/%<>&|^]', l)]
        if not occ: return None, None
        m = rng.choice(occ)
        lines[k] = l[:m.start()] + rng.choice(OPS) + l[m.end():]
    elif op == 'lit':
        occ = [m for m in re.finditer(r'"[^"\\]*"|\b\d+(\.\d+)?\b|\btrue\b|\bfalse\b|\bnil\b', l)]
        if not occ: return None, None
        m = rng.choice(occ)
        lines[k] = l[:m.start()] + rng.choice(LITS) + l[m.end():]
    elif op == 'stmt':
        t = rng.choice(STMTS).format(a=rng.choice(names), b=rng.choice(names), op=rng.choice(OPS), lit=rng.choice(LITS))
        ind = re.match(r'\s*', l).group(0) or '\t'
        lines.insert(k, ind + t)
    elif op == 'arg':
        occ = [m for m in re.finditer(r'\(([^()]*)\)', l)]
        if not occ: return None, None
        m = rng.choice(occ)
        args = [x for x in m.group(1).split(',')]
        if rng.random() < 0.5 and len(args) > 0 and args[0].strip(): args.pop(rng.randrange(len(args)))
        else: args.insert(rng.randrange(len(args) + 1), rng.choice(names + LITS))
        lines[k] = l[:m.start()] + '(' + ','.join(args) + ')' + l[m.end():]
    elif op == 'assign':
        if ':=' in l: lines[k] = l.replace(':=', '=', 1)
        elif ' = ' in l: lines[k] = l.replace(' = ', ' := ', 1)
        else: return None, None
    elif op == 'star':
        occ = [m for m in re.finditer(r'[&*]', l)]
        if occ and rng.random() < 0.5:
            m = rng.choice(occ)
            lines[k] = l[:m.start()] + l[m.end():]
        else:
            ms = toks(l)
            if not ms: return None, None
            m = rng.choice(ms)
            lines[k] = l[:m.start()] + rng.choice(['*', '&', '-', '!', '<-']) + l[m.start():]
    elif op == 'newfn':
        # a new function: another function's body, under a new or colliding name
        c, d = rng.choice(fs)
        nm = rng.choice(['vglNew%d' % rng.randrange(1000), rng.choice(names), 'init', 'main', 'len', 'string', 'TestVgl', 'Vgl', '_',
                         '\u00c3x', '\u01c5x', '\u00e9x', '_x', 'x\u00c3', 'any', 'min', 'clear'])
        sig = rng.choice(['()', '() int', '() error', '(s string) int', '() (int, error)'])
        body2 = lines[c + 1:d]
        if rng.random() < 0.5 and body2:
            j = rng.randrange(len(body2))
            t = rng.choice(STMTS).format(a=rng.choice(names), b=rng.choice(names), op=rng.choice(OPS), lit=rng.choice(LITS))
            body2.insert(j, '\t' + t)
        pre = [rng.choice(DIRS)] if rng.random() < 0.3 else []
        lines += [''] + pre + ['func %s%s {' % (nm, sig)] + body2 + ['}']
    elif op == 'move':
        j = rng.choice(body)
        x = lines.pop(k)
        lines.insert(j, x)
    elif op == 'swapargs':
        occ = [m for m in re.finditer(r'\(([^()]*,[^()]*)\)', l)]
        if not occ: return None, None
        m = rng.choice(occ)
        args = m.group(1).split(',')
        i, j = rng.randrange(len(args)), rng.randrange(len(args))
        args[i], args[j] = args[j], args[i]
        lines[k] = l[:m.start()] + '(' + ','.join(args) + ')' + l[m.end():]
    elif op == 'comment':
        lines.insert(k, '\t// vgl %d' % rng.randrange(10**6))
    elif op == 'directive':
        # (a directive anywhere: in a body, between declarations, at the end)
        j = rng.choice([k, a, b + 1, len(lines)])
        lines.insert(j, rng.choice(DIRS))
    elif op == 'gover':
        # (a go version in the file's build constraints)
        lines.insert(0, '//go:build go1.%d' % rng.randrange(12, 27))
        lines.insert(1, '')
    return '\n'.join(lines), op

if __name__ == '__main__':
    path, seed = sys.argv[1], int(sys.argv[2])
    rng = random.Random(seed)
    src = open(path).read()
    for _ in range(20):
        out, op = mutate(src, rng)
        if out is not None and out != src: break
    else:
        print('none'); sys.exit(0)
    open(path, 'w').write(out)
    print(op)
