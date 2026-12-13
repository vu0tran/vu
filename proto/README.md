# vuproto: Protocol Buffers for Vu

`vuprotoc.vu` reads `.proto` files and writes a Vu module: a struct per message, an enum per enum,
and functions to encode and decode them. `wire.vu` is the runtime those modules import (varints,
zigzag, fixed32/64, length-delimited values, keys, skipping unknown fields, Float bits).

```
vu run proto/vuprotoc.vu --out gen shapes.proto     # writes gen/shapes_pb.vu (-I DIR for imports)
cp proto/wire.vu gen/
```

```
import shapes_pb
from shapes_pb import Shape, Point, CIRCLE

fn main(fs: Fs) throws:
  let s = Shape(name: "c1", kind: CIRCLE, center: Point(x: 1, y: 2), tags: ["a", "b"])
  let bs = shapes_pb.Shape_encode(s)               # [Byte]
  fs.write("shape.bin", bs)?
  let back = shapes_pb.Shape_decode(bs)?           # throws on malformed input
  print("{back == s}")
```

## What's read

proto3, and proto2's basics: `syntax`, `package`, `import` (from the importing file's folder, then
each `-I DIR`; the imported types go into the same module), `message` (nested to any depth), `enum` (`allow_alias`),
every scalar type, `repeated` (packed by default in proto3, `[packed = ...]` either way), `map<K, V>`,
`oneof`, `optional`, `required`, `[default = ...]`, `reserved`, `extensions`, and options (read past).
`service` and `extend` blocks are read past. Groups, `google/protobuf/*` imports (the well-known
types) and editions are refused with a message.

## The mapping

| proto | Vu |
|---|---|
| `int32` `int64` `uint32` `uint64` `sint*` `fixed*` `sfixed*` | `Int` (a uint64 or fixed64 at or above 2^63 is the negative Int with the same 64 bits) |
| `float`, `double` | `Float` (a `float` is rounded to 32 bits, to nearest even, when written) |
| `bool` | `Bool` |
| `string`, `bytes` | `Str` (a proto3 `string` must be UTF-8 to decode, as protoc requires) |
| `enum E` | `type E:` with a variant per value and `E_Unknown(value: Int)` for numbers it doesn't list (proto3 enums are open). `E_num(e)`, `E_of(n)`, `E_name(e)` |
| `message M` | `type M:` (nested `Outer.Inner` is `Outer_Inner`), every field with a default, so `M()` is the empty message |
| a message field | `M?` (`nil` when absent) |
| `repeated T` | `[T]` |
| `map<K, V>` | `{K: V}` (insertion order; encoded in that order) |
| `optional T` (proto3), `optional T` (proto2) | `T?` |
| `required T` (proto2) | `T` (its `[default]`, or the zero value) |
| proto3 singular scalar | `T`, the zero value when absent, not written when zero (a `-0.0` is written, as protoc does) |
| `oneof o { ... }` | a field `o: M_O?` of an enum `M_O` with a variant per member, `M_Member(value: T)` |

Each message `M` gets `M_encode(m) -> [Byte]`, `M_decode(bs: [Byte]) -> M throws`, and the pieces
they're made of (`M_write(&w, m)` appends to a buffer, `M_merge(bs, &pos, end, &m)` reads into an
existing value, as protobuf's MergeFrom does). Field names that are Vu keywords get a `_` (`by_`);
names are made unique by appending `_` where two would collide (enum values first take their own
name, then `E_VALUE`).

Encoding writes fields in field-number order, as protoc's C++ does, so the bytes are the same as
protoc's. Decoding accepts packed and unpacked repeated fields alike, merges a message field that
appears twice, keeps the last of a scalar, skips unknown fields (including groups), and reads keys,
lengths and varints the way protoc's parser does (a key or length of at most 5 bytes, a varint of at
most 10, extra high bits dropped).

## Tests (`tests/`)

protoc is the reference (Python's `google.protobuf` isn't needed; with only protoc installed it can
encode and decode text format, which is all these use):

- `roundtrip.py N SEED DIR`: N random messages of `all.proto` (every scalar type, repeated packed and
  unpacked, maps of every key kind, oneofs, optional, nested and recursive messages, a field number of
  2^29-1, an import) written both as protobuf text and as a Vu expression. protoc encodes the text;
  the Vu program encodes its value (must be byte-identical to protoc's), decodes protoc's bytes (must
  `==` its value), and encodes what it decoded (byte-identical again).
- `unknown.py DIR`: decodes those messages with `thin.proto`, which knows a few of the fields; what
  the Vu side keeps must match what protoc keeps.
- `agree.py DIR COUNT SEED`: mutated messages (bytes changed, cut short, inserted): protoc and the
  Vu decoder must agree on which ones parse.
- `fuzz.vu`: mutated messages under ASan/UBSan (`tests/try.sh`): each one decodes or fails, never
  crashes, and what decodes re-encodes stably.
- `p2/run.sh`: proto2 (required, defaults, packed and unpacked, closed enums, a group to skip).
- `floats/run.sh`: the Float to bits conversions against Python's `struct`, 300,000 patterns.

## Benchmark (`bench/run.sh`)

`bench.proto`'s Order (a title, an author message, 20 items each with a name, 1 to 3 tags, a double,
a bool and two ints, and 50 packed int32s: 1,024 bytes), encoded and decoded 200,000 times. Python's
protobuf isn't installed here, so the comparison is protoc's C++ (libprotobuf 3.21.7, Homebrew) and a
hand-written C encoder and decoder for this one message (`bench.c`). Instructions retired
(`/usr/bin/time -l`, Apple M1 Max), per message:

| | encode | decode |
|---|---|---|
| Vu (vuprotoc) | 16,200 | 33,500 |
| C++ (protoc, libprotobuf 3.21) | 18,700 | 85,700 |
| C by hand | 9,500 | 52,300 |

Decoding allocates every string and list; the C++ and hand-written C decoders use malloc and free
for each, which most of their decode time is. The machine was loaded while measuring, so wall
times aren't reported.

## Gaps

- No JSON mapping, no text format, no services, no extensions, no groups, no well-known types.
- Unknown fields are skipped, not kept (re-encoding drops them).
- proto2: an `optional` field's `[default]` isn't applied (it's `nil` when absent); closed enums
  keep unknown numbers in `E_Unknown` instead of moving them to unknown fields. A missing
  `required` field fails the decode (as C++'s ParseFromString does), checked per occurrence of the
  message rather than after merging.
- A oneof's message member that appears twice is replaced, not merged.
