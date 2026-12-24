import subprocess,sys,re,statistics,time,hashlib,json
import os
S=os.environ["FIELD_WORK"]   # a scratch folder: in/CASE.work (the fixtures), diag/ (binaries and C)
def run(binary,data,gold):
    t=time.perf_counter_ns()
    c=subprocess.run(["/usr/bin/time","-l",binary],input=data,capture_output=True)
    w=(time.perf_counter_ns()-t)/1e6
    assert c.returncode==0,c.stderr[:300]
    assert hashlib.sha256(c.stdout).hexdigest()==gold, "output mismatch "+binary
    return w,int(re.search(rb"(\d+)\s+instructions retired",c.stderr)[1])/1e6,int(re.search(rb"(\d+)\s+maximum resident set size",c.stderr)[1])/2**20
n=int(sys.argv[1]); sa,sb=sys.argv[2],sys.argv[3]
for case in sys.argv[4:]:
    data=open(f"{S}/in/{case}.work","rb").read()
    gold=json.load(open(fos.environ["FIELD_NEXT"]+"/bench/field/cases/{case}/golden.json"))["work"]["stdout"]
    r={sa:[],sb:[]}
    for i in range(n):
        for s in ((sa,sb) if i%2 else (sb,sa)): r[s].append(run(f"{S}/diag/{case}.{s}",data,gold))
    def med(s,k): return statistics.median(x[k] for x in r[s])
    def mn(s,k): return min(x[k] for x in r[s])
    print(f"{case:10s} wall med {med(sa,0):7.2f} -> {med(sb,0):7.2f} ms ({(med(sb,0)/med(sa,0)-1)*100:+5.1f}%)  min {mn(sa,0):7.2f} -> {mn(sb,0):7.2f} ({(mn(sb,0)/mn(sa,0)-1)*100:+5.1f}%) | ins {med(sa,1):7.2f} -> {med(sb,1):7.2f}M ({(med(sb,1)/med(sa,1)-1)*100:+5.1f}%) | rss {med(sa,2):6.2f} -> {med(sb,2):6.2f} MiB ({(med(sb,2)/med(sa,2)-1)*100:+5.1f}%)",flush=True)
