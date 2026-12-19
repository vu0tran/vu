# The order pipeline: specification

One program: a batch job that takes a day's worth of shop data as text (a product catalog, orders, a
warehouse map and a set of business rules), checks it, joins it, sums it, ranks it, routes it,
computes statistics, writes invoices and applies rules, and prints one checksum line. Every
implementation of this document must print the same line for the same `N`.

The program generates its own input from a fixed seed (section 4), so nothing is read from disk.
Inputs are generated as **text** and then parsed back, as they would be if they came from files.

This document is the whole definition. A reference implementation in Rust is in `rust/`, but you
should not need it: where this text and the Rust disagree, report it.

Conventions used throughout:

- **Int** means a 64-bit signed integer. All integer arithmetic in this document is exact: no
  value overflows for `1 <= N <= 4,000,000` (section 17), except in the PRNG and the hash, which
  are defined with wrap-around (section 1).
- `a / b` on Ints is division truncated toward zero, `a % b` the remainder with the sign of `a`
  (as in C, Rust, Go and Vu). Every division in sections 4 to 16 has non-negative operands, except
  where the rules language says otherwise (section 13).
- "In order" means in increasing index order. Lists are 0-based.
- All text is ASCII. "Length" of a string means its length in bytes.
- `{x:05}` means x in decimal, padded on the left with zeros to at least 5 digits (Python's format).

## 0. Command line and output

```
pipeline [N] [--stages]
```

- `N`, the number of orders, defaults to `1000000`; it must be from 1 to 4,000,000.
- The program prints one line: `pipeline N=<N> checksum=<16 lowercase hex digits>`.
- With `--stages`, it first prints the ten stage lines (section 15), then that line.

The program has ten stages, numbered 0 to 9. Each stage feeds some values into its own
**digest** (section 1.3); the final checksum combines the ten digests (section 15). The stages are:

| # | name | what it computes |
|---|---|---|
| 0 | generate | the four input texts |
| 1 | parse | the catalog CSV and the order JSON lines |
| 2 | validate | typed orders, and a reject count per error kind |
| 3 | group | revenue by region, customer, day, and category x week |
| 4 | rank | top customers, top products, a full sort of the orders |
| 5 | graph | topological order, shortest paths, shipping cost per order |
| 6 | stats | per-region, per-category statistics; a least-squares fit |
| 7 | text | city and postal counts; one invoice per billable order |
| 8 | rules | parse the rules; evaluate them against every valid order |
| 9 | output | a JSON report; invoice hashes, deduplicated |

The stages are described in the order a program would naturally compute them, but the order of
computation is free: only the values fed to each digest matter. (The reference computes the
shipping costs of section 10.3 before stage 3, for instance.)

## 1. Integers, the random generator and the hash

### 1.1 The random generator: splitmix64

A generator has one 64-bit state. `next()` is:

```
state = state + 0x9E3779B97F4A7C15                      (wrapping)
z = state
z = (z XOR (z >>> 30)) * 0xBF58476D1CE4E5B9             (wrapping multiply)
z = (z XOR (z >>> 27)) * 0x94D049BB133111EB             (wrapping multiply)
return z XOR (z >>> 31)
```

`>>>` is a logical (zero-filling) right shift of the 64 bits. All of this is the same in signed
two's-complement arithmetic, if multiplication and addition wrap at 64 bits. As signed 64-bit
values the constants are `0x9E3779B97F4A7C15 = -7046029254386353131`,
`0xBF58476D1CE4E5B9 = -4658895280553007687`, `0x94D049BB133111EB = -7723592293110705685`.

`below(n)` (for `n >= 1`) draws one value and returns `(next() >>> 1) % n`: the top 63 bits as a
non-negative Int, modulo n. Each call to `below` draws exactly one `next()`. Nothing else draws.

`pick(list)` is `list[below(len(list))]`.

A generator "seeded with s" starts with `state = s`.

Test vector: seeded with 101, the first three `next()` values are `0xd1024a5fad64d717`,
`0x0466a7d0954b76a3`, `0x44c666b6b3e8ba5a`; with the same seed, the first three `below(25)` calls
return 5, 10, 16.

### 1.2 The hash: FNV-1a 64

```
h = 0xcbf29ce484222325          (signed: -3750763034362895579)
for each byte b:  h = (h XOR b) * 0x100000001b3      (wrapping multiply; 0x100000001b3 = 1099511628211)
```

Written as hex, a hash is always its 64 bits as an unsigned number, in 16 lowercase hex digits with
leading zeros (a negative signed value must not print with a minus sign). Test vectors:
FNV of the empty string is `cbf29ce484222325`, of `a` is `af63dc4c8601ec8c`, of `12;-5;` is
`bdfde93bcd51c0a2`.

### 1.3 Digests

Each stage has a digest: an FNV-1a 64 hash, started at the offset basis above, over a stream of
bytes. Values are **fed** to it in a stated order:

- feeding an Int appends its decimal text (with a leading `-` if negative, no `+`, no leading
  zeros) followed by one `;` byte;
- feeding a string appends its bytes followed by one `;`;
- feeding a hash (only in stage 9) appends its 16 hex digits followed by one `;`.

So feeding the Int 12 and then the Int -5 hashes the bytes `12;-5;`. A digest can be computed by
building that text and hashing it at the end, or by hashing as you go: the result is the same.

## 2. Tables

These lists are fixed. A value's **index** is its position in its list (0-based), and the
documents call it by that index where they say "index".

```
REGIONS    = NA, EU, APAC, LATAM, MEA, OCE
STATUSES   = pending, paid, shipped, delivered, cancelled, refunded
PAYMENTS   = card, paypal, bank, cod, giftcard
CATEGORIES = books, music, video, games, toys, garden, tools, kitchen, bath, bedding,
             office, pets, sports, outdoor, auto, beauty, health, grocery, baby, electronics
CITIES     = Springfield, Riverside, Fairview, Georgetown, Salem, Madison, Clinton, Franklin,
             Greenville, Bristol, Oxford, Arlington, Ashland, Burlington, Manchester, Milton,
             Newport, Dover, Lake Forest, San Marco, Port Royal, New Haven, Glen Ellyn, El Paso
STREETS    = Oak, Maple, Pine, Cedar, Elm, Washington, Lake, Hill, Park, Main, Church,
             River, Sunset, Highland, Mill, Spring
SUFFIXES   = St, Ave, Rd, Blvd, Ln
COUPONS    = SAVE5, SAVE10, SAVE20, FREESHIP, VIP, WELCOME
OPS        = <, <=, >, >=, ==, !=
REJECTS    = bad_json, bad_date, bad_field, bad_sku, unknown_sku, bad_qty, bad_address
```

(There are 6 regions, 6 statuses, 5 payments, 20 categories, 24 cities, 16 streets, 5 suffixes,
6 coupons, 6 ops and 7 reject kinds. Four cities have two words.)

Constants: `NUM_PRODUCTS = 50000`, `NUM_NODES = 300`, `NUM_HUBS = 10`, `NUM_RULES = 300`,
`FIRST_DAY = 19723` (the day number of 2024-01-01), `NUM_DAYS = 731`, and
`CUSTOMERS = 100 + N / 10`.

An order is **billable** when its status is `paid`, `shipped` or `delivered` (indexes 1 to 3).

## 3. Calendar

A **day number** is the number of days since 1970-01-01 in the proleptic Gregorian calendar
(1970-01-01 is day 0, 2024-01-01 is day 19723). Leap years: divisible by 4 and not by 100, or
divisible by 400. Days in a month: 31, except April, June, September, November (30) and
February (28, or 29 in a leap year).

- `week(d) = (d + 3) / 7` (weeks start on Monday; day 0 was a Thursday).
- `dow(d) = (d + 3) % 7` (0 is Monday, 6 is Sunday).
- `date(d)` is the text `YYYY-MM-DD` of day d (`{y:04}-{m:02}-{d:02}`).

Any correct conversion works. One that does (Howard Hinnant's), with `/` here being floor division
for the negative case, which never occurs in this program:

```
days_from_civil(y, m, d):           # m 1..12, d 1..31
  if m <= 2: y = y - 1
  era = y / 400;  yoe = y - era * 400
  doy = (153 * (m - 3 if m > 2 else m + 9) + 2) / 5 + d - 1
  doe = yoe * 365 + yoe / 4 - yoe / 100 + doy
  return era * 146097 + doe - 719468

civil_from_days(z):
  z = z + 719468
  era = z / 146097;  doe = z - era * 146097
  yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
  y = yoe + era * 400
  doy = doe - (365 * yoe + yoe / 4 - yoe / 100)
  mp = (5 * doy + 2) / 153
  d = doy - (153 * mp + 2) / 5 + 1
  m = mp + 3 if mp < 10 else mp - 9
  return (y + 1 if m <= 2 else y, m, d)
```

## 4. Stage 0: generate

Four texts are generated: the **catalog**, the **graph**, the **rules** and the **orders**. Each is
a sequence of lines, every line (including the last) ending in `\n`. Each text has its own
generators; nothing is shared between them, so they can be generated in any order.

### 4.1 The catalog (generator seeded with 101)

The first line is `sku,category,price_cents,weight_g,warehouse`. Then, for each product
p = 0 .. 49999, in order, draw:

1. the SKU: `a = below(25)`, `b = below(26)`, `num = below(100000)`; the SKU is the letter
   `'A' + a`, the letter `'A' + b`, `-`, and `{num:05}` (for example `FH-32141`). If that SKU was
   already given to an earlier product, draw all three again (a, b, num, in that order) until the
   SKU is new;
2. `category = below(20)` (an index into CATEGORIES);
3. `weight = 50 + below(20000)` (grams);
4. `price = 199 + weight / 4 + below(5000)` (cents);
5. `warehouse = 10 + below(290)` (a node of the graph, never one of the hubs 0..9).

and write the line `{sku},{category name},{price},{weight},{warehouse}`. Product p's **index** is p.
The first SKU letter is never `Z`.

The catalog starts:

```
sku,category,price_cents,weight_g,warehouse
FH-32141,kitchen,4378,13714,84
XT-27000,tools,5745,11103,96
MH-72051,beauty,6440,18190,175
```

### 4.2 The warehouse graph (generator seeded with 202)

300 nodes, 0 .. 299. Two kinds of line: `road U V C` is an undirected road between nodes U and V
with cost C; `dep U V` says warehouse U supplies warehouse V (U must come before V). In this order:

1. For v = 1 .. 299: `u = below(v)`, `c = 1 + below(100)`; write `road {u} {v} {c}`. (This makes
   every node reachable from every other.)
2. 900 times: `u = below(300)`, `v = below(300)`; if `u == v` then `v = (v + 1) % 300`;
   `c = 1 + below(100)`; write `road {u} {v} {c}`.
3. A permutation: `P = [0, 1, ..., 299]`; for i = 299 down to 1: `j = below(i + 1)`, swap `P[i]`
   and `P[j]`.
4. 600 times: `a = below(300)`, `b = below(300)`; if `a == b` then `b = (b + 1) % 300`; write
   `dep {P[min(a, b)]} {P[max(a, b)]}`.

So the graph text has 1199 `road` lines followed by 600 `dep` lines. The same road or dep may
appear more than once; every line counts. Because every dep goes from an earlier to a later
position of P, the deps form a directed acyclic graph.

### 4.3 The rules (generator seeded with 303)

For id = 1 .. 300, in order: `region = pick(REGIONS)`, `payment = pick(PAYMENTS)`, then
`k = below(10)`: if `k < 7` the rule is a `discount` with `amount = 5 * (1 + below(20))` (basis
points), otherwise a `fraud` rule with `amount = 5 * (1 + below(10))` (score points). Then the
condition text is `LEAF + " and " + COND(0)` (the LEAF's draws first), generated by the functions below, and the line is

```
rule {id} {region} {payment} {discount|fraud} {amount}: {condition}
```

`COND(depth)`: if `depth >= 2`, return `LEAF` (without drawing anything else first). Otherwise
`k = below(10)`:

- k = 0, 1, 2: `"(" + COND(depth+1) + " and " + COND(depth+1) + ")"`
- k = 3, 4: `"(" + COND(depth+1) + " or " + COND(depth+1) + ")"`
- k = 5: `"not " + COND(depth+1)`
- k = 6 .. 9: `LEAF`

Each sub-call's draws happen in the order of the text (left part entirely before right part).

`LEAF`: `t = below(11)`, then, by t (draws are made in the order they appear in the text; `op`
is `pick(OPS)`):

| t | text | draws |
|---|---|---|
| 0 | `total {op} {100 * (5 + below(300))}` | op, then the number |
| 1 | `qty {op} {1 + below(12)}` | op, then the number |
| 2 | `weight / 1000 {op} {below(60)}` | op, then the number |
| 3 | `ship * 2 + items {op} {below(4000)}` | op, then the number |
| 4 | `dow == {below(7)}` | |
| 5 | `c = below(7)`: if c < 6, `coupon == "{COUPONS[c]}"`; if c = 6, `coupon != ""` | |
| 6 | `hour {op} {below(24)}` | op, then the number |
| 7 | `(total - maxline) % 7 == {below(7)}` | |
| 8 | `status != "{pick(STATUSES)}"` | |
| 9 | `-total + {100 * below(300)} {op} customer % 1000` | the number, then op |
| 10 | `city == "{pick(CITIES)}"` | |

The rules text starts:

```
rule 1 OCE paypal discount 25: status != "delivered" and ((total == 9300 and status != "cancelled") or (status != "refunded" and dow == 0))
rule 2 APAC card discount 75: ship * 2 + items < 1467 and city == "Manchester"
rule 3 NA cod discount 30: weight / 1000 > 26 and total == 19600
```

### 4.4 The orders

There are N orders, i = 0 .. N-1, one line each, in order. Order i has id `i + 1`. Each order uses
two generators: its **choice** generator A, seeded with `10000000 + 2*i`, and a **body**
generator seeded with `10000001 + 2*src`, where src is found as follows. With A, in this order:

1. `d = A.below(1000)` (always drawn). If `d < 8` and `i > 0`, the order is a **resubmission**:
   `src = i - 1 - A.below(min(i, 1000))`. Otherwise `src = i`.
2. `e = A.below(1000)`. If `e < 12`, the order is **malformed** with kind `m = A.below(8)`.
3. Generate the body (4.5) from the body generator seeded with `10000001 + 2*src`.
4. If malformed, make the malformation's further draws from A (4.6).

A resubmission has the same body as order src would have had before any malformation (its body
generator is the same), with its own id and its own malformation, if any. This is how identical
invoices arise.

### 4.5 An order's body

With the body generator, in this order:

1. `customer = 1 + below(CUSTOMERS)`
2. `day = FIRST_DAY + below(731)` (so 2024-01-01 .. 2025-12-31)
3. `sec = below(86400)` (second of the day)
4. `region = pick(REGIONS)`
5. `house = 1 + below(9999)`
6. `street = pick(STREETS)`
7. `suffix = pick(SUFFIXES)`
8. if `below(100) < 20`: `apt = 1 + below(500)`; otherwise no apartment (and no draw)
9. `city = pick(CITIES)`
10. `zip5 = below(100000)`
11. if `below(100) < 25`: `plus4 = below(10000)`; otherwise none
12. `s = below(100)`; status is `pending` if s < 10, `paid` if s < 25, `shipped` if s < 55,
    `delivered` if s < 85, `cancelled` if s < 93, else `refunded`
13. `payment = pick(PAYMENTS)`
14. `count = 1 + below(5)`; then for each of the `count` items, in order:
    `h = below(2)`; the product index is `below(1000)` if h = 0, else `below(50000)`; then
    if `below(20) == 0`, `qty = 5 + below(46)`, else `qty = 1 + below(4)`. The item's SKU is that
    product's SKU from 4.1. (Items may repeat a product.)
15. if `below(100) < 30`: `coupon = pick(COUPONS)`; otherwise no coupon.

The timestamp is `{date(day)}T{sec/3600:02}:{sec/60%60:02}:{sec%60:02}Z`, for example
`2024-10-17T02:32:56Z`. The address is
`{house} {street} {suffix}` + (`, Apt {apt}` if there is one) + `, {city}` + ` {zip5:05}` +
(`-{plus4:04}` if there is one), for example `6835 River Ln, Salem 54657` or `6758 Elm Rd, Apt 112, Greenville 88048-2190`.

### 4.6 Malformations

By kind m (draws from A, after the body). For m = 2 to 7 the change is made to the body's values
before the line is written (the body's own draws are unchanged); for m = 0 and 1 it is made to the
written line:

| m | reject kind it causes | change |
|---|---|---|
| 0 | bad_json | after writing the line (4.7), keep only its first `len / 2` bytes (len = the line's length without `\n`) |
| 1 | bad_json | after writing the line, append one `}` |
| 2 | bad_date | `v = A.below(4)`; in the timestamp text: v=0: bytes 5..6 (the month) become `13`; v=1: bytes 8..9 (the day) become `32`; v=2: bytes 0..9 (the date) become `2025-02-29`; v=3: byte 10 (`T`) becomes a space |
| 3 | bad_field | `v = A.below(3)`: v=0: region becomes `XX`; v=1: status becomes `lost`; v=2: payment becomes `barter` |
| 4 | bad_sku | `k = A.below(count)`: item k's SKU is written in lowercase (`ab-12345`) |
| 5 | unknown_sku | `k = A.below(count)`: item k's SKU has its first letter replaced by `Z` (`ZB-12345`) |
| 6 | bad_qty | `k = A.below(count)`, then `q = A.below(5)`: item k's qty becomes `-q` (so 0, -1 .. -4) |
| 7 | bad_address | `v = A.below(2)`: v=0: the address is written without the space, zip5 and plus4: it ends with the city; v=1: in place of ` {zip5:05}` and any plus4, the address ends with ` {zip5 / 10:04}` (four digits), even if the body drew a plus4 |

(Byte positions count from 0; "bytes 5..6" are the two bytes at positions 5 and 6.)

### 4.7 An order's line

The line is JSON with no whitespace, keys in this order, and `coupon` present only when there is a
coupon. The first line at N = 1000 (customer ids depend on N through CUSTOMERS):

```
{"id":1,"customer":163,"ts":"2024-10-17T02:32:56Z","region":"OCE","address":"6835 River Ln, Salem 54657","status":"pending","payment":"cod","items":[{"sku":"RH-12878","qty":1},{"sku":"MQ-44098","qty":3}],"coupon":"WELCOME"}
```

Ints are written in plain decimal (a `-` for the negative quantities of 4.6). No string contains a
`"`, a `\` or a control character, so nothing is escaped. The next two lines at N = 1000 are:

```
{"id":2,"customer":111,"ts":"2025-03-17T11:51:22Z","region":"NA","address":"8375 Lake Rd, Apt 320, Glen Ellyn 11287","status":"cancelled","payment":"card","items":[{"sku":"WJ-24045","qty":2},{"sku":"GJ-18156","qty":3},{"sku":"LN-94008","qty":2},{"sku":"OQ-34720","qty":3},{"sku":"AA-61617","qty":2}]}
{"id":3,"customer":152,"ts":"2025-12-25T09:20:05Z","region":"LATAM","address":"157 Mill Ln, Ashland 88791","status":"delivered","payment":"cod","items":[{"sku":"SY-38265","qty":2},{"sku":"TP-66682","qty":2},{"sku":"KB-85611","qty":3}]}
```

### 4.8 Stage 0 digest

Feed, in order: the catalog text (as one string), the graph text, the rules text, the orders text's
total length in bytes (an Int, newlines included), and then, for every order line whose index i
(0-based) satisfies `i % 1000 == 0`, that line as a string, without its `\n`.

## 5. Stage 1: parse

### 5.1 The catalog

Skip the header line; split each other line on `,` into five fields: SKU, category name (map it to
its index in CATEGORIES), price, weight, warehouse. Row r (0-based, after the header) is product r.

### 5.2 Order lines

Each order line is parsed as JSON. A line is **JSON-OK** when all of this holds, and otherwise it is
rejected as `bad_json`:

- The whole line is exactly one JSON value, an object, with nothing before or after it. (The lines
  use a subset of JSON: objects, arrays, strings and integers, with no whitespace anywhere, no
  escapes in strings, and integers of the form `-?[0-9]+`. A strict parser of that subset is
  enough; a full JSON parser gives the same answers on these lines.)
- It has the keys `id` (an integer), `customer` (an integer), `ts`, `region`, `address`, `status`,
  `payment` (strings), and `items`: a non-empty array whose elements are objects that each have
  `sku` (a string) and `qty` (an integer).
- If it has `coupon`, that is a string. A line without `coupon` has no coupon.
- Other keys, in the order or in an item, are ignored; an integer is any `-?[0-9]+` that fits in an
  Int (`-0` and `01` would be accepted). The generator never writes such things.

(The generator never writes other keys, repeated keys, `null`, booleans, floats or whitespace;
the only lines that fail are the two bad_json malformations, which a full JSON parser rejects too.)

### 5.3 Stage 1 digest

Feed, in order:

1. the number of products (50000), the sum of their prices, the sum of their weights, the sum of
   their warehouse numbers;
2. the number of order lines (N);
3. over the JSON-OK lines only: their number; the sum of `id`; the sum of `customer`; the total
   number of items; the sum of every item's `qty` (negative ones included); the sum of the lengths
   of `address`; the number of lines with a coupon.

## 6. Stage 2: validate

Each JSON-OK line becomes a **valid order**, or is rejected with exactly one kind: the first check
that fails, in this order.

1. `bad_date`: `ts` must be exactly 20 bytes of the form `YYYY-MM-DDTHH:MM:SSZ`: digits at positions
   0-3, 5-6, 8-9, 11-12, 14-15, 17-18, `-` at 4 and 7, `T` at 10, `:` at 13 and 16, `Z` at 19; the
   month 1..12, the day from 1 to the days in that month of that year, hour 0..23, minute 0..59,
   second 0..59. The order's `day` is the day number of the date, its `sec` is
   `hour*3600 + minute*60 + second`.
2. `bad_field`: `region` must be one of REGIONS, `status` one of STATUSES, `payment` one of
   PAYMENTS (exact, case-sensitive). They become indexes.
3. `bad_sku`: every item's `sku` must match the regular expression `[A-Z]{2}-[0-9]{5}` in full
   (Python `re.fullmatch`).
4. `unknown_sku`: every item's `sku` must be a catalog SKU. Each item becomes a **line**: (product
   index, qty).
5. `bad_qty`: every item's `qty` must be at least 1.
6. `bad_address`: the address must contain a match of

   ```
   , ([A-Z][a-z]+(?: [A-Z][a-z]+)*) ([0-9]{5}(?:-[0-9]{4})?)$
   ```

   (Python `re.search`; no address contains a newline). Group 1 is the order's **city** and group 2
   its **postal** code. (Since a city can't contain a comma, the match, when there is one, starts at
   the last `, ` of the address.)

Lines that aren't JSON-OK count as `bad_json`. So every one of the N lines ends up either a valid
order or in exactly one of the seven REJECTS kinds. Valid orders keep their input order.

### 6.1 Stage 2 digest

Feed, in order: the number of valid orders; the seven reject counts in REJECTS order; over valid
orders, the sum of `day`, the sum of `week(day)`, the sum of `sec`; then the number of valid orders
in each region (6 Ints, REGIONS order), in each status (6, STATUSES order), and with each payment
(5, PAYMENTS order).

## 7. Values derived for each valid order

For a line (product p, qty q), the **line total** is `price(p) * q`. For a valid order:

- `subtotal` = the sum of its line totals;
- `weight` = the sum of `weight(p) * q` over its lines;
- `qty` = the sum of q over its lines; `items` = its number of lines;
- `maxline` = the largest of its line totals;
- `hour` = `sec / 3600`;
- `ship`, the shipping cost: section 10.3.

## 8. Stage 3: group (billable orders only)

Over the **billable** valid orders, compute:

- per region: the number of billable orders and the revenue (the sum of `subtotal`);
- per customer: the revenue (the sum of `subtotal` of that customer's billable orders);
- per day number: the revenue;
- per (category, week) pair: the sum of the line totals of every line whose product has that
  category, of an order with that `week(day)`.

**This stage must be computed per region in parallel** (section 16): each region's orders are
grouped separately, and the per-region maps are then merged (by adding) in region order.

Stage 3 digest. Feed, in order:

1. for each region in REGIONS order: its billable count, its revenue;
2. for each customer that has at least one billable order, in increasing customer id: the id, the
   revenue;
3. for each day number that has at least one billable order, increasing: the day number, the revenue;
4. for each (category, week) pair with at least one line, ordered by category index, then week:
   the category index, the week, the sum.

## 9. Stage 4: rank

- **Top customers**: all customers of stage 3 (those with billable revenue), ordered by revenue,
  largest first; equal revenue by smaller id first. Keep the first 100 (or all, if fewer).
- **Top products**: each product's **units** is the sum of `qty` over the lines of billable orders
  that are of that product. Order the products with units > 0 by units, largest first; equal units
  by SKU in byte order (`AB-...` before `AC-...`). Keep the first 100 (or all, if fewer).
- **Order sort**: all valid orders (billable or not), sorted by region index ascending, then day
  ascending, then subtotal **descending**, then id ascending.

Stage 4 digest. Feed, in order: for each top customer, its id and revenue; for each top product, its
SKU (a string) and its units; then the id of every valid order in the sorted order.

## 10. Stage 5: graph

### 10.1 Topological order

Over the 300 nodes and the `dep` edges (a `dep U V` line is an edge U -> V; a line that appears
twice is two edges, both counted in V's in-degree), repeatedly take the **smallest-numbered** node
whose remaining in-degree is 0, append it to the order, and remove its outgoing edges (lowering
each target's in-degree by one per edge). The result has all 300 nodes. (This is Kahn's algorithm
with a min-priority queue.)

### 10.2 Shortest paths

The `road` lines form an undirected graph with non-negative costs (a road may appear more than once).
The **hubs** are nodes 0 .. 9. For each hub, compute the least total cost from the hub to every
node (Dijkstra). Every node is reachable. Region r's depot is hub r (so hubs 0..5 are the depots of
NA, EU, APAC, LATAM, MEA, OCE; hubs 6..9 serve only for the digest).

### 10.3 Shipping cost

For every **valid** order (billable or not): for each of its lines (product p, qty q), the line's
shipping cost is `dist(hub = order's region index, warehouse(p)) * ((weight(p) * q + 999) / 1000)`
(the road cost times the started kilograms). The order's `ship` is the sum over its lines.

### 10.4 Stage 5 digest

Feed, in order: the 300 node ids in topological order; for each hub 0..9, its distances to nodes
0..299 (3000 Ints, hub by hub); for each region in REGIONS order, the sum of `ship` over the valid
orders of that region; the largest `ship` of any valid order, and the id of the valid order with
it (on a tie, the smallest id).

## 11. Stage 6: stats

**This stage must be computed per region in parallel** (section 16).

For each region and each category: take the line totals of every line of the region's **billable**
orders whose product has that category (a list of `n` Ints, possibly empty). When `n > 0`:

- `sum` = their sum; `sumsq` = the sum of their squares (Ints);
- `mean_micro = sum * 1000000 / n` (Int division);
- the variance, computed in 64-bit IEEE floats in exactly this order, with `a = float(sum)`,
  `b = float(sumsq)`, `c = float(n)` (each the nearest double to the Int):
  `var = (b - a * a / c) / c`, that is: `t1 = a * a`, `t2 = t1 / c`, `t3 = b - t2`, `var = t3 / c`;
  no fused multiply-add;
- `variance = trunc(var)` (truncated toward zero, to an Int);
- `std_milli = trunc(sqrt(max(var, 0.0)) * 1000.0)` (`sqrt` is the correctly rounded IEEE square
  root);
- `median`: sort the n values; if n is odd, the middle one (index n/2); if even, `(v[n/2 - 1] +
  v[n/2]) / 2` (Int division).

**A least-squares fit of price against weight** over the whole catalog (all 50000 products, not
per region): with Ints `sx = sum of weights`, `sy = sum of prices`, `sxx = sum of weight*weight`,
`sxy = sum of weight*price`, and then in floats `n = float(50000)`, `fx = float(sx)`,
`fy = float(sy)`, `fxx = float(sxx)`, `fxy = float(sxy)`:

```
slope     = (n * fxy - fx * fy) / (n * fxx - fx * fx)
intercept = (fy - slope * fx) / n
```

each operation rounded in turn, left to right as parenthesized (`n * fxy` and `fx * fy` are separate
products; no fused multiply-add). Then `slope_micro = trunc(slope * 1000000.0)` and
`intercept_micro = trunc(intercept * 1000000.0)`. (They are 250887 and 2683884581 at every N.)

Stage 6 digest. For each region in REGIONS order, for each category in CATEGORIES order, when
`n > 0`, feed these 8 Ints: region index, category index, n, sum, mean_micro, variance, std_milli,
median. Then feed slope_micro and intercept_micro.

## 12. Stage 7: text

- For each city in CITIES order, the number of valid orders whose city (section 6) is that city.
- The number of valid orders whose postal code has the `-dddd` part (10 bytes long).
- An **invoice** for every **billable** order, in input order. The invoice is this text, each line
  ending in `\n`, where `money(c)` is `{c / 100}.{c % 100:02}` (amounts are never negative) (so 4378 is `43.78` and 5 is `0.05`):

  ```
  INVOICE
  customer: C{customer:07}
  date: {date(day)}
  ship to: {city} {postal}
  region: {region name}
  payment: {payment name}
  {sku} x{qty} @ {money(price)} = {money(line total)}      <- one line per order line, in order
  subtotal: {money(subtotal)}
  shipping: {money(ship)}
  total: {money(subtotal + ship)}
  ```

  At N = 1000 the first invoice (order 3; for other N >= 3 only its customer line changes) is:

  ```
  INVOICE
  customer: C0000152
  date: 2025-12-25
  ship to: Ashland 88791
  region: LATAM
  payment: cod
  SY-38265 x2 @ 44.70 = 89.40
  TP-66682 x2 @ 14.22 = 28.44
  KB-85611 x3 @ 52.31 = 156.93
  subtotal: 274.77
  shipping: 51.96
  total: 326.73
  ```

  (The invoice doesn't contain the order id, so a resubmitted order gives the same text as its
  original when both are billable.) Each invoice's **hash** is the FNV-1a 64 of its text.

Stage 7 digest. Feed, in order: the 24 city counts; the plus4 count; the number of invoices; the sum
of the invoices' lengths in bytes.

## 13. Stage 8: rules

### 13.1 Syntax

Each line of the rules text is `rule {id} {REGION} {PAYMENT} {kind} {amount}: {condition}`: split
the line at the first `: `; the part before is six fields separated by single spaces.

The condition is an expression. Tokens, separated by any number of spaces:

- an integer: one or more digits `[0-9]+` (no sign: `-` is an operator);
- a string: `"` then any bytes up to the next `"` (no escapes; may be empty: `""`);
- a word: `[a-z_]+`. The words `and`, `or`, `not` are keywords; any other word is a field name;
- the symbols `==` `!=` `<=` `>=` `<` `>` `+` `-` `*` `/` `%` `(` `)` (two-byte symbols are
  matched before one-byte ones).

Grammar, lowest precedence first (`{ }` is repetition, `[ ]` optional); binary operators
associate to the left:

```
or    := and { "or" and }
and   := not { "and" not }
not   := "not" not | cmp
cmp   := sum [ ("==" | "!=" | "<" | "<=" | ">" | ">=") sum ]
sum   := term { ("+" | "-") term }
term  := unary { ("*" | "/" | "%") unary }
unary := "-" unary | atom
atom  := INTEGER | STRING | FIELD | "(" or ")"
```

So `not` binds looser than a comparison (`not hour == 5` is `not (hour == 5)`) and tighter than
`and`; `-total + 900 >= customer % 1000` is `((-total) + 900) >= (customer % 1000)`.

### 13.2 Values and fields

A value is an Int, a string or a Bool. The fields of a valid order are:

| field | type | value |
|---|---|---|
| `total` | Int | subtotal (section 7) |
| `items` | Int | number of lines |
| `qty` | Int | sum of quantities |
| `weight` | Int | weight in grams |
| `ship` | Int | shipping cost (10.3) |
| `hour` | Int | `sec / 3600` |
| `dow` | Int | `dow(day)` |
| `customer` | Int | customer id |
| `maxline` | Int | largest line total |
| `region` | string | region name |
| `status` | string | status name |
| `payment` | string | payment name |
| `coupon` | string | the coupon, or `""` when the order has none |
| `city` | string | the city from section 6 |

Arithmetic (`+ - * / %` and unary `-`) is on Ints, with `/` truncating toward zero and `%` taking
the sign of its left operand (as in C); `x / 0` and `x % 0` are 0. No generated rule can overflow.
A comparison of two Ints compares numbers; of two strings compares bytes (only `==` and `!=` occur
in generated rules). `and`, `or`, `not` take and give Bools; `and` and `or` may stop early (nothing
has side effects, so it changes no result). Generated rules are always well-typed: comparisons
between values of the same type, arithmetic on Ints, the condition a Bool, field names from the
table. An implementation may assume this.

### 13.3 Applying the rules

A rule **applies** to a valid order when the rule's region and payment are the order's. For every
valid order (billable or not), go through the rules that apply to it, in id order, and evaluate each
condition. When it is true, the rule **hits** the order:

- a `discount` rule adds `subtotal * amount / 10000` (Int division, per hit) to the order's raw
  discount;
- a `fraud` rule adds `amount` to the order's fraud score.

The order's **discount** is `min(raw discount, subtotal / 2)`. The order is **flagged** when its
fraud score is at least 100.

Stage 8 digest. Feed, in order: the number of rules (300); for each rule in id order, its id and its
number of hits (over all valid orders); the sum of all orders' discounts; the number of flagged
orders; the sum of all orders' fraud scores.

## 14. Stage 9: output

- The **unique invoices**: the number of distinct hashes among the invoice hashes of stage 7 (a set
  of hashes). `duplicate_invoices` = number of invoices - unique invoices.
- The **hash sum**: the sum of all invoice hashes, wrapping at 64 bits.
- The **report**: one line of JSON, no whitespace, keys in exactly this order:

```
{"orders":N,"valid":V,"billable":B,
 "rejected":{"bad_json":..,"bad_date":..,"bad_field":..,"bad_sku":..,"unknown_sku":..,"bad_qty":..,"bad_address":..},
 "revenue":{"NA":..,"EU":..,"APAC":..,"LATAM":..,"MEA":..,"OCE":..},
 "top_customers":[[id,revenue],...],
 "top_products":[["SKU",units],...],
 "topo_first":[n0,...,n9],
 "delivery_total":D,
 "fit":{"slope_micro":..,"intercept_micro":..},
 "discount_total":..,"fraud_flags":..,
 "invoices":I,"unique_invoices":U,"duplicate_invoices":I-U}
```

(shown on several lines here; the real report is one line with nothing between the tokens).
`valid`, `billable` and `revenue` are from stages 2 and 3; `top_customers` and `top_products` are
the first 10 of stage 4's lists (fewer if the lists are shorter; `[]` if empty); `topo_first` is
the first 10 nodes of the topological order; `delivery_total` is the sum of `ship` over all valid
orders; `discount_total` and `fraud_flags` are from stage 8. All numbers are Ints in decimal.

The report for N = 1000 is in section 18.

Stage 9 digest. Feed, in order: the report (a string), the hash sum (as a hash: 16 hex digits),
the number of unique invoices (an Int).

## 15. The checksum

Each stage's line is `stage {k} {name} {digest as 16 hex digits}`, k = 0..9, with the names of
section 0 (`generate`, `parse`, `validate`, `group`, `rank`, `graph`, `stats`, `text`, `rules`,
`output`), for example `stage 3 group 7300ae19e664dd43`. The **checksum** is the FNV-1a 64 of the
ten lines, each followed by `\n`, concatenated in order (k = 0 first). `--stages` prints those
ten lines, as they are hashed, before the result line.

## 16. Parallelism

Stages 3 and 6 are defined per region: each region's billable orders produce that region's part,
and the parts are combined in REGIONS order. Implementations must compute these two stages with a
loop over the six regions whose passes run in parallel (in Vu, a `par for` over the regions, or
another parallel loop over them), each pass touching only its own region's results, then merge.
Every merged value is a sum of Ints or a value computed from a single region, so the result can't
depend on the number of threads. Everything else may be sequential or parallel, as the
implementation likes.

## 17. Sizes and overflow

At `N <= 4,000,000`, every Int stays far inside 64 bits:

- a line total is at most 50 * 10210 = 510,500 (the largest price is 199 + 20049/4 + 4999 = 10210);
  a subtotal at most 5 lines of that, 2,552,500; revenue sums at most 4,000,000 times that,
  about 1.1 * 10^13;
- a shortest path is at most 299 * 100 = 29,900; a line's started kilograms at most
  ceil(50 * 20049 / 1000) = 1003; so `ship` is at most 5 * 29,900 * 1003, about 1.5 * 10^8;
- in stage 6, a (region, category) cell's `sumsq` is at most (its number of lines) * 510,500^2,
  and `sum * 1000000` at most (its number of lines) * 5.1 * 10^11. With this generator a cell holds
  about 1/120 of the billable lines: measured at N = 4,000,000, the largest cell `sum` is about
  1.7 * 10^9 (so `sum * 1000000` about 1.7 * 10^15) and the largest `sumsq` about 1.5 * 10^14;
- in the fit, `sxx` and `sxy` are below 2.1 * 10^13;
- in the rules, `ship * 2 + items` is below 4 * 10^8, and a discount hit's
  `subtotal * amount` below 2.6 * 10^8.

Only the PRNG and the hashes wrap, by definition.

## 18. Expected values

N = 1000 (`pipeline 1000 --stages`):

```
stage 0 generate 56375184c75a48b9
stage 1 parse c6f4f4e91150f331
stage 2 validate d2607266aaf7aca1
stage 3 group 7300ae19e664dd43
stage 4 rank fa027e05ff3dde5e
stage 5 graph 9e55a2ae2d572114
stage 6 stats be71bee7a75610d2
stage 7 text 4a7902a156e2f39d
stage 8 rules 8a35d79ac6159b43
stage 9 output d884d955bb0e9fb1
pipeline N=1000 checksum=337da67ffae0a033
```

The report at N = 1000:

```
{"orders":1000,"valid":988,"billable":737,"rejected":{"bad_json":1,"bad_date":1,"bad_field":3,"bad_sku":0,"unknown_sku":4,"bad_qty":2,"bad_address":1},"revenue":{"NA":5840434,"EU":7575014,"APAC":7037903,"LATAM":7201970,"MEA":7437062,"OCE":7776668},"top_customers":[[118,979779],[131,825011],[115,774816],[58,731267],[15,715638],[49,670556],[103,654849],[133,621106],[95,620246],[187,602291]],"top_products":[["SI-16469",51],["KQ-07780",49],["TK-56797",49],["XX-95816",49],["IH-97525",48],["UH-97074",48],["VP-81546",48],["JP-57219",47],["OA-79088",47],["SE-16859",47]],"topo_first":[0,2,3,4,5,17,19,21,28,31],"delivery_total":8852868,"fit":{"slope_micro":250887,"intercept_micro":2683884581},"discount_total":377742,"fraud_flags":12,"invoices":737,"unique_invoices":734,"duplicate_invoices":3}
```

N = 1,000,000 (the default; `pipeline --stages`):

```
stage 0 generate 6fdf29c6c18c7da8
stage 1 parse 28d907ff8c22d245
stage 2 validate 96c3fb94e7a0a3dd
stage 3 group 433e14a33832b964
stage 4 rank 07ba2e1deb169d57
stage 5 graph 102b4a64f023a687
stage 6 stats 49040eb0d7abe7f0
stage 7 text 42ae933220073a7f
stage 8 rules 1f08ee02a9d05067
stage 9 output 8bc6d7803e3580e4
pipeline N=1000000 checksum=129e86930f1b427f
```
