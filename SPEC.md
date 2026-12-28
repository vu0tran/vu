# Vu 0.1

A small systems language aiming at four things at once: few tokens for an LLM to read and
write, fast compiles, no memory bugs, and C/Rust-level speed. The compiler translates Vu
to C and lets the system C compiler do the optimizing.

## A complete program

```
type Tree:
  left, right: Tree?

fn make(d: Int) -> Tree:
  if d == 0: return Tree(nil, nil)
  return Tree(make(d - 1), make(d - 1))

fn check(t: Tree) -> Int:
  var n = 1
  if l = t.left: n += check(l)
  if r = t.right: n += check(r)
  return n

fn main():
  print("nodes: {check(make(arg(1, 10)))}")
```

## Syntax

- Python-style: blocks open with `:` and are indented with spaces. A block can also be a
  single statement on the same line (`if x: return y`).
- Comments start with `#`. Names use ASCII letters, digits and `_` only, so two different
  names can never look identical.
- Source code is ASCII outside string literals and comments. Only space, tab, newline,
  carriage return, vertical tab and form feed count as whitespace, so a non-breaking space
  pasted from a web page is reported (`unexpected character U+00A0`) rather than silently
  accepted. Blocks and expressions can nest at most 4000 levels deep.
- Top level holds only `fn`, `type`, `const`, `interface` and `impl`. There is no global mutable state.

## Types

| Type | Meaning |
|---|---|
| `Int` | 64-bit signed integer. Overflow stops the program. |
| `Float` | 64-bit IEEE float |
| `Bool` | `true` / `false` |
| `Byte` | 0..255, one byte in memory. Literals: `65`, `0x41` or `'A'`. Overflow stops the program. |
| `Int32` | a struct field's type only: an `Int` kept in 4 bytes (see below) |
| `Str` | an owned string of bytes: `s.len`, `s[i]` (a Byte), `s[a..b]` (a new Str), `+`, `+=`, `== <`, `s.reserve(n)` |
| `[T]` | growable list: `xs.len`, `xs.push(v)`, `xs.pop()` (removes and returns the last element; stops the program if empty), `xs.truncate(n)` (keeps the first n), `xs.copy_within(to, from, n)` (as memmove; plain values only), `xs[i]` (bounds-checked), `xs[a..b]` (a slice, below), `xs.reserve(n)` |
| `T?` | optional: either a `T` or `nil` (`Int?`, `Str?`, `[T]?`, a struct or enum...; not a capability or another optional). Recursive types must use it (or a list or map). Read it with `if x = opt:`, `opt else default` (see Errors) or `opt?.field` (Control flow). |
| `{K: V}` | map from Int, Byte, Bool or Str keys to any value (see Maps) |
| `Set[T]` | set of Int, Byte, Bool or Str elements (see Sets) |
| `(A, B)` | tuple: two to 16 values, elements `t.0`, `t.1`... (see Tuples, below) |
| `type Name:` | a struct, fields listed below it (`x, y: Float` declares two fields) |
| `type Name:` with variants | an enum (see Enums) |
| `Fs` | the capability to read and write files (see Capabilities) |

