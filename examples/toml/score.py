import subprocess,json,math,re,sys
T = (sys.argv[1] if len(sys.argv) > 1 else 'toml-test') + '/tests/'   # a clone of github.com/toml-lang/toml-test
def norm(v):
    if isinstance(v,list): return [norm(x) for x in v]
    if set(v)=={'type','value'} and isinstance(v['type'],str) and isinstance(v['value'],str):
        t,x=v['type'],v['value']
        if t=='float':
            f=float(x); return (t,'nan' if math.isnan(f) else f)
        if t=='integer': return (t,int(x))
        if t.startswith(('date','time')):
            x=x.replace('t','T').replace('z','Z').replace(' ','T'); x=re.sub(r'(\.\d*?)0+(?=$|[Z+-])',r'\1',x); x=re.sub(r'\.(?=$|[Z+-])','',x); x=x.replace('+00:00','Z')
        return (t,x)
    return {k:norm(x) for k,x in v.items()}
ok=0;bad=[];n=0
for f in open(T+'files-toml-1.0.0').read().split():
    if not f.endswith('.toml'): continue
    n+=1; r=subprocess.run(['./toml'],stdin=open(T+f,'rb'),capture_output=True)
    if f.startswith('invalid'): good=r.returncode==1 and b'panic' not in r.stderr
    else:
        try: good=r.returncode==0 and norm(json.loads(r.stdout))==norm(json.load(open(T+f[:-5]+'.json')))
        except Exception as e: good=False
    if good: ok+=1
    else: bad.append((f,r.returncode,r.stderr.decode('utf8','replace')[:150]))
print(ok,'of',n,f'{100*ok/n:.2f}%'); [print(*b) for b in bad[:30]]
