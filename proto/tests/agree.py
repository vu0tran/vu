#!/usr/bin/env python3
"""Mutates roundtrip.py's reference messages and asks protoc and the Vu decoder whether each still
parses: they should agree on which messages are well formed.

usage: agree.py WORKDIR COUNT SEED   (after roundtrip.py N SEED WORKDIR)
"""
import glob, os, random, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
work, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rng = random.Random(seed)
refs = [open(p, "rb").read() for p in sorted(glob.glob(work + "/ref_*.bin"))]
refs = [r for r in refs if r]
mdir = work + "/mut"
os.makedirs(mdir, exist_ok=True)
paths = []
for i in range(count):
    b = bytearray(rng.choice(refs))
    for _ in range(rng.randint(1, 3)):
        k = rng.randrange(4)
        at = rng.randrange(len(b))
        if k == 0: b[at] = rng.randrange(256)
        elif k == 1: del b[max(at, 1):]
        elif k == 2: b[at] ^= 1 << rng.randrange(8)
        else: b.insert(at, rng.randrange(256))
    p = f"{mdir}/m_{i}.bin"
    open(p, "wb").write(b)
    paths.append(p)
with open(work + "/accept.vu", "w") as fh:
    fh.write("""import all_pb

fn main(fs: Fs) throws:
  let a = args()
  var out = ""
  for i in 1..a.len:
    match all_pb.All_decode(bytes(fs.read(a[i])?)):
      ok(_): out += "1"
      err(_): out += "0"
  print(out)
""")
r = subprocess.run([ROOT + "/vu", "run", work + "/accept.vu"] + paths, capture_output=True, text=True, check=True)
vu = r.stdout.strip()
agree = 0
for i, p in enumerate(paths):
    with open(p, "rb") as fh:
        ok = subprocess.run(["protoc", "-I" + HERE, "--decode=vutest.All", "all.proto"], stdin=fh,
                            capture_output=True, cwd=HERE).returncode == 0
    if (vu[i] == "1") == ok: agree += 1
    else: print(f"{p}: protoc {'accepts' if ok else 'rejects'}, vu {'accepts' if vu[i] == '1' else 'rejects'}")
print(f"{count} mutated messages: vu and protoc agree on {agree}")
sys.exit(0 if agree == count else 1)
