#!/usr/bin/env python3
"""Bit patterns for floats.vu: doubles and floats to round-trip through wire's conversions, and
doubles with the float32 bits C rounds each to (Python's struct). Run: ./run.sh"""
import random, struct, sys
r = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 5)
def s64(u): return u - 2**64 if u >= 2**63 else u
for _ in range(100000):
    c = r.random()
    if c < 0.2: u = r.getrandbits(52)                       # subnormals
    elif c < 0.3: u = (r.choice([1, 2, 2045, 2046]) << 52) | r.getrandbits(52)
    else: u = r.getrandbits(63)
    if r.random() < 0.5: u |= 1 << 63
    print("d", s64(u))
    print("f", r.getrandbits(32))
    e = r.randint(1023 - 160, 1023 + 130)
    u = (e << 52) | r.getrandbits(52)
    if r.random() < 0.1: u = (e << 52) | (r.getrandbits(23) << 29) | (1 << 28)   # exact ties
    if r.random() < 0.5: u |= 1 << 63
    x = struct.unpack("<d", struct.pack("<Q", u))[0]
    try: fb = struct.unpack("<I", struct.pack("<f", x))[0]
    except OverflowError: fb = 0xFF800000 if x < 0 else 0x7F800000
    print("r", s64(u), fb)
