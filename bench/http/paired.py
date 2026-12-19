from contextlib import contextmanager,ExitStack
import os,socket,statistics,sys,time,re,subprocess as sp

@contextmanager
def server(version,name,threads):
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
    p=sp.Popen(['taskset','-c','0' if threads==1 else '0,1',f'../../{version}/{name}',str(port)],env=dict(os.environ,VU_THREADS=str(threads)),stdout=sp.DEVNULL)
    try:
        for i in range(100):
            if p.poll() is not None: raise RuntimeError(p.returncode)
            try:
                with socket.create_connection(('127.0.0.1',port),timeout=1):break
            except OSError: time.sleep(.05)
        sp.check_output([sys.executable,'check.py',str(port)])
        yield port
    finally:
        p.terminate()
        p.wait(timeout=5)

def rate(port,dur):
    out=sp.check_output(['taskset','-c','2,3','wrk','-t2','-c50',f'-d{dur}s','-s','post.lua',f'http://127.0.0.1:{port}/'],text=True,timeout=20,stderr=sp.STDOUT)
    assert 'Non-2xx' not in out and 'Socket errors' not in out,out
    return float(re.search('Requests/sec: +([0-9.]+)',out)[1])

for n in [1,2]:
    for name in ['standard','raw']:
        with ExitStack() as stack:
            ports={v:stack.enter_context(server(v,name,n)) for v in ['before','after']}
            times={v:[] for v in ports}
            for p in ports.values(): rate(p,1)
            for i in range(6):
                for v in list(ports)[::1 if i%2==0 else -1]:
                    times[v].append(rate(ports[v],2))
            print(name,n,times)
            b,a=[statistics.median(t) for t in times.values()]
            print('JSON',name,n,'before',round(b,2),'after',round(a,2),'req/s',round((a/b-1)*100,2),'percent')
