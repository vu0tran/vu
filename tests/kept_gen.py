#!/usr/bin/env python3
"""Random programs for scans kept between calls (compiler/c4e_keep.vu): kept_gen.py SEED > prog.vu

Structs with lists in fields, functions that scan them (skip, sum, count, max, min, first match, with
random tests, searches by a key that changes), and functions that change them in every way the language has. main runs them in a random
order and prints every result. The program must print the same with VU_KEEP=off."""
import random, re, sys


def program(seed):
    r = random.Random(seed)
    plain = r.random() < .5   # elements the compiler may keep as a list per field (c4b_soa.vu)
    n = r.choice([520, 640, 1000, 1024, 2111, 4096, 5000])
    fields = [('hp', 'Int'), ('kind', 'Byte'), ('on', 'Bool'), ('w', 'Float'), ('name', 'Str')]
    o = ['type Pos:', '  x, y: Int = 0', '', 'type Item:', '  hp: Int = 0', "  kind: Byte = 'a'", '  on: Bool = false',
         '  w: Float = 0.0', '  name: Str = ""', '  pos: Pos = Pos()', '  kids: [Int] = []', '',
         'type Inner:', '  deep: [Int] = []', '  gap: Int = 0', '',
         'type W:', '  cells: [Int] = []', '  items: [Item] = []', '  flags: [Bool] = []', '  lim: Int = 3',
         '  inner: Inner = Inner()', '  at: Int = 0', '  others: [Int] = []', '  tags: [Str] = []', '',
         'fn item(i: Int) -> Item:',
         "  return Item(i * 37 % 91 - 20, byte(97 + i % 5), i % 7 == 0, float(i % 13) * 0.5, \"n{i % 9}\", Pos(i % 17, 0 - i % 5), [i])", '',
         'fn bump(var it: Item, by_: Int):', '  it.hp += by_', '  if by_ % 3 == 0: it.on = not it.on', '',
         'fn raise(var x: Int, d: Int):', '  x += d', '',
         'fn churn(var xs: [Int], i: Int):', '  xs[i % xs.len] = i', '  xs.push(i)', '',
         'fn maybe(var xs: [Int], i: Int) -> Int throws:', '  xs[i % xs.len] = 77',
         '  if i % 2 == 0: fail "even"', '  xs[(i + 9) % xs.len] = 78', '  return i', '',
         'fn turn(var w: W, i: Int):', '  w.cells[i % w.cells.len] = i % 50', '']

    if plain:
        i = o.index('type Item:')
        o[i+1:i+8] = ['  hp: Int = 0', "  kind: Byte = 'a'", '  on: Bool = false', '  w: Float = 0.0', '  x, y: Int = 0']
        i = o.index('fn item(i: Int) -> Item:')
        o[i+1] = "  return Item(i * 37 % 91 - 20, byte(97 + i % 5), i % 7 == 0, float(i % 13) * 0.5, i % 17, 0 - i % 5)"

    def ei(e, d=0):   # an Int of the element e
        c = [f'{e}.hp', f'{e}.x', f'{e}.y', str(r.randint(-5, 60))] if plain else [f'{e}.hp', f'{e}.pos.x', f'{e}.pos.y', f'{e}.name.len', f'{e}.kids.len', str(r.randint(-5, 60)), f'{e}.hp']
        if d < 2 and r.random() < .3: return f'({ei(e, d+1)} {r.choice("+-*")} {ei(e, d+1)})'
        return r.choice(c)

    def eb(e, d=0):
        k = r.random()
        if d < 2 and k < .3: return f'({eb(e, d+1)} {r.choice(["and", "or"])} {eb(e, d+1)})'
        if k < .4: return f'{e}.on'
        if k < .48: return f'not {e}.on'
        if k < .56: return f"{e}.kind {r.choice(['==', '!=', '<'])} '{r.choice('abcde')}'"
        if k < .64 and not plain: return f'{e}.name == "n{r.randint(0, 9)}"'
        if k < .72: return f'{e}.w {r.choice(["<", ">", ">="])} {r.randint(0, 6)}.5'
        if k < .8: return f'{e}.hp {r.choice(["==", "<", ">"])} k'
        return f'{ei(e)} {r.choice(["==", "<", ">", "<=", ">=", "!="])} {r.choice([str(r.randint(-20, 70)), "k", ei(e)])}'

    def ci(e, d=0):   # over [Int]
        if d < 2 and r.random() < .25: return f'({ci(e, d+1)} {r.choice("+-*")} {r.choice([str(r.randint(0, 9)), e, "k"])})'
        return e

    def cb(e, d=0):
        if d < 2 and r.random() < .25: return f'({cb(e, d+1)} {r.choice(["and", "or"])} {cb(e, d+1)})'
        return f'{ci(e)} {r.choice(["==", "<", ">", "!="])} {r.choice([str(r.randint(-5, 95)), "k"])}'

    scans = []
    for i in range(r.randint(5, 9)):
        lst = r.choice(['w.cells', 'w.items', 'w.items', 'w.inner.deep', 'w.flags', 'w.cells'])
        each = r.random() < .5
        e = 'e' if each else f'{lst}[i]'
        head = f'for e in {lst}:' if each else f'for i in {r.choice(["0", "0", "0", "lo", "3", "64"])}..{lst}.len:'
        if lst == 'w.items': val, test = ei(e), eb(e)
        elif lst == 'w.flags': val, test = '1', r.choice([e, f'not {e}'])
        else: val, test = ci(e), cb(e)
        kind = r.choice(['skip', 'skip', 'sum', 'count', 'best', 'max', 'first', 'break'])
        var = r.random() < .3
        o.append(f'fn scan{i}({"var " if var and kind == "skip" and not each else ""}w: W, k: Int, lo: Int) -> Int:')
        if kind == 'skip':
            o += ['  var h = 7', f'  {head}', f'    if {test}:', f'      h = (h * 31 + {val if val != "1" else "3"} % 1000) % 1000003']
            if var and not each:
                if lst == 'w.items': o.append(f'      {r.choice(["w.items[i].hp = 5", "w.items[i].on = false", "bump(&w.items[i], k)" if not plain else "w.items[i].x = 3", "w.items[(i + 70) % w.items.len].on = k > 30", "w.lim += 1"])}')
                elif lst != 'w.flags': o.append(f'      {r.choice([f"{lst}[i] = 2", f"{lst}[(i * 3) % {lst}.len] += 1", f"raise(&{lst}[i], 1)"])}')
                else: o.append('      w.flags[(i + 200) % w.flags.len] = k % 2 == 0')
            o.append('  return h')
        elif kind == 'sum': o += [f'  var s = {r.randint(-3, 9)}', f'  {head}', f'    if {test}: s += {val}' if r.random() < .6 else f'    s += {val}', '  return s']
        elif kind == 'count': o += ['  var s = 0', f'  {head}', f'    if {test}: s += 1', '  return s']
        elif kind == 'max':
            f = r.choice(['max', 'min'])
            o += [f'  var m = {r.randint(-9, 60)}', f'  {head}', f'    m = {f}(m, {val})' if r.random() < .6 else f'    if {test}: m = {f}(m, {val})', '  return m']
        elif kind == 'best':
            up = r.random() < .5
            o += [f'  var m = {-10**9 if up else 10**9}', '  var at = -1', f'  {head}']
            t = f'{val} {">" if up else "<"} m' if r.random() < .5 else f'm {"<" if up else ">"} {val}'
            if r.random() < .4: t = f'{t} and {test}' if r.random() < .5 else f'({test}) and {t}'
            o += [f'    if {t}:', f'      m = {val}'] + ([] if each else ['      at = i']) + ['  return m * 100003 + at']
        elif kind == 'first':
            o += [f'  {head}', f'    if {test}: return {val if each else "i"}', '  return -1']
        else:
            o += ['  var got = -5', '  var c = 0', f'  {head}', f'    if {test}:', f'      got = {val}', '      c += 1', f'      if c == {r.randint(1, 6)}: break', '  return got * 10 + c']
        o.append('')
        scans.append((i, var and kind == 'skip' and not each))

    # searches by a key that is another each time: through what is kept of the keys' hashes
    finds, given = [], []
    asked = False
    for i in range(r.randint(1, 4)):
        by = 'hp' if plain else r.choice(['name', 'name', 'hp', 'pos.x'])
        key = 'key' if r.random() < .8 else 'q.key'
        ty = 'Str' if by == 'name' else 'Int'
        form = r.choice(['i', 'e', 'ie'])
        e = 'w.items[i]' if form == 'i' else 'e'
        head = {'i': f'for i in {r.choice(["0", "0", "lo"])}..w.items.len:', 'e': 'for e in w.items:', 'ie': 'for i, e in w.items:'}[form]
        same = f'{e}.{by} == {key}' if r.random() < .7 else f'{key} == {e}.{by}'
        if r.random() < .3: same = f'{e}.{r.choice(["on", "kind != 97", "hp > k"]).replace("kind != 97", "kind != " + chr(39) + "a" + chr(39))} and {same}'
        if r.random() < .3: same += f' and {eb(e)}'
        what = f'{e}.hp' if form == 'e' else 'i'
        var = form == 'i' and r.random() < .4
        q = f'Q{ty}'
        o.append(f'fn find{i}({"var " if var else ""}w: W, key: {ty}, q: {q}, k: Int, lo: Int) -> Int:')
        kind = r.choice(['first', 'first', 'all', 'break', 'sum'])
        if kind == 'first': o += [f'  {head}', f'    if {same}: return {what}', '  return -1']
        elif kind == 'sum':
            var = False
            o[-1] = o[-1].replace('(var w', '(w')
            o += ['  var s = 3', f'  {head}', f'    if {same}: s += {e}.hp', '  return s']
        else:
            o += ['  var h = 7', f'  {head}', f'    if {same}:', f'      h = (h * 31 + {what} + 50) % 1000003']
            if var: o.append('      ' + r.choice(['w.items[i].hp += 1', 'w.items[i].on = false', 'w.items[(i + 90) % w.items.len].hp = k', 'w.lim += 1'] if plain else ['w.items[i].name = "n3"', 'w.items[(i + 90) % w.items.len].name += "y"', 'w.items[i].hp += 1', 'w.items[i].pos.x = 4']))
            if kind == 'break': o.append('      break')
            o.append('  return h')
        o.append('')
        finds.append((i, ty, var))
        if kind == 'first' and form != 'i' and '.key' not in same and not re.search(r'\bk\b', same) and r.random() < .6:
            # (the same search in a function that is given the list)
            o += [f'fn in_list{i}(items: [Item], key: {ty}) -> Int:', f'  {head}'.replace('w.items', 'items'), f'    if {same}: return {what}', '  return -1', '']
            given.append((i, ty))
    o += ['type QStr:', '  key: Str = ""', '', 'type QInt:', '  key: Int = 0', '']

    muts = [
        'w.cells[j % w.cells.len] = j % 97', 'w.cells[j % w.cells.len] += 3', 'w.items[j % w.items.len].hp = j % 60',
        'w.items[j % w.items.len].on = j % 2 == 0', "w.items[j % w.items.len].kind = 'c'", 'w.items[j % w.items.len].pos.x = j % 19',
        'w.items[j % w.items.len].name = "n{j % 11}"', 'w.items[j % w.items.len].name += "x"', 'w.items[j % w.items.len].kids.push(j)',
        'w.items[j % w.items.len] = item(j)', 'w.items.push(item(j))', 'w.cells.push(j % 97)', 'w.flags.push(j % 3 == 0)',
        'w.flags[j % w.flags.len] = j % 2 == 0', 'w.inner.deep[j % w.inner.deep.len] = j % 80', 'w.inner.deep.push(j % 80)',
        'w.cells.swap(j % w.cells.len, (j * 7) % w.cells.len)', 'bump(&w.items[j % w.items.len], j)', 'raise(&w.cells[j % w.cells.len], 2)',
        'raise(&w.items[j % w.items.len].hp, 2)', 'churn(&w.cells, j)', 'let z = maybe(&w.cells, j) else 0', 'w.at = j % w.cells.len\n    w.cells[w.at] = 9',
        'if w.cells.len > 600: w.cells.truncate(w.cells.len - 5)', 'if w.items.len > 600:\n      let gone = w.items.pop()', 'for i in 0..5: w.cells.push(i + j % 50)',
        'for i in w.cells.len - 9..w.cells.len: w.cells[i] += 1', 'for i in 100..130: w.items[i].hp = i % 9', 'for i in 0..3: w.items.push(item(i + j))',
        'if j % 5 == 0: w.cells.sort()', 'if j % 7 == 0:\n      for var e in w.items: e.hp += 1', 'if j % 7 == 0:\n      for var c in w.cells: c += 1',
        'if j % 9 == 0: w.inner = Inner([5] * 700, 2)', 'if j % 9 == 0: w.cells = [j % 40] * 600', 'if j % 6 == 0: other = copy(w)', 'if j % 5 == 0: swap(&w, &other)',
        'if j % 6 == 1: swap(&w.cells, &other.cells)', 'turn(&w, j)', 'turn(&other, j)', 'if j % 8 == 0:\n      var t = copy(other)\n      t.cells[3] = 1\n      swap(&t, &w)',
        'let ix = [j % 500, j % 300]\n    w.cells[ix[1]] = 44', 'if j % 11 == 0: w = make(n + j % 90)', 'w.others.push(j)\n    w.others[0] = 3',
        'for i in 0..w.items.len:\n      if w.items[i].hp == j % 50:\n        w.items[i].hp = 1\n        break', 'if j % 10 == 0:\n      for i in 0..w.cells.len: w.cells[i] = w.cells[i] % 90']
    o += ['fn make(n: Int) -> W:', '  var w = W()', '  for i in 0..n:', '    w.cells.push(i * 7919 % 97)', '    w.items.push(item(i))', '    w.flags.push(i % 40 == 3)',
          '    w.inner.deep.push(i * 31 % 80)', '  w.others.push(1)', '  for i in 0..500: w.tags.push("t{i * 7 % 65}")', '  return w', '', 'fn main():', f'  let n = {n}', '  var w = make(n)', '  var other = make(600)', '  var j = 1']
    o += ['  for step in 0..160:', f'    j = (j * 1103515 + {r.randint(1, 9999)}) % 1000003', f'    let k = {r.choice(["30", "step / 40 * 7", "j % 3 + 20", "5"])}']
    if plain:
        muts = [m.replace('.pos.x', '.x') for m in muts if '.name' not in m and '.kids' not in m and (r.random() < .1 or '&w.items[' not in m and 'var e in w.items' not in m)]
    some = r.sample(muts, r.randint(2, 6))
    for m in some:
        if r.random() < .3 and '\n' not in m and not m.startswith('let') and not m.startswith('if') and not m.startswith('for'): o.append(f'    if step % {r.randint(2, 9)} == 1: {m}')
        else: o.append('    ' + m)
    for i, var in scans:
        c = f'scan{i}({"&" if var else ""}w, k, {r.choice(["0", "5", "step", "64"])})'
        o.append(f'    let r{i} = {c}')
    for i, ty, var in finds:
        kx = r.choice(['"n{j % 12}"', '"n{step % 9}x"', '"n{j % 9}"'] if ty == 'Str' else ['j % 90 - 20', 'step % 60', 'j % 19'])
        o.append(f'    let f{i} = find{i}({"&" if var else ""}w, {kx}, Q{ty}({kx}), k, {r.choice(["0", "5", "64", "step"])})')
    if r.random() < .5:
        # (x in a list of the struct, of Str or Int)
        o.append(f'    let m0 = 1 if {r.choice(["k", "j % 97", "41"])} in {r.choice(["w", "other"])}.cells else 0')
        o.append('    let m1 = 1 if "t{step % 50}" in w.tags else 0')
        o.append('    ' + r.choice(['if step % 3 == 0: w.tags.push("t{j % 60}")', 'w.tags[j % w.tags.len] = "t{j % 70}"', 'if step % 4 == 0 and "t{step % 33}" in w.tags: w.tags.swap(0, j % w.tags.len)']))
        asked = True
    for i, ty in given:
        kx = r.choice(['"n{j % 12}"', '"n{step % 9}"'] if ty == 'Str' else ['j % 90 - 20', 'j % 19'])
        o.append(f'    let g{i} = in_list{i}({r.choice(["w", "w", "other"])}.items, {kx})')
    # (filtered comprehensions, types unwritten: their loops are scans too)
    comps = []
    for m in range(r.choice([0, 0, 1, 2, 3])):
        lst, e = r.choice([('w.cells', 'e'), ('w.items', 'e.hp'), ('other.cells', 'e')])
        t = r.choice([f'{e} > k', f'{e} == k', f'{e} != 3 and {e} > k'])
        o.append(f'    let c{m} = ' + r.choice([f'[{e} for e in {lst} if {t}]', f'[{e} + i for i, e in {lst} if {t}]', f'{{{e} for e in {lst} if {t}}}',
                 f'{{i: {e} + 1 for i, e in {lst} if {t}}}', f'[i for i in 0..{lst}.len if {lst}[i]{e[1:]} > k]']))
        comps.append(m)
    if r.random() < .3: o.append('    if step % 3 == 0: other.cells = [e + 1 for e in other.cells if e != j % 50]\n    while other.cells.len < 600: other.cells.push(j % 90)')
    pure = [i for i, var in scans if not var]
    if pure and r.random() < .4:   # the same struct read from every thread, by loops that copy its words
        i = r.choice(pure)
        o += ['    var got = [0] * 12', f'    par for q in 0..12: got[q] = scan{i}(w, k + q % 2, 0)', '    var all = 0', '    for g in got: all = (all * 7 + g) % 1000003', '    print("{all}")']
    o.append('    print("' + ' '.join(['{r%d}' % i for i, _ in scans] + ['{f%d}' % i for i, _, _ in finds] + ['{g%d}' % i for i, _ in given] + (['{m0}{m1}'] if asked else []) + ['{c%d.len}' % m for m in comps]) + '")')
    return '\n'.join(o) + '\n'


if __name__ == '__main__': print(program(int(sys.argv[1])), end='')
