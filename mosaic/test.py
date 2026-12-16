"""Run against a disposable directory only. Requires gio for the Linux trash test."""
import json, os, pathlib, subprocess, sys, tempfile, time, urllib.request, urllib.error
from pathlib import Path

exe = str(Path(sys.argv[1] if len(sys.argv)>1 else './mosaic').resolve())
count = int(os.environ.get('MOSAIC_FILES','1000'))
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp).resolve()
    root=t/'Map'
    root.mkdir()
    (root/'empty').mkdir()
    (root/'cycle').symlink_to(root)
    (root/'outside').symlink_to(t)
    (root/'İstanbul-zero').touch()
    (root/'odd <&> 😃.txt').write_bytes(b'hi')
    if sys.platform.startswith('linux'):
        (root/os.fsdecode(b'bad\xff')).touch()
    for i in range(count):
        d=root/f'dir{i//100}'
        if i%100==0: d.mkdir()
        with (d/f'item{i}.dat').open('wb') as f: f.truncate(i+3)
    env=dict(os.environ, MOSAIC_HEADLESS='1',HOME=tmp,XDG_DATA_HOME=str(t/'data'))
    profile=json.loads(subprocess.check_output([exe,'--profile','10',str(root)],env=env,timeout=20))
    assert profile['complete'] and profile['elapsed_seconds'] >= 0,profile
    assert profile['files']==count+2 and profile['folders']==(count+99)//100+1,profile
    assert profile['skipped']==int(sys.platform.startswith('linux')),profile
    assert set(profile)=={'elapsed_seconds','files','folders','skipped','complete'}
    proc=subprocess.Popen([exe,str(root)],env=env,stdout=subprocess.PIPE,text=True)
    try:
        url,token=proc.stdout.readline().strip().split('#')
        def api(route,value='',origin=url[:-1],key=token):
            r=urllib.request.Request(url+route,data=b'',headers={'Origin':origin,'X-Mosaic':key,'X-Value':value.encode().hex()})
            with urllib.request.urlopen(r, timeout=30) as response: return json.load(response)
        for wrong in [dict(key='no'),dict(origin='http://example.org')]:
            try: api('status',**wrong)
            except urllib.error.HTTPError as e: assert e.code==403
            else: raise AssertionError('unauthorized request succeeded')
        start=time.monotonic()
        s=api('status')
        while not s['done']: s=api('step/1')
        assert s['files']==count+2 and s['total']==count*(count+5)//2+2, s
        v=api('view/1/0/files/0')
        print(count,'files scanned and ranked in',round(time.monotonic()-start,3),'seconds')
        assert v['rows'][0]['size']==count+2 and v['matches']==count+2
        assert api('view/1/0/files/80')['rows'][0]['size']==count+2-80
        assert api('view/1/0/files/0','i\u0307stan')['matches']==1
        assert api('view/1/0/items/0','DIR')['matches']==(count+99)//100
        assert api('view/1/0/files/0','ODD')['matches']==1
        assert api('view/1/0/items/0')['matches']==(count+99)//100+3
        for view in [v,api('flat/1/0/files/0')]:
            assert sum(r['row']['size'] for r in view['tiles'])==s['total']
            assert abs(sum(r['w']*r['h'] for r in view['tiles'])-1.45)<1e-6
            for r in view['tiles']:
                assert abs(r['w']*r['h']/1.45-r['row']['size']/s['total'])<1e-6
        assert 'error' in api('trash/1/0')
        def trash(r): return api('trash/1/'+str(r['id']))
        groups=api('types/1/0/files/0/-1')
        assert sum(g['total'] for g in groups['regions'])==s['total']
        for g in groups['regions']:
            assert sum(x['row']['size'] for x in g['tiles'])==g['total']
            assert abs(sum(x['w']*x['h'] for x in g['tiles'])-g['bounds']['w']*g['bounds']['h'])<1e-8
        assert api('types/1/0/files/0/7')['matches']==count+1
        assert api('types/1/0/files/0/7/2e646174')['matches']==count
        assert api('types/1/0/files/0/7/2e646174','ODD')['matches']==0
        assert api('types/1/0/files/0/4','ODD')['matches']==1
        assert api('types/1/0/files/0/0')['matches']==0
        assert 'error' in api('types/1/0/files/0/8')
        trail=api('trail/1/'+str(v['rows'][0]['id']))
        assert len(trail)==3 and trail[-1]['id']==0
        listing=api('tree/1/'+str(trail[1]['id'])+'/items/0')
        assert trail[0]['id'] in [r['id'] for r in listing['rows']]
        assert api('view/1/0/files/0')['matches']==count+2
        first,second,third=v['rows'][:3]
        path=Path(first['path'])
        path.write_bytes(b'changed')
        assert 'error' in trash(first) and path.exists()
        p=Path(second['path'])
        p.rename(t/'moved')
        p.symlink_to(t/'moved')
        assert 'error' in trash(second) and p.is_symlink()
        if sys.platform.startswith('linux'):
            # Leave the root listing cached, then trash from within a child.
            folder=v['tiles'][0]['row']['id']
            api('view/1/'+str(folder)+'/files/0','item')
            res=trash(third)
            assert res['total']==s['total']-third['size'] and not Path(third['path']).exists(),res
            assert (t/'data/Trash/files'/third['name']).exists()
            assert api('types/1/0/files/0/7/2e646174')['matches']==count-1
            assert 'error' in trash(third)
            assert api('view/1/0/files/0')['matches']==count+1
        assert 'error' in api('scan',str(t/'missing'))
        assert api('scan',str(root/'empty'))['gen']==2
        assert 'error' in trash(first)
        assert api('step/2')['files']==0
        assert not api('view/2/0/files/0')['tiles']
        api('quit')
        assert proc.wait(timeout=3)==0
        print('All checks passed')
    finally:
        if proc.poll() is None: proc.terminate()
        proc.wait()
