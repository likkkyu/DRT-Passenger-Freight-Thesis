from replay import *
import tempfile,shutil,subprocess
out=fresh()
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp)
    for n in ['ch4_factorial_20261211','ch4_20261210']:
        src=E/n;f=t/n;f.mkdir()
        (t/'drt_energy_20261202').symlink_to(PAX.parent,target_is_directory=True) if not (t/'drt_energy_20261202').exists() else None
        a,b=('run_factorial.py','runs.json') if 'factorial' in n else ('run_ch4.py','results.json')
        shutil.copyfile(src/a,f/a)
        digest(src/a)
        with (out/(a+'.log')).open('x') as log:
            subprocess.run([sys.executable,'-B',str(f/a)],cwd=f,stdout=log,stderr=subprocess.STDOUT,check=True)
        rows=read(src/b);new=json.loads((f/b).read_text())
        result=[]
        for x,y in zip(rows,new,strict=True):
            assert x['scene']==y['scene']
            result.append(dict(scene=x['scene'],same_routes=int(x['routes']==y['routes']),
                changed=' '.join(k for k in x.keys()|y.keys() if k!='seconds' and x.get(k)!=y.get(k))))
        write(out,b+'.csv',result)
        print(n,len(result),sum(r['same_routes'] for r in result),Counter(r['changed'] for r in result),flush=True)
    save(out,'inputs.json',files)
