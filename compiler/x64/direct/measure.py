"""Measure real process wall time, using a separate output and an empty
compiler cache for each vknip build. OS page cache is left alone."""
import argparse, hashlib, json, os, statistics, subprocess, tempfile, time
from pathlib import Path
d=Path(__file__).resolve().parent
root=d.parents[2]
p=argparse.ArgumentParser()
p.add_argument("backend",choices=["native","llvm"])
p.add_argument("-o",type=Path,required=True)
p.add_argument("--runs",type=int,default=1)
args=p.parse_args()
elapsed=[]
for _ in range(args.runs):
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"vknip"
        env=dict(os.environ,VU_STD=str(root/"std"),XDG_CACHE_HOME=tmp)
        cmd=(["sh",d/"build.sh",exe] if args.backend=="native" else
             ["compiler/vuc","build","knip/vknip.vu","-o",exe])
        start=time.monotonic()
        subprocess.run(cmd,env=env,cwd=root,check=True)
        elapsed.append(round(time.monotonic()-start,4))
        data=exe.read_bytes()
        print(json.dumps(dict(backend=args.backend,seconds=elapsed[-1],size=len(data),
                              sha256=hashlib.sha256(data).hexdigest())),flush=True)
        args.o.write_bytes(data)
        args.o.chmod(0o755)
print(json.dumps(dict(backend=args.backend,median_s=statistics.median(elapsed))))
