#!/usr/bin/env python3
"""Decodes roundtrip.py's reference messages (all.proto's All) with thin.proto, which knows only a few
of their fields: the Vu decoder must skip every other field (varints, fixed, length-delimited,
nested), and re-encoding what it kept must give what protoc keeps, compared as protoc's text.

usage: unknown.py WORKDIR   (after roundtrip.py N SEED WORKDIR)
"""
import glob, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
work = sys.argv[1]
thin = work + "/thin"
os.makedirs(thin, exist_ok=True)
subprocess.run([ROOT + "/vu", "run", ROOT + "/proto/vuprotoc.vu", "--out", thin, HERE + "/thin.proto"],
               check=True, stdout=subprocess.DEVNULL)
subprocess.run(["cp", ROOT + "/proto/wire.vu", thin], check=True)
refs = sorted(glob.glob(work + "/ref_*.bin"), key=lambda p: int(re.findall(r"\d+", os.path.basename(p))[0]))
with open(thin + "/t.vu", "w") as fh:
    fh.write("""import thin_pb

fn main(fs: Fs) throws:
  let a = args()
  for i in 1..a.len:
    let m = thin_pb.All_decode(bytes(fs.read(a[i])?))?
    fs.write(a[i] + ".thin", thin_pb.All_encode(m))?
""")
r = subprocess.run([ROOT + "/vu", "run", thin + "/t.vu"] + refs, capture_output=True, text=True)
if r.returncode != 0:
    print(r.stdout, r.stderr); sys.exit(1)

def decode(path):
    with open(path, "rb") as fh:
        out = subprocess.run(["protoc", "-I" + HERE, "--decode=vutest.All", "thin.proto"], stdin=fh,
                             capture_output=True, cwd=HERE, check=True).stdout.decode()
    # protoc prints the unknown fields by number: drop them (and their blocks).
    kept, skip = [], 0
    for line in out.splitlines():
        s = line.strip()
        if skip:
            if s.endswith("{"): skip += 1
            elif s == "}": skip -= 1
            continue
        if s[:1].isdigit():
            if s.endswith("{"): skip = 1
            continue
        kept.append(line)
    return "\n".join(kept)

bad = 0
for p in refs:
    if decode(p) != decode(p + ".thin"):
        bad += 1
        print("differs:", p)
print(f"{len(refs)} messages decoded with unknown fields skipped: {len(refs) - bad} agree with protoc, {bad} differ")
sys.exit(1 if bad else 0)