A list slice `xs[a..b]` (bounds-checked) reads part of a list without copying it: `let v = xs[1..4]`
is a read-only view (the list can't change while it lives, as with `let` of a field), and
`for x in xs[2..n]` loops over the range. `var v = xs[1..4]` makes a copy that's yours to change.
Either bound may be left out, for a list or a Str: `s[..3]` is `s[0..3]` and `xs[i..]` is
`xs[i..xs.len]`. The value before `[i..]` is read again for its length, so it must be a name, or a
field or element of one (indexed by a name or a literal): put a call's result in a variable first.
`s[..]` is an error (write `s`). There are no negative indexes.

**A list of a plain struct may be kept as lists of its fields.** Nothing in Vu points into a list,
so how a `[P]` is laid out is the compiler's choice. When `P` has only `Int`, `Float`, `Bool` and
`Byte` fields, the compiler may keep every `[P]` of the program as one list per hot field plus one
list of the other fields together (the layout C and Rust programs write by hand as "struct of
arrays", or hot/cold splitting), so a loop over `ps[i].x` reads only the `x` values, one after
another. It does when that's cheaper for the program's loops, counted in bytes read per element and
streams of memory. A loop with branches can still benefit when it scans just one or two
fields of records at least 64 bytes wide. The cost estimate discounts this saving for
branches and excludes it for a parallel reduction. Uses of a `[P]` as a whole can prevent
splitting. A slice, a sort, `in`, `==`, JSON, a
built-in function given one, a generic function with `P` in its type arguments, or a `par` loop
indexing one keeps `P`'s lists as they are. Everything else a list value does works the same either
way (being returned, moved, kept in a struct, a list, a map or an optional, captured), and so do the
checks and their messages. Optimized builds only (`vu build`, `vu run --release`); `vu check
--checks` says which structs are split, and `VU_SOA=off` builds without it (`VU_SOA=full` and
`VU_SOA=hotcold` force a layout, for measuring).

**A big `[Int]` may be kept in fewer bytes.** For the same reason, a `var xs: [Int] = []` or
`var xs = [v] * n` that the rest of its block only indexes, assigns elements of, pushes to, pops,
truncates, reserves, sorts, loops over, measures and passes to functions that do the same with it
may be kept at 1, 2 or 4 bytes an element: once it has 2^20 elements (8 MB as 8-byte Ints) and every
value it holds fits, and widened in place by the first value that doesn't. What every operation gives
is the same (values, lengths, checks, their messages and their order); only time and memory change.
When every value the list can be given is known to fit (`[0] * n` written only with constants, `x % k`,
`min`/`max` with a constant and the like, and moved or `swap`ped only with lists that fit too: a Game of
Life's two grids), it is kept at that width from the start, whatever its size.

A list that a loop whose passes go to threads reads in runs, one element after the next (`a[p + i]`
for `i` the counter of a `for i in 0..d` inside it), is looked at where that loop starts instead, not
as it is filled, and only when the loops read some run on more than one pass (a layer's weights, read
again for every row). The loop then has a copy for each of 1, 2 and 8 bytes, and all such lists it
reads are brought to one of those widths before it. One read in sums of products
(`sum += a[p + i] * b[q + i]`, or `-=`) is looked at whatever its size: at 1 or 2 bytes an element such
a sum reads 16 or 8 elements a step where at 8 bytes it reads 2 (and 8 a step where one side is an
ordinary 8-byte list, as a second layer's `sum += hidden[i] * a[q + i]`). Any other from 2^20 elements. A list
whose elements the loops read once stays at 8 bytes: looking at it costs about as much as one reading
gains.

`vu check --checks` notes the loops that read such lists, and `VU_NL=0` builds without it.

`vu build app.vu --report` builds and prints which optimizations the build applied, line by line:

```
app.vu: 3 of the 50 optimizations the report knows by name applied, by line
app.vu:3: for i in 0..4: t += i * i
    Loop copy with deferred checks
    Small loops written out whole
app.vu:4: print("{t} and {t + 1}")
    Template built at its exact size

what each one needs
  Small loops written out whole: a literal-bound range loop of 2 to 16 passes with a small body, ...
```

and then each loop's remaining checks, as `vu check --checks` gives them. The first part is read off
the C the build wrote, so it is what the binary does; it lists the optimizations that leave a name
of their own in the C (50 of them), in the program's files and not in the standard library's. An
optimization missing from a line where you expected it was not applied there: the last part says
what each one needs.

`vu build app.vu --explain` prints the application loop report on stderr while building.
It describes checks, optimization choices and conditions for adaptive execution. Actual
scheduling depends on runtime measurements.

When a range loop pushes onto a local Int list, resets a local sum to zero and adds each
element in order, the compiler can reuse the previous prefix. Only new entries need checked
addition. The first sum includes preexisting elements. Other mutations or references in the
outer loop disable this transformation.

**Only the fields you read.** In an optimized build, a function like

```vu
fn status(line: Str) -> Str:
  let fields = line.split("|")
  if fields.len < 3: return "missing"
  return fields[2]
```

can stop at the third field. Testing `fields.len == 3` needs a fourth field to tell
whether the record continues. An exact length, a dynamic index or a use of the whole
list keeps the complete split. The same rules apply to whitespace. Empty separators
and out-of-range indices retain their errors. Comparing `s.lower()` with another
string can compare the mapped bytes directly, including case mappings that expand
one character into several. A series of literal string guards that leave the block
can share a switch. Even when two guards contain the same word, the first match wins.

**Pure calls inside loops.** If a function such as `fn key(s: Str) -> Str` returns
`s.lower().replace("-", "_")` with no visible effects, a loop can reuse its result
for unchanged arguments. The first evaluation stays where the source calls it.
A skipped branch or a loop with no iterations does no work. Repeated calls on a
loop variable can share a result within one iteration. A string kept beyond that
iteration has its own storage.

This also works for direct string operations such as `query.lower()`,
`text.find(needle)` and `text.replace(old, new)` when the receiver and
arguments stay fixed. Changing the text or passing it by mutable reference
prevents reuse. In an automatically parallelized loop, each chunk can
compute a string operation or a short predicate privately on first use.
A worker that skips the call does no work for it.

For a small dictionary, a loop such as
`for i in 0..ids.len: total += score(names[ids[i]])` can reuse a
pure helper's result by index. This also works with `names[i % names.len]`.
The list and any other arguments must stay fixed. The first access still
checks the index and evaluates the call where it appears. A chunk keeps
a bounded table of scalar results. Larger dictionaries and short loops
use ordinary calls.

For example, a lexer can write

```vu
fn in_name(c: Byte) -> Bool:
  return ('a' <= c and c <= 'z') or ('A' <= c and c <= 'Z') or ('0' <= c and c <= '9') or c == '_'

fn name_end(s: Str, start: Int) -> Int:
  var i = start
  while i < s.len and in_name(s[i]): i += 1
  return i
```

Vu can turn a group of literal comparisons on one byte into a small
lookup table, even when written directly in the loop or split among
pure helpers. For a short identifier the loop tests individual bytes.
For a long one it can test 16 at once. It stops at the first mismatch.
The compiler also recognizes a byte offset within a guarded interval,
such as adding 32 from `'A'` through `'Z'`, when the result always fits
in a Byte. Bounds errors and effects still occur in source order.

When an owned local string is last used in `let folded = names.lower()`
or `let caps = names.upper()`, Vu can reuse the buffer. A change in byte
width switches to the general case converter for the remaining text.

Temporary lists initialized with a repeated scalar can reuse their buffer
if they stay local. Every element is initialized again.

**A page of sorted results.** Sorting by a numeric key and reading only
`for i in offset..min(offset + 50, rows.len)` can select the first
`offset + 50` rows in stable order. The offset must be fixed, the rows copyable,
and the page the only reader of elements. The list length stays the same.
A large or late page uses the ordinary full sort. Checked arithmetic in the
loop header still runs only when the loop is reached.

**Lists read only in part.** When a list of split pieces is read only for its first or last piece
or its length, the other pieces aren't found or kept. When a sorted `[Int]` is read only at fixed
places near its ends (`ys[0]`, `ys[ys.len - 1]`), those Ints are picked in one pass, without the
sort. A list that is built and read only for `.len` is only counted.

**Everyday spellings.** These run as their faster equivalents, with the same results and the same
panics:

```vu
if s.find("GET ") == 0: ...                      # looks at the start only, as startswith does
for x in xs:
  if x == wanted: found = true                   # stops at the first match, when nothing else is done
m[x % 10] = m.get(x % 10, 0) + 1                 # one lookup, also with -, max(...) and min(...)
if names[i].lower() == names[j].lower(): ...     # compared without building the two strings
s.replace("<", "&lt;").replace(">", "&gt;")      # one pass
```

The one-pass replace needs literal texts, each old text one byte, and none of them in a text that an
earlier call puts in; other chains run call by call.

Set `VU_WORKLOAD=off` at build time to compare without these compiler rewrites.
Runtime string search and the C compiler's own optimizations remain active.

Structs are built with positional or named arguments: `Body(1, 2)` or `Body(x: 1, y: 2)`.
A field can have a default, used when a construction leaves it out:

```
type Opts:
  name: Str
  limit: Int = 10
  tags: [Str] = []
  inner: Inner = Inner()

let a = Opts(name: "a")          # limit 10, tags [] (each construction gets its own list)
let b = Opts("b", 20)            # positional: fields with defaults can be left off the end
```

A struct field declared `Int32` holds an `Int` from -2147483648 to 2147483647 in 4 bytes instead of
8, for structs kept by the million. Reading it gives an `Int`; storing into it (construction, `=`,
`+=` and the rest, `from_json`) checks the range and stops the program when the value doesn't fit,
in release builds too, as a Byte's range is checked (an out-of-range literal is a compile error, and
`from_json` fails instead). It can't be passed with `&` (to a `var` parameter or `swap`), since it
isn't an Int's 8 bytes: copy it into a variable and store it back. `Int32` is only a struct field's
type: not a variable's, parameter's, list element's or enum variant's.

```
type Node:
  k, pos, end: Int32               # 12 bytes, not 24
  name: Str

var n = Node(1, 0, 10, "x")
n.end += 5                         # read as an Int, the sum checked to fit as it's stored
let len = n.end - n.pos            # an Int
```

A default is a constant: a literal, a const, `[]`, `{}`, `nil`, a list or map of those, or a struct
or variant built from them (arguments are evaluated in the order written, then the defaults).
Defaults that build each other without end (`A`'s default builds a `B` whose default builds an `A`)
are an error; make one of them `nil`. Generic types' fields can't have defaults yet, and
`from_json` still needs every field that isn't optional.
`s.reserve(n)` and `xs.reserve(n)` make room for `n` more bytes or elements up front, so a
string or list built in a loop of known length grows without reallocating (a negative `n`
stops the program).
Bytes in bulk, each checked once: `s.read_le(at, n)` and `s.read_be(at, n)` read n bytes (1 to 8) of a
`Str` or `[Byte]` as an Int, least or most significant first (8 bytes give all 64 bits, so the Int
may be negative), and `bs.take_str()` turns a `[Byte]` list into a `Str` without copying it,
leaving the list empty. Writing is the other way round, onto the end of a `[Byte]` list:
`bs.write_le(v, n)` and `bs.write_be(v, n)` append the low n bytes (1 to 8) of the Int v, and
`bs.write(x)` appends the bytes of a `Str` or `[Byte]` as one copy. A Float's bits: `x.bits()` gives
the 64 bits of the double as an Int and `float_from_bits(i)` turns them back; `x.bits32()` and
`float_from_bits32(i)` do the same through a 32-bit float (x rounded to the nearest one).
Integer literals become a Float or Byte where one is expected. Other conversions are explicit:
`float(i)`, `int(f)`, `int(b)`, `byte(i)` (stops the program if i isn't 0..255).

String literals are `Str` values and can interpolate: `let msg = "{n} items"`. Escapes are
`\n \t \r \0 \\ \"`, and Byte literals take the same ones (`'\r'`). An interpolation can hold
any expression, including other strings, as in Python 3.12: `"{m["k"]} {", ".join(xs)}"`. Every
Vu string but a raw one (below) interpolates, so a literal brace is always doubled, inside nested
strings too (`{{`).
A string that is nothing but one interpolation of a string literal (`"{"x"}"`) is an error: it's
almost always a brace meant literally (`s.startswith("{") and s.endswith("}")` is one string), and
the message says to double it. With other text around it (`"a{"\0"}b"`) it's fine.
Strings are
immutable byte strings; the text functions in Built-ins read them as UTF-8. `bytes(s)` copies one
into a `[Byte]` list, and `str(bs)` copies back.

A short interpolation passed to a borrowed Str parameter can use temporary
space in the caller. Keeping the text beyond that call still preserves its
bytes. A string borrowed from a table stays valid across changes to a separate
numeric record. If its owner can change, Vu preserves the old text first.

Text over several lines goes in a `"""` string. Its text starts on the line after the opening `"""`
and ends before the closing one, which stands on a line of its own; the closing `"""`'s indentation
is removed from every line (a line indented less is an error), and so is the last line break. Quotes
need no escaping; escapes, interpolation and `{{ }}` work as in any string (an interpolation closes on
the line it opens).

```
let page = """
  <h1 class="title">{title}</h1>
  <p>{n} items</p>
  """                                  # "<h1 class=\"title\">...</h1>\n<p>... items</p>"
```

A raw string, `r"..."`, has no escapes and no interpolation: its text is exactly what's written, for
regexes, Windows paths, JSON and C. It ends at the first `"`; to hold a `"`, put `#`s after the `r`
and as many after the closing quote (`r#"..."#` ends at the first `"#`). `r"""` is the raw form over
several lines, with the same rules for lines and indentation as `"""`. A raw string is a literal like
any other (a `const`, a match arm, a `const` parameter's argument).

```
let pat = re.compile(r"(\w+)@(\w+)\.com")?   # "(\\w+)@(\\w+)\\.com"
let body = r#"{"name": "vu", "tags": []}"#     # no {{ }} and no \"
let c = r"""
  int main(void) { printf("%d\n", 1); }
  """
```

**Tuples** hold a few values without naming a struct for them: a function returns two values in one.

```
fn divmod(a: Int, b: Int) -> (Int, Int):
  return a / b, a % b                # the same as return (a / b, a % b)

let (q, r) = divmod(17, 5)           # q is 3, r is 2; var (q, r) = ... to change them
let (_, r2) = divmod(7, 2)           # _ skips an element: r2 is 1
let t = divmod(9, 4)
print("{t.0} {t.1}")                 # 2 1; t.0.1 is element 1 of element 0
var scores: [(Str, Int)] = [("ann", 3)]
let pos: {Str: (Int, Int)} = {"a": (1, 2)}
```

A tuple type `(A, B)` has two to 16 elements (`(T)` is just `T`), written in any type: lists, maps,
optionals, fields, generics (`fn flip[A, B](t: (A, B)) -> (B, A)`), channels. A tuple is a struct
whose fields are its elements, so it moves, copies (when every element is plain data), lays out and
frees as one, and `t.0` follows the rules of a field (`let v = t.0` of a list is a view that freezes
`t`; `t.0 = x` needs a `var t`). `let (a, b) = t` moves the tuple's elements into `a` and `b` (`t`
can't be used after), without copying them; when the tuple isn't the function's to move (a parameter,
a field: `let (xs, n) = h.pair`), each name is a `let` of its element instead: a view or a copy. A
tuple's element types come from its values, or from the type expected where it goes (`f() else (nil,
"")`). Tuples compare with `==` element by element and, like structs, can't be put in a string; JSON writes one as an
array (`[1,"a"]`) and reads exactly as many elements back. Not yet: nested patterns (`let ((a, b), c)`),
`for (k, v) in ...`, and assigning to `(a, b)` (use `swap(&a, &b)`).

Constants are numbers, `true`/`false`, or text: `const MAX = 64`, `const SCALE = 2.5 * MAX`,
`const GREETING = "hello"`, `const PAGE = """...""" + FOOTER`. A text constant can't interpolate, and
using it is the same as writing its text, so it can be passed to a `const` parameter (a SQL query, a
template). Constants are evaluated in the order they use each other, across modules (`geo.ORIGIN`).

A constant can also be a list, map, struct or variant built from constants, at any depth:

```
const PRIMES = [2, 3, 5, 7]
const WORDS: [Str] = ["if", "else", "while"]     # a type, when the value doesn't say it ([] or {})
const KW = {"if": 1, "else": 2, "while": MAX}
const ORIGIN = Point(x: 0, y: 0)
const TABLE = [PRIMES, [1, 2]]                    # each const that names another gets its own copy

fn is_kw(w: Str) -> Bool:
  return w in KW                                  # read anywhere, on any thread, without passing it
```

It's deeply read-only and every function reads it as it reads a borrowed parameter: indexing,
`.len`, `in`, `for x in PRIMES`, slices (`let part = PRIMES[1..3]`), `let v = ORIGIN`, and passing
it to a read-only parameter all work; changing it (`PRIMES.push(1)`, `KW[k] = v`, `&PRIMES`) or moving
it (`var xs = PRIMES`, an `own` parameter, `[PRIMES]` in a function) doesn't compile. A Str read out of
one is copied, as from any borrowed value; a list of plain values copies with `var xs = PRIMES[0..PRIMES.len]`. Par loops
and tasks read it directly, and a closure doesn't capture it. A list of number or text literals is
static data; anything else is built once before `main` starts. It holds only plain data (no closures,
channels or `Shared` values), and its parts are literals, other constants, and structs and variants
(no calls, interpolation, or indexing into another constant). Reading one is pure.

## Variables and functions

- `let` is immutable, `var` is mutable. Every variable is initialized when declared. Types
  are inferred inside functions and written out in signatures.
- Parameters are **read-only by default**. A parameter declared `var` can be modified, and
  the caller marks the argument with `&`, so every mutation is visible at the call site:

  ```
  fn advance(var bodies: [Body], dt: Float): ...
  advance(&bodies, 0.01)
  ```

- **Owned parameters.** A parameter declared `own` takes ownership of its argument: inside
  the function it's a local the function may change, move, store or return, and it's freed
  at the end if it wasn't. At the call the argument is moved, exactly as by `let`, so using
  the variable afterwards is an error, and a field or a borrowed value can't be passed:

  ```
  fn add(var lexer: Lexer, own tok: Token):
    lexer.toks.push(tok)          # stored, not copied
  add(&lx, t)                     # t is moved; using it again is an error
  ```

  A `Str` variable that is used again (later, elsewhere in the same statement, or in a `while`
  condition, which runs again) is copied instead of moved. The move happens after the other arguments are evaluated, so
  `consume(items, items.len)` works; borrowing the same variable in another argument is an
  error (except different fields of a struct: see the next point). `own` is only special before a parameter name. `swap(&a, &b)` exchanges two owned
  values of the same type without copying either.
- **Two fields in one call.** What `&` marks can't be reached through another argument of the same
  call. Different fields of one struct can't meet, so `restock(&shop.shelf, shop.ledger)` and
  `trade(&shop.shelf, &shop.ledger)` are fine, as are fields of fields (`&d.p.a, d.q.a`) and a
  tuple's elements. `f(&shop.shelf, shop.shelf.rows)` and `f(&shop, shop.ledger)` are errors: one
  holds the other. So is any path with an index, a map's key or a Shared's `.value` beside a `&` of
  the same variable, and `swap(&p.a, &p.b)`.
- **Const parameters.** A `Str` parameter declared `const` takes only text written into the
  program: a string literal (without `{...}`), literals joined with `+`, or the caller's own
  `const` parameter. Text built at run time doesn't compile there, so an API can make injection
  impossible: `pg.query(net, &db, "select * from users where id = $1", [id])` takes values only as
  parameters. A function with a `const` parameter can't be used as a value.

  ```
  fn run_sql(var db: Db, const sql: Str, args: [Str]) ...
  run_sql(&db, "delete from t where id = $1", [id])       # fine
  run_sql(&db, "delete from t where id = " + id, [])       # error: built at run time
  ```

- **Defaults and named arguments.** Trailing parameters can have a default, and a call can name
  its arguments after the positional ones, as a struct construction can:

  ```
  fn render(page: Page, indent: Int = 2, title: Str = "", tags: [Str] = []) -> Str: ...
  render(p)                         # indent 2, title "", tags [] (each call gets its own list)
  render(p, 4)
  render(p, title: "Home")          # positional first, then any named ones, in any order
  render(title: "Home", page: p)
  ```

  A default is a constant, by the rule for fields' defaults (a literal, a const, `[]`, `{}`, `nil`,
  or a struct or variant built from those), checked once where it's written and made again at each
  call that leaves the argument out; it can't use the earlier parameters. It names consts and types
  where the function is written (another module's private const works), so a call where a local
  variable has the name the default uses is an error. Once one parameter has a default, every one
  after it needs one; a `var` parameter can't have one (the caller passes the variable, `f(x: &v)`),
  and an `own` or `const` one can (a `const` one's must be text). Arguments are evaluated in the
  order written, then the defaults. Naming works for every call of a function by name:
  methods (`x.f(k: 1)`, the receiver being the first parameter), interface functions (the defaults
  go in the interface's signature, not the impl), generic, nested and extern functions, and `spawn`.
  A function used as a value has its whole signature (`let h = render` is a `fn(Page, Int, Str,
  [Str]) -> Str`): calls through a value pass every argument, by position. A closure can't have
  defaults.
- **Locals may shadow** a function, a constant or a built-in: `let text = ...` and
  `let max = 10` are fine. Calling the shadowed function in that scope is an error that says
  so. Type and variant names stay reserved.
- **Strings are copied unless moving is free.** Taking a `Str` from a field, a list element, a
  parameter, a loop binding, or a frozen variable copies it (`let name = p.name`), as far as the
  program can tell: `let` points at the text instead, and takes its own copy only if what it points
  into is about to change or be moved (or a closure borrows it) while it's in scope. A `Str` variable
  given away (`xs.push(s)`, `m[k] = s`, a struct field, `let t = s`) is moved only when that's its
  last use in the block that declared it; anywhere else it's copied, so using it again is always
  fine. Other owned values (lists, structs, enums) are never copied implicitly. A `for` loop over a
  list it makes (`for x in f()`), a local list at the list's last use, or a list field of a local
  struct or `own` parameter that the rest of the block doesn't read (`for k in n.kids`), or a list
  bound by such a `match` at its last use, consumes it: an element given away at its last use in the
  loop's body or an `if` or `match` in it (a `Str`, `copy(x)` of any element, or a `Str` field
  like `x.name`) is moved out of the list, not copied; so is a `match` binding of such an element,
  of a local or `own` parameter at its last use, or of a temporary (`match x: Word(w): out.push(w)`), and a map's value in `for k, v in m`
  (its keys are still copied). What compiles is the same; only the copy is saved.
- **`let` of a part is a view.** `let items = bag.items`, where the value is a list, struct
  or enum that can't be moved (it's a field or element, or something borrowed), gives a
  read-only view instead of a move. Until the view's block ends, the variable it comes from
  is frozen: it can be read but not changed or moved, so the view can never dangle.
  `var items = bag.items` still means a move and is rejected for a field.
## Enums and match

An enum lists its variants; each variant holds zero or more named values:

```
type Token:
  Num(value: Int)
  Word(text: Str)
  End

fn show(t: Token) -> Str:
  match t:
    Num(v): return "number {v}"
    Word(w): return "word " + w
    End: return "end"
```

- Variants are created like functions (`Num(1)`, `Word(text: "hi")`) or by name (`End`).
  Variant names are top-level names, so they must be unique in their module.
- An arm may name several variants, with commas: `Red, Orange: return "warm"`. If they bind
  values, each binds the same names with the same types, at any position: `Num(v), Pair(_, v):
  return v`. A `_` is an arm of its own, and `|` isn't used (`End | Num(_)` is an error).
- `match` must handle every variant or end with a `_:` arm, and a `_` arm when every variant
  is already handled is an error (it would never run). `_` also skips a value: `Num(_):`.
- Bindings follow the same rules as `if v = opt`: they borrow from the matched value, which
  can't be changed or moved inside the arm. `match var x:` gives write access through the
  bindings (`Num(v): v += 1`). An arm that binds nothing may change or move the matched value
  (`match p.toks[p.i]: RParen: p.i += 1`): the variant was read before it runs. An enum of plain
  data (copied by `let`) binds copies instead, so its arms may change the matched value too, and
  the bindings keep the values they had (`match var` still binds the values themselves).
- Enums whose variants hold no values can be compared with `==` and `!=`; others are
  inspected with `match`.
- `match` also works on an `Int`, a `Byte` or a `Str`, with arms of literal values, several to an
  arm, ranges (`..` leaves the end out, `..=` includes it), and a `_` arm, which it always needs:

  ```
  match n:
    0: return "none"
    1, 2, 3: return "few"
    4..=9: return "some"
    _: return "many"
  match b:
    'a'..='z', '_': return true
    _: return false
  match cmd:
    "add", "+": return Add
    _: return Bad(cmd + "")
  ```

  Arms whose values overlap, or that can't match the type (`'a'` on an Int, 300 on a Byte), are
  errors. It's an if chain that compares every value before any arm runs, so an arm may change the
  matched variable.
- An enum with only plain-data values is copied; otherwise it moves, like a struct. In an
  enum that moves, a variant holding more than 24 bytes is stored behind a pointer when
  another variant is smaller, so one big variant doesn't make every value big.

## Generics

Functions and types can take type parameters, in brackets after the name:

```
type Pair[A, B]:
  first: A
  second: B

type Opt[T]:
  Some(value: T)
  None

fn largest[T](xs: [T], better: fn(T, T) -> Bool) -> T?:
  if xs.len == 0: return nil
  var best = xs[0]
  for x in xs:
    if better(x, best): best = x
  return best

let p = Pair(1, "one")                       # Pair[Int, Str]
let o: Opt[Str] = None
let m = largest([3, 9, 4], fn(a, b) => a > b)  # T is Int: m is 9
let xs: [Int] = empty()                         # fn empty[T]() -> [T]: T from the expected type
```

- Type arguments are inferred, never written at a call: from the arguments, then from the type
  the result is expected to have (`let xs: [Int] = empty()`, `return`, a field, `?`, `else`).
  A closure argument's parameter types come from what's known by then, and its result tells the
  rest. When nothing says what a type parameter is, the error asks for a type.
- A generic type is written with its arguments (`Pair[Int, Str]`, `[Opt[Int]]`), except where it's
  created: `Pair(1, "one")`.
- Each use with new type arguments makes a separate copy of the function or type (as C++
  templates and Rust do), so generic code runs as fast as hand-written code. Each copy is
  checked on its own, and an error inside one says which: `(in largest[Str], used on line 12)`.
- Type arguments can be any type except capabilities, nothing, and borrowing closures. Type
  arguments nest at most 32 deep, and a program has at most 2,000 copies, so a function that
  calls itself with ever bigger types (`f[[T]]` from `f[T]`) is an error, not a hang.

## Interfaces

An interface names functions that several types provide. Each type gives its own in an `impl` block:

```
interface Shape:
  fn area(s: Self) -> Float
  fn grow(var s: Self, amount: Float)

impl Shape for Circle:
  fn area(c: Circle) -> Float:
    return 3.14159 * c.r * c.r
  fn grow(var c: Circle, amount: Float):
    c.r += amount

area(c)                                   # Circle's area: chosen by the type, at compile time
fn total[T: Shape](xs: [T]) -> Float: ... # a bound: T must implement Shape
let shapes: [Shape] = [Circle(1), Rect(2, 3)]   # values of any type that implements Shape
for s in shapes: print("{area(s)}")      # each calls its own type's area
```

- An interface function's first parameter is the value it works on, of type `Self` (borrowed, or `var`
  to change it). `Self` appears nowhere else: not in other parameters, not in the result.
- An `impl` gives every function of the interface, each with exactly the interface's signature
  (with the type in place of `Self`). Interfaces can be implemented for structs, enums (including
  generic instances like `Pair[Int, Str]`), `Int`, `Float`, `Bool`, `Byte` and `Str`, once per type.
- A call `area(x)` goes to the function for `x`'s type. In generic code, that's the type argument's
  function, so it costs what a direct call does. A bound (`[T: Shape]`) makes a type argument that
  doesn't implement the interface an error at the call, naming both.
- The interface's name is also a type: a `Shape` value holds a value of any type that implements it
  (on the heap) and calls that type's functions through a table, as Go's interface values and Rust's
  `Box<dyn Shape>` do. A value becomes one where a `Shape` is expected (`let`, a list, a field, an
  `own` parameter, `return`) and is moved in. Passed to a borrowed `Shape` parameter, it's lent:
  nothing is moved, copied or allocated. When every type that implements the interface is plain data
  of at most 4 words (as `Circle` and `Rect` above), its values are kept in place instead, in a union
  of those types as an enum's variants are: a `[Shape]` is one block and making a value allocates
  nothing (lent to a borrowed parameter, such a value is copied: a few words). An interface with at most 4 types calls the value's own function directly, after testing
  which type it holds, so it costs about what an enum's `match` does.
- Interface functions can fail (`throws`, `throws E`) and take `var` and `own` parameters. An interface
  function isn't a value (wrap it: `fn(c: Circle) => area(c)`). Interface values can't be compared
  with `==`, matched, written as JSON, used as map keys, or put in a `Shared` value (the type behind
  one could hold a connection); they can go through channels.
- **Generic interfaces** take type parameters, used in their functions' other parameters and
  results:

  ```
  interface Store[T]:
    fn get(s: Self, i: Int) -> T
    fn put(var s: Self, x: T)

  impl Store[Int] for Ints: ...           # each instance is implemented like an interface
  fn total[S: Store[Int]](s: S) -> Int: ...
  fn first[S: Store[T], T](s: S) -> T:    # T comes from the instance S implements
    return get(s, 0)
  let all: [Store[Str]] = [Words(["a"])]  # values of an instance
  ```

  A type implements one instance of a generic interface (`Store[Int]` or `Store[Str]`, not both),
  so `get(x, 0)` always knows which.

## Closures and function values

```
fn apply(f: fn(Int) -> Int, x: Int) -> Int:
  return f(x)

fn adder(n: Int) -> fn(Int) -> Int:
  return own fn(x) => x + n         # owns a copy of n: can be returned and stored

fn main():
  let k = 10
  print("{apply(fn(x) => x * k, 4)}")  # 40: borrows k for the call
  let add5 = adder(5)
  print("{add5(1)}")                   # 6
  fn shout(s: Str) -> Str:             # a nested function with a block body
    return s + "!{k}"
  var handlers: [fn(Str) -> Str] = []
  handlers.push(on_get)                # a named function (fn on_get(path: Str) -> Str) is a value too
  print(shout(handlers[0]("/")))
```

- **Function types** are `fn(A, B) -> R`, `fn(Str) -> Int throws` (it fails with a message), and
  `fn(T)` for one that returns nothing. `(fn(Int) -> Int)?` is an optional one. `fn(own Conn)`
  takes ownership of that argument: a call moves it in, as for an `own` parameter, and a closure of
  that type names it `own` (`fn(own c) => serve(c)`), or gets that from where it goes. A named
  function with `own` parameters is a value of such a type. `fn(var pg.Db, Str)` may change that
  argument: calls pass it with `&` (`f(&db, sql)`), as for a `var` parameter, and a named
  function with `var` parameters is a value of such a type.
- **Closures**: `fn(x: Int) -> Int => x * k` is an expression. Parameter and return types can be
  left out when the context gives them (an argument, a typed `let`, a field). `fn name(...): ...`
  inside a function is a nested function with a block body, bound to `name`; it can't call
  itself (make it top-level to recurse). Closure parameters are read-only, except `own` ones and
  `var` ones; a closure with a `var` parameter must be `own fn` (`own fn(var db: pg.Db) =>
  ...`), since a borrowing one could be handed, with `&`, a variable it also borrows.
- **Field selectors.** `rows.sort(key: .score)` means `rows.sort(key: fn(r) => r.score)`.
  A selector can fill a whole positional or named argument when the call supplies the input
  type of a one-parameter function. It can follow fields (`.customer.name`), read a tuple
  position (`.0`) or take a length (`.tags.len`). Each selector takes its own argument,
  so `data.sum_by(rows, .store, .amount)` groups by store and sums amounts. The usual
  rules for reading and moving fields apply. For calculations, method calls or indexing,
  write the closure explicitly, as in `fn(r) => r.price * r.quantity`.
- **What a closure can see.** It reads the variables it names from where it's written, and
  can't change them. A plain closure **borrows** them: it can be called, bound with `let`, or
  passed to a function, but not stored, returned, sent or put in a `var`, so it can never
  outlive what it points at. While a `let`-bound one exists, the variables it borrows are
  frozen (readable, not changeable or movable).
- **`own fn`** copies what it captures into the closure (Str and plain values are copied,
  lists, structs and enums are moved, so using them afterwards is an error). Such a closure is
  an ordinary owned value: it moves like a list, can be returned, stored in fields, lists and
  maps, sent on channels and given to `spawn`, and it's freed with its owner. A closure that
  captures nothing is a plain function value either way.
- **Calling**: `f(x)`, `h.handler(req)`, `routes[path](req)`, `make()(x)`. A function value that
  throws is handled like any call that can fail: `f(x)?`, `f(x) else d`, `match f(x):`.
- **Named functions as values**: `let f = double`, `apply(double, 3)`, `util.parse`. A function
  that fails with typed errors (`throws E`) can't be a value; wrap it in a closure. A generic function becomes a value given a type:
  `let f: fn(Int) -> Int = identity`. A function with defaults is a value of its whole signature:
  its defaults and parameter names stay with calls by its name.
- A closure that captures a capability (`os`, `net`) carries it: whoever holds the closure can
  use that capability through it.
- Function values can't be compared, printed or converted to JSON. A call through one is an
  indirect C call; a closure's captured variables live in an env (on the stack for a borrowing
  closure, on the heap for an own one).
- **Known closures are called directly.** When a call passes a closure written right there, a named
  function, or a `let` bound to one, to a read-only parameter of function type, the compiler makes a
  copy of the called function for it in which calls through that parameter call the closure's code
  directly, so the C compiler can inline it (as Rust copies a generic function for each closure's
  type). The copy passes the parameter on the same way to the functions it calls. Nothing you can
  observe changes: the value is still passed, and a panic's trace names the function as written.
  A closure whose body is one expression and whose captures are Ints, Floats or Bools can be computed
  in place in the copy's loops, its captures read where the closure keeps them, so a loop that adds
  its result to an Int is summed as `s += x` is (checked once, after the loop, when its terms allow):
  `s += f(x)`, and a fold, `acc = f(acc, x)` with `f` adding to its first parameter
  (`fn(a, x) => a + (x ^ k)`).

## Methods

`x.f(args)` is another way to write `f(x, args)`: any function whose first parameter takes `x`
can be called on it.

```
fn dist(a: Point, b: Point) -> Float: ...
fn grow(var s: Stack, v: Int): ...

a.dist(b)                 # dist(a, b)
st.grow(3)                # grow(&st, 3): a var first parameter changes the receiver, as xs.push does
"hi".shout().len          # chains; works on Int, Str, lists, enums, interface values too
xs.largest(fn(a, b) => a > b)   # generic functions infer from the receiver
```

- The function is looked up where the call is written (its own functions and `from` imports), then
  in the module that defines the receiver's type, so `p.norm()` works for a `geo.Point` without
  importing `norm` by name. Locals never hide a method.
- Built-in methods come first (`s.split()`, `xs.push(v)`, `m.get(k, d)`), and a struct field holding
  a function is called by `h.handler(x)` as before. Capabilities, channels, optionals and function
  values have only their built-in methods.
- The receiver is passed exactly as the first argument would be: borrowed, `&x` for a `var`
  parameter (so it must be a variable, field or list element, and every rule about `&` applies:
  not while it's borrowed, not twice in one call unless as different fields, not inside an index), or moved for `own`.
  A failing method is handled like any failing call (`x.f()?`, `else`, `match`).

## Operators

`x in xs` asks whether a list holds a value, a map a key, or a Str a substring; `x not in xs` is
`not (x in xs)`, at the same precedence (a comparison: `a not in b == c` is an error, as any chain).

```
if k not in seen: seen[k] = true
if word not in ["if", "else"]: names.push(word)
```

Two spellings of one sum compile to the same code: for an Int or Float variable, `x = x + e` and
`x = x - e` are `x += e` and `x -= e` (when `e` doesn't name `x`), and for an Int `k`, `1 + k` is
`k + 1`. Nothing about the result, the overflow check or the messages changes with the spelling.

A program can define `+ - * / %` for its own structs and enums, and `-` alone (negation), with a
function named by the operator. `v += w` is then `v = v + w`.

```
type V:
  x, y, z: Float

fn +(a: V, b: V) -> V: return V(a.x + b.x, a.y + b.y, a.z + b.z)
fn *(a: V, s: Float) -> V: return V(a.x * s, a.y * s, a.z * s)
fn *(s: Float, a: V) -> V: return a * s
fn *(a: V, b: V) -> Float: return a.x * b.x + a.y * b.y + a.z * b.z   # a dot product
fn -(a: V) -> V: return V(-a.x, -a.y, -a.z)

let p = origin + dir * 2 - -offset     # precedence as for numbers
vel += gravity * dt
```

- Which function runs depends on both operands' types, so `V * Float`, `Float * V` and `V * V` are
  three functions; each pair of types has at most one. A number literal operand is a Float when
  only a Float parameter fits (`v * 2`, `2 * v`).
- At least one operand must be a struct or enum: the operators on numbers and Str can't be
  redefined. `fn ==(a: T, b: T) -> Bool` gives a type its own equality (below); `<` and the rest
  aren't operators that can be defined.
- An operator's parameters are borrowed (never `var` or `own`), it returns a value, and it can't
  fail or have type parameters. It's found by its types in any module the program loads, without importing it by name.
- `xs[i] += v` on a struct reads the place, then assigns it, so the place can't call a function
  (`xs[next()] += v` is an error: put the index in a variable).
- It's an ordinary call: same code as writing `add(a, b)`, and the same rules for moving and
  borrowing.

**`==` and `!=` compare what values hold**, for lists, maps, sets, optionals, structs, tuples and
enums at any depth (and `x in xs` uses the same test on a list of them):

```
P(1, 2) == P(1, 2)                         # true: field by field
[[1], [2]] == [[1], [2]]                   # element by element, lengths first
{"a": 1, "b": 2} == {"b": 2, "a": 1}       # true: maps and sets in any order, as in Python
Add(Num(1), nil) != Num(1)                 # enums: the variant, then its fields
tree_a == tree_b                           # recursive types too

type Money:
  cents: Int
  note: Str

fn ==(a: Money, b: Money) -> Bool: return a.cents == b.cents   # Money's own ==, used everywhere
```

- A Float compares as Float `==` does: a NaN anywhere makes two values unequal, `-0.0` equals
  `0.0`. Both sides must have the same type (`Int?` with `Int` is an error: unwrap it first).
- A type with its own `fn ==` is compared with it wherever it is: directly, as a field, an element or
  a map value, and `!=` is its opposite. `fn ==` takes two values of one type and returns a Bool.
- A value that holds a function, channel, interface value, capability, connection or `Shared` value
  can't be compared; the error names the field (`Btn.on is a function value (fn(Int) -> Int)`).
- Operands are only read, never moved. No `<` on these types: `sort(key:)` says the order.

## Errors

A function marked `throws` can stop with an error message instead of returning:

```
fn parse_digit(b: Byte) -> Int throws:
  if b < '0' or b > '9': fail "not a digit: {b}"
  return int(b) - 48
```

Every call to such a function must handle the error, or the program doesn't compile:

```
let d = parse_digit(b)?              # pass it on: only inside a function marked throws
let d = parse_digit(b) else 0        # replace it with a fallback value
let d = parse_digit(b) else continue # or leave: else return [value], else break, else continue,
                                     # or else fail value (in a function marked throws)
parse_digit(b) else panic("bad")     # or stop the program
match parse_digit(b):                # inspect it
  ok(d): print("{d}")
  err(msg): print(msg)
```

- `call() else log(...)`, with a call that returns nothing, is a statement too: the other call runs
  when the first fails.
- The parts of an expression are computed from left to right, each keeping the value it had then: operands
  (the left side of `in` too), arguments, the pieces of a text, the elements of a literal, and in a map
  literal each key before its value: `"{s}{change(&s)}"` starts with the `s` from before `change`.
- An assignment (`=`, `+=` and the rest) computes its value first, then finds the place, and finds it
  once: `xs[next()].s += line()` calls `line()`, then `next()`, each once, and `xs[i] = take(&i)`
  stores into the element at the `i` that `take` left. So do `.push(v)`, `.write(v)`, `.write_le(v, n)` and
  `.write_be(v, n)`; other methods find what they're called on first, then compute their arguments.
- `call() else x = value` (or `+=` and the rest) is a statement: when the call fails, the
  assignment runs and the program goes on; when it succeeds, its value is dropped:
  `pg.exec(net, &db, sql, [id]) else failed += 1`.
- `?` can go anywhere in an expression: `items.push(parse(&p)?)`, `add(num(a)?, num(b)?)`,
  `if parse(s)? > 3:`. Each one runs before the rest of its statement, in the order written,
  so it is an error where that would change what runs: after a call to its left in the same
  statement, on the right of `and`/`or`, in an `else` fallback, or in a `while` condition
  (which runs again on every pass). Calls in the `?`'d call's own arguments move with it, so
  `share(pg.from_url(os.env("DATABASE_URL"))?)` is fine. In an `elif` condition it runs only when the conditions
  before it were false.
- When an error passes up with `?` or `fail`, every value the function owns is freed first.
- `?` and `fail` aren't allowed inside `par` loops, since every iteration must run; use
  `else` or `match` there.
- In `match f(x):`, what `ok(v)` and `err(e)` bind is the arm's own: it can be moved on
  (`ok(c): spawn serve(c)`, `ok(v): result = v`).
- If `main` is marked `throws` and an error reaches it, the program prints `error: <message>`
  to standard error and exits with code 1. (`panic` exits with 101.)
- File operations and reading numbers from text can fail the same way (see Built-ins).

`else` also reads an optional (`T?`): the value inside, or the fallback when it's `nil`, with the
same ways to leave:

```
let name = user.nickname else "anon"          # a Str? field: the text is copied, the field stays
let port = find_port(cfg) else 8080           # a call returning Int?
let row = first_row(rows) else return         # or else break / continue / fail "..." / panic(...)
print((lookup(k) else "?") + "!")             # else binds loosest: parentheses inside a larger expression
```

- An optional held in a field or list element whose value isn't plain data or a `Str` (a list, a
  struct) can't be taken out by `else` (that would move it out of its owner): unwrap it in place
  with `if x = ...:`, or read a field of it with `x?.name` (Control flow). A whole local variable is
  moved out, as `let` would.

### Typed errors

`throws E`, with `E` an enum, makes a function fail with values of `E` instead of messages, so
a caller can tell the errors apart:

```
type ConfigError:
  Missing(key: Str)
  Bad(key: Str, why: Str)

fn port(m: {Str: Str}) -> Int throws ConfigError:
  if not ("port" in m): fail Missing("port")
  let n = int(m["port"]) else -1
  if n < 0: fail Bad("port", "not a number")
  return n

match port(conf):
  ok(p): print("{p}")
  err(e):                      # e is a ConfigError
    match e:
      Missing(k): print("set {k}")
      Bad(k, why): print("{k}: {why}")
```

- `?` passes an `E` on from a function that `throws E` too, and also into a plain `throws`
  function, where it becomes the message (`Bad(port, not a number)`: the variant and its plain
  fields). A plain `throws` call can't be passed on with `?` inside `throws E` (handle it with
  `else` or `match`, and `fail` an `E`), and neither can a different enum's errors.
- A `main` marked `throws E` prints `error: <message>` and exits 1, as for messages.

## JSON

`to_json(x)` writes a value as JSON, and `from_json(text, Type)` reads one, checking it against
the type. The code for each type is generated at compile time, so no tree of JSON values is built:

```
type Item:
  sku: Str
  qty: Int
  gift: Bool?

type Order:
  id: Str
  items: [Item]

let o = from_json(body, Order)?             # it can fail, so ?, else or match
print(to_json(o.items[0]))                  # {"sku":"A-1","qty":2,"gift":null}
let counts = from_json(text, {Str: [Int]}) else {}
```

- Types: `Int`, `Float`, `Byte`, `Bool`, `Str`, lists, maps with `Str` keys, structs, tuples, enums
  and optionals of those. Anything else (a capability, a channel, a connection, a map with other
  keys) is a compile error that names the field.
- A tuple is an array of its elements: `(1, "a")` is `[1,"a"]`, and reading one needs exactly
  that many elements.
- A struct is an object with its fields in order. A field that is missing is an error unless
  it's optional (then `nil`); fields the type doesn't have are skipped; a field that appears
  twice must be valid both times, and the last one is kept. The decoder can predict the next
  field even in indented input. It checks the complete name and colon before taking that path.
  A compact object in declaration order can take this shortcut for several fields in a row.
  Whitespace, other keys and changes of order resume the ordinary decoder at the first difference.
- When a helper returns an optional decoded value and a caller only reads it inside an
  `if` binding, the compiler may borrow unescaped strings from the input for that block.
  Retained strings remain valid after the input goes out of scope.
  The same borrowing rules apply to a compact record containing a list of simple
  values or flat records. If a later field requires a fresh parse, Vu releases
  the temporary list first. Duplicate fields still have to be valid on every
  occurrence, and the last value wins.
- An enum variant without fields is a string (`"Dot"`); one with fields is an object with one
  key: `{"Rect": {"w": 2, "h": 3}}`. Variants are named without their module.
- `nil` is `null`. A Float that is infinite or NaN is written as `null`; reading a number too
  large for a Float is an error. An `Int` must be written without a fraction or exponent and
  fit in 64 bits, and a `Byte` must be 0 to 255.
- Strings are checked to be UTF-8 and `\u` escapes (including surrogate pairs) are decoded;
  writing replaces invalid UTF-8 with U+FFFD. Nesting deeper than 1000 levels is an error.
- An error says where: `items[0].qty: expected a number at byte 49`.

## Maps

```
var counts: {Str: Int} = {}
counts["the"] = 1                    # insert or replace
counts[w] = counts.get(w, 0) + 1     # .get(key, default) for plain-data and Str values
if "the" in counts: ...
let n = counts["the"]                # a missing key stops the program; check with 'in' first
counts.remove("the")                 # returns true if the key was there
print("{counts.len}")                # how many keys
for k in counts: print(k + " {counts[k]}")
for k, n in counts: print(k + " {n}")        # keys and values together, no second lookup
for k, var n in counts: n += 1               # change values in place
let squares = {1: 1, 2: 4, 3: 9}
```

- Keys are Int, Byte, Bool or Str. The map keeps its own copy of each key; a key variable
  that isn't used again in its block is moved into the map instead of copied.
- Iteration follows insertion order, like Python, so output is deterministic.
- Hashing is keyed with a random key per run, so input that an attacker controls can't be
  chosen to collide (hash flooding): Int keys with one keyed multiplication (Fibonacci hashing,
  so runs of keys spread evenly), strings with a keyed multiply-mix, and a map whose inserts
  start probing far (keys chosen to collide, or very bad luck) hashes its keys again from then
  on, Ints with a stronger keyed mix (as Go's maps hash integers), strings with SipHash. (For
  strings, far depends on how full the table is: random keys in a big map that's over half full
  probe a few hundred slots now and then, and that isn't taken for an attack.)
- A map whose Int, Byte or Bool keys are dense (their range less than 4 times their count, from 8
  keys) is kept as an array indexed by key instead of a hash table, until too many keys would make
  it sparse: a few far from the others (a sentinel, ids from another range) are kept beside the array, in
  the same order; with more of those than of the others it's hashed for good. While its keys have only ever been added in increasing
  order (ids handed out in order, `for i in 0..n: m[i] = ...`), key order is insertion order, so it
  keeps just the values; the first key added before one it holds gives it back its keys and order
  list, for good. That changes speed and memory, never what the map does (order, `in`, `.get`,
  `.remove`, `.len`).
- With Int, Byte or Bool keys, values of more than 256 bytes (a struct of 33 Ints) are kept outside
  the table, each in a block of its own, so a growing map moves pointers, not values. That changes
  speed and memory only.
- Every Str-key map hashes with the same per-run key, so a Str that can't change (a `let`, a loop
  variable, a read-only parameter) and is the key of two or more lookups is hashed once, by the
  first lookup that needs it, and that hash serves the rest, in any map (three maps keyed by one
  row's key: one hash, not three). `x in ["if", "else", ...]` (literal Strs or Ints) compares x with
  each in place, without building the list.
- While a loop or binding borrows a map, the map can't be changed. In `for k, var v in m`
  the loop has exclusive access: values change only through `v`, and keys never change.
- A key built by an expression (`m["k{i}"] = v`, `m[s[0..2]]`) works for inserting and for
  reading plain-data values. To read or change an owned value (a list, string, enum...)
  through a computed key, put the key in a variable first: `let k = s[0..2]`, then `m[k]`.
- In a `par` loop a map from outside is read-only; a list of maps can be split between
  iterations like any list (`rows[i][k] = v`).

## Sets

```
var seen: Set[Str] = {}              # empty: typed by where it goes, as {} for maps
let vowels = {'a', 'e', 'i'}         # a set literal: braces without ':'
if seen.add(w): print("new " + w)    # .add(x) is true when x wasn't there yet
seen.remove(w)                       # true when it was
if c in vowels: ...
print("{seen.len}")
for w in seen: print(w)              # insertion order, as maps
let evens = {x for x in xs if x % 2 == 0}   # a set comprehension
let both = a & b                     # intersection; a | b union; a - b difference; a ^ b in one only
seen |= more                         # in place: s |= t, s -= t (and s &= t, s ^= t)
```

- Elements are Int, Byte, Bool or Str (map keys' types). A set is kept as a map with no values (the
  same table, hashing, flood protection and dense-key array), so it moves, borrows, copies its Str
  elements in (or moves a variable's last use) and is read-only in `par` loops exactly as a map is.
- `a | b` and the other operators make a new set: a's elements in a's order, then b's.
- JSON: a list of the elements in order; read back from a list, an element listed twice is kept once.
- `x in {1, 2, 3}` makes no set: it's tested as `x in [1, 2, 3]` is, in place. Inside a string's `{...}`, put a set literal in parentheses
  (`"{({1, 2}).len}"`), since `{{` is a literal brace. A program's own type named `Set` (or generic
  `Set[T]`) is used instead of the built-in one.

## Memory model (why there are no memory bugs)

Every value has exactly one owner and is freed automatically when its owner goes out of
scope. There are no pointers or references in the type system, so there are no lifetimes
to annotate. The compiler enforces five rules:

1. **Moves.** Assigning a list, an optional, or a struct containing them moves it. Using a
   variable after it was moved is a compile error, including on only some paths and inside
   loops. Plain-data structs (only Int/Float/Bool fields) are copied instead. To keep using a
   value and also have one you own, make a deep copy: `var mine = copy(doc)` (Built-ins).
2. **Borrows can't escape.** A function can read or modify what it's given but can't keep
   it, return it, or move out of it. References can't be stored, so they can't dangle.
3. **Exclusive mutation.** A value passed as `&x` can't also be passed in another argument
   of the same call. This rules out aliasing bugs like appending a list to itself.
4. **No mutation while borrowed.** Inside `for x in xs` or `if v = opt`, the borrowed value
   can't be modified, pushed to, or moved. This rules out iterator invalidation. With
   `for var x in xs` the loop gets exclusive access and the list can't be touched at all
   except through `x`.
5. **Nil is checked.** An optional must be unwrapped with `if x = opt:` before use.
6. **No data races.** In `par for i in a..b:` the iterations run on different threads.
   Inside the loop, everything from outside is read-only, except list elements indexed by
   exactly the loop counter: iteration `i` owns `xs[i]` and may read, write, or push to it.
   Any other access to `xs` in the loop is rejected, and so are `break` and `return`.
   A `par for` can't be written inside another, but the body may call a function that has one:
   that inner loop runs on the thread running the pass, and once some of the pool's threads are
   idle (the outer loop has fewer passes left than threads, as in `par for p in 0..3` on 16
   cores), they take its chunks too, so the inner loops keep every core busy (par loops in several
   tasks at once share the pool's threads the same way). The chunks are the same either way, and
   each runs whole on one thread. Inside an unordered loop's chunk, a
   search's, or an exported function, an inner `par for` runs in order on its thread.

At runtime, indexing and slicing are bounds-checked, and integer arithmetic checks for
overflow and division by zero. A failed check stops the program with a message and exit
code 101. It never reads or writes memory it shouldn't. In hot loops the checks are cheap: indexes
whose range the loop shows (`xs[i + k]` with `i` the counter, `xs[0]`, `t[x & 255]`, the two
ends of `while lo < hi`) are checked once before it starts, and so are sums that can only grow
so much (`s += int(b)`, or `s += x` and `s += xs[i] * xs[j]` over a big `[Int]` kept at 1, 2 or 4 bytes an
element), and sums over the elements of a list the function made itself: a list made as `[k] * n`
and used in that loop alone holds what the loop stores into it, and any other is read once before the
loop to see what range its elements (or its structs' `Int` fields) are in
(`abs(xs[j] - px) + abs(ys[j] - py)`, `balls[i].x - balls[j].x`). Indexes that are themselves read from a list the loop
only reads (`dist[a[2 + e * 3]]`, `for w in adj[u]: seen[w] += 1`) are tested once before the loop too, when it is inside no other
and has a loop inside it: the elements at the positions read, a whole list of indexes, or every row of a `[[Int]]`; a loop that only computes numbers runs first with its checks recorded
instead of stopping it (so the C compiler can vectorize it), then again checked if any failed. A nest
of two or three range loops around one assignment to an element of a `[[Float]]`, `[[Int]]` or flat list
(`c[i][j] += a[i][k] * b[k][j]`, `t[j][i] = a[i][j]`, `out[i * n + j] = ...`, or a sum kept in a variable
and stored after the inner loop) is checked once before it starts, and may run in another order or in
32 x 32 tiles, so it walks memory a row at a time; each element's operations keep their order, so Floats
come out the same to the last bit (`vu check --checks` says which nests and in what order). Either way the program stops at the
same check, with the same message, as when each operation is checked in order. Recursion too deep for the stack
(on the main thread or a `par` worker, whose stack is 256 MB too) also stops with `panic: stack overflow` and exit
code 101, as in Rust, instead of crashing with a signal.

One sum is proved instead of checked (the tree-sum rule). Trees are owned, so no node is reachable
twice, and nodes are separate allocations of at least two pointers, so fewer than 2^60 are alive. A
function whose first parameter t is a borrowed node `T` (or `T?`), with no loops, closures or matches,
that keeps `var n = c0`, adds to n only small constants (`n += c`) and its own results on t's links
(`n += f(x, ...)` with `if x = t.left`, each link once), and returns n or a small constant, gives at
most C times the nodes in t, where C (at most 7) is |c0| plus the constants' |c|, or the largest
constant returned. Such adds into n aren't checked; anything else keeps every check:

```
fn count(t: Tree) -> Int:      # at most 1 per node: count's adds into n are not checked
  var n = 1
  if l = t.left: n += count(l)
  if r = t.right: n += count(r)
  return n
```

`main` runs with a 256 MB stack (on macOS the process's own thread's, set when the program is linked;
on Linux a thread or a stack of its own), so deep recursion (a recursive-descent parser,
a compiler walking a deep tree) has room before it reaches that limit.

Freed tree nodes go to a per-thread, per-type free list and are reused by later
allocations; at the start of each `par` loop the threads pool their free lists, so nodes freed
on one thread are reused by others (a thread also hands nodes back when it holds more than it made
or took itself, as one that frees values received from other tasks does). Short strings (up to 256
bytes) are reused the same way, and so are interface values' and owning closures' contents, by size.
Short strings' and small lists' buffers are carved from 64 KB slabs of one size each; a slab whose
buffers are all free is found when new slabs are needed (a walk of the free lists every 8 MB or so of
new slabs) and goes to other sizes, or its memory back to the system, so a program that moves from one
size of values to another holds what it uses, not every size's peak.
Building with `--malloc` uses plain `malloc`/`free` instead. A tree built by a call that can reach
no older node (what it borrows has nowhere to keep one, its `var` and `own` parameters' types can't
hold one, it can't fail), when it's only lent to another call or bound by a `let` that's only read,
is built in a region: its nodes and the buffers of its lists of nodes are carved in order and all
freed at once when it's dropped. A node type gets regions when its fields are plain values, `Str`s and
links to its own type (`T?`, `[T]`, in any variant): a parser's syntax tree, a formatter's document.
The strings in the tree are freed one by one at the drop, by a walk of the tree; the call's arguments
are made before the region starts, and par loops inside the call run in order on its thread. Not in
programs with tasks, nor where a panic would be caught and the thread go on (a chunk of a search or a
sum, a library's exported function), nor for generic types or calls that do little (no loop, no
recursion: the region would cost more than it saves).

A `var xs = [true] * n` (or `false`) that the rest of its block only indexes (`xs[i]`, `xs[i] = b`,
`xs.len`) and never hands anywhere, loops over or uses in a par loop or closure is kept as one bit an
element on Linux (a sieve's flags in an eighth of the memory, 1.2 to 2.1 times as fast measured
there), and as a byte an element on macOS, where bytes measured faster; `VU_BITS=1` or `0` at build
time chooses. Indexes are checked either way.

A small list of plain values (Int, Float, Byte, Bool) that the rest of its block only reads, indexes,
loops over and lends (never pushes to, moves, returns or stores) lives on the stack: a literal
(`let v = [x, y, z]`), or the result of a function whose every `return` is a list literal of the
same n elements (at most 16), which then writes them straight into the caller's array instead of
making a list. Such a `var` may also be assigned another literal or call of n elements
(`p = add(p, d)`), and a call like that lent to another call (`add(v, scale(p, k))`) is kept on the
stack too. Nothing changes but where the elements live: their length is n, and indexes are checked
against it. A 3-vector loop written with `[Float]` ran as fast as the same loop with a struct
(CHANGELOG.md, "Small lists returned on the stack").

An optional of a plain value (`Int?`, `Float?`, `Bool?`, `Byte?`, a struct or enum of plain data) is
kept in place, as the value and whether there is one (as Rust's `Option`): a `[Int?]` or a result of
`Hit?` allocates nothing. An optional `Shared` value (`Shared[Config]?`) is the handle itself, one
word, with a null pointer for `nil`. Other optionals (`Tree?`, `Str?`, a list) point to a node, so a recursive
type's link is one word and `nil` is a null pointer. A struct's fields are laid out by size in C
(8-byte ones, then `Int32`, then `Bool` and `Byte`), so none is padded; only the size shows.

## Capabilities

A program can only touch files if `main` asks for the file-system capability and passes it
to the code that needs it:

```
fn save(fs: Fs, path: Str, text: Str) throws:
  fs.write(path, text)?         # writes a Str or [Byte]

fn main(fs: Fs) throws:
  save(fs, "out.txt", "hello")?
  let back = fs.read("out.txt") else ""
```

On Linux and macOS, `fs.read` may request kernel read-ahead on an already-open
regular file of at least 4 MiB. It opens paths in program order. On macOS, `fs.read` of a pipe or a
socket (a named pipe, `/dev/stdin` when it is one) whose writer sends small pieces quickly sleeps a
few microseconds (at most 100) between reads, as `os.read_stdin()` does.

`fs.read` and `fs.write` can fail (missing file, no permission, a zero byte in the path), so
they are handled like calls to a `throws` function: with `?`, `else` or `match`. So can
`fs.list(dir)` (the names in a folder, sorted, each folder's ending in `/`), `fs.mkdir(path)` (with
any missing parents), `fs.remove(path)` (a file or an empty folder) and `fs.rename(from, to)`;
`fs.exists(path)` returns a Bool.

An `Fs` can't be created anywhere else, so a function that isn't handed one has no way to
read or write files, and its signature shows that. To hand out less than all of it,
`dir.open(fs, path)` (the `dir` module) opens one folder as a `Dir`, which reaches only what's inside
it: code given a `Dir` and no `Fs` can't touch any other file. `main` may only take capabilities as
parameters (`Fs`, `Os`, `Net` and `Ffi`, see Calling C). Printing to standard
output needs no capability. `fs.temp_dir()` creates a new private directory under `$TMPDIR`
(or `/tmp`) and returns its path; it can fail.

The operating-system capability `Os` (`fn main(os: Os)`, alone or next to `fs: Fs`)
covers the rest of the outside world:

- `os.run(["gcc", "-O2", "x.c"])` runs a program (found on `PATH`) with those arguments,
  waits, and returns its exit code (128 + the signal number if a signal killed it). Output
  goes to the program's own standard output and error. It fails if the list is empty, an
  argument contains a zero byte, or the program can't be started.
- `os.output(["git", "rev-parse", "HEAD"])` runs a program the same way and returns what it wrote
  to standard output and standard error together, whatever its exit code.
- `os.read_stdin()` reads all of standard input, to its end (it can fail, so `?` or `else`).
  When the next statement is a loop that pushes its words as Ints,
  `let text = os.read_stdin()?` then `for w in text.split(): xs.push(int(w)?)` (an empty
  `var xs: [Int] = []` may come between them), the complete words may be converted between the
  reads, while the rest is still arriving: a reader on a pipe spends much of its time waiting. The
  list, the text and every error are the same as converting afterwards. (Not for a list the
  compiler keeps in fewer than 8 bytes an element.)
  On macOS, from a pipe whose writer sends small pieces quickly, it sleeps a few microseconds (at
  most 100) between reads rather than be woken for each piece; the end of the input is seen that
  much later.
  Reading it a line at a time with the `stdio` module needs no capability: standard input and
  output are the program's own streams.
- `os.read_stdin(n)` reads up to n bytes of standard input as they arrive (`""` at its end); it
  can fail. What `print` and `write` have buffered is written out before it waits, so the other
  side of a pipe sees an answer before it sends more. (`print` and `write` need no capability;
  reading input does.)
- `os.stdin_ready()` says whether `os.read_stdin(n)` would return at once (input is waiting, or it
  has ended), without waiting; `os.stdin_ready(0.01)` waits up to that many seconds for input. A
  server over stdio can take in what came while it worked.
- `os.env("CC")` returns an environment variable, or `""` when it isn't set.
- `os.clock()` returns seconds from a monotonic clock, as a Float, for timing.
- `os.time()` returns the wall-clock time: seconds since 1970-01-01 00:00 UTC, as a Float (see
  the `time` module for dates).
- `os.sleep(seconds)` waits; other tasks run meanwhile. It never returns early, and
  within about 0.1 ms of the time on an idle machine (2 ms on macOS for a second or more); so do
  the `timeout:`s below.

The network capability `Net` (`fn main(net: Net)`) makes TCP servers and clients. It's built on
tasks (see Tasks and channels below), so each connection usually gets its own task, and code waits
for the network as if nothing else were running:

```
fn handle(net: Net, own c: Conn):
  while true:
    let data = net.recv(c, timeout: 30.0) else return   # "" once the other side has closed
    if data.len == 0: return
    net.send(c, data) else return                       # sends all of a Str or [Byte]

fn main(net: Net) throws:
  let l = net.listen(8080)?          # 0 picks a free port; net.port(l) says which
  while true:
    let c = net.accept(l) else continue
    spawn handle(net, c)
```

- `net.listen(port) -> Listener` (IPv6 and IPv4 where the system has IPv6, else IPv4), `net.accept(l) -> Conn`, `net.connect(host, port) -> Conn`,
  `net.recv(c) -> Str` and `net.send(c, data)` can each fail, so they're handled with `?`,
  `else` or `match`. `accept`, `connect`, `recv` and `send` take `timeout: seconds`; when it
  passes, the call fails with "timed out". `net.peer(c)` is the other end's address as text
  (`"203.0.113.7"`, `"2001:db8::1"`; an IPv4 client of a dual-stack listener as IPv4).
- A `Listener` or `Conn` is owned like a struct: moved (into a task, for example), borrowed,
  and closed when its owner goes out of scope. It can't be made any other way, copied, or
  compared.
- `recv` returns at least one byte unless the connection is closed (at most about 1 MB per
  call). TCP is a byte stream, so a request can arrive in pieces or several at once.
- `send` returns once the operating system has taken every byte; while the connection is full,
  other tasks run. It never kills the program when the other side has gone away.
- `connect` looks names up on a helper thread (other tasks keep running) and tries each
  address the name has.
- `net.resolve(host) -> [Str]` (it can fail; takes `timeout:`) gives the addresses a name stands
  for, as text (`"127.0.0.1"`, `"::1"`), in the order `connect` tries them. An address resolves to
  itself, and the C library's older spellings of one are read as it reads them (`"0x7f.1"` is
  `127.0.0.1`), so check the addresses it returns, not the text. A program that must refuse some addresses (a fetcher that stays off the local network)
  resolves first, checks, then connects to the address it checked.
- When the process runs out of file descriptors, `accept` waits and tries again until a
  connection is closed.

TLS uses the same `Conn` and `Listener`, so `recv`, `send` and `accept` work unchanged:

```
let c = net.tls_connect("example.com", 443)?               # checks the certificate and the name
let c = net.tls_connect("localhost", port, ca: ca_pem)?    # trust these certificates instead
let l = net.tls_listen(8443, cert: cert_pem, key: key_pem)?
```

- Certificates and keys are PEM text (read them with `fs.read`), so a program that has no `Fs`
  can't read key files from disk. `cert` may hold intermediate certificates after the server's.
- `tls_connect` checks the server's certificate against the system's certificates (or only
  those in `ca`) and that it is for the host name or IP address given. There is no option to
  turn the check off. `timeout:` covers connecting and the handshake.
- A server's handshake happens on its first `recv` or `send`, in the connection's own task, so
  a slow client can't hold up `accept`. A handshake that fails is that call's error.
- TLS 1.2 and 1.3 (OpenSSL), linked only into programs that use it. Keys protected by a
  password aren't supported.

## Tasks and channels

`spawn f(args)` runs `f` as a new task: a lightweight thread. Tasks run on every core: there is
one task thread per core the program may use (`VU_THREADS=n` sets the number), new tasks go to
the threads in turn, counting main as the first task. With multiple threads, the first
spawn is assigned to the next thread so it can run alongside main. An idle thread can
take a task that hasn't started. Once running, a task stays on its thread. A task runs
until it waits for the network, a channel, a timer or a call that can block (below).
Then another task that's ready on that thread runs. Tasks share nothing but
channels: the arguments move into the new task, so every
parameter of `f` that isn't plain data or a capability must be `own`. (On macOS, at most 2 threads open a file or folder for `fs.read`
or `fs.list` at once, since its kernel serializes `open`: `VU_OPEN_GATE=n` changes the number, 0 lifts it.) `f` returns nothing and
can't fail (no caller would receive the result or the error). When `main` returns, the program
ends, whatever its tasks are doing.

Tasks talk through channels. `Chan[T]` is a queue of up to n values of type T:

```
fn worker(own jobs: Chan[Int], own results: Chan[Int]):
  while true:
    let n = jobs.recv() else return      # fails once the channel is closed and empty
    results.send(n * n)                  # moves the value in; waits while the channel is full

fn main() throws:
  let jobs: Chan[Int] = chan(16)         # chan(n) takes its type from where it goes
  let results: Chan[Int] = chan(16)
  for i in 0..4:
    spawn worker(jobs, results)          # passing a channel to an own parameter shares it
  for n in 0..100:
    jobs.send(n)
  jobs.close()
  var total = 0
  for k in 0..100:
    total += results.recv()?
```

- `ch.recv()` fails when the channel is closed and empty, or when its `timeout: seconds` passes.
  `ch.send(v)` on a closed channel stops the program; `ch.send(v, timeout: s)` instead fails (the
  channel stayed full that long, or is closed: `v` is then freed), so it's handled like `recv`.
  `ch.close()` wakes every task waiting on it.
- Passing a channel to an `own` parameter shares it (both sides keep using it); `ch.share()`
  makes another handle to store in a struct or list. The channel is freed, with any values still
  in it, when its last handle goes.
- `os.sleep(seconds)` waits without blocking other tasks.
- **`select`** waits for whichever of several things happens first, then runs that arm:

  ```
  select:
    let job = jobs.recv():          # a value from jobs
      run(job)
    results.send(r):                # room in results: r goes in (a variable moves only if this arm runs)
      sent += 1
    net.readable(conn):             # data (or the other side's close) on a connection; a nil Conn? sits out
      let d = net.recv(conn)?
    stop.closed():                  # stop is closed and empty
      return
    timeout 5.0:                    # nothing else within 5 seconds
      print("idle")
  ```

  An arm followed by `if condition` takes part only when that's true (`jobs.closed() if not
  jobs_done:`), which is how a loop stops waiting on a channel it has seen closed; a closed channel's
  arm would otherwise be ready on every pass. When several arms are ready, one is picked at random,
  so a busy channel can't keep the others waiting. A select waits on one connection at most, and its
  channels must be variables or fields. A select with no timeout waiting on channels nothing will
  feed isn't reported as a deadlock: it waits.
- `ch.closed()` says whether the channel was closed: closing one channel is how one task tells
  many to stop (each checks `closed()` between the things it waits for).
- If every task is waiting on a channel and nothing (a connection, a timer) can wake any of
  them, the program stops with "deadlock".
- Each task has its own stack (8 MB of address space, used as it grows), so a stack overflow in a
  task is reported like one in `main`. A thread with nothing to do takes new tasks (ones that
  haven't started) from a busy thread's queue, so a task that never waits doesn't hold up the new
  tasks queued behind it. A task that has started stays on its thread, and main always stays on
  the first thread.
- A call that can wait on the system (`fs.read`, `fs.write`, `fs.list`, `fs.mkdir`, `fs.remove`,
  `fs.rename`, `fs.exists`, `os.run`, `os.output`, `os.read_stdin`, `os.stdin_ready`) doesn't hold up
  the other tasks of its thread: made by a task that shares its thread, it runs on a thread kept for
  such calls while the task waits, as for the network (so `fs.read` of a FIFO no one has opened yet
  waits for a writer without stopping `main`). A task alone on its thread makes the call itself.
  Up to 512 such calls are in progress at once; more wait their turn.
- Lines printed by tasks on different threads never mix: each `print` and `eprint` writes its line
  in one piece. The order of lines from different tasks is whatever order they ran in.
- A connection or listener can move to a task on another thread (through a channel or `spawn`);
  it's watched by the thread of the task using it.
- A closure that captures values can be moved into a task, but not shared by several directly:
  share it (below), or use a named function, which makes a new value each time it's named
  (`spawn serve(c, handle)`).

### Shared values

```
type Config:
  name: Str
  limits: {Str: Int}

fn handle(own c: Conn, own cfg: Shared[Config]): ...   # cfg.value.limits["max"]

let cfg = share(Config("prod", {"max": 100}))   # Shared[Config]: moved in, read-only from now on
spawn handle(c1, cfg)                            # an own parameter gets another handle to it
spawn handle(c2, cfg)
let h = share(own fn(req: Request) => answer(req, base))   # closures too: h.value(req)
```

- `share(v)` moves `v` into a `Shared[T]`, which any number of tasks, on any thread, can read at
  the same time. `s.value` is the value; nothing can change it (assignments, `push`, `&`, `var`
  bindings and moves out of it are compile errors), so readers never see it change and need no
  locks. It's freed when its last handle goes. A channel inside is still a channel: tasks send and
  receive through it (a pool of connections in a `Chan[pg.Db]` inside a `Shared` value works).
- `s.unique` is the value too, but writable (`s.unique.nodes.push(n)`, `grow(&s.unique)`), for
  building a value in place before tasks see it: using it while another handle exists (another
  `s.share()`, a task's) stops the program. A value read by tasks and filled by one owner first
  can then be one `Shared` field from the start.
- Passing a `Shared` value to an `own` parameter (or `spawn`) gives the callee another handle, as
  for channels; `s.share()` makes one to store. `let t = s` moves the handle. `copy()` of a `Shared`
  value gives another handle to the same value, wherever the `Shared` sits (a field, a list, a map,
  an optional, an enum variant; the rest is copied), when what it holds could be copied itself: a
  task's copy of a big state shares its read-only tables instead of copying them. One holding a
  `SharedMap`, a channel, a function value or anything else `copy` refuses is refused too (adds or
  sends through the copy would reach the original): `S.t.value.ids is a SharedMap[Str, Int]`.
- A `Shared` value can't hold a connection, a listener or a C handle (using one from several tasks
  at once isn't safe), nor a closure that borrows local variables. Channels inside are fine,
  whatever they carry: a task takes a value out of a channel to own, so a `Chan[Conn]` is too.
- `.value` is read through a variable or field holding the handle, so the value stays alive while
  it's read: `make().value` is refused; write `let s = make()` first.

### Memo: values computed once, shared

```
fn load(m: Memo[Str, Pkg], path: Str) -> Pkg: ...       # may ask m for other paths

fn worker(own m: Memo[Str, Pkg], own path: Str):
  let p = m.get(path, fn(x) => load(m, x))               # Shared[Pkg]: p.value
  print(p.value.name)

let m: Memo[Str, Pkg] = memo()
spawn worker(m, "a")                                     # an own parameter gets another handle
spawn worker(m, "b")
```

- `m.get(key, compute)` gives key's value as a `Shared[V]`. The first task (or `par` loop thread)
  to ask for a key runs `compute(key)`; one that asks while it runs waits for it; every later call
  gets the same value, frozen, without running `compute`. So a value is computed once however many
  tasks need it, and no task can see it change: a Memo is a shared table that only grows, with no
  locks to write.
- Keys are Int, Byte, Bool or Str; values are whatever a `Shared` value can hold. `m.len()` is how
  many values it has, `m.share()` another handle (passing it to an `own` parameter makes one too);
  the values are freed with the last handle.
- A computation may ask the Memo (or another) for other keys. One that needs its own key, directly or
  through others (a's computation waits for b, whose waits for a), stops the program saying so,
  instead of waiting forever.
- A computation can't wait on anything else: a task waiting for its value holds its thread, so a
  `recv`, `send` that would wait, `os.sleep`, a select or a network call inside one stops the program
  (`spawn` is fine). It can run `par` loops; their threads can't ask for the key being computed.

**Computed in place: `m.get(key) else value`.** A closure can't change the asking task's variables, so
a value that needs the task's own state (a worker's type checker, its caches) is computed with `else`:

```
fn facts_of(var w: Checker, fs: Fs, pkg: Str) -> {Str: Int}: ...   # loads pkg into w, checks it

fn worker(own m: Memo[Str, {Str: Int}], ...):
  var w = new_checker()
  ...
  let f = m.get(pkg) else facts_of(&w, fs, pkg)    # Shared[{Str: Int}], read in place: f.value
```

- The first task to ask for `key` runs the else's expression right there, as code of its own (it may
  change the task's variables, pass them with `&`, or ask the Memo for other keys); what it gives
  becomes key's frozen value, for every task. A task asking while it runs waits; later ones get the
  value without running anything. The rules of a computation hold (it can't wait, and one that needs
  its own key stops the program).
- It must give a value: `else return`, `break`, `continue`, `fail`, an assignment, or a call that stops
  the program are refused (the key would be left without one, and the tasks waiting for it would wait
  forever), and so is `?` inside it, as in any `else`.
- The key is claimed before the expression runs and the Memo's handle is kept for it, so the expression
  may change the key's variable, or the variable or field that held the Memo.
- `m.get(key)` alone is an error: give the computation one way or the other.

### SharedMap: one table several threads add to

```
type Tables:
  ids: SharedMap[Str, Int] = shared_map()      # a field default makes a new one per value

fn worker(own t: Tables, own names: [Str]):
  for n in names:
    let id = t.ids.add(n, fresh_id(n))         # the id n has: this one, or one another task added first
    let old = t.ids.get(n + "!", -1)           # -1: no value (yet)

let t = Tables()
spawn worker(Tables(t.ids.share()), ["a", "b"])
spawn worker(Tables(t.ids.share()), ["b", "c"])
```

- `m.add(key, value)` gives key `value` if it has none, and returns the value key has: `value`, or
  the one another task (or `par` loop thread) added first. An entry never changes or goes once added,
  so two tasks interning the same key get the same value. `m.get(key, default)` reads one, without
  locks; a read racing another thread's add of that key may give the default.
- Keys are Int, Byte, Bool or Str; values Int, Float, Bool or Byte (plain data: nothing another thread
  would count references to). Share anything bigger as an Int id into a table only its owner writes.
- `m.len()`, `m.share()` (another handle; passing one to an `own` parameter or `spawn` makes one too).
  It's freed with its last handle. It can sit in a `Shared` value and still be added to through
  `.value`. No iteration, `m[k]` or `in`: what a table several threads fill holds depends on timing.

### Signals and stopping

`os.signals()` returns a `Chan[Str]` on which SIGTERM, SIGINT and SIGHUP arrive (as `"TERM"`,
`"INT"`, `"HUP"`) instead of ending the program. Every call gives a handle to the same channel. A
task waiting on it isn't part of a deadlock: a signal can always come.

```
let stop = os.signals()
spawn run_server(net, l, stopping)    # checks stopping.closed() between requests
let sig = stop.recv()?
stopping.close()                      # tell every task, then wait for them (or not) and return
```

`http.serve` (the standard library) does all of this for HTTP servers.
- Task operations (spawn, channels, the network, `os.sleep`) can't be used inside a `par` loop.

## Calling C

An `extern` block names a C file that is compiled into the program, the libraries it links,
and the handle types and functions it provides. Calling C needs the `Ffi` capability, so a
function that isn't handed one can't run C code:

```
extern "sqlite_glue.c":             # next to this .vu file
  link "sqlite3"                    # -lsqlite3
  type Db drop db_close             # an opaque C pointer; db_close(p) frees it
  fn db_open(ffi: Ffi, path: Str) -> Db throws
  fn db_exec(ffi: Ffi, db: Db, sql: Str) throws
  fn db_count(ffi: Ffi, db: Db, table: Str) -> Int

fn main(ffi: Ffi) throws:
  let db = db_open(ffi, "app.db")?
  db_exec(ffi, db, "create table if not exists t(x)")?
  print("{db_count(ffi, db, "t")}")
                                    # db is closed here, when it goes out of scope
```

- An extern function's first parameter is `ffi: Ffi` (it isn't passed to C). The others can be
  `Int`, `Float`, `Bool`, `Byte`, `Str`, `[Byte]`, `[Int]`, `[Float]` or an extern type; it returns
  one of the scalars, `Str`, an extern type or nothing.
- A `[Byte]`, `[Int]` or `[Float]` reaches C as a pointer to its elements and their count, without a
  copy. A `var` one C may change in place (not its length): to get bytes back, make a buffer of the
  size C needs and have C return how many it wrote.

  ```
  extern "z_glue.c":
    link "z"
    fn crc(ffi: Ffi, data: [Byte]) -> Int        # C: int64_t crc(const uint8_t *p, int64_t n)
    fn scale(ffi: Ffi, var xs: [Float], k: Float)  # C: void scale(double *p, int64_t n, double k)
  ```
- A handle (`type Db drop db_close`) is owned like a struct: moved, borrowed, stored in lists,
  maps and fields, and freed exactly once, by calling its drop function, when its owner goes.
  Vu code can't make one (only extern functions return them), copy one, or compare two. An
  `own` parameter gives the handle to C, which must free it.
- An extern function can't be called inside a `par` loop (the program stops): C libraries
  aren't known to be thread-safe. The check costs nothing in functions no par loop can reach (by
  calls, or as a function value).
- A glue header (`extern "cols.h":`) is C with no state of its own: a big program built in parts
  includes it in every part, so its functions (`static inline`) are inlined into the Vu code that
  calls them, as cheap as reading a list. A `.c` glue file is compiled once, so its calls stay
  calls. Use a header for small, hot functions over memory the handles own.
- `vu check` checks the Vu side; the C file is compiled by `vu build` and `vu run`.

The C side. The glue file is included after Vu's runtime, so it can use these:

| Vu | C parameter | C result |
|---|---|---|
| `Int` / `Float` / `Bool` / `Byte` | `int64_t` / `double` / `bool` / `uint8_t` | the same |
| `Str` | `const vu_str *s` (`s->data`, `s->len`; borrowed for the call) | `vu_str`, made with `vu_str_from(p, n)` |
| `[Byte]` / `[Int]` / `[Float]` | `const uint8_t *p, int64_t n` / `const int64_t *` / `const double *` (`var`: without `const`); `p` may be NULL when `n` is 0 | (not a result) |
| an extern type | `void *` | `void *` (never NULL) |
| `throws` | after the others: `T *out` (if it returns a value), then `vu_str *err` | `bool`: true on success; on failure set `*err = vu_errf("fmt", ...)` |

`vu_cstr(s)` makes a NUL-terminated copy (free it with `free`), or returns NULL when the string
contains a zero byte. The compiler declares each function's expected C signature before
including the file, so a definition that doesn't match is a compile error. C names can't be C
keywords or start with `vu_`, `fn_` or `drop_`. (`par` is a keyword only right before `for`;
elsewhere it's an ordinary name.)

C code is outside Vu's checks: the glue must not keep a borrowed `vu_str` or list pointer after the
call, write past a list's count,
free a borrowed handle, or return a handle that is still owned elsewhere.

Glue that runs code later, outside a call from Vu, goes through the runtime's wrappers whenever that
code can reach Vu's runtime (makes a string, frees one): `vu_thread_create(&t, attr, fn, arg)` in place
of `pthread_create`, `vu_atexit(fn)` in place of `atexit`, and
`VU_CALLBACK(static, R, name, (params), (args)) { ... }` (or `VU_CALLBACK_VOID(static, name, (params),
(args))`) to define a function a C library calls back, such as a qsort comparator. On macOS arm64 a
program keeps each thread's runtime state in a register only when its glue uses no other way to start
threads, register exit or signal functions, look functions up by name, or hand out function pointers;
other glue still works, without that mode. Direct calls of `pthread_create` and `atexit` count as the
wrappers (macros make them so in that mode), and a function handed to a C library that touches no
thread state (a qsort comparator that only compares bytes) needs no `VU_CALLBACK`. Whether the glue
can keep that mode, and the runtime's carved buffers (glue that frees a buffer other than by a direct
call of `free` or `realloc` can't), is decided on the glue as the linker would see it: the build
compiles the program's C up to and including the glue to two objects, with the options of every
compile that includes it, and reads their symbols and relocations: one at -O0 (with the predefined
macros of the build's own level), so nothing of the glue's is inlined away, and one at the build's own
level, which is the code that runs (what only optimization keeps, such as a branch on
`__builtin_constant_p` in an inline function, is there). In both, the functions defined before the
glue (the runtime's, the generated code's) are kept out of line (clang's noinline attribute over
them; with gcc, -fno-inline), so the glue's uses of them are calls, judged by name, and every
function is in a section of its own (-ffunction-sections), so each call or address from one function
to another has a relocation (an assembler leaves one out within a section). Each mode needs both objects to allow it. An LTO build's objects are
compiled without LTO: what LTO might bring together across the glue and other libraries is covered
only by the lists of library functions. Both are allowlists: carving stays only if
every C library function the glue refers to is one known never to free, reallocate or keep a buffer
it's given (not free under any name, realloc, getline, setvbuf, the zone functions, hdestroy...), and
the register mode only if each is known not to call back on another thread nor to load registers from
memory (setjmp and longjmp and their kin, the ucontext functions, `__builtin_longjmp`,
`__builtin_unwind_init`, `_Unwind_*` and `__cxa_throw` turn it off), the glue has no constructor or destructor,
names x28 in no instruction but the C compiler's own save at entry and restore at each exit, makes no
call or jump through a pointer (a switch's jump table, a thread-local's lookup and the stack probe
aside; no computed `goto`), hands a library function that calls back (qsort, bsearch, pthread_once...)
only its own functions by name, maps no memory executable (in both objects, every call to mmap is a direct call whose protection
is a constant without PROT_EXEC put in the third argument register just before it; a protection from
a variable, mmap's address taken, mprotect, madvise, the Mach VM calls, shm_open, memfd_create,
pkey_mprotect, MAP_JIT's write switch and cache flushes turn it off), and takes no function's address
but for the wrappers, `VU_CALLBACK`, or a pure function (one that calls only leaf functions such as
memcmp, nothing through a pointer), in this compile or another part of a split build. Of the runtime,
glue may use only its interface: the string functions (`vu_str_from`, `vu_str_from_c`, `vu_cstr`,
`vu_str_cat_bytes`, `vu_str_reserve`), `vu_errf`, `vu_err`, `vu_panic`, `vu_malloc`, the drops
(`drop_Str`, `drop_X_...`), `vu_thread_create`, `vu_atexit`, `vu_task_yield`, `vu_oflush` and the
thread state the task macros read; a call of any other runtime function keeps neither mode. Glue that
undefines or redefines a macro of the runtime's (`#undef free`), or makes a macro of one of its
functions' names, keeps neither (and the runtime's free and realloc macros are said again after the
glue). Code in any section but the main text section, a linked library, a line directive of the glue's
own (`#line`), a raw string or a `#pragma` that gives functions attributes keeps neither; a sanitizer's
build of a program with glue doesn't keep the register mode.

## Libraries for C and Python

`export fn` makes a function a plain C function of the same name too, and `vu build --lib` builds
the file's exported functions into a shared library (`libNAME.so`, or `.dylib` on macOS) with a
header declaring them (`NAME.h`):

```
export fn count_words(text: Str) -> Int:
  return text.split().len

export fn mean(xs: [Float]) -> Float throws:
  if xs.len == 0: fail "mean of no numbers"
  var t = 0.0
  for x in xs: t += x
  return t / float(xs.len)
```

```
vu build --lib words.vu           # libwords.so and words.h
```

```c
int64_t count_words(const char *text, int64_t text_len);
double mean(const double *xs, int64_t xs_len, char **vu_err);
```

From Python, with ctypes:

```python
import ctypes
lib = ctypes.CDLL("./libwords.so")
lib.count_words.restype = ctypes.c_int64
lib.count_words.argtypes = [ctypes.c_char_p, ctypes.c_int64]
print(lib.count_words(b"the quick brown fox", -1))   # 4
```

- Parameters can be `Int`, `Float`, `Bool`, `Byte` (as for extern functions), `Str` (a pointer
  and a length; a negative length reads up to the first zero byte) and `[Byte]`, `[Int]` or
  `[Float]` (a pointer and a count). Both are read in place, during the call only.
- Results are those scalars, nothing, or a `Str` or list: a copy made with `malloc` (a Str's with
  a zero byte after it), with its length in `*vu_out_len` when that isn't NULL. The caller frees
  it with `free`.
- A function that `throws` takes `char **vu_err` last: a message (free it) when it fails, with a
  result of 0 or NULL, and NULL when it succeeds. Typed errors (`throws E`) can't be exported.
- An exported function gets no capabilities, so a library can't reach files, the network or
  programs, whatever it's called with. It can use `par` loops, not tasks or channels (yet).
- It's called on the caller's threads, from as many at once as the caller likes.
- In a function that `throws`, a panic on the calling thread (an overflow, an index out of range)
  is returned as its error, `panic: ` and the message, instead of ending the program that loaded
  the library; what the function had allocated by then isn't freed. Elsewhere (a function that
  can't fail, or a `par` loop's other threads) a panic prints its report and ends the process
  (exit 101), as it does a program.
- Plain loops go on threads by themselves there too ("Parallel loops by themselves"): in a function
  that `throws`, those whose chunks catch their own panics (sums, searches, pipelines, element loops
  that read what they write) run on the pool, and a parallel map runs as a pipeline when it is one,
  so a panic on another thread still comes back as the call's error. A child of `fork` runs its
  loops on its own thread. A fold of 300,000 calls of a 300-step function in such a function took
  0.05 s instead of 0.37 s.
- Only the main file's functions can be exported, without type parameters, and with names that
  aren't C keywords or already the C library's (the C compiler names a clash). Exported functions
  are ordinary Vu functions too, and a library may have a `main` (it isn't run).

```
vu build --lib doc.vu -o doc.o                  # an object, to link into another program, and doc.h
vu build --lib --glue adapter.c doc.vu -o doc.o # with C of its own compiled in
vu build --lib --c-only doc.vu                  # doc.c and doc.h: nothing compiled
```

- With `-o NAME.o` the library is one object file. Only its exported functions (and its glue's) are
  visible, so several Vu libraries can go into one program.
- `--glue FILE.c` compiles a C file with the library, after everything the C declares, so it can use
  what `export fn` can't express: hold a Vu struct (`T_Name`) for as long as it likes, call any function
  of the main file (`fn_name`), drop values (`drop_S_Name`). Its functions that aren't static are the
  library's too. Those names are the compiler's own and can change with it; a change shows as a C
  compile error, not at run time.
- A big library is built in parts like a big program: the first build uses every core, and a rebuild
  compiles only the parts an edit changed. The C of `--c-only` or `--emit-c` is one file, which the C
  compiler takes whole every time, so prefer `--glue` to including that C in a file of yours.

## Pure calls in loops

```
for i in 0..xs.len:
  if abs(xs[i] - mean(xs)) > 2.0 * stdev(xs): out.push(i)   # mean and stdev run once, not every pass
for w in words:
  if weight(w) > 300: total += weight(w)                    # weight(w) runs once a pass
```

A call in a loop of a pure function (as `vu check --pure` judges it, without `throws`, `var` or
`own` parameters or function values, returning a plain value: `Int`, `Float`, `Bool`, `Byte`, or a
struct or enum of them) whose arguments the loop never changes is made once for the loop; one whose
arguments also read the pass's own variable (the counter, the element, a `let` of the body's top
level) and that one pass can reach twice is made once a pass. A variable changes only where its name
is written (assigned, passed with `&`, a method called on it, `for var`, `if var`, `match var`), so
a list passed in is the same on every pass however much else the loop writes. The first call is
still made where it's written, when the loop first reaches it: a loop that never gets there never
makes it, and a call that panics panics on that pass with its message. Not for short functions
without a loop or a call (the C compiler already inlines those), a function that may `eprint` and go
on, calls inside closures, tasks or `par` loops, or method calls (`x.f()`). `vu check --checks`
lists each call kept this way under its loop.

For a recursive function that reads a tag from a list element and returns
early for several tags, Vu can inline those cases and one small recursive arm.
The tag read checks the index. Later reads of the same immutable element can
reuse that check. Recursive calls check their own indexes when reached, so
a short-circuited expression never reads an unused child.

## Adaptive memoization

```
vu build fib.vu --memo-train "30" -o fib    # trained on a run with the argument 30
vu: memo: fib: cached (2692537 calls, 100.0% would hit, a hit saves 224 ns, a lookup costs 12 ns: net 565.1 ms)
```

Without `--memo-*`, an optimized build (`vu build`, `vu run --release`) caches some functions by default,
with no training: those that can be cached (below) whose arguments are Int, Bool or Byte (or optional),
structs of those or enums whose variants carry nothing, and whose result is a number, an optional
number or such a struct or enum, and whose call does enough to beat a lookup: it calls itself,
directly or through other functions (`a(n)` calling `b(n - 1)` calling `a(n - 2)`), or its loops make
about 256 passes or more (a loop to a literal bound counts its passes; any other, 1,000). A Float
argument (or a struct with a Float field) counts only in a recursion: from a continuous range it
almost never repeats, but a recursion reaches the same `x * 0.5` by many paths. A pair recursing
through each other, `a(56)`: 33.7 s uncached, instant cached. A recursion whose subproblems overlap
(its calls of itself pass parameters as they are, a parameter plus or minus a literal, literals or
variants: `fib(n - 1) + fib(n - 2)`, `paths(P(p.r + 1, p.c))`) is cached rather than forked onto
threads (Parallel recursion), which only divides by the cores what the cache makes linear: `fib(90)`
forked never ends, cached it takes no time. A range split at a computed midpoint, whose calls never
repeat, is still forked. Str arguments and results count too, for a recursion on a different Str
(`lev(a[1..a.len], b)`, 512 entries; a key over 64 bytes isn't looked up): a loop over a Str is mostly
a scanner going through a whole file, and a recursion passing its Strs on unchanged with indexes
(`match(p, i + 1, s, j)`) would hash both whole Strs to save one cheap step. Edit distance recursing
on slices of eight words: 10.0 billion instructions uncached, 21 million cached. A recursion that passes its Strs and lists on as they are (`ed(a, b, i + 1, j)`,
`best(items, i + 1, cap - items[i].w)`, `wb(text, dict, i + w.len)` in a loop) is cached too, keyed
within each call from outside: those parameters, which can be any plain data (a `[[Int]]` grid, a list
of structs, a map; no handle), are the same all the way down, so the key is the other parameters
and that outer call, and nothing is hashed, copied or compared by its bytes. The recursion must branch
(two calls of itself or more, or one in a loop), and every call of itself must pass those parameters
by their own names; a call from anywhere else (through another function too) starts a new outer call,
which reuses nothing from an earlier one. The other arguments must be such a parameter plus or minus
something, a literal or a variant (`i + 1`, `cap - items[i].w`), and the calls must differ (two calls
with different arguments, or one in a loop): a walk over a tree, `f(t, t.kids[n])` or `f(h, 2 * i + 1)`,
reaches each node once and isn't cached. Edit distance of 4,000 pairs of 7- to 10-letter words,
`ed(a, b, i, j)`: 13.1 billion instructions before, 0.11 billion now. Each cache turns itself off when fewer than 1 in 10 lookups hit, as below, so a
function whose keys don't repeat pays a load and a branch a call from then on. `VU_MEMO=off` builds
without. A loop on threads summing such a function over 400,000 keys, 20,000 distinct: 0.59 s and
5.4 cpu-s uncached, 0.05 s and 0.28 cpu-s cached.

For a small numeric record, Vu can use just the fields a pure function reads as
its automatic cache key, including through simple calls to other pure functions.
A changed field that the calculation ignores can then reuse the result. Passing
the whole record to an unknown reader keeps all its fields in the key.

Some pure formatting helpers take one Int and append their result directly to
another string. For example, `label(day)` in `"start={label(day)}"` might compute
several integer fields. An optimized build can cache up to 16 bytes of output
per key on the calling thread. It checks the whole key, copies the bytes into
the destination and stops probing if the initial lookups miss too often.
Longer results use the usual formatting code. `VU_MEMO=off` disables this cache too.

The optimized `vu run` cache can remember a slow pure integer loop across runs.
For example, `mix(19)` in `main` can reuse its answer if `mix` takes and returns
one Int, makes no calls and takes at least 5 ms. Vu considers up to 16 literal
inputs per eligible function. A dynamic argument outside that set is never stored
on disk. This applies to single-threaded programs without foreign code using
the launcher's own cached executable. The 128 slots are shared by all such
functions. A changed build, missing entry or damaged cache causes recomputation.
`VU_RUN_CACHE=off` disables the run cache, including this file. Standalone
`vu build` binaries only use the in-memory cache.

`--memo-train ARGS` builds the program with every function that can be cached counted, runs it with
those arguments, and builds it again with a cache in front of the functions where the training run's
repeated calls cost clearly more than looking them up: the calls that would have hit, times what they
took, more than twice every call's lookup and every miss's store, and by at least 1 ms. Nothing is
decided at run time but turning a cache off, so every function that isn't cached has exactly the C it
has without the option, and a program with nothing worth caching is built exactly as before.

- A function can be cached when it's pure (what `vu check --pure` says, followed through the
  functions each call resolved to: no capability, handle, `var` parameter, function value, output,
  task or channel, anywhere below it), takes only `Int`, `Float`, `Bool`, `Byte`, `Str`, `[Int]`,
  `[Float]` and `[Byte]`, optionals of the first five, structs of up to 8 fields of the first five
  (not generic), and enums whose variants carry nothing (not `own`), and returns one of the first
  five, an optional of the first four, or such a struct (with no Str field) or enum, without
  `throws`. A struct's fields are a key word each, as that many number arguments (a Str field by its
  bytes, as a Str argument); an enum is its tag; an optional is a word for whether it's there and one
  for its value (a `Str?` its bytes), so `nil` and `0` (or `""`) are two keys. Untrained, a struct with
  a Str field and a `Str?` aren't taken; training and `--memo-force` take them. A panic
  never returns, so nothing of it is kept.
- A `Shared` value read through `.value` is no handle there: it can't change while it's read, so a
  function that takes one (or a struct holding one) and only reads it is pure. It stays impure when
  it uses `.unique` (even a `var` parameter's: whether that stops the program depends on the handles
  other tasks hold), or when what's shared holds a handle itself (`Shared[SharedMap[K, V]]` is still
  added to, a `Chan` inside still sends, a closure inside is a function value). What the memo caches
  doesn't change: a function taking a `Shared` isn't a candidate (its key would be a handle), and one
  taking only plain values can reach a `Shared` only by making one with `share()`, which isn't pure.
- A struct with handles among its fields (a context holding a `Memo`, an `Ffi`, a channel or a closure
  next to its data) is no handle to a function that reads none of those fields: such a function is
  pure, so its calls can run on threads in a loop or be computed once (it isn't cached: its key would
  be the struct). Reading such a field (a field whose type holds a handle, matched by name), or
  calling a function that does, makes it impure. The struct must hold its handles only in fields: an
  enum carrying one is impure to take (a `match` binds the handle with no field read), and so is a
  generic struct whose type argument is a handle (`Box[Chan[Int]]`). On vlint 2,404 of its 6,252
  functions were pure and 2,568 are; golint 709 of 2,204 and 944; golint's loops on threads, 35 and 68.
- The key is the arguments, compared in full (Floats by their bits: `0.0` and `-0.0` are two keys); a
  Str or list is hashed and copied into the cache. A key bigger than four times the biggest the
  training saw (at least 256 bytes) isn't looked up.
- Each thread (or `par` worker) has its own cache of 64 to 16,384 entries (twice the distinct keys
  the training saw), in sets of 4 with CLOCK eviction. Over each window of lookups (at least 4,096), a
  hit rate under the break-even rate the training measured turns the cache off for every thread and
  frees it; from then on a call costs a load and a branch.
- Behind each thread's cache, a function whose arguments and result are numbers (Int, Float, Bool,
  Byte) has a second level every thread shares, in a program that runs threads: a value one thread
  computed is found there by the others instead of computed again in each thread (four times the
  entries, at least 4,096, never removed; found values count as hits). A loop on threads over 400,000
  keys of which 20,000 differ: 0.27 s and 2.4 cpu-s with each thread's cache alone, 0.05 s and 0.28
  cpu-s with the shared level.
- A call deep in its stack (past its first 64th) skips the cache, so a recursion that fits without
  it fits with it, but for at most that 64th (where the cache's frames are bigger).
- `--memo-force f,g:256:1000` caches named functions whatever a profile says (entries, and the hits
  in 65,536 lookups below which the cache turns off; 0: never), for tests; `VU_MEMO_DEBUG=1` says
  when a cache turns off.

### Pure calls computed once, at compile time, or once a statement

```
fn fib(n: Int) -> Int:
  if n < 2: return n
  return fib(n - 1) + fib(n - 2)

print(fib(80))                                   # 23416728348467685 in the C: nothing runs
if dist(a, b) > lo and dist(a, b) < hi: ...      # dist(a, b) made once
```

- A pure function (as for memoization, aborting allowed) with a loop or a call in it, called with
  constant arguments (literals, consts), gives the same value every time: in an optimized build its
  first call's value is kept, at the call, and later calls get a copy (a value over 1 MB is never
  kept).
- When those arguments are Int, Bool and Float literals (or consts of an Int literal) and the
  function takes and returns Int, Bool or Float, the compiler runs it: the value itself goes into the
  C. It runs only what it can run exactly as the program would: such locals, literals and consts,
  operators, `float(i)`, `if`, `while`, range loops and calls of such functions, each call's value
  kept as it goes (so `fib(80)` is 80 calls). Float math is strict IEEE in the program and in the
  compiler alike, and a Float result goes into the C as the shortest text that reads back as it
  (`-0.0` and subnormals included). Anything else (a Str, a list, a method such as `x.sqrt()`, a
  field, another function), an overflow, a division by zero, a shift out of range, an infinite or NaN
  result, recursion deeper than 160 or more than 2 million steps (16 million in all a program), and
  the call is left to run, where a panic stays a panic at its line.
  `VU_COMPTIME=off` turns it off; `VU_COMPTIME_REPORT=1` prints each call's value or why it wasn't run.
- A pure function of numbers and Bools called twice in one statement with the same local names and
  literals as arguments (`f(x) > 0 and f(x) < 9`) is called once: whichever call runs first fills a
  slot, the others read it, even when the first is on a branch not taken. Only where nothing in the
  statement can change those locals (no `&` argument, closure or `spawn`).

## Python: vu speedup

`vu speedup FILE.py:FUNC` ports a slow Python function to Vu, checks the port against the
original, and swaps it in:

```
vu speedup suggest.py:close_matches --port close_matches.vu   # a port you or an agent wrote
vu speedup suggest.py:close_matches                           # a model writes it (ANTHROPIC_API_KEY or OPENAI_API_KEY)
vu speedup suggest.py:close_matches --prompt                  # what to give an agent
```

- The function needs type hints of `int`, `float`, `bool`, `str`, `bytes`, `list[T]`,
  `dict[str, T]`, `tuple[T, ...]`, `tuple[T, T]` (any length, one type) and `T | None`, and must be pure (its result from its
  arguments, which it leaves alone; a function that changes them is refused).
- Inputs: thousands generated from the hints (edge cases, Unicode, ints past 64 bits, infinities
  and NaN), plus calls recorded from a script (`--record script.py ARGS`) or listed in a JSON file
  (`--inputs-file`). The port runs on each in a separate process and must give the same answer:
  the same values and types (floats to the last bit), and the same exception class where the
  original raises (the port fails with `"ValueError: message"`; a class of the function's module
  works too).
- The port is a Vu file with a function of the same name and the matching Vu types (`str` is
  `Str`, `list[str]` is `[Str]`, `dict[str, int]` is `{Str: Int}`, `int | None` is `Int?`); the
  prompt gives the exact signature. Without `--port`, a model writes it in a loop that feeds back
  the compiler's errors and the answers that differ (`--attempts`, default 6).
- It's swapped in only when it's faster (1.2x or more on the inputs; `--force` overrides, and
  `--no-apply` only checks): a few lines after the function, which say so. The Vu version runs only
  on what it can take; an int over 64 bits, a string Python can't encode, an argument of another
  type than the hint, a panic, or `fail "vu-speedup: fallback"` (a port handing a call back) run
  the original instead.
- Arguments of `int`, `float`, `bool`, `str`, `bytes` and lists of numbers or strings are passed
  directly (a CPython extension it builds, or ctypes without Python's headers); the others as JSON.
  The library and the extension are in `_vu_MODULE/` beside the module, with the port.
- Needs Python 3 (`PYTHON=path` picks one) and a C compiler. `examples/speedup` has ports of
  `difflib.get_close_matches`, jellyfish's Jaro-Winkler and Damerau-Levenshtein, and GPS-track
  code, with what they measured; `tests/run_speedup.sh` checks them.

## Control flow

```
if cond: ...
elif cond: ...
else: ...
if v = opt: ...          # unwrap an optional (read-only binding)
if var v = opt: ...      # unwrap with write access
if v = opt and v > 0: ...    # conditions after a binding see it
while cond: ...
while v = opt: ...       # unwrap again on every pass; the loop ends at the first nil
for i in 0..n: ...       # 0 to n-1
for i in 1..=n by 2: ... # inclusive, step 2
for i in n..0 by -1: ... # n down to 1 (n..=0: down to 0)
for x in xs: ...         # read each element
for var x in xs: ...     # modify each element
for i, x in xs: ...      # each element and its index (0, 1, ...); for i, var x too
par for i in 0..n: ...   # iterations run in parallel, on every core (OMP_NUM_THREADS or VU_THREADS: fewer) (see rule 6)
unordered for i in 0..n: s += x(i)   # its sums may be split and reassociated, its chunks run on threads (Unordered sums, below)
break / continue / return
```

A step's sign is part of how it's written, so a loop's direction is known when it's compiled: `by
k` counts up and `k` must be positive when the loop starts, `by -k` counts down (`i = a, a - k, ...`
while `i > b`, or `i >= b` for `..=`) and `k` must be positive too. Anything else is a panic ("loop
step must be positive, got -1"), and a literal 0 an error, so no step loops forever; to count down by
a step held in a variable, write `by -k`. A loop counting down is compiled as written (its indexes are
all checked) and can't be a `par` loop.

`for i, x in xs` works on lists, slices (`xs[a..b]`: `i` counts from 0, as Python's `enumerate`),
and the pieces of `s.split()`, `s.chars()` and `s.codes()`; on a map the same form gives keys and
values. The index is a read-only `Int`, and the loop is the index loop `for i in 0..xs.len` with the
element borrowed as in `for x in xs` (the list can't change while it runs). A `Str` isn't looped over
directly: `for i in 0..s.len` with `s[i]` gives its bytes.

`a if c else b` is a value: `a` when `c` is true, else `b`, and only the one chosen is computed
(`xs[0] if xs.len > 0 else -1` is safe). It works anywhere a value does (`let`, arguments,
interpolations, conditions), binds looser than `or`, and chains: `"neg" if n < 0 else "zero" if n
== 0 else "pos"`. Its two values have one type, except that `nil` and a `T` make a `T?` and an Int
literal beside a Float is a Float. A move in one value is a move on that path only, as in an if
statement. A `?` can't be inside it, and an `else` fallback before its `if` needs parentheses:
`(f(x) else 0) if c else 1`.

**Bindings in conditions.** `if v = opt and cond:` (and `elif`) tests `cond` with `v` bound; the
else runs when opt is nil or cond is false. More bindings may follow, `if a = f() and b = g(a):`,
but then not an elif or else (it would be the else of the later bindings too: nest the ifs). `or`
can't follow a binding, and a `?` can't be in a condition after one (it would run before the
binding is made). What the condition
moves is moved on some paths only. `while v = opt:` (and `while var v`, with the same `and` forms)
is `while true:` / `if v = opt: ...` / `else: break`: opt is evaluated again on every pass, `break`
and `continue` work as in any loop, and `v` borrows as in an `if`: a place it binds can't change in
the body (`while x = s.next` freezes `s`), while a call's value is the pass's own, so
`while x = pop_front(&q):` may change `q`. A `?` in it runs on every pass.

**Optional chaining.** `x?.name` reads a field of an optional `x: T?`: the field's value as an
optional, nil when x is nil. A field that is already optional isn't wrapped again, so chains work:
`p.boss?.address?.city`. `x?.m(args)` calls a method the same way (its arguments run only when x
isn't nil). With `else`: `p.q?.n else 0`.

```
let n = user.boss?.age            # Int?
let city = user.boss?.home?.city else "?"
cart?.push(item)                  # a method that changes its receiver binds x for writing, as if var
```

- What it gives follows a field read: plain data and `Str` are copied; a list or struct field is a
  read-only view into x (x can't change while it lives; one of a call's value can't be taken: store
  it first). Nothing can be assigned or pushed through it: unwrap with `if var v = x:`.
- The `.` after it applies to the optional: `x?.items.len` is an error, `x?.items?.len` an `Int?`.
- A method that can fail can't be called through `?.`.
- `?.` is one token, and after a call that can fail it keeps the meaning it had: `f()?.name` passes
  f's error on, then reads the field (the type tells the two apart: a call that can fail, or an
  optional). `f()??.name`, for a call that can fail returning an optional, does both.

Operators: `+ - * / %` (Int `/` truncates), `<< >> & | ^` (Int and Byte), `== != < > <= >=`,
`and or not` (`and` and `or` stop as soon as the answer is known, so `i < xs.len and xs[i] > 0` is
safe), and `+` to join strings. Arithmetic stops the program on overflow; for hashes, checksums and
random number generators, `+% -% *%` wrap around at 64 bits instead (and `+%= -%= *%=`), and `>>>`
shifts right filling with zeros (`>>` keeps the sign). A shift by less than 0 or more than 63 stops
the program. A Byte literal holds one character, any character: `'{'` is a brace, not an interpolation.
Int literals can be hex (`0xFF`). `[v] * n` makes a list of n copies of plain values.
Float math is strict IEEE: never fused, so results are identical on every machine. To fuse,
ask for it: `fma(a, b, c)` is `a * b + c` rounded once (one instruction on most CPUs, and the same
result on every machine).
Comparisons can't be chained.

### Comprehensions

```
let ys = [x * 2 for x in xs]                  # a list built by a loop
let big = [p.name for p in people if p.age > 30]
let sq = [i * i for i in 0..n by 2]           # ranges as in for: .., ..=, by
let kv = ["{k}={v}" for k, v in m]            # a map's keys and values
let pairs = [x * 10 + y for x in 0..3 for y in 0..x if y > 0]   # clauses nest left to right
let lens = {w: w.len for w in words}          # a map comprehension
```

A comprehension is the loop you would write, run just before the statement that holds it:
`[e for x in xs if c]` is `var ys: [T] = []` then `for x in xs: if c: ys.push(e)`, and its value is
`ys`, moved to where it's used (`{k: v for ...}` assigns `m[k] = v`; a key seen again keeps the last
value). So everything a loop does applies: it goes through what `for` goes through (lists, slices,
maps, ranges, `s.chars()` and `s.split(sep)`), it borrows the list as `for x in xs`
does (an element that would move `x` out of a list of lists, or change the list, is refused as in
the loop), its counters follow the loop's naming rules (no shadowing a local) and are gone after it,
a `?` in it fails the function at the first failing pass, and it is a parallel map or filter (below)
whenever the loop would be one, with room reserved before pushing where the loop gets that. `T` is
the type of `e` (of `k` and `v`); a `let` with a type, or a `return` from a function whose result is
a list or map, gives it instead (`let fs: [Float] = [1 for x in xs]`). An element whose type can't be
told (`nil`, `[]`) needs that annotation; one with no value (a call returning nothing) is an error.

`let ys = [e for x in xs]` (or `var`, with a list type or none) is those two statements with `ys`
itself the list its loop fills, so it compiles to what the loop written out by hand compiles to
(given the same type: with none written, the list's type is found from `e`). A `ys` declared with
`let` can't be changed once its loop is done.

Since it runs before its statement, a comprehension can't be where the statement might not compute
it: on the right of `and`/`or`, in an `if` expression's value, an `else` fallback, an `elif` or `while`
condition, a constant or a default; and one that calls functions can't come after a call in the same
expression (`f(g(), [h(x) for x in xs])` would run `h` before `g`). Name it on a line of its own there.

There is no `xs.map(f)` or `xs.filter(f)`: a comprehension says the same, and as the loop it is, its
element is computed inline and the loop can run on the pool, where a function taking `f` calls a
function value on each pass and stays in order. A generic function written in Vu still works as a
method, with known closures called directly: `fn map[T, U](xs: [T], f: fn(T) -> U) -> [U]`.

### Unordered sums

A Float sum in order is one long chain of additions, each waiting for the last. To let the CPU
run several at once, ask for it:

```
var s = 0.0
unordered for i in 0..xs.len:
  s += xs[i] * ys[i]
```

`unordered for i in a..b:` runs its passes as a `for` does (in order, or on threads when nothing
could tell: below); only its sums change. A sum is a variable from outside the loop that the body
changes only with `+=` or `-=` (Float or Int; any number of them, in branches or inner loops too;
`s = s + e` and `s = s - e` are those).
The passes are cut into chunks of 4096 (the last one shorter), and in each chunk each sum is split
into 8 partial sums: pass t of the chunk (counting from 0) adds into partial t mod 8, partial 0 of
chunk 0 starting at the sum's value and every other partial at -0.0; after the chunk's last full block of 8 passes the partials are combined as
`((p0 + p4) + (p2 + p6)) + ((p1 + p5) + (p3 + p7))`, and the chunk's last (its length mod 8) passes
add to that in order. The chunks' results are then added in a tree: adjacent pairs, level by level
(c0 + c1, c2 + c3, ...), an odd one out moving up a level as it is, until one is left. A loop of at
most 4096 passes is one chunk, its result the 8 partials'. That order depends only on the number of
passes, so the result is the same on every run, thread count and machine (the same IEEE operations;
Vu still never fuses them). It can differ from the plain loop's in the last bits, and its error is
bounded the usual way: at most gamma(min(n, 4096)/8 + 11 + ceil(log2(chunks))) * sum |x| for n
passes (gamma(d) = d u / (1 - d u), u = 2^-53), against gamma(n) in order. Split sums are often but
not always closer to the exact sum. Rules:

- The body may not read a sum, or change it other than by `+=` and `-=` (`t = s * 0.5` is an error),
  and it may not leave early: no `break`, `continue`, `return`, `?` or `fail`, no closures.
- The range is a plain `a..b` (no `..=` or `by`), and its length must fit in an Int.
- Signed zeros, infinities and NaN come out as in order (a sum is -0.0 only when every term and its
  start are; inf + -inf is NaN either way), except an overflow: finite terms can reach infinity in
  one order and not the other (MAX, MAX, -MAX, -MAX is inf in order and 0 split).
- An Int sum is exact either way, but whether an overflow stops the program can differ: a partial,
  or an add in the chunks' tree, can overflow where the running sum wouldn't (and the other way
  round). Every add is checked.
- Inside `par for`, each pass's unordered sum is its own, so threads change nothing.

The C compiler may then keep the 8 partials in registers or SIMD lanes: a sum of 100,000 Floats
ran 7.9 times as fast as Rust's `iter().sum()`, which must keep the order (CHANGELOG.md, "Unordered
sums"). `*=`, `min` and `max` reductions and `unordered for x in xs` are not in this version.

**On threads, without `par`.** When nothing a pass does can be seen by another, an unordered loop's
chunks run on Vu's thread pool (the one `par for` uses; loops started at the same time, in several tasks,
share its threads) by themselves, with the same result: the
chunks and their tree are the same however many threads run them. The compiler decides from the
body, which must:

- change only variables it declares, and its sums (no `last = i`, `xs[i] = v`, `log.push(x)`,
  `t.add(1)` on a `var` receiver from outside, or `&x` of an outside variable to a `var` parameter);
- call only built-ins without effects, `eprint` and `exit` (not `print`, `write`, `args`, `arg`,
  `random_bytes`, `chan`, `share`, `memo`, `shared_map`) and functions `vu check --pure` finds pure,
  pure but may panic, `exit` or `eprint`, or deterministic but writing a `var` parameter (it's handed
  one of the body's own); not a function value;
- name no handle (`Fs`, `Os`, `Net`, `Chan`, a `SharedMap`, ...) and not write a `Shared` (`.unique`).

Otherwise the chunks run in order on the loop's thread. They do too inside a `par for` (its threads
are the pool's: only a nested `par for` shares its chunks out, rule 6), while as many tasks run as the pool has threads (every core already has work), in an exported function (a panic must
return to its caller), in an OpenMP build, and when the loop in order computes a pure call once
(for the whole loop, or once a pass for a call in a nested loop) that the chunks would each make on
every pass. `vu check --checks` says which loops can run on
threads, and for the others why not.

Only when it pays: the first two chunks run on the loop's own thread, the second timed, and the pool
is woken only if the others would take more than 0.2 ms at that rate; so a loop of at most 4096 passes, or
a one-term sum of a million (0.13 ms on an M1 Max), never wakes a thread (CHANGELOG.md, "Parallel unordered
loops", has the measurements). A panic in a chunk on the pool is caught on its thread; the loop
waits for the chunks before the first one that failed (not for later ones, which a loop in order
never reaches, so a later pass that would run forever doesn't hold it up) and runs that one again on
its own thread, where it panics with the message and backtrace the loop in order gives. A pass whose
recursion overflows a pool thread's stack (256 MB, as `main`'s) is handled the same way, and so is
an `exit` or an `eprint` reached in a chunk on the pool: the chunk stops there, before the message
is written, and runs again in order on the loop's thread, where it takes effect. So the first exit
in order wins, an earlier pass's panic comes before a later pass's exit, and messages to stderr
come in order. A chunk that only wrote a message then finishes, and the chunks after it run in order
on the loop's thread (a loop that warns on many passes runs about as in order). Not
handled: a pass that overflows the stack of the loop's own thread, while it runs a chunk on the pool,
reports the stack overflow even when an earlier pass would have panicked; and what a failed chunk
had allocated isn't freed (the program is stopping; after a chunk stopped by `eprint` it goes on,
and it then ends without the leak check).

### Parallel maps and filters

A plain `for` loop that builds lists (a comprehension too: it is such a loop) runs on the thread pool
by itself when nothing could tell, with the same lists, in the same order, as in order:

```
for x in xs: out.push(f(x))           # a map
for i in 0..n: out.push(g(i))         # a map of a range
for x in xs:
  if p(x): out.push(x)                # a filter
for r in rows:
  if ok(r): good.push(r.id)           # a partition: several outputs, each in order
  else: bad.push(r.id)
```

The loop is `for i in a..b` or `for x in xs` over a list (not `for var`). A range end or a list that
isn't a name, a number or fields of one is computed once before the loop, as the loop computes it
anyway (one with a `?` or an `else` in it keeps the loop in order). Its outputs are lists
from outside that it pushes onto in statements (`out.push(v)`) and names nowhere else; its body
follows the rules for an unordered loop on threads (above: it changes only its own variables, calls
only pure functions and built-ins without effects, names no handle) and has no `break`,
`return`, `?`, `fail` or closure (a `continue` is fine), and no pure call computed once for the loop (as for an unordered
loop, above). And a pass must do some work: call a function or a method (other
than its pushes and `min`, `max`, `abs`, `float`, `int`, `byte`, `ord`, `chr`, `sqrt`, `fma`), hold a
loop, or build a string (an interpolation, or `+` with a literal). A pass of a few operations
(`out.push(x * 3 + 1)`) is bound by memory, so threads don't pay, and a program whose loops are all
like that keeps its Vu code on one thread (where the runtime's per-thread state can be plain statics,
faster on macOS). The passes are cut into chunks of 4096, as an unordered loop's:
a loop of at most 4096 passes runs as written. Otherwise each chunk pushes onto lists of its own,
which are then moved onto the outputs in chunk order: chunk 0 runs first, on the loop's thread,
timed; if the others would take more than 0.2 ms at its rate (and the program has more than one
thread, isn't in a `par` loop's chunk, an exported function or an OpenMP build), they run on the
pool, else in order on the loop's thread. Either way each output gets the same elements in the same order. A
panic stops the program with the first failing pass's message, as an unordered loop's chunks do,
and the same limits apply (a stack overflow of the loop's own thread while the pool runs, what a
failed chunk allocated). `vu check --checks` says which loops run on threads and, for a loop that
pushes onto a list from outside but stays in order, why. A debug build (`--debug`, `vu run` without
`--release`) keeps every such loop as written, as it does the loops of the next section and
parallel recursion: its C compiles faster. Not in this version: a loop whose
outputs are fields (`s.items.push(x)`), `for i in a..=b` and `by`, and loops in a
program whose lists of structs are kept as a list per field, where that rewrite changes the loop.

### Automatic operations on lists

```
var sum = 0
let rows = from_json(text, [Reading])?
for row in rows: sum += row.value
```

When nothing else reads the list, Vu can sum an Int field while decoding.
The zero initializer can also go between the decode and the loop. A fresh
map there can collect sums by a Str field in first-seen order.

```
let events = from_json(text, [Event])?
var totals: {Str: Int} = {}
for e in events:
  totals[e.service] = totals.get(e.service, 0) + e.bytes
```

The streaming path handles records of up to eight Int and Str fields in
declaration order, including JSON whitespace. A scalar sum can also read
a list of Int. Escapes in unused string values are checked. Other shapes,
escaped grouping keys and overflow fall back to the ordinary decoder and
loop. The entire input is checked before any addition can report overflow.

```
rows.sort(key: fn(r) => -r.score)
var k = 100
if rows.len < k: k = rows.len
for i in 0..k: print("{rows[i].score}")
```

If a local list is only read through a small prefix after a numeric sort,
Vu can keep just the leading entries in sorted order. Equal keys retain
their original order. Reading the suffix or passing the list on can
require the full sort. A loop that groups or counts distinct Int keys
in a fresh map can use a temporary array when the keys are clustered.
Map iteration still follows first insertion order.

When a loop fills a fresh list of numeric records and only a small
sorted prefix is needed, the compiler can keep just the best rows as
they arrive. A loop that only groups the rows can update the groups
directly. When many Int keys lie in a small range, Vu can pack running
sums into two bytes each. If later code only reads the number of groups
and iterates over them, the sums can stay packed. For widely spaced keys,
Vu can keep a signed 48-bit key and a small sum in one word. Reads still
return ordinary Int values in first insertion order. An outlier, a long
probe or a full table switches to the ordinary map before processing that
row. Changing the map or passing it on requires ordinary entries.
Vu can fetch upcoming sparse buckets in advance. On Linux it can also
ask for large pages for the biggest temporary tables.
If a set of Int keys is only counted, Vu can use a bitmap
and count sparse keys in separate partitions. The producer still runs
once, in order. Checked sums still report overflow after the producer
has finished. Reading other rows, asking for the original list length,
or observing the map's entries can require more storage.

Ordinary loops can also use a SIMD shuffle for a 16-byte lookup table,
share string map entry indices across repeated grouping passes, build a
temporary adjacency list in a single edge buffer for a final read-only walk,
or compute four independent Float row products together. Each row keeps
its original addition order. Vu checks sizes, keys and bounds as needed
before using these paths. See `bench/automatic/rows.vu` for examples.
Both `vu build` and `vu run` consider them. Use `vu build --explain` to
see what the compiler recognized. A runtime guard may still choose the
original loop.

```
for user in users:
  for order in orders:
    if order.uid == user.id: total += order.cost
```

For repeated scans like this one, Vu can index an Int field and visit every
matching row in its original order. A mutable search key keeps the ordinary scan.
Two Int fields can share a composite index, as in
`if order.uid == user.id and order.year == year: total += order.cost`.
Both search values must be immutable names or simple field reads. A loop ending
the match with `break` or `return` still finds the first exact match. The index
is built only after repeated scans and costs space proportional to the list.
A miss in an inclusive range ending at `orders.len` still raises a bounds error.

A loop such as `for word in words(text)` can stream a helper's result when its
only statement returns `s.split()`, `s.split("::")`, `s.chars()` or `s.codes()`
on a borrowed string parameter. The separator must be a nonempty literal when
present. Early exits then skip creating the remaining pieces.

On a native Linux build with a supported accelerator, Vu may try an
independent wrapping integer loop on the GPU. The compiler times its own
fixed test, including transfers, before enabling this path. Small lists
and machines without a usable device keep the CPU loop. See
`bench/next/README.md` for the conditions.

### Parallel loops by themselves

Four more kinds of plain loop run on the pool by themselves, with the result, and any panic, `exit`
or `eprint` (handled as a panic, above), exactly as in order:

```
for i in 0..n: out[i] = f(i)          # writes elements at its counter
for i in 0..n: grid[i][j] = g(i, j)   # (also out[i].x = v, and only on some passes: if p(i): out[i] = 1)
for i in 0..n: hits[i] += f(i)        # reads what it writes (lists of plain elements)
for var p in ps: p.x += p.vx * dt     # the same, as for i in 0..ps.len with ps[i]
for x in xs: total += cost(x)         # an Int sum or count (s += e, s -= e)
for i in 0..n: best = max(best, score(i))   # an Int min or max
for x in xs:                          # a search: one if that ends in break or return
  if matches(x, q): return x
for i in 0..n: h = (h * 31 + f(i)) % m      # a pipeline: any loop, f(i) computed first for every i
```

**Element loops.** The loop is `for i in a..b` (the ends as for a parallel map) or `for var x in xs`
(`xs` a variable). Its outputs are lists from outside that it uses only at exactly its counter
(`out[i]` written, `out[i] += e`, `out[i]` read, `out[i].f`, `out[i][j]`; `out.len` too), never
pushes onto, and its body follows a parallel map's rules otherwise (it changes nothing else from
outside, calls only pure functions, does some work a pass, has no `break` or `return`). Passes that
only write run on the pool as they are: when one fails, the first failing chunk in order runs again,
writing what it wrote before, and stops the program with the first failing pass's message. A loop
that reads its outputs' elements needs their elements plain (numbers, Bools, plain structs): each list
is copied aside first, and when any chunk panics the lists are put back and the loop runs again as
written, from its start, so it stops as it would in order.

**Int sums, counts, mins and maxes.** A loop (`for i in a..b`, or `for x in xs` over a list) whose
only effect outside its own variables is `s += e`, `s -= e`, `m = max(m, e)` or `m = min(m, e)` on
Int variables from outside, which it reads nowhere else. Each chunk keeps its own sums and the sum of
the absolute values it added; the sums are added on only if `|s|` plus those absolute sums fits in an
Int, since then no order of the adds can overflow. Otherwise, or when a chunk panics, the loop runs
again as written from its start (its body is pure, so the first run did nothing anyone could see).
Float sums keep their order: write `unordered for` to let them be split.

**Searches.** A loop (`for i in a..b`, or `for x in xs` over a list) whose body, otherwise as a
parallel map's, has one `if COND:` at its top (no `elif`, `else` or binding) whose block ends in
`break` or `return`. Its chunks look for their first pass with `COND` true, each stopping as soon as
an earlier chunk has found one; then the loop as written runs from the first pass found, so the if's
block, which may change anything, runs exactly as in order. Not a search that calls the function it's
in (its first hit's pass would run twice at every level); searches and sums inside another search's
chunks, or inside the pass it runs again, run as written. When a chunk panics the loop runs as
written from its start, so a panic before the first hit stops the program as in order and one after
it never happens.

A chunk the loop in order would never reach (after a failing pass) may already be running on another
thread when the failure is seen. For sums, counts, mins, maxes and searches, once such a chunk has
held the loop up for 10 ms, a free thread runs the chunks up to the failing one again, in order (a
sum's chunks from the sum so far), so a panic or `exit` there stops the program as in order even if
that later pass never ends. What doesn't stop the program there (a search's hit before the failure,
an `eprint`), and a failure in a pipeline or in an element loop that reads what it writes, still wait
for the later pass to end: one that never ends holds the loop up where the loop in order goes on.

**Pipelines.** Any other loop (`for i in a..b`, or `for x in xs` over a list, with no `break`,
`return` or `try`) whose statements, before any one with a `continue` in it, make a call of a pure
function on every pass, with arguments that mention the loop's variable and nothing the loop changes
(the built-in methods that only read, such as `s.lower()` or `m.get(k, 0)`, change nothing):
in a statement, an if's condition or a match's subject (not after `and`/`or`, not in an if
expression). The calls are made first, for every pass, in chunks; then the loop runs in order, as
written, with each pass's result in place of its call. So a fold (`h = h * 31 + f(i)`), a Float sum,
or a loop that prints or pushes gets its calls on the pool and keeps the rest in order. When a chunk
panics, the loop runs as written from its start, and it stops as it would. A call that takes less
than 15 ns a pass stays in the loop, since storing its results and reading them back costs about as
much as running them on other threads saves.

Only when it pays, as for a parallel map: the first chunk runs timed, and the others go to the pool if
they would take more than 0.2 ms at its rate. A loop keeps what it gets on one thread instead when it
reads a list kept narrow (other than in runs, which it reads at the one width the list has when the
loop starts) or as bits, when its nest is tiled or reordered, when it searches a list
through an index, or when its lookups in an Int-key map are fetched ahead. `vu check --checks` says
which loops run on threads. `VU_PARMAP=off` at build time turns these, and parallel maps, off.

A loop over the pieces of a split (`for line in text.split("\n")`, or a list split just before it and
only looped over) takes the pieces 65,536 at a time, each batch's loop on the pool, instead of making
the list of all of them first, so its memory stays near a run on one thread.

A loop of 200,000 calls to a 200-step function writing `out[i]` took 0.02 s instead of 0.15 s on a
10-core M1 Max, and an Int sum of 300,000 such calls 0.06 s instead of 0.46 s. A search through
400,000 passes of a 200-step function found its hit at pass 320,000 in 0.030 s instead of 0.266 s
(at pass 30,000: 0.006 s instead of 0.023 s; at pass 1,000, in the first chunk: 1.0 ms instead of
0.8 ms). A fold `h = (h * 31 + f(i)) % m` over 300,000 calls of a 150-step function took 0.028 s
instead of 0.22 s, and a Float sum of the same number of calls 0.030 s instead of 0.215 s, the same
bits as in order.

### Parallel recursion

A pure function that sums over a tree's two links runs the second call on another thread while the
first runs, by itself:

```
fn work(t: Node, seed: Int) -> Int:
  var n = cost(t.v, seed)
  if l = t.left: n += work(l, seed)
  if r = t.right: n += work(r, seed)
  return n
```

The compiler looks for two statements in a row of the form `if x = t.link: n += f(x, a...)` (no
`else`, nothing else in the block, the same `n`) in a function `f(t, a...) -> Int` that can't fail
and that `vu check --pure` finds pure (or pure but may panic), whose first parameter `t` is a
borrowed struct whose links are fields of its own type, optional (`left: Node?`), and whose other
parameters (at most 6) are Int, Float or Bool. The second call's arguments are worked out before the
first call: each must be a name (not `n`, the binding or `t`), a literal, `not` of a Bool, or Float
arithmetic, none of which can panic. The tree can't change while `t` is borrowed, and a tree is owned,
so the calls reach separate nodes: the result is the same as in order. Panics come out as in order
too: a call on another thread that panics is caught there, and run again on the caller's thread when
the calls in order would reach it; it panics there with the same message. A panic in the first call
comes first, as it would in order. A thread waiting for a call helps only with the calls queued under
it, and a call later in order than a failed one, still running, doesn't hold up the panic: after
10 ms the failed call (or the outermost call still waited for whose caller isn't itself a queued call)
runs again in order on the thread that caught the failure.

A function whose parameters (at most 7) are all Int, Float or Bool, with no tree, does the same for two
statements in a row `n += f(a...)`:

```
fn count(lo: Int, hi: Int) -> Int:
  if hi - lo <= 16: return leaves(lo, hi)
  let mid = lo + (hi - lo) / 2
  var n = 0
  n += count(lo, mid)
  n += count(mid, hi)
  return n
```

f is pure, so the calls can't see each other. The second call's arguments follow the same rule, and
may also be `name + k` or `name - k` for an Int (`k` a literal): worked out before the first call, an
overflow there keeps the call from going to another thread, and it panics in its place as in order.
Two lets in a row do the same (`let a = f(lo, mid)` then `let b = f(mid, hi)`, with `var` or a
type too), when the second call's arguments don't read `a`. So does a return or let in f that first computes two calls of f combined (`return f(x) + f(y)`,
`let v = max(f(x), f(y)) + 1`, `return f(x) * 7 + f(y)`, `return f(x) + 1 + f(y)`): an optimized build
writes it as two lets and the rest, with what the first side computes after its call (`* 7`, `+ 1`)
between them, so everything is still computed in the order written. f may return a Float as well as an Int:
the results are added in the same order, so the sum has the same bits (adaptive Simpson to depth 17:
0.046 s instead of 0.248 s). Parameters may also be lists that f only
reads, passed down by name (`fn sum(xs: [Int], lo: Int, hi: Int)`): the list can't change while f
borrows it, so both threads read the same list. Such a function's lists are passed as lists, not kept
narrow. Summing a 40-step function over a million-element list in halves took 0.022 s instead of
0.135 s.

f may also return a list, when the two calls are two lets (`let a = msort(xs, lo, mid)`,
`let b = msort(xs, mid, hi)`, then `return merge(a, b)`): the second list is built on another thread
and moved back. Merge sort of two million Ints: 0.07 s instead of 0.17 s. Read-only parameters may be maps, structs,
enums and Strs as well as lists; the second call reads them through the caller's.

Only when it pays: the calls run on Vu's pool (the one `par for` uses) only while a call at that place
takes more than 0.3 ms. One call in 64 runs in order, timed, and turns the place on; a call that then
took less turns it off. The calls under a timed one keep the place, and one in 64 of them looks at the
clock: past 0.3 ms the place turns on there, so a single long call forks from then on instead of
running to its end in order. Below the first 7 levels of forks, and whenever the place isn't forking, the
calls go to a copy of `f` without the check, so a call that doesn't fork costs about what it did
without this. Not in debug builds, `--lib`, `--wasm` and OpenMP builds, programs that `spawn`, or
inside `par for` or a parallel loop's chunk. `VU_FJ=0` at build time turns it off.

A depth-21 tree's 16 subtrees (with 200 steps of work a node) took 0.62 s instead of 4.09 s on a
10-core M1 Max; 3 million calls on a 7-node tree took the same 0.05 s (7% more instructions:
CHANGELOG.md, "Parallel recursion"). Without a tree, a range of a million leaves split in halves took
0.042 s instead of 0.336 s, and Fibonacci of 40 (`n += fib(k - 1)`, `n += fib(k - 2)`) 0.056 s instead of
0.402 s, each a single call.


## Scans kept between calls

```
fn overdue(b: Book) -> Int:          # called again and again
  var n = 0
  for o in b.orders:
    if o.state == 1 and o.day < 2: n += 1
  return n

fn pay(var b: Book, i: Int):         # somewhere else
  b.orders[i].state = 2
```

An optimized build remembers what a loop over the whole of a list **in a struct's field** found, a
block of 64 elements at a time, and the next time computes only the blocks something was stored into
since. Nothing is written for it and nothing about the results changes: the order, the panics and the
line they stop at are the plain loop's. The loop and the stores may be in different functions.

The loop is `for x in s.items` or `for i in a..s.items.len` with one statement, one of:

- `if TEST: ...`, with any body (it goes only over blocks where some element passes);
- `n += VALUE`, with or without a test, for Ints;
- `m = max(m, VALUE)` or `min`, or `if VALUE > m: m = VALUE` (and `at = i`), for Ints.

TEST and VALUE read the element and its plain fields, the counter, literals, and at most three Int,
Bool or Byte variables; a variable with another value than the last time starts over. A function that is
given the list (`fn find(rows: [Row], name: Str)`, called `find(b.rows, name)`) counts too. Not kept: a loop
over a list in a local variable, a Float sum, a test that calls a function
(but see the next paragraph), a struct used in JSON or given to C code, a field a generic function
names.

**Searches by key.** A search whose key is another each time skips the blocks that can't hold the key:

```
fn find(b: Book, name: Str) -> Int:
  for i, r in b.rows:
    if r.name == name: return i
  return -1
```

It is a loop as above, or with a counter (`for i, r in ...`), whose test compares an Int or Str of the
element with a variable, or a field of a struct in one, by `==`. After an `and` the test may say
anything, a call too. The answer is the loop's own: the first match is still the first. `x in s.names`, where `names` is a list of
Str (or, from 2,048 elements, of Int) in a struct, is such a search as well. A sum over one key's elements
(`if l.order == order: t += l.amount`) keeps the sum while the key stays the same, and searches by
key when it is another each time. Lists of 256
elements or more, 2 to 4 bytes an element and at least 8 KB; `VU_KEEP_KEYS=off` turns only these off. For a key you
look up all the time a map is still faster: this is for the loop that is there anyway.

It turns itself on where a list of 2,048 elements or more is scanned repeatedly, and off, for longer
each time, where more than a quarter of the blocks changed. It takes an eighth of a byte an element for
a sum, less for a test. `vu build --report` lists the loops; `VU_KEEP=off` at build time turns it off.

## Built-ins

`print(s)` prints a string and a newline; `print("x = {x}, e = {e:.9}")` interpolates.
Format specs follow Python: `{n:8}` width (at most 1000), `{e:.9}` decimals (at most 100),
`{b:02x}` zero-padded hex, `{e:.3e}` scientific notation (`1.235e+05`; 6 decimals without `.N`,
for a Float or an Int). A Float without a precision prints as the shortest text that
reads back as exactly the same number (`0.1`, `1e+21`, `0.30000000000000004`).
Alignment and fill come before the width, as in Python: `{name:<12}` (left), `{n:>8}` (right),
`{title:*^30}` (centered, filled with `*`, the odd one after), for a Str, a number or a Bool; a Str
is left-aligned by default and a number right-aligned, `{s:.10}` keeps a Str's first 10
characters, and `{n:<05}` or `{s:05}` fills with zeros. The fill is one ASCII character other than
`{` and `}`. Widths count characters as `char_count()` does (code points, not display columns: `中`
counts 1). The width is a literal; for a width held in a variable, `s.ljust(w)`, `s.rjust(w)` and
`s.center(w)` (below).
`write(x)` outputs a Str or `[Byte]` exactly as is; `eprint(s)` prints a Str and a newline
to standard error. `exit(code)` ends the program at once with that exit code, flushing
output first; like `panic`, it never returns, so a function may end with it. `args()`
returns all command-line arguments as a `[Str]` (index 0 is the program).
`swap(&a, &b)` exchanges two values of the same type. Also: `panic("...")`, `sqrt`, `fma`, `abs`,
`min`, `max` (of two or more numbers, or of a list), `float`, `int`, `byte`, `str`, `bytes`.
A NaN always prints as `nan`, as in Python.

`copy(x)` is a deep copy of any value: lists, maps, sets, optionals, structs, tuples and enums are
copied all the way down, so changing the copy never changes `x` (Python's `copy.deepcopy`). `x` is
only read, never moved or frozen, so `xs.push(copy(xs[0]))` and `d.kids.push(copy(d))` work.

```
var plan = copy(base)                   # base unchanged by what follows
plan.steps.push("deploy")
let snapshot = copy(state.items)        # a field, an element, a view: any value
```

Values that hold something that can't be copied are rejected, naming the path to it as `==` does:
a function value, a channel, a `SharedMap`, an interface value, a capability or a C handle
(`can't copy Job values: Job.done is a function value (fn(Int)), which can't be copied`). A `Shared`
value is copied as another handle to the same value when what it holds could be copied itself, and
refused otherwise, with the path through it (`S.t.value.ids is a SharedMap[Str, Int]`; see Shared
values). Plain
values (numbers, plain-data structs) are the value itself, and a call's result is used as it is
(nobody else has it). Each type copied gets one C function, so recursive types work (a linked list
of 3,000,000 nodes copies; one of 30,000,000 stops with "stack overflow"), and the copy costs no
more than the loop you'd write: 15% fewer instructions than copying 2,000 structs of a Str and a
`[Int]` by hand. A function of your own named `copy` (or a module's) is called instead of the
built-in, so `copy` isn't reserved.

A Float has the C math library's functions as methods: `x.sin()`, `cos`, `tan`, `asin`, `acos`,
`atan`, `sinh`, `cosh`, `tanh`, `exp`, `expm1`, `log` (natural), `log1p`, `log2`, `log10`,
`floor`, `ceil`, `trunc` (each a Float), and `y.atan2(x)`, `x.pow(y)`, `x.hypot(y)`, `x.fmod(y)`,
`x.copysign(y)`. They call the library's functions without letting the C compiler compute any
itself (it would turn `pow(x, 2.0)` into `x * x`, which differs in the last bit for some x), so
the results are the same bits as Python's `math` functions and float `**` on the same machine,
except `hypot` (Python's `math.hypot` is its own algorithm). Out of their domain they give NaN or
an infinity where Python raises ValueError. `(-2.5).floor()` is `-3.0`; `int(x)` makes an Int.

`arg(i, 10)` reads command-line
argument i as an Int and `arg(i, "default")` as a Str, falling back to the default when it's
missing.

`float(s)` and `int(s)` on a Str read a number from text and can fail, so they're handled
with `?`, `else` or `match`: `let n = int(s) else 0`. The whole string must be the number
(no spaces, no hex, no `inf`/`nan`), and `float(s)` rounds correctly.

The common Python helpers, with Python's names and behavior:

```
let parts = line.strip().split(",")     # s.split(sep); s.split() splits on runs of whitespace
let csv = ", ".join(parts)              # sep.join(items), items a [Str]
if name.startswith("vu_"): ...          # also s.endswith(suffix)
let t = s.strip()                       # also s.lstrip(), s.rstrip(); s.strip("xy") strips those bytes
let col = name.ljust(w)                 # padded to w characters; also s.rjust(w), s.center(w), s.center(w, "*")
let ys = sorted(xs)                     # a sorted copy; sorted(xs, reverse: true)
xs.sort()                               # in place; xs.sort(reverse: true)
xs.sort(by: fn(a, b) => a.n > b.n)     # any element type: by says whether a goes first (stable)
xs.sort(key: .age)                      # by what the function gives for each (Int, Float, Byte, Bool or Str)
xs.swap(i, j)                           # exchange two elements in place
xs.sift_up(i, by: f)                    # heap moves (std heap uses them): xs[i] up while f(it, parent);
xs.sift_down(i, by: f)                  # down below the children f puts before it
let lo = min(xs)                        # min/max of a list, or of two or more numbers: max(a, b, c)
if 3 in xs: ...                         # whether an element == 3 (lists of Int, Float, Byte, Bool, Str)
```

A loop that searches a list it doesn't change (`x in xs`, `for j in 0..xs.len: if xs[j] == x: ...;
break`, or a call of a function that is such a search) builds a hash index of it once the searches
have looked at a few times its length (Int, Float and Str lists), and frees it when the loop ends:
the same answers (the first position, by `==`), without a scan each.

A first-index function like this also works on a constant list of strings.

```
fn position(labels: [Str], label: Str) -> Int:
  for i in 0..labels.len:
    if labels[i] == label: return i
  return -1
```

With a small literal list the compiler can group candidates by byte length.
Duplicate labels still give the first matching index.

For `ids.sort(by: fn(i, j) => before(rows[i], rows[j]))` the compiler can
pack an ordering by several Int fields into a single key when their ranges
fit. The order stays stable, including when `reverse: true`.

Text: strings are bytes, and these read them as UTF-8 characters, with Python's names and results:

```
"straße".upper()          # "STRASSE": Python's full Unicode case mapping (also s.lower())
"aé中😀".char_count()     # 4 (s.len is 10: bytes)
for c in s.chars(): ...    # each character as a Str
s.codes()                  # each character's code point, an [Int]: [97, 233, 20013, 128512]
s.normalize("NFC")          # Unicode normalization: "NFC", "NFD", "NFKC" or "NFKD", as Python's
s.is_alpha()                # and is_digit, is_space, is_alnum, is_upper, is_lower, is_decimal: Python's isalpha()...
ord("é")                   # 233; chr(233) is "é"
s.find("é")                # the byte index of the first "é" (for s[a..b]), or -1
s.find("é", 10)            # the first at or after byte 10 (a negative start counts from the end)
s.rfind("é")               # the byte index of the last "é", or -1 (s.rfind("") is s.len)
s.count("ab")              # how many times, not overlapping
s.replace("a", "b")        # every "a" replaced
if "ab" in s: ...          # whether s contains "ab"
s.is_utf8()                # whether s is valid UTF-8
```

- When only the length is needed, Vu can count characters for
  `s.chars().len` and `s.codes().len` without making a list.
  `s.hex().len` takes twice the byte length. A test like
  `s.count(part) > 0` can stop after the first match. An empty
  pattern always matches, even in an empty string.
- Bytes that aren't UTF-8 are read as Python's `decode(errors="replace")` reads them: each bad
  stretch is one character, U+FFFD in `chars()`, counted once by `char_count()`; `upper()` and
  `lower()` leave them as they are. `ord` of such a string, of `""` or of more than one character
  stops the program, and so does `chr` of a number that isn't a code point (0 to 0x10FFFF, not a
  surrogate).
- `upper()` and `lower()` match Python's, from tables of Unicode 15.1 (Python 3.13), except that
  `lower()` always turns `Σ` into `σ` (Python uses `ς` at the end of a word). `tests/run_text.sh`
  checks every function here against Python on random text.
- `find`, `count` and `replace` with `""` work as in Python: `find` gives 0, `count` one more than
  the number of characters, and `replace` puts the new text between every two characters.

Hashing and encoding, on bytes (a `Str`); no capability needed:

```
sha256(data)                       # the 32-byte digest; sha256(data).hex() for hex text
hmac_sha256(key, data)             # HMAC-SHA256
pbkdf2_sha256(password, salt, n)   # PBKDF2-HMAC-SHA256 with n iterations, 32 bytes
random_bytes(16)                   # from the kernel's generator (for keys and nonces)
b64encode(data)                    # standard base64 with padding
let raw = b64decode(text)?         # fails on text that isn't base64 (like Python's validate=True)
let k = from_hex("00ff")?          # fails on anything but hex digits in pairs; s.hex() makes them
```

`tests/run_crypto.sh` checks each against Python's `hashlib`, `hmac` and `base64`.

- Whitespace means ASCII whitespace (space, tab, newline, carriage return, vertical tab, form
  feed). `strip(chars)` removes bytes, which is the same as Python's characters for ASCII.
- In optimized builds, an immutable `let parts = s.split(",")` followed immediately by its only
  consumer, `for part in parts:`, can stream each piece without allocating a list. This requires
  a simple immutable source and an omitted or nonempty literal separator. The body must not
  reference the original string or list.
- `s.split(sep)` with an empty `sep` stops the program, as Python raises an error.
- **Splitting doesn't copy when it needn't.** `for x in s.split(sep)` (and `s.split()`, `s.chars()`)
  makes no list: each piece is read where it is in `s`. `let parts = s.split(sep)` keeps the pieces
  where they are too, and they become copies of their own before `s` changes or the list is moved;
  `row(line.split(","))` given to a read-only `[Str]` parameter does the same for the call. Either way
  the pieces behave as list elements do: read-only, and copied when stored or kept.
- `sorted`, `.sort`, `min(xs)` and `max(xs)` work on lists of Int, Float, Byte and Str (and
  sorting also on Bool). Sorting is stable, including with `reverse: true`. Strings compare
  byte by byte, which for UTF-8 is the same as Python's order. A NaN sorts after every number
  (before them when reversed). `min` or `max` of an empty list stops the program.
- A sort of at least 2^18 elements (of numbers, Bools, and the keys of a Str sort or a `key:` sort;
  not `by:`) runs on every core, in 64 parts whatever the cores, with the same result: 4 million Ints
  and 4 million Floats took 25 ms instead of 94 ms on a 10-core M1 Max. Its threads run no Vu code, so
  a program whose own code runs on one thread keeps doing so.

## Tooling

```
vu check file.vu            # errors only: no binary, no C compiler (milliseconds)
vu check --checks file.vu   # also: the index and overflow checks each loop still makes on every pass,
                            # and the structs whose lists are kept as a list per field, and the loops
                            # whose reads through an index list (xs[idx[i]]) are fetched ahead, and the
                            # [Int]s kept narrow that they read, the list literals looped over or scanned
                            # (x in [...]) in place, with no list made, the loops whose searches of a list
                            # look in an index, and the pure calls a loop makes once (for the loop, or once
                            # a pass)
vu check --index file.vu    # also: what the language server knows (items, fields, variables' types), as JSON lines
vu check --server file.vu   # check a sequence of edits on standard input, one JSON object per line
vu check --json --index --focus lib.vu --buffer lib.vu text.vu --state st main.vu
                            # (the language server's check) main.vu's program with lib.vu's text read from
                            # text.vu, lib.vu's variables indexed, and incremental: see vu lsp
vu check --caps file.vu     # what the program can reach: the capabilities main asks for (fs, os, net, ffi)
vu check --dups file.vu     # functions defined under the same name in more than one module
vu def NAME file.vu         # where NAME is defined (file:line: its first line), in every module loaded
vu run file.vu [args]       # starts with a quick build, then runs with args
vu run --release file.vu    # optimized build, then run (options go before the file;
                            #   everything after it goes to the program)
#!/usr/bin/env -S vu run     # first line of a script: run it as ./script.vu
vu build file.vu [-o out]   # optimized native binary
vu build --lib file.vu      # a shared library of its export fn functions, and a C header
                            #   (-o NAME.o: an object to link; --glue FILE.c: C of its own compiled in)
vu build --c-only file.vu   # write the C (file.c; with --lib, file.h too) and compile nothing
  --profile  report where the CPU time went, at exit (also for run)
  --pgo ARGS profile-guided: build with counters, run with ARGS (repeatable; through sh, in this
             folder, output discarded), build again for what the runs did (gcc, or clang with llvm-profdata)
  --memo-train ARGS  adaptive memoization (repeatable, like --pgo): built with every function that
             could be cached counted, run with ARGS, built again with a cache for the functions whose
             repeated calls cost clearly more than looking them up (see Adaptive memoization)
  --memo-use PROFILE / --memo-save PROFILE  the same from a saved profile / keep the training's
  --debug    -O0 build for fast iteration
  --malloc   use malloc/free instead of the node free list
  --san      build with AddressSanitizer + UBSan (implies --malloc)
  --san-pool same sanitizers with Vu's own node allocator (freed nodes are poisoned)
  --tsan     build with ThreadSanitizer (use CC=clang and run with
             OMP_TOOL_LIBRARIES=.../libarcher.so; see CHANGELOG.md)
  --emit-c F write the generated C to F
  --time     report front-end and C compiler time
  --static   link every library in (no shared libraries needed where it runs; with glibc,
             host name lookups still need glibc's libraries there)
  --wasm     a WebAssembly (WASI) module, out.wasm, with zig's C compiler (see WebAssembly)
vu fmt file.vu... [--check] # rewrite spacing the one way (--check: list files it would change)
vu test file.vu...          # run each fn test_... in its own process; report which pass
vu get [file.vu]            # fetch the packages in vu.pkg, write vu.lock (see Packages)
vu search WORDS / vu add NAME  # the package registry (see Packages); vu publish NAME VERSION
vu version                  # the release: vu 0.2.0
vu new web NAME             # a folder NAME with a web app: main.vu, public/, Dockerfile, fly.toml, railway.json
vu new app NAME             # a web app with accounts on PostgreSQL, pages rendered on the server, CSRF-checked forms
vu new api NAME             # a JSON API on PostgreSQL with accounts and sessions: main.vu, Dockerfile, railway.json
vu lsp                      # a language server for editors (diagnostics, quick fixes, formatting, hover, definition, completion)
```

Plain `vu run` starts with a quick build. For a script containing a loop,
a successful cached run taking at least one second of wall time promotes
later invocations to the optimized build. The hint is local to the run cache
and the main source text. Dependencies still go through normal compilation
and cache validation. Each invocation runs the program once. Use `--debug`
to keep quick-build panic traces, or `--release` to optimize immediately.

`vu run` keeps each program's binary (in `$XDG_CACHE_HOME/vu/run`, or `~/.cache/vu/run`), so running
it again, unchanged and with the same options, starts it without the C compiler: a script that
takes 234 ms the first time takes 9 ms after (measured on Linux x86-64). A change to the program or
a module it imports builds it again. It keeps the 64 programs used last and forgets one whose file
is gone; `VU_RUN_CACHE=off` builds every time.

Quick builds (`vu run`, `vu build --debug`) use clang when it's installed and `CC` isn't set: it
compiles Vu's C about 3 times as fast as gcc. A build of a big program (more than about 6,000 lines
of C in its functions) is split: its functions are compiled as several C files, as many at once as
there are cores, and each one's object file is kept (in `~/.cache/vu/parts`), so a rebuild after an
edit compiles only the part that changed. On a 20,000-line program, an edit and `vu run` takes
0.64 s (Rust's `cargo run`: 0.70 s), and an optimized rebuild 2.4 s (`cargo build --release`:
14.0 s; see `bench/rebuild`). Functions are grouped by source file, and in an optimized split build
each part gets its own copy of the small functions (up to 80 lines of C) of other parts it calls, so
they are inlined as in one C file: the split binaries run as fast as one file's (vgolint 0.5% fewer
instructions, the compiler the same). An edit to such a small function compiles again every part
that calls it. Lines added or removed in one function don't change the C of the functions below it
(the line numbers they pass to the runtime are offsets from their own start, looked up in a small
table of their own when a panic reports one), except in a `--debug` build, whose debug information
needs every function's real lines. The functions edited lately (up to 8) go in a small part of their
own, so editing the same function again compiles only that part. `VU_SPLIT=off` builds one C file;
`VU_SPLIT=always` splits any program.
A program built as one file with clang reads the system headers from a precompiled header made once
per set of C compiler options (in `~/.cache/vu/pch`, at most 8): the same binary, about 0.06 s less per
build. `VU_SYS_PCH=off` goes without.

- **`vu fmt`**: blocks indented 2 spaces per level, one space around binary operators and after
  commas and colons, none inside brackets or before a call's `(`, and runs of blank lines down to
  one. Comments and the spacing before a comment at the end of a line are kept, and strings are
  never touched. Formatting doesn't change what a program does: `tests/run_fmt.sh` checks that every
  `.vu` file here compiles to the same C before and after, and that formatting twice changes
  nothing more.
- **`vu test`**: a test is a top-level function named `test_...` that takes nothing but
  capabilities (`fn test_save(fs: Fs) throws:`). Each runs in its own process, so a panic or a
  failed `assert` fails that test only. `assert(cond)` stops the program (exit 101) naming the
  assertion's text; `assert(cond, message)` gives the message instead.
- **`vu build --profile`** (or `vu run --profile`): an optimized build that, at exit, prints where the
  CPU time went: by function (self, and total with what it calls) and by line, from a sample of each
  thread's call stack at every tick of the kernel's CPU timer (often 250 a second, across all
  threads). `vu-profile.txt` has all of it, and `vu-profile.folded` one stack per sample for
  `flamegraph.pl` or speedscope (`VU_PROF_OUT=prefix` moves them). The profiled program keeps each
  call's frame and the line it's at; a small leaf function (no loop, no call to another of the
  program's functions) keeps none, so its time is counted on its caller's line, as if it were
  inlined (its frame would cost more than it does, and that cost would be counted as its own). The
  optimizer moves work between neighbouring lines, so shares by line are approximate. It's built
  with the release builds' `-O3`; the frames made vgolint's run 1.08x slower (single-threaded, user
  time) and a loop calling a two-push function 1.17x.
- **`vu check --server file.vu`** reads one request per line until EOF. Send `{}` to read
  the file again or `{"text":"fn main(): print(\"ok\")\n"}` to check an unsaved replacement.
  Each response is one JSON object with `ok`, `skipped` (function bodies reused),
  `message`, `file`, `line` (one-based, zero if unavailable) and `edits`. The server
  runs an isolated worker per request and keeps private state from successful checks.
  It can reuse unchanged ordinary function bodies when a body changes. Changes to
  declarations can require a full check. An error leaves the session available.
  For some ownership diagnostics the server suggests changing `let` to `var`, adding
  `own` to a parameter or marking an argument with `&`. Each suggestion passes a
  fresh check of the program before it is returned. Edits have an LSP `range`
  (zero-based lines and UTF-16 character offsets, end exclusive) and `newText`.
  The server never applies the edit to disk. Review the change in ownership before
  accepting it. Editors can request the same fixes with `textDocument/codeAction`.
- **`vu lsp`** speaks the Language Server Protocol on standard input and output: the compiler's
  error for each open file (re-checked on every change), and formatting with `vu fmt`. A file without
  `fn main` is checked in the program of an open main file that imports it (else alone, as `vu check`
  of it would). After a check that found nothing, an edit only inside the bodies of one file's ordinary
  (non-generic) functions has only that file's functions checked again (`vu check --state`): every
  other function is checked against declarations, which haven't changed. Any other change (a
  signature, a type, a const, a generic function, an import, another file, a file added or removed)
  checks everything. Either way the answer is the one a whole check gives (ts/vlint.vu: 0.55 s -> 0.15-
  0.23 s per edit).
- **Other machines**: Vu runs on Linux on x86-64 and ARM64 (`tests/run_arm64.sh` runs the test
  programs under qemu); `CC=aarch64-linux-gnu-gcc VU_MARCH= vu build ...` cross-compiles. The runtime
  also has a macOS port (kqueue in place of epoll) that compiles and links for macOS on x86-64 and
  ARM64 but hasn't been run on a Mac; `par` loops there need clang with libomp.
- **WebAssembly**: `tools/wasm.sh` builds the compiler itself for WASI (with zig): `vuc.wasm` runs
  `check` and `fmt` in a browser or any WASI runtime, with the standard library given as `/std`
  (`VU_STD=/std`). It's what the playground on vulang.org runs. `tests/run_wasm.sh` checks that it
  gives the same errors and formatting as the native compiler on every targeted test. Building
  programs there isn't possible (no C compiler), and a program nested more than a few hundred
  levels deep runs out of a browser's stack.
  `vu build --wasm app.vu` makes `app.wasm` for WASI (run it with `wasmtime app.wasm ARGS`, with
  `--dir .` for files). It needs zig's C compiler (`pip install ziglang`, or `zig` on the PATH;
  `VU_WASM_CC` names another). WASI has one thread and no sockets or processes, so a program that
  uses tasks, channels, `Net`, `os.signals`, TLS or C files is refused (exit 2, with the reason);
  `os.run` fails with "not available in WebAssembly", and too-deep recursion stops with the
  runtime's trap instead of the "stack overflow" panic. `tests/run_wasm.sh` builds every example
  and targeted output and panic test this way and checks they print what the native builds do.

Every compile error comes from Vu's own front end, before the C compiler runs, so `vu check`
gives the same errors as a build. For an edit-and-fix loop, `check` while fixing errors and
`run` to test; keep `build` (or `run --release`) for timing and shipping.

### When something goes wrong

A panic prints what went wrong and where. In quick builds (`vu run`, `--debug`) it also
prints the chain of calls that led there; optimized builds give the panic's own line:

```
panic: index 3 out of bounds for a list of length 3
  at deep.vu:5 in third
  called from deep.vu:9 in second
  called from deep.vu:14 in first
  called from deep.vu:19 in main
```

Deep recursion is collapsed (`at f.vu:2 in f (74841 times in a row)`), and long chains show
their first 12 calls and the outermost one. A panic inside a `par` loop leads back to the line
of the loop. When several threads panic at once, exactly one report is printed.

With `--json` (on `check`, `run` or `build`), compile errors and panics are printed to standard
error as one JSON object per line, for tools and agents:

```
{"type": "error", "file": "x.vu", "line": 4, "message": "...", "source": "    xs.push(1)"}
{"type": "panic", "message": "...", "file": "x.vu", "line": 5,
 "backtrace": [{"function": "third", "file": "x.vu", "line": 5}, ...]}
{"type": "error", "message": "..."}      # main returned an error
```

A collapsed frame has `"times": N`; frames left out of a long backtrace are counted in
`"more_calls"`. Setting `VU_PANIC=json` when running any Vu binary does the same for panics.
Strings in JSON are valid UTF-8: bytes that aren't become U+FFFD.

The generated C carries `#line` directives, so gdb, sanitizer reports and core dumps point at
Vu source lines: `gdb -ex "break deep.vu:5" ./prog`.

Source files must be UTF-8 (a file that isn't gets an error naming the line). Windows line
endings (`\r\n`) are accepted, and so is a byte-order mark at the start. A file can have at
most 1,048,574 lines.

## Modules

Each file is a module. `import geo` reads `geo.vu` from the folder of the file that imports
it; `from geo import area, Point` imports names to use bare:

```
import geo
from util import describe

fn total(shapes: [geo.Shape]) -> Float:
  var t = 0.0
  for s in shapes: t += geo.area(s)
  return t

fn main():
  let shapes = [geo.unit(), geo.Circle(geo.Point(1.0, 2.0), 2.0)]
  match shapes[0]:
    Circle(c, r): print(describe(1))      # arms name variants bare (or geo.Circle(c, r))
    _: print("other")
```

- Everything a module defines can be used from outside: functions, types, variants and
  constants, written `geo.name`. Names never clash between modules.
- Imports go at the top level, anywhere in the file. Each module is read once; modules may
  import each other in a cycle. A program can have up to 2047 modules, and a module's name
  starts with a letter. A local variable can't be named like a module the file imports.
- Constants are evaluated in the order they use each other, across modules.
- Errors, panics and backtraces name the file each line is in (`at geo.vu:12 in geo.area`).
- Names can't contain `__` except as leading underscores: Vu uses it for names from modules.
- When there is no `geo.vu` next to the importing file, `import geo` looks in the standard
  library: the folder named by the environment variable `VU_STD`, or else `std/` next to the
  compiler (one level up from `compiler/vuc`).

### Packages

Code from other repositories comes in as packages, listed in `vu.pkg` next to the main file (or in
a folder above it):

```
need github.com/vu0tran/pg v0.2.0 net            # source, version (a git tag), what it may receive
need git+file:///srv/git/util.git v1.0.0          # any git URL
need ../shared                                    # a local folder (no version)
need github.com/someone/log v1.1.0 as slog        # imported as slog instead of log
```

- `vu get` fetches every package (with git) into the cache (`$VU_PKG_DIR`, else `~/.cache/vu/pkg`),
  then the packages those need (from each package's own `vu.pkg`), picking the highest version
  anyone asks for, and writes `vu.lock`: each package's version, commit, and the SHA-256 of its
  files. Every `build`, `run` and `check` hashes the packages again and stops if one changed since
  `vu.lock` was written (in the cache, or a tag that moved); `vu get` accepts the change.
- `import pg` finds the package's `pg.vu` (the last part of its source; `as` changes the import
  name, not the file). A file next to the importing one comes first, then the packages, then `std`.
  Inside a package, imports see its own files and the packages its `vu.pkg` lists.
- **A package receives only the capabilities its line grants** (`fs`, `net`, `os`, `ffi`): code in
  it that would hold a capability it wasn't granted is a compile error naming the package: a
  function taking or returning one (directly, or inside a struct, enum, list, map, optional, channel,
  or a function value that takes or returns one), an interface function that takes or returns one, a
  closure written in the package that takes or returns one, an `extern` block without `ffi`, and
  `args()` or `arg()` (the command line, where secrets are sometimes passed) without `os`. A package
  can pass on only what it was granted itself. So a dependency whose new version starts reading
  environment variables, files or the network, or calling C, stops the build until someone edits
  `vu.pkg` to allow it ([examples/supply-chain](examples/supply-chain)). What the program hands a
  package on purpose is its choice: a `Dir` (one folder), or a closure such as `fn(k) => os.env(k)`.
- Two different modules can't have the same name (a package and a local file, say); import a
  package under another name with `as`.
- **The registry** names packages: `need clock v1.2.0 os` (a name instead of a source) is the
  package the registry lists as `clock`. Its index (`https://vulang.org/registry/index.txt`, or
  `VU_REGISTRY`) records each version's commit and the SHA-256 of its files when it was published,
  and `vu get` refuses a fetch that differs from them (a tag moved, or the host changed the files),
  as Go's checksum database does. `vu search WORDS` lists packages; `vu add NAME [VERSION]` adds the
  line to `vu.pkg`, granting the capabilities the registry says the package takes (it prints them),
  then fetches it. `vu publish NAME VERSION [DIR] [fs net os ffi]`, in a package's repository, prints
  the index lines for a tag; they go in by pull request to the index (github.com/vu0tran/vulang-web).

## The standard library

Modules in `std/`, written in Vu, imported like any other module.

**`scan`**: compact batch input for whitespace-separated integers.

```
import scan
let values = scan.ints(os)?
```

`scan.ints` reads standard input to its end, splits it on runs of ASCII whitespace, and converts
every field to an `Int`. Empty input gives an empty list; an invalid or out-of-range field fails.
It is that read and loop (above, under `os.read_stdin()`), so the fields are converted as they arrive.
Use `os.read_stdin` and `split` directly when the input has mixed fields or must be processed as it
arrives.

**`time`**: dates from `os.time()` seconds, in UTC and in time zones.

```
import time
print(time.iso(os.time()))                # 2026-10-26T21:30:05.123Z
print(time.http_date(os.time()))          # Mon, 26 Oct 2026 21:30:05 GMT
let d = time.utc(t)                       # d.year, d.month, d.day, d.hour, d.minute, d.second, d.ms, d.weekday
let t = time.parse_iso("2026-10-26T21:30:05+02:00")?    # RFC 3339 -> seconds; can fail
let ny = time.zone(fs, "America/New_York")?             # from /usr/share/zoneinfo; can fail
let l = time.local(ny, t)                 # l.date (a Date), l.offset (-14400), l.abbrev ("EDT"), l.dst
print(time.iso_in(ny, t))                 # 2026-10-26T15:30:05.000-04:00
let u = time.from_local(ny, time.Date(2026, 11, 1, 1, 30, 0, 0, 0))   # wall clock -> seconds
```

- Zones come from the system's tz database files (TZif): `time.zone(fs, name)`, `time.local_zone(fs)`
  for `/etc/localtime`, or `time.parse_tzif(name, bytes)` for a file you have (no capability).
  `time.fixed(seconds, "ABC")` and `time.utc_zone()` need no file. After a file's last change
  (usually 2037) its POSIX rule (`EST5EDT,M3.2.0,M11.1.0`) gives the changes.
- `from_local` reads a wall-clock time that happens twice (clocks going back) as the first one, and
  one that never happens (clocks going forward) with the offset from before the change: Python's
  `fold=0`. Fields out of range roll over (month 13 is January of the next year).
- `tests/run_time_zones.py` checks every zone against Python's `zoneinfo` around every change from
  1800 to 2200, and broken files (refused with "is not a valid time zone file").

**`heap`**: a priority queue kept in a list, ordered by a function that says whether a comes first.

```
import heap
let first = fn(a: Job, b: Job) -> Bool => a.due < b.due
heap.push(&q, Job(3, "c"), first)       # q[0] is always the first
let next = heap.pop(&q, first)          # removes and returns it (stops the program if q is empty)
heap.heapify(&xs, first)                # a list made into a heap in place
```

**`vec`**: 2D and 3D vectors of Floats (`V2`, `V3`) with operators (Operators, above).

```
import vec
from vec import V3
let q = p + V3(0.0, 1.0, 0.0) * 2.0      # + - between vectors, * and / by a Float, Float * V3, -p
v += q                                    # += -= *= /=
p.dot(q)                                  # p.cross(q), p.length(), p.length_sq(), p.unit(), p.dist(q)
p.lerp(q, 0.5)                            # p.mul(q) (each component), p.vmin(q), p.vmax(q), d.reflect(n)
```

V2's functions end in `2d` (`dot2d`, `length2d`, `dist2d`, `lerp2d`, `unit2d`, `cross2d`), and
`a.perp()` turns one a quarter turn. `unit()` of a zero vector is the zero vector.

**`data`** (a prototype): operations that say the result wanted, each choosing its algorithm from
the rows it's given (a dense array for keys in a small range, one hash table for few keys, a
radix-partitioned hash for many scattered ones; a heap or a sampled threshold for top-k).

```
import data
let g = data.sum_by(rows, .store, .amount)    # g.keys ascending, g.vals[i] is g.keys[i]'s sum
let c = data.count_by(rows, .store)           # the same with counts; g.get(7, 0), g.to_map()
let n = data.count_distinct(rows, .user)
let top = data.top_k(rows, 10, .score)        # row indices, largest first, ties in row order
let best = data.top_sums(rows, 10, .paid, .store, .amount)
let low = data.bottom_k(rows, 10, .score)
let w = data.sum_by_str(rows, .name, .n)      # Str keys in byte order (count_by_str, get_str...)
```

Keys are Int (or Str with the `_str` forms); a sum that overflows stops the program; the key and
value functions are called once per pass, so they should be cheap. `docs/intent-ops.md` has the
design and the measurements against Rust.

`top_sums(rows, k, keep, key, amount)` visits rows in order. It calls `keep` once
per row and `key` then `amount` once each for a kept row. It sums by Int key
in a map and selects up to `k` groups with a bounded heap. The returned
`Ranking` holds parallel `keys` and `vals` lists in descending order of total,
with smaller keys first on ties. Negative `k` panics. Zero still checks the
sums for overflow and returns empty lists.

**`log`**: lines on standard error with the time and a level; `log.json` writes one JSON
object per line for machines.

```
import log
log.info(os, "listening on {port}")      # 2026-10-26T21:30:05.123Z info listening on 8080
log.warn(os, "slow")                      # also log.error
log.json(os, "info", "request", [log.Field("path", req.path), log.Field("ms", "{ms}")])
```

**`http`**: HTTP/1.1 servers and clients, over TCP or TLS. The simplest server gives a handler to
`http.serve`:

```
import http

fn route(req: http.Request) -> http.Response:
  if req.method == "GET" and req.path == "/": return http.text(200, "hi")
  return http.text(404, "not found")

fn main(net: Net, os: Os) throws:
  http.serve(net, os, 8080, route, 10.0)?   # returns after SIGTERM / SIGINT
```

`http.serve(net, os, port, handler, grace)` runs one task per connection, on every core, and calls
`handler` (any `fn(http.Request) -> http.Response`, a closure too) for each request. On SIGTERM or
SIGINT it stops accepting, lets the requests in progress finish (each connection closes after its
current request, idle ones within a second), and returns when every connection is done or `grace`
seconds have passed. An idle keep-alive connection is closed after 60 s.

A server can also keep its own accept loop and task per connection, and ask `http.next` for each
request:

```
import http

type Hello:
  msg: Str

fn handle(net: Net, own c: Conn):
  var r = http.reader()
  while true:
    let req = http.next(net, c, &r, 60.0) else return   # wait up to 60 s for each piece
    var resp = http.text(404, "not found")
    if req.method == "GET" and req.path == "/":
      resp = http.json(200, to_json(Hello("hi")))
    http.reply(net, c, req, resp) else return
    if not http.keep_alive(req): return

fn main(net: Net) throws:
  let l = net.listen(8080)?
  while true:
    let c = net.accept(l) else continue
    spawn handle(net, c)
```

- `http.next` fails with `http.Closed` (the client left or went quiet) or `http.Bad(status, why)`
  (a malformed or too large request, already answered with that status, after which the
  connection should be closed). Requests are read strictly: header sections up to 64 KB and
  100 lines, bodies up to 10 MB by `Content-Length` or chunked (not both, and only one of
  each), `Expect: 100-continue` answered, an HTTP/1.1 request must have exactly one `Host`.
- A `Request` has `method`, `path`, `query` (after `?`), `version`, `headers` (names in
  lowercase) and `body`. `http.header(req, "Content-Type")` and `http.query(req, "q")` return
  a `Str?`; query values are percent-decoded.
- `http.reply(net, c, req, resp)` adds `Content-Length` and `Connection` as needed and leaves
  the body out for `HEAD`. A header name or value containing a line break is an error, so
  request data can't inject headers. `http.text`, `http.json` and `http.response(status,
  content_type, body)` make responses; `http.Response(status, headers, body)` is the full form.
- Pipelined requests are answered in order; the server doesn't rescan what it has already
  read, so a request sent a byte at a time costs time in proportion to its size.
- `http.stream(net, req, &state, on_data)?` hands the body to `on_data(&state, piece) -> Bool` as it
  arrives (chunked or not), for streams and bodies too big to keep; returning false stops reading.
- The client: `http.get(net, url)`, `http.post(net, url, content_type, body)`, and
  `http.send(net, http.ClientRequest(method, url, headers, body, timeout, ca))` for the rest
  (`ca`: PEM certificates to trust for https, `""` for the system's). It sends one request per
  connection and reads bodies by length, chunked, or until the connection closes (up to 64 MB).
  It returns redirects instead of following them.
- **Where the client connects.** It looks the host up, checks each address, connects to an address
  it checked, and then starts TLS for the host name, so a name can't pass the check as one address and
  connect to another (DNS rebinding). It never connects to a link-local address (169.254.0.0/16,
  fe80::/10, and the metadata addresses 100.100.100.200 and fd00:ec2::254), however it's written
  (an IPv6 form carrying the IPv4 address too): that's where clouds serve a machine's credentials,
  the usual prize of a request forged through an app (SSRF). A program that means to reach a metadata
  service uses `net.connect`. `http.get_public(net, url)`, `http.send_public(net, req)` and a
  `Client` with `client.public_only = true` also refuse loopback, private and shared networks,
  multicast and reserved ranges: use them for URLs that come from users (a link preview, a webhook
  to call). `http.ip_class(addr)` says which an address is: `"metadata"`, `"private"` or `"public"`.
- `client.fetch_all(net, requests)` sends a list of requests and gives an `http.Fetched` for each
  (`ok`, `resp`, `error`), in order: those to an HTTP/2 server go out at once on one connection, as
  many streams as the server allows, and their answers come back interleaved.
- A `Client` keeps connections open between requests and speaks HTTP/2 to https servers that
  offer it (ALPN), else HTTP/1.1 with keep-alive:

  ```
  var client = http.client()
  let r = client.fetch(net, http.req("GET", "https://api.example.com/items"))?
  var post = http.req("POST", "https://api.example.com/items")
  post.body = to_json(item)
  post.headers.push(http.Header("Content-Type", "application/json"))
  let r2 = client.fetch(net, post)?        # on the same connection
  ```

  It keeps up to `client.max_idle` open connections (8; the least recently used is closed first);
  `client.http2 = false` turns HTTP/2 off, and `client.opened` and `client.reused` count. A kept
  connection the server has closed or is closing (GOAWAY) is noticed before use; a request that
  still fails because of it, or that an HTTP/2 server refused, goes once more on a new connection
  if it's safe to repeat (GET, HEAD, OPTIONS, TRACE, PUT, DELETE, or with an `Idempotency-Key`
  header). One request at a time per client (several tasks: one client each).
  `net.tls_connect(..., alpn: "h2,http/1.1")` and `net.protocol(conn)` are what it uses.

**`web`**: an app on top of `http`: routes, middleware, forms, cookies, static files and HTML
templates.

```
import http
import web

fn show(req: http.Request, c: web.Ctx) -> http.Response:
  let who = web.val(c, "user") else "nobody"
  return web.html(200, web.render("<h1>{{id}}</h1><p>for {{who}}</p>", [web.v("id", web.param(c, "id")), web.v("who", who)]))

fn auth(req: http.Request, c: web.Ctx, next: fn(http.Request, web.Ctx) -> http.Response) -> http.Response:
  if s = web.get_cookie(req, "sid"):
    if u = web.verify("a secret: 32 random bytes", s): return next(req, web.with(c, "user", u))  # signed
  return next(req, c)

fn main(net: Net, os: Os, fs: Fs) throws:
  var app = web.app()
  web.use(&app, web.logger(os))          # middleware runs in the order added, around what follows
  web.use(&app, web.same_origin)
  web.use(&app, auth)
  web.get(&app, "/items/:id", web.SignedIn("/login"), show)   # also post, put, patch, delete, and web.route(&app, METHOD, ...)
  web.get(&app, "/static/*file", web.Anyone, web.files(fs, "public"))
  web.serve(net, os, app, 8080)?         # http.serve with the app; stops on SIGTERM / SIGINT
```

- **Every route says who may call it**, before its handler, so a route nobody decided about can't be
  added (it doesn't compile, and the error says how to say it):
  - `web.Anyone`: no check (the home page, static files, a webhook that checks its own signature).
  - `web.SignedIn(login)`: someone is signed in: middleware put a `"user"` value in the context
    (`auth.users` does it from the session; `web.with(c, "user", id)` in your own). Otherwise 401,
    or, for a page (GET or HEAD) when `login` isn't `""`, a redirect to `login` with `?next=` the page
    (encoded; `web.redirect` keeps it on the site).
  - `web.Only(check)`: `check(req, c) -> Bool` says yes, seeing the route's parameters and the
    context: `web.Only(fn(r, c) => is_admin(c))`. Otherwise 403 (401 when no one is signed in).

  Refusals are JSON (`{"error": ...}`) for a client that sends or asks for JSON. WebSocket and stream
  routes take a Who too, checked before the connection is handed over. A Who decides who may call a
  route, not which rows they may see: a query still says `where user_id = $2`.

- A handler is a `fn(http.Request, web.Ctx) -> http.Response`. The first route that matches the
  method and path answers (HEAD runs a GET route); a path that matches only other methods' routes
  gets 405 with `Allow`, any other 404. `:name` matches one non-empty part of the path, `*name` the
  rest (last only); `web.param(c, name)` gives it percent-decoded. A bad pattern panics when it's
  added.
- Middleware is a `fn(http.Request, web.Ctx, next) -> http.Response`: it can answer itself, call
  `next`, or call it with `web.with(c, name, value)` for handlers to read with `web.val`.
  `web.logger(os)` logs each request; `web.same_origin` refuses requests that change things (not GET,
  HEAD or OPTIONS) that a browser marks as coming from another site (`Sec-Fetch-Site`, else `Origin`).
- **Templates escape.** `web.render(template, values)` replaces each `{name}` (written `{{name}}` in a
  Vu string) with a value: `web.v(name, text)` is escaped (`& < > " '`), `web.h(name, html)` is a
  `web.Html` inserted as it is (made by `render`, `web.join(list)`, or `web.trust(text)`, which says
  the text is HTML already). The template is a `const` parameter, so it's written in the program;
  values are never read as templates, and a `{name}` with no value panics. `web.html(status, h)`
  sends it with `nosniff`, `X-Frame-Options: DENY` and a referrer policy; there is no way to send a
  `Str` as HTML except through `trust`. (Escaping is for text and quoted attributes: a URL in an
  `href` still needs checking.)
- Forms: `web.form(req)` gives the fields of an `application/x-www-form-urlencoded` body as a map (the
  first of a name wins), `web.field(req, name)` one of them.
- File uploads: `web.parts(req)?` reads a `multipart/form-data` body (a form with
  `enctype="multipart/form-data"`) into `web.Part`s (`name`, `filename`, `content_type`, `data`), and
  fails on a malformed one (at most 1,000 parts). `web.file(parts, name)` is the first file of that
  name, `web.part_value(parts, name)` a plain field. The browser's `filename` is never safe as a path:
  `web.safe_filename(p.filename)` keeps its last part without control characters, quotes or leading
  dots.
- Cookies: `web.get_cookie(req, name)`; `web.set_cookie(&resp, web.cookie(name, value))`, whose
  defaults are `Path=/`, `HttpOnly`, `Secure` and `SameSite=Lax` (a `web.Cookie`'s fields change
  them: `max_age`, `same_site`...); `web.clear_cookie(&resp, name)`. Values are percent-encoded, so
  any text is safe in one. `web.sign(secret, value)` and `web.verify(secret, signed)` (HMAC-SHA256,
  compared in constant time) make a cookie the client can read but not change.
- Server-sent events (a browser's `EventSource`): `web.stream(&app, "/rooms/:id/events", web.Anyone, own fn(own s,
  req, c) => follow(net, s, web.param(c, "id")))` passes the middleware like any GET, then hands the
  handler the open stream; `web.event(net, &s, name, data)?` sends one (`""` for the default
  name; data of any lines), `web.keep_alive(net, &s)?` a comment that keeps proxies from closing a
  quiet stream. Sending fails once the client has gone, which ends the handler. HTTP/1.1 only (an
  HTTP/2 request gets 505). `tests/run_sse.sh` reads the streams as the HTML standard says
  `EventSource` does, with 30 clients at once and clients that leave, and in Chromium.
- Other origins: `web.cors(origins, credentials)` lets pages on those origins (exactly
  `"https://app.example.com"`, or `"*"` without credentials) call the app: it answers preflights,
  adds `Access-Control-Allow-Origin`, and, for origins listed by name with credentials, lets them
  past `web.same_origin` (put it first): with `"*"` or without credentials, cross-site requests that
  change things are still refused, since a browser sends cookies on a cross-site form post whatever
  CORS says. Other origins get no CORS headers. `tests/run_cors.sh` checks it in Chromium.
- Clients: `req.peer` is the address the request came from (`net.peer`), and
  `web.client_ip(req, proxies)` the client's, behind that many proxies that each add to
  `X-Forwarded-For` (Railway, Fly and Render: 1), counted from the right so a client can't choose
  it. `web.limit(os, max, seconds, proxies, paths)` is middleware that answers 429 (with
  `Retry-After`) past `max` requests in `seconds` from one client to paths starting with one of
  `paths` (all if empty): `web.use(&app, web.limit(os, 20, 60.0, 1, ["/login", "/signup"]))`.
  The counts are in memory, for up to 100,000 clients at a time.
- Metrics: `let m = web.metrics(os)`, `web.use(&app, web.track(os, m))` (first, so it times the
  rest) and `web.get(&app, "/metrics", web.Anyone, web.metrics_page(m))` give Prometheus's text format:
  `http_requests_total` by method and status, `http_request_duration_seconds` as a histogram, and
  `process_start_time_seconds`. Methods HTTP doesn't define count as `OTHER`, so clients can't add
  labels without end. Put the page behind a check if the app is public.
- `web.redirect(status, to)` goes only to a path on the same site: anything else (`//host`, a
  scheme, a backslash, a control character) goes to `/`.
- Static files: `web.files(fs, folder)` is a handler for a `*name` route. Names that would leave the
  folder (`..`, encoded or not), hidden files (a part starting with `.`), a NUL or a backslash get 404;
  a name ending in `/` gets its `index.html`. Each file has a `Content-Type` by its extension, `nosniff`,
  and an ETag, and `If-None-Match` gets 304. Symbolic links inside the folder are followed.
- WebSockets: `web.websocket(&app, path, who, handler)` (the same patterns as `get`). The handshake passes
  the middleware like any request (which can refuse it: 401...), then the handler gets the open
  socket to own, with the request and the context, and has the connection until it returns:

  ```
  fn chat(net: Net, own inbox: Chan[Str], own s: ws.Socket, req: http.Request, c: web.Ctx):
    var sock = s
    ws.send_text(net, &sock, "hello " + web.param(c, "room")) else return
    while true:
      var incoming = ws.buffered(sock)            # part of the next message read already
      if not incoming:
        select:
          let t = inbox.recv():                   # from other tasks: send it on
            ws.send_text(net, &sock, t) else return
          net.readable(sock.conn):
            incoming = true
      if incoming:
        let m = ws.recv(net, &sock) else return
        # ... handle m
  app.websocket("/rooms/:room", own fn(own s, req, c) => chat(net, inbox.share(), s, req, c))
  app.allow_origin("https://other.example")    # pages there may open these sockets too
  ```

  A browser page from another origin is refused (403), since any site's page could otherwise
  open a socket that carries the user's cookies; requests with no `Origin` (not from a browser)
  are let in. `web.serve_tls` serves an app over TLS (HTTP/2 for browsers that offer it;
  WebSockets use HTTP/1.1). `http.Site` is what makes this work: a handler, and a function that
  takes over the connection when the handler answers 101 (`http.serve_site`).
- `tests/run_web.sh` checks routes, forms, escaping and cookies against a Python model on random
  input, and an app against hostile requests (including 400 random paths that try to leave the
  static folder), under the sanitizers and ThreadSanitizer.

**`re`**: regular expressions with Python's syntax and results (`re.compile`, `re.search`,
`re.prefix` for Python's `re.match`, `re.fullmatch`, `re.findall`, `re.finditer`, `re.sub`,
`re.split`, `re.group`), run as RE2 does: time linear in the text whatever the pattern, so no
pattern can be made to take exponential time. A DFA built when the pattern is compiled finds where
each match ends, another run backwards finds where it starts, and only groups need more work; patterns
the DFAs can't express (loops whose body can match nothing), or would make too big (a DFA over 4,096
states or 50,000 cells), run on a Pike VM. A pattern that is text, or `|` between texts, builds no DFA:
memmem finds it. Backreferences and lookaround aren't
supported (they can't run in linear time); `\d \w \s` are ASCII. Offsets are byte offsets.
For some short, end-anchored patterns with a literal prefix, Vu can record
capture boundaries while reading ASCII input. A failed prediction restarts
the ordinary search with fresh captures. The order of alternatives, unmatched
groups and UTF-8 byte offsets are unchanged.
`re.check(pattern)` is `""` when the pattern compiles and compile's error message when it doesn't,
without building the DFAs (most of a compile's work), for patterns that are only checked.
`tests/run_re.sh` compares it with Python's `re` on thousands of random patterns.

```
import re
let r = re.compile("(\\w+)@(\\w+)\\.com")?
if m = re.search(r, text): print(re.group(m, text, 2) else "")   # nil if group 2 didn't take part
let parts = re.split(re.compile(",\\s*")?, line)
```

Loops whose body can match nothing (`(a*)*`) give the groups Python gives. Possessive repeats
(`a*+`) are refused like backreferences: they need backtracking.

**`zlib`**: decompression of DEFLATE data in the zlib and gzip formats or raw, and `crc32` and
`adler32`. It answers what Python's `zlib.decompress` answers for the same bytes (data after the
stream is ignored, as there) and fails with zlib's messages on anything else; `tests/run_zlib.py`
compares the two, damaged data included. It takes no capability, so whatever it is given, it can't
touch a file or the network. The `_max` forms fail once the result would pass a size, before using
the memory for it (a zip bomb).

```
import zlib
let page = zlib.gunzip_max(body, 50 << 20)?   # Content-Encoding: gzip, at most 50 MB
let text = zlib.decompress(data)?             # zlib.compress's format; zlib.inflate(raw) for raw DEFLATE
print("{zlib.crc32(text)}")
```

Compression, as zlib does it (hash chains over a 32 KB window, lazy matching from level 4, each block
written with its own Huffman codes, the fixed ones or none, whichever is smallest): the output is
within a few percent of C zlib's size at the same level, and Python's `zlib` and `gzip` read it back
(`tests/run_zlib_compress.py`).

```
let z = zlib.compress(text)            # zlib format, level 6; compress_level(text, 0..9)
let gz = zlib.gzip(body)               # Content-Encoding: gzip; gzip_level(body, n)
let raw = zlib.deflate(data)           # raw DEFLATE; deflate_level(data, n)
```

Data that arrives in pieces (a download, a socket) decompresses as it comes, in at most 32 KB plus the
piece's output of memory:

```
var z = zlib.stream("gzip", 0)?        # "zlib", "gzip" or "raw"; a size limit, 0 for none
let part = zlib.feed(&z, piece)?       # the output so far (fails on bad data)
let rest = zlib.finish(&z)?            # after the last piece (fails if the stream stopped short)
zlib.unused(z)                         # input after the end of the stream
```

**`zstd`**: Zstandard (RFC 8878), written in Vu: decompression of every frame the reference `zstd`
makes (any level, `--long` windows, with or without the checksum or content size, several frames
and skippable frames one after another), the XXH64 checksum, and compression that `zstd -d` reads
back (greedy matching over a 2 MB window, Huffman-coded literals, FSE-coded sequences with each
block's own tables; about zstd -1's size). `tests/run_zstd.py` checks it against the `zstd` command,
damaged frames included. Like `zlib` it takes no capability, and `decompress_max` fails once the
result would pass a size. Dictionaries aren't supported (a frame that names one fails).

```
import zstd
let text = zstd.decompress(data)?             # every frame; decompress_max(data, 50 << 20) for a limit
let z = zstd.compress(text)                   # level 1; compress_level(text, 0) for raw blocks only
print("{zstd.xxh64(text, 0)}")
```

`zstd/vuzstd.vu` is a command-line tool around it (`vuzstd -d IN OUT`, `vuzstd -z IN OUT`).

**`path`**: file paths as text, as Python's `os.path` gives them on Linux and macOS (`tests/run_path.py`
compares them): `path.join(a, b)`, `join_all(parts)`, `dir`, `base`, `ext` (".gz" of "a.tar.gz"),
`stem`, `without_ext`, `clean` (normpath), `is_abs`, `parts`, `rel(target, start)`, and
`within(folder, p)`, which says whether a path stays inside a folder once `..` is resolved (for names
from outside, like a URL's path: `path.within(root, path.join(root, name))`). Text only: symbolic
links aren't followed.

**`cli`**: command-line arguments (named `cli`, since `args()` is the built-in that gives them):

```
import cli
var p = cli.parser("serve", "Serves a folder over HTTP.")
cli.flag(&p, "verbose", "v", "print each request")
cli.option(&p, "port", "p", "8080", "the port to listen on")    # a default
cli.required(&p, "root", "r", "where the files are")             # must be given
cli.positional(&p, "mode", "dev or prod")
cli.rest(&p, "files", "files to preload")                        # zero or more
let a = cli.parse(p, args())?          # a mistake fails with the message and the usage
if a.help: print(cli.usage(p))         # -h or --help
let port = int(cli.get(a, "port"))?    # cli.has(a, "verbose"), cli.all(a, "files")
```

It takes `--name value`, `--name=value`, `-n value`, `-nvalue`, `-abc` (short flags together) and
`--` (the rest is positional); an option given twice keeps both (`cli.all`; `get` gives the last).

**`ws`**: WebSockets (RFC 6455), server (`ws.accept(net, c)` on a connection from `net.accept`) and
client (`ws.connect(net, "ws://..." or "wss://...")`); `ws.recv` returns whole messages (`Text`,
`Binary` or `Closed`), answering pings and closes itself; `ws.send_text`, `ws.send_binary`,
`ws.ping`, `ws.close`; `ws.poll(net, &s, seconds)` is `recv` that gives nil if no message starts
arriving in that time, so a handler can do other work in between (`ws.accept_request` does the
handshake for a request http already read). Text is checked to be UTF-8; messages are limited to 16 MB. `ws.connect_ca`
checks a `wss://` server against given certificates instead of the system's. Over TLS, give
`ws.accept` connections from a `net.tls_listen` listener. `tests/run_ws.py` tests it against
Python's `websockets` and against broken frames.

**HTTP/2**: `http.serve` also speaks HTTP/2 to clients that open with its preface (prior
knowledge, as `curl --http2-prior-knowledge`), and `http.serve_tls(net, os, port, cert, key,
handler, grace)` offers it to browsers through ALPN; the same handler answers both versions. The
`h2` module does it (HPACK, flow control, the frame types, request trailers); requests on one
connection are answered in turn. `net.tls_listen(..., alpn: "h2,http/1.1")` offers protocols for
other uses. Against clients that try to use up the server: a header list decodes to at most 64 KB
however it's compressed (no "HPACK bomb"), a header block comes in at most 32 frames, 100 streams at
once, 10 MB per request body and 20 MB of unfinished bodies per connection, and since requests are
answered in turn, cancelling streams ("rapid reset") starts no more work than sending requests
would. `tests/run_h2.py` runs these attacks, and checks against `httpx`.

**`pg`**: a PostgreSQL client over `Net`: SCRAM-SHA-256 or plain-password sign-in, TLS,
parameterized queries, text results.

```
import pg
var db = pg.connect(net, pg.config("localhost", 5432, "app", password, "appdb"))?   # fails with a message
let rows = pg.query(net, &db, "select id, name from users where age > $1", ["30"])?
let name = pg.text(rows, 0, "name") else ""       # row 0's name, nil for NULL
let n = pg.exec(net, &db, "delete from users where id = $1", ["{id}"])?   # rows affected
```

- **Typed rows**: `let users: [User] = pg.query_as(net, &db, "select id, email from users where id > $1", [n])?`
  reads the rows into structs by column name (the type comes from where the result goes);
  `let u: User? = pg.one_as(...)?` gives the first row or nil. The server turns the rows into JSON
  (the statement runs as a CTE, so `insert/update/delete ... returning` work too) and `from_json`
  checks them: a missing column is an error unless the field is optional, NULL is nil, a value of
  the wrong kind is an error naming the field. bigint fits `Int`, numeric and floats `Float`,
  `json`/`jsonb` nested structs, arrays lists, timestamps text (ISO 8601, in the session's time
  zone).
- The SQL is a `const` parameter, so values reach the server only as parameters (`$1`...), as text
  (`nil` is NULL); the server converts them to each column's type. `pg.get_int`, `get_float` and
  `get_bool` read a column as a number or Bool. For typed rows, have the server make JSON
  (`select row_to_json(u)::text from users u`) and read it with `from_json`.
- `query` and `exec` fail with a `pg.Error`: `Server(code, message, detail)` (code is the SQLSTATE,
  such as `23505` for a unique violation), `Network`, `Auth` or `Protocol`; `pg.describe(e)` makes
  a message. After a server error the connection is still usable; after a network error it isn't.
- Each SQL text becomes a prepared statement on the connection the first time it runs, so the
  server parses and plans it once; later runs send only the values. A table that changes shape
  under it, or `DISCARD ALL`, is handled: outside a transaction the query is run again. For a pooler
  that can't keep prepared statements (PgBouncer in transaction mode): `db.prepare = false`.
- TLS: set `cfg.tls = true` (as `sslmode=verify-full`: the server's certificate must be valid and
  for `cfg.host`), and `cfg.ca` to PEM text to trust instead of the system's certificates
  (`cfg.ca = fs.read("server-ca.pem")?`). A server that says it doesn't do TLS is refused, and so
  are bytes it sends before the handshake (they'd be read as if they came over TLS). `tests/run_pg_tls.py`
  runs a fake server with a test CA, a certificate for another host, a self-signed one, and these.
  `net.start_tls(&conn, host, ca:, alpn:, timeout:)` is what it uses: TLS on a connection already open.
- `pg.from_url(os.env("DATABASE_URL"))?` reads the URL hosting platforms give
  (`postgresql://user:password@host:port/db?sslmode=require`): %-escapes are decoded, the port
  defaults to 5432 and the database to the user, an IPv6 host goes in brackets, and `sslmode`
  `require`, `verify-ca` or `verify-full` turns on TLS (always checking the certificate).
- `pg.run_sql(net, &db, sql)?` runs SQL that can't be written in the program (a migration file, a
  console): several statements, no parameters, the last one's rows. Never build it from values.
- `pg.transaction(net, &db, own fn(var tx: pg.Db) throws => transfer(net, &tx, a, b)?)?` runs a
  function in a transaction: committed when it succeeds, rolled back when it fails (and its error
  passed on).
- One query at a time per connection. For several tasks, `pg.pool(net, cfg, n)?` opens n connections
  in a `Chan[pg.Db]`: take one with `recv()`, and return it with `pg.give_back(net, pool, db, cfg)`,
  which replaces a connection that broke (a database restart) with a new one. Not yet: MD5
  passwords, binary results.
- **COPY**: `pg.copy_in(net, &db, "copy items (id, name) from stdin", rows)?` loads a `[[Str?]]` (nil
  is NULL) in one go, escaped for COPY's text format, and gives the count; nothing is loaded if
  anything fails. 100,000 rows take 0.2 s here, against 1.2 s for 10,000 single inserts.
  `pg.copy_out(net, &db, "copy (...) to stdout with (format csv, header)")?` gives the output.
- **LISTEN/NOTIFY**: `pg.listen(net, &db, "events")?` on a connection kept for it, then
  `let n = pg.wait_note(net, &db, 30.0)?` gives the next `pg.Note` (`channel`, `payload`, `pid`) or
  nil after the timeout; notifications that arrive while that connection runs a query are kept, in
  order. `pg.notify(net, &db, channel, payload)?` sends one (at commit, inside a transaction).
  Channel names are letters, digits and `_`.
  `tests/run_pg.sh` runs it against a real PostgreSQL.

**`auth`**: passwords, sessions and CSRF tokens, for apps with accounts.

```
import auth
let stored = auth.hash_password(password)           # "pbkdf2_sha256$600000$SALT$HASH" (Django's format)
if auth.check_password(attempt, stored): ...        # compares in constant time; false for a malformed hash
auth.setup(net, &db)?                                # the sessions table (PostgreSQL)
let token = auth.login(net, &db, os, user_id, 30)?   # a session for 30 days
auth.set_session(&resp, token, 30)                   # its cookie: HttpOnly, Secure, SameSite=Lax
let who = auth.current_user(net, &db, os, req)?      # the user id (a Str?), from the cookie or a Bearer token
auth.logout(net, &db, req)?                          # and auth.clear_session(&resp); auth.logout_all(net, &db, id)
web.use(&app, auth.users(net, os, pool, cfg))        # middleware: the session's user as "user", for web.SignedIn
```

- Hashes are PBKDF2-HMAC-SHA256 with 600,000 iterations (OWASP's number) and a random 22-character
  salt, written as Django writes them, so users can move between a Django app and a Vu app with their
  passwords. `auth.needs_rehash(stored)` says when to hash again at sign-in (fewer iterations than now).
  `check_password` refuses hashes asking for more than 10 million iterations. A hash takes about half
  a second; in a program with tasks it lets the other tasks on its thread run every 10 ms or so.
- Session tokens are 32 random bytes in URL-safe base64 (`auth.new_token()`, also for reset links and
  API keys); the table keeps only their SHA-256 (`auth.token_hash`), so a copy of it can't sign
  anyone in. `auth.session_token(req)` reads `Authorization: Bearer TOKEN`, else the `session` cookie.
  `auth.prune(net, &db, os)?` deletes ended sessions.
- `auth.users(net, os, pool, cfg)` is middleware that finds who is signed in, for routes that say
  `web.SignedIn` or `web.Only`: a request with a live session (Bearer token or cookie) goes on with
  the user's id as `"user"` in the context and the token as `"session"` (for `csrf_token`); any other
  goes on without them, and the route's Who decides. It takes a connection from the pool only for a
  request that has a token (503 if none is free or the database fails). It takes the pool and a
  `pg.Config` to own: pass `pg.from_url(url)?` again, or `env.value.pool.share()`.
- `auth.csrf_token(secret, session)` is an HMAC of the session token for a hidden form field
  (`csrf_token`) or an `X-CSRF-Token` header; `auth.csrf_ok(req, secret, session)` checks it.
  (`web.same_origin` refuses most cross-site requests already.)
- `vu new api NAME` and `vu new app NAME` write apps that use all of this: sign-up, sign-in, sign-out
  and per-user data, each route with its Who.
- `tests/run_auth.sh` checks the hashes against Django (both ways), malformed hashes, tokens, CSRF and
  cookies, the sessions in a real PostgreSQL, and that app over HTTP, plain and under the sanitizers.

**`ai`**: language models through Anthropic's Messages API or OpenAI's Chat Completions (and the
services compatible with it: set `m.base`).

```
import ai
let m = ai.anthropic(os.env("ANTHROPIC_API_KEY"), "claude-sonnet-4-5")    # or ai.openai(key, "gpt-4o-mini")
let r = ai.chat(net, os, m, "You answer in one sentence.", [ai.user(question)], 300)?
print(r.text)                       # and r.stop, r.input_tokens, r.output_tokens
```

- `ai.stream(net, os, m, system, msgs, max_tokens, out)?` is the same with the answer sent on the
  channel `out` piece by piece as the model writes it (`out` is closed at the end; a reader that
  closes it early stops the stream). Run it in its own task and relay the pieces, to a browser with
  `web.event` for example (`examples/saas` has `/ask/stream`).
- A conversation alternates `ai.user(text)` and `ai.assistant(text)`; the system prompt is its own
  argument (`""` for none). The answer's text blocks are joined; other blocks (tool calls) are
  skipped. A busy service (429, 5xx, 529) is asked twice more, after its `Retry-After` (at most 20
  s) or 1 s then 4 s; other refusals fail with the service's message. For OpenAI's reasoning
  models set `m.limit_field = "max_completion_tokens"`. Not yet: streaming, tools, images.
- `tests/run_ai.sh` checks the requests against a fake server: the same paths, headers and JSON
  bodies as Anthropic's and OpenAI's Python libraries send (compared by hand), the answers, the
  retries and the errors.

**`migrate`**: database migrations from `.sql` files.

```
import migrate
let applied = migrate.run(net, fs, &db, "migrations")?   # 001_users.sql, 002_notes.sql, ... each once, in order
```

- Each file runs in a transaction with its record in `vu_migrations`, so it applies completely or
  not at all; a failing one stops the run with the server's message and the file's name. Instances
  starting at once take turns (an advisory lock), and the later ones find the work done. A file
  that ran and has changed since is an error. Files can't have their own `BEGIN`/`COMMIT`.
- `vu new api` keeps its tables in `migrations/`. `tests/run_jobs.sh` checks two files, a rerun, a
  failing file (rolled back), its fix, an edited file, and two instances at once.

**`jobs`**: background jobs kept in PostgreSQL, shared by any number of workers.

```
import jobs
jobs.setup(net, &db)?
jobs.enqueue(net, &db, os, "welcome", email, 0.0)?      # a kind, a payload (JSON, say), a delay in seconds
spawn jobs.work(net, os, pool.share(), cfg, ["welcome"], 0.5, stop.share(), own fn(j: jobs.Job) -> Str => send_welcome(net, j))
```

- A handler returns `""` when the job is done (it's deleted) or what went wrong: the job is tried
  again after 10 s, 20 s, 40 s... (at most an hour) until it has had 5 tries, then kept with
  `failed` set and its last error. `jobs.counts` gives `[waiting, failed]`; `jobs.retry_failed`
  starts the failed ones again.
- Workers take jobs with `FOR UPDATE SKIP LOCKED`, so they never wait for each other or take the
  same job, and with a 5-minute lease: a job whose worker crashed is taken again when the lease
  ends. So a job runs at least once, and more than once only after a crash. `jobs.take`,
  `jobs.done` and `jobs.retry` are the steps, for a loop of your own. `work` runs until `stop` is
  closed.
- `tests/run_jobs.sh`: 6 workers on 4 connections run 200 jobs, with a tenth failing once, each
  succeeding exactly once; delays, kinds, a lease that ends, and a job failing until it's failed.

**`stripe`**: payments with Stripe: Checkout sessions, any API call, and webhooks with their
signatures checked.

```
import stripe
var s = stripe.new(os.env("STRIPE_SECRET_KEY"))
let c = stripe.Checkout("price_123", 1, "payment", "https://example.com/thanks", "https://example.com/cart", user_id, email)
let session = stripe.checkout(net, &s, c)?          # session.id, session.url: redirect the buyer there
let v = stripe.call(net, &s, "GET", "/v1/customers", [stripe.Field("email", email)], "")?   # a json.Value
let e = stripe.verify_webhook(os.env("STRIPE_WEBHOOK_SECRET"), req, os.time())?   # e.kind, e.object (JSON)
```

- `call(net, &s, method, path, fields, idempotency_key)` sends form fields (nested names as Stripe
  writes them: `line_items[0][price]`) with the secret key, to a `/v1/` path only, keeping the
  connection open between calls. A refusal fails with Stripe's message and code (`stripe: Your card
  was declined. (card_declined)`).
- `verify_webhook` checks the `Stripe-Signature` header as Stripe's libraries do (HMAC-SHA256 of
  `TIMESTAMP.BODY`, any of several `v1` signatures, in constant time), and refuses a timestamp more
  than 5 minutes old, or (stricter than Stripe's libraries) more than 5 minutes ahead. Answer 400
  when it fails; Stripe tries again. Stripe may send an event more than once (and a captured one
  can be replayed within the 5 minutes): act on each `e.id` once. `stripe.sign_payload(secret,
  body, t)` makes a header for tests.
- `tests/run_stripe.sh` checks the calls against a fake Stripe server and 86 webhook cases against
  what Stripe's Python library decides.

**`s3`**: objects in Amazon S3 and the services that speak its API (Cloudflare R2, MinIO, Backblaze
B2, DigitalOcean Spaces), with requests signed by AWS Signature Version 4.

```
import s3
var b = s3.bucket("https://s3.us-east-1.amazonaws.com", "us-east-1", "my-bucket", key_id, secret)
s3.put(net, os, &b, "avatars/42.png", data, "image/png")?
let data = s3.get(net, os, &b, "avatars/42.png")?     # fails with s3.NotFound(key), Denied, Failed or Network
let there = s3.exists(net, os, &b, key)?; s3.delete(net, os, &b, key)?
let url = s3.presign(b, "PUT", "uploads/" + name, 600, os.time())?  # a browser uploads there for 10 minutes
```

- Keys are any text, encoded in the URL as S3 expects. Amazon's endpoints get virtual-hosted URLs
  (`bucket.host`) when the bucket's name allows it; other endpoints get path-style URLs, which they
  all accept. R2's region is `"auto"`.
- `tests/run_s3.sh` compares 120 random requests per run (keys with every reserved character and
  Unicode, six endpoints, bodies up to 5,000 bytes, times up to 2100) with botocore's signatures and
  presigned URLs, and runs put, get, exists, delete and a wrong secret against moto's S3, which
  checks signatures.

**`mail`**: sending email over SMTP or through Resend's API.

```
import mail
var m = mail.message("App <hello@example.com>", "ada@example.com", "Your sign-in link", text)
m.html = page                                            # optional; also m.cc, m.bcc, m.reply_to
mail.send_smtp(net, os, mail.smtp("smtp.example.com", 587, user, password), m)?
let id = mail.send_resend(net, os.env("RESEND_API_KEY"), m)?
```

- SMTP: TLS from the start on port 465 (`cfg.implicit_tls`), else STARTTLS, which is required except
  for a server at `localhost` (a local relay); sign-in with PLAIN or LOGIN, only over TLS. A server
  that sends anything between its answer to STARTTLS and the handshake is refused (that's how a man
  in the middle would slip a command into the encrypted session).
- An address, name or subject with a line break is refused, so headers can't be injected. Names and
  subjects that aren't ASCII are RFC 2047 encoded words; bodies are UTF-8 in base64; with `html`, the
  message is `multipart/alternative`. Bcc recipients get it without appearing in the headers.
- `tests/run_mail.sh` sends through aiosmtpd (STARTTLS with sign-in, TLS from the start, a local
  relay) and a fake Resend, and reads what arrived with Python's `email` package.

**`sqlite`**: SQLite databases (a file, or `":memory:"`) through the sqlite3 C library, so it takes
the `Ffi` capability, and libsqlite3 where the program is built.

```
import sqlite
var db = sqlite.open(ffi, "app.db")?
sqlite.exec(ffi, &db, "create table if not exists users (id integer primary key, name text)", [])?
let n = sqlite.exec(ffi, &db, "insert into users (name) values (?)", ["ada"])?   # rows changed
let id = sqlite.last_id(ffi, db)
let rows = sqlite.query(ffi, &db, "select id, name from users where id > ?", ["0"])?
for r in 0..rows.count:
  print(sqlite.text(rows, r, "name") else "")     # nil for NULL
```

- As with `pg`, the SQL is a `const` parameter and values go as parameters (`?`), as text (`nil`
  is NULL); `get_int` and `get_float` read a column as a number. One statement per call; errors
  are SQLite's message. `tests/run_sqlite.sh` checks it against Python's sqlite3 module.
- `sqlite.run_sql(ffi, &db, sql)` is for SQL that can't be written in the program (a console, a tool
  a model calls): one statement as given, with no parameters, and a `Result` of columns and typed
  values (`sqlite.Null`, `Integer(n)`, `Real(x)`, `Text(s)`, `Blob(b)`) and the rows changed. It
  refuses more than one statement, as Python's sqlite3 does ("You can only execute one statement
  at a time."). `sqlite.in_transaction(ffi, db)` says whether one is open. `mcp/sqlite` uses both.

**`dir`**: a folder as a capability. `dir.open(fs, path)` needs `Fs`; the `Dir` it returns resolves
every path inside the folder, in the kernel, so "..", symlinks that lead out (or absolute ones) and
folders swapped during an operation can't reach anything outside.

```
import dir
let d = dir.open(fs, "/srv/data")?
let text = d.read("notes/today.txt")?      # paths are relative to the folder
d.save("out/report.txt", text)?            # creates or replaces in place; never through a symlink
for e in d.list("notes")?: print(e.kind + " " + e.name)    # sorted; kind "dir", "file", "link", "other"
let i = d.info("notes/today.txt")?         # kind, size, mode, modified, accessed, changed, created
d.mkdir("a/b/c")?                          # with any missing parents
d.rename("a.txt", d, "b.txt")?             # fails if b.txt exists: never replaces it
d.remove("b.txt")?
let p = d.real("notes")?                   # the absolute path, symlinks resolved (inside the folder)
```

- Linux uses `openat2` with `RESOLVE_BENEATH` (5.6 and later). Elsewhere, or with `VU_DIR_WALK=1`
  (for tests), each name is opened in turn and any symlink or `..` is refused. macOS gets the same
  result with one `openat` (`O_NOFOLLOW_ANY`) for a path of plain names whose folders are readable,
  and walks the rest.
- Only regular files are read or written: a FIFO or a device is refused. `link_info` describes a
  symlink itself; `info` follows it (inside the folder only). Errors read like Node's:
  `ENOENT: no such file or directory`.

**`stdio`**: `stdio.line()` is the next line of standard input (without its `"\n"`), or `nil` once
it has ended; `stdio.flush()` writes out what `print` and `write` have buffered. No capability.

**`json`**: JSON whose shape isn't known ahead, as a tree (`from_json(text, Type)` reads into a declared
type, and is faster).

```
import json
let v = json.parse(text)?                  # a json.Value: Null, Flag, Whole, Num, Text, Arr or Obj
let id = json.int_at(v, "id") else 0       # also str_at, num_at, bool_at, strs_at, at (a copy), has, keys
print(json.kind(v) + " " + json.stringify(v))
```

- `stringify` writes what JavaScript's `JSON.stringify` writes: keys in their order, numbers as
  JavaScript prints them (`1e+21`, `1.5e-7`, `100000000000000000000`), the same escapes, and invalid
  UTF-8 as U+FFFD. A key given twice keeps its first place and its last value, as `JSON.parse` does.
  Nesting deeper than 1000 levels is an error.

**`mcp`**: a Model Context Protocol server over stdio. It answers the protocol itself (the 2026-07-28
revision, with the version in each request's `_meta`, and the earlier ones that start with
`initialize`) and hands the program each tool call:

```
import mcp
import stdio
let s = mcp.server("my-server", "1.0.0", TOOLS)?    # TOOLS: the tools/list array as JSON text
while true:
  let line = stdio.line() else break
  match mcp.handle(s, line):
    mcp.Reply(text): mcp.send(text)
    mcp.ToolCall(c): mcp.send(mcp.result(s, c, mcp.text("done")))   # or mcp.tool_error(msg)
    mcp.PromptGet(_): continue                  # (only for a server with prompts)
    mcp.Quiet: continue
```

A program can answer other methods itself (resources, say): it names them in `s.extra` and gets
`mcp.Request(c, method)` with the request's params in `c.args`, answered with `mcp.reply(s, c,
fields)`; `mcp.notify(method, params)` sends a notification. With `s.unknown_tool = ""`, a call to a
tool that isn't listed comes to the program too.

A server with prompts gives them as JSON too (`mcp.set_prompts(&s, PROMPTS)?`) and gets
`mcp.PromptGet(c)` for each `prompts/get`, answered with `mcp.prompt_result(s, c, description,
text)` or `mcp.error_reply(c, code, message)`.

`mcp/filesystem/main.vu` is a whole server on it: the reference MCP filesystem server's 14 tools,
reaching only the folders it was started with; `mcp/time`, `mcp/fetch`, `mcp/sqlite` and `mcp/git` are more.

The standard library's own C (`dir`, `stdio`) is part of Vu, like the runtime: its modules may make the
`Ffi` they pass to their extern functions (`Ffi()`), which no program or package can.

## Not in v0

A `\w` that's Unicode in `re` (it's ASCII).
