import subprocess,sys,json,statistics,hashlib,re
import os
S=os.environ["FIELD_WORK"]   # a scratch folder: in/CASE.work (the fixtures), diag/ (binaries and C)
def one(case,mode):
    data=open(f"{S}/in/{case}.work","rb").read()
    b=f"{S}/diag/{case}.diag"
    if mode=="pipe": c=subprocess.run([b],input=data,capture_output=True)
    else:
        with open(f"{S}/in/{case}.work","rb") as f: c=subprocess.run([b],stdin=f,capture_output=True)
    assert c.returncode==0,c.stderr[:300]
    return json.loads(c.stderr.decode().strip().splitlines()[-1]),hashlib.sha256(c.stdout).hexdigest()
for case in sys.argv[1:]:
    gold=json.load(open(fos.environ["FIELD_NEXT"]+"/bench/field/cases/{case}/golden.json"))["work"]["stdout"]
    for mode in ("pipe","file"):
        rows=[]
        for _ in range(7):
            r,h=one(case,mode); assert h==gold; rows.append(r)
        med=lambda f: statistics.median(f(r) for r in rows)
        r=rows[-1]
        print(f"{case} [{mode}] startup={med(lambda r:r['startup_ins'])/1e6:.1f}M")
        for st in ("read","parse","rest"):
            print(f"   {st:6s} ins={med(lambda r:r[st]['ins'])/1e6:7.2f}M cyc={med(lambda r:r[st]['cyc'])/1e6:7.2f}M wall={med(lambda r:r[st]['ns'])/1e6:7.2f}ms cpu={med(lambda r:r[st]['user_us']+r[st]['sys_us'])/1e3:6.2f}ms (sys {med(lambda r:r[st]['sys_us'])/1e3:.2f}) faults={med(lambda r:r[st]['faults']):.0f}")
        print("   "+", ".join(f"{k}={r[k]}" for k in r if not isinstance(r[k],dict) and k!='startup_ins'))
