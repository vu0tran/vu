"""Scratch comparison for the standard x64 and ARM runners."""
from pathlib import Path
import hashlib, os, platform, shutil, statistics, subprocess as sp, sys, tempfile, time

root = Path.cwd()
td = tempfile.TemporaryDirectory()
tmp = Path(td.name)
base = os.environ.copy()
base.update(VU_STD=str(root/'std'), VU_RUN_CACHE='off', VU_CACHE='', CC='true', TMPDIR=str(tmp))
targets = sorted(Path("tests/targeted").glob("*.vu"))
good = [f for f in targets if f.read_bytes().split(b'\n')[1].startswith((b'# expect: output ',b'# expect: panic '))]
print(platform.machine(),len(targets),len(good),os.cpu_count(),flush=True)

def timed(cmd,env=base):
    start = time.monotonic()
    p = sp.run(cmd, capture_output=True,env=env)
    if p.returncode:
        print('FAILED',cmd[:4],p.stdout[-800:],p.stderr[-800:],flush=True)
        p.check_returncode()
    return time.monotonic()-start,p.stdout

def seed():
    src = Path('compiler/bootstrap.sh').read_text()
    assert src.count('-O2')==1
    defs = [('gcc','-O2'),('gcc','-Og'),('gcc','-O0'),('gcc','-O1'),('clang','-O1')]
    bins=[]
    for tool,opt in defs:
        where=tmp/(tool+opt)
        where.mkdir()
        for f in ('vuc_seed.c','vuc_seed_tail.h'):
            (where/f).symlink_to(root/'compiler'/f)
        sh = where/'bootstrap.sh'
        sh.write_text(src.replace('-O2',opt))
        wall,_=timed(['sh',sh],dict(base,CC=tool))
        exe = where/'vuc'
        ver=sp.check_output([exe,'version'],env=base)
        print('bootstrap',tool,opt,round(wall,2),exe.stat().st_size,ver.strip(),flush=True)
        bins.append(exe)
    proof={}
    measurements={v:{'small':[],'check':[],'large':[]} for v in bins}
    users=[*good[::15],Path('examples/json.vu')]
    for i in range(3):
        for v in bins[i:]+bins[:i]:
            for key,programs in [('small',users),('check',[Path('compiler/vuc.vu')]),('large',[Path('golint/main.vu')])]:
                delta=0
                sha=hashlib.sha256()
                for path in programs:
                    if key=='check':
                        dt,o=timed([v,'check',path])
                    else:
                        dt,o=timed([v,'build',path,'--emit-c',tmp/'x.c','-o',tmp/'bin'])
                        sha.update((tmp/'x.c').read_bytes())
                    delta+=dt
                    sha.update(o)
                assert proof.setdefault(key,sha.digest())==sha.digest(),(v,key)
                measurements[v][key].append(delta)
    for v,t in measurements.items():
        print('measure',v.parent.name,len(users),{k:round(statistics.median(x),4) for k,x in t.items()},flush=True)
    print('all generated C identical',len(users),flush=True)

def wasm():
    env=dict(os.environ,TMPDIR=str(tmp))
    sp.run(['./vu','version'],env=env,check=True)
    tm,output=timed(['tools/wasm.sh',tmp/'wasm'],env)
    print('wasm compiler',round(tm,3),output[-150:],flush=True)
    legacy={}
    for name in ('wasm_diff.py','wasm_programs.py'):
        p=tmp/name
        p.write_bytes(sp.check_output(['git','show','28d367ddd91a76c805f0640be63140f7f7c6da61:tests/'+name]))
        legacy[name]=p
    zigprog=Path(sp.check_output([sys.executable,'-c','import pathlib,ziglang;print(pathlib.Path(ziglang.__file__).with_name("zig"))'],text=True).strip())
    assert os.access(zigprog,os.X_OK)
    env2=dict(env,VU_WASM_CC=f'{zigprog} cc')
    examples=sorted(Path('examples').glob('*.vu'))
    for name,files in [('wasm_diff.py',[tmp/'wasm/vuc.wasm','compiler/vuc','std',*targets,*examples]),('wasm_programs.py',['./vu',*examples,*good[::12]])]:
        want=None
        for k,script,en in [('base',legacy[name],env),('new',Path('tests')/name,env2)]:
            secs,out=timed([sys.executable,script,*files],en)
            print('wasm',name,k,round(secs,3),out.splitlines()[-1],hashlib.sha256(out).hexdigest()[:10],flush=True)
            if want is None: want=out
            else:assert out==want
    for k,src in [('wrong',b'# attack: fail\n# expect: output should-fail\nfn main(): print("normally_ok")\n'),('broken',b'# attack: fail\n# expect: output ignored\nfn main(): does_not_exist()\n')]:
        (tmp/'targeted').mkdir(exist_ok=True)
        file=tmp/'targeted'/(k+'.vu');file.write_bytes(src)
        r=sp.run([sys.executable,'tests/wasm_programs.py','./vu',file],env=env2,capture_output=True)
        assert r.returncode==1 and b'1 failed' in r.stdout,(k,r.returncode,r.stdout[-240:],r.stderr[-240:])
    print('both failures detected',flush=True)

if sys.argv[1]=='seed':seed()
else:wasm()
