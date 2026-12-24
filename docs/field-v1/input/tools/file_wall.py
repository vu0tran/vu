import subprocess,sys,re,statistics,time,resource,os
import os
S=os.environ["FIELD_WORK"]   # a scratch folder: in/CASE.work (the fixtures), diag/ (binaries and C)
n=int(sys.argv[1]); sa,sb=sys.argv[2],sys.argv[3]
def run(b,case):
    with open(f"{S}/in/{case}.work","rb") as f:
        t=time.perf_counter_ns()
        c=subprocess.run([b],stdin=f,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        w=(time.perf_counter_ns()-t)/1e6
    assert c.returncode==0
    return w
for case in sys.argv[4:]:
    r={sa:[],sb:[]}
    for i in range(n):
        for s in ((sa,sb) if i%2 else (sb,sa)): r[s].append(run(f"{S}/diag/{case}.{s}",case))
    q=lambda s,p: sorted(r[s])[int(len(r[s])*p)]
    print(f"{case:10s} file-stdin wall: min {min(r[sa]):7.2f} -> {min(r[sb]):7.2f} ({(min(r[sb])/min(r[sa])-1)*100:+5.1f}%)  p25 {q(sa,.25):7.2f} -> {q(sb,.25):7.2f} ({(q(sb,.25)/q(sa,.25)-1)*100:+5.1f}%)  med {statistics.median(r[sa]):7.2f} -> {statistics.median(r[sb]):7.2f} ({(statistics.median(r[sb])/statistics.median(r[sa])-1)*100:+5.1f}%)",flush=True)
