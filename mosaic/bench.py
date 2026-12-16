"""Local synthetic benchmark. No trash requests. Run with two paths to compare."""
import os, time, json, sys, tempfile, subprocess, statistics, urllib.request, hashlib
from pathlib import Path
N=int(os.getenv("N","120000"))
rounds=int(os.getenv("ROUNDS","7"))
bins=sys.argv[1:] or ["./mosaic"]
def comparable(data):
    # Ignore fields introduced for the new type map and tree. The timing
    # includes the complete response, with comparison done afterwards.
    def common(obj):
        return {k:v for k,v in obj.items() if k not in ('kind','parent','formats','regions')}
    return json.dumps(json.loads(data,object_hook=common),sort_keys=True).encode()

def bench(exe,root):
    p=subprocess.Popen([exe,str(root)],env=dict(os.environ,MOSAIC_HEADLESS='1'),stdout=subprocess.PIPE,text=True)
    try:
        base,token=p.stdout.readline().strip().split('#')
        def req(route,value=''):
            request=urllib.request.Request(base+route,data=b'',headers={'Origin':base[:-1],'X-Mosaic':token,'X-Value':value.encode().hex()})
            with urllib.request.urlopen(request) as r:return r.read()
        def now():return time.perf_counter_ns()/1000000
        s=json.loads(req('status'))
        t=now()
        while not s['done']:s=json.loads(req('step/1'))
        t1=now()
        v=req('view/1/0/files/0')
        t2=now()
        assert s['files']==N and not s['skipped']
        d=json.loads(v)['tiles'][0]['row']['id']
        start=now()
        nav=[req('view/1/'+str(i)+'/files/0') for i in [d,0]*4]
        stop=now()
        q=['p','pr','pro','proj','proje','projec','project','project_','project_4']
        results=[req('view/1/0/files/0',k) for k in q]
        t3=now()
        results+=[req('view/1/0/files/0',k) for k in ['.zip','raw','Vacation','invoice','zzzz','jpg','2025']]
        t4=now()
        req('quit')
        assert p.wait()==0
        return [t1-t,t2-t1,t2-t,stop-start,t3-stop,t4-t3,t4-t],hashlib.sha256(b''.join(map(comparable,[v]+nav+results))).hexdigest()
    finally:
        if p.poll() is None:p.terminate()
        p.wait()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for i in range(N):
        d=root/f'Group-{i//1000:03}'/f'Batch-{i//100:05}'
        if i%100==0:d.mkdir(parents=True,exist_ok=True)
        name=['Vacation','Project','Invoice','Music','Camera','Source','Report','Memo','Copy','Résumé'][i%10]
        ext=['zip','mov','pdf','jpg','raw','csv','m4a'][i%7]
        with (d/f'{name}_{i:06}_2025-12-15_export.{ext}').open('wb') as f:f.truncate((i*104729)%1234567)
    values={b:[] for b in bins};hashes=set()
    for i in range(rounds+1):
        for exe in bins[::1 if i%2==0 else -1]:
            nums,h=bench(exe,root)
            hashes.add(h)
            if i:values[exe].append(nums)
            print(exe,[round(z,2) for z in nums],flush=True)
    assert len(hashes)==1,hashes
    for i,title in enumerate(['scan','rank + view','scan through first view','four round trips','nine incremental queries','seven distinct queries','combined workload']):
        med=[statistics.median(v[i] for v in values[b]) for b in bins]
        print(title,[round(m,2) for m in med],round(med[0]/med[-1],2),'x')
