from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'thesis_static_pure_check_20261222'
sys.path.insert(0,str(OLD))
from review import *
def fresh(name):
    d=HERE/name
    check(d.parent==HERE and not d.exists(),'new output')
    d.mkdir()
    return d
def dataset():
    for line in (OLD/'SHA256SUMS').read_text().splitlines():
        h,f=line.split('  ',1)
        check(sha(OLD/f)==h,f)
    old=read(OLD/'matched/witness.json')
    for s,b,plans in data():
        ref=old[s.i*9]
        check(ref['i']==s.i and ref['mode']=='separate','base')
        tighter=commitments(s,ref['cargo'])
        check(tighter.keys()==b['limits'].keys() and all(t<=b['limits'][o]+1e-7 for o,t in tighter.items()),'deadline')
        yield s,b,plans,ref,tighter
def compile_cpp(src,exe):
    subprocess.run(['clang++','-std=c++17','-Wall','-Wextra','-Werror','-pedantic','-O3',str(src),'-o',str(exe)],check=True)
def build(exe,what):
    # Same paired insertion engine, only the departure clock changes.
    a=(OLD/'witness.cpp').read_text()
    i=a.index('    double dep=')
    j=a.index('    int b=0',i)
    k=a.index('        if(z>hi',j)
    h=a.index('    if(z>min(960.',k)
    l=a.index('\n}',h)
    if what=='free':
        a=(a[:i]+'    double latest=960,z=600,km=0,w=0,raw=0;\n'+a[j:k]+
        '        raw+=2.4*d[b][a];latest=min(latest,hi[a]-raw);raw+=3;\n'+a[k:h]+
        '''    raw+=2.4*d[b][0];
    if(z>960+1e-9||latest<600-1e-9||max(raw,z-latest)>180+1e-9)return {-1,0,0};
    return {km,min(w,max(0.,z-latest-raw)),max(raw,z-latest)};'''+a[l:])
    else:check(what=='first','clock')
    file=exe.with_suffix('.cpp')
    file.write_text(a)
    compile_cpp(file,exe)
    return sha(file)
def route(s,contract,path,free=True):
    # Latest start by backward traversal. Choose smallest shift from original departure.
    x=s.e.s
    loc=[x['depot']]+x['loc']
    def legs(a,b):return 24*math.dist(loc[a],loc[b])
    check(len(path)>=8 and len(set(path))==len(path) and all(1<=o<=100 for o in path),'length')
    l=960.
    v=0
    for o in reversed(path):
        a,b=x['time_windows'][o-1]
        l=min(b*60+contract.get(o-50,0),l-3-legs(o,v))
        check(l>=60*a-1e-7,'early reverse')
        v=o
    latest=l-legs(0,v)
    start=max(600.,60*x['time_windows'][path[0]-1][0]-legs(0,path[0]))
    def replay(t):
        v=0
        hold={}
        done={}
        length=0.
        for o in path:
            t+=legs(v,o)
            length+=legs(v,o)
            a,b=x['time_windows'][o-1]
            t=max(t,a*60)
            if o<=50:
                check(o in contract and not x['node_type'][o-1] and t<=b*60+1e-7,'pickup')
                hold[o]=round(20*x['demand_cargo'][o-1])
                check(len(hold)<=6 and sum(hold.values())<=20,'mass')
            else:
                check(o-50 in hold,'pair')
                hold.pop(o-50)
                done[o-50]=max(0,t-b*60)
                check(done[o-50]<=contract[o-50]+1e-7,'late')
            v=o
            t+=3
        check(not hold and len(done)*2==len(path),'close')
        return t+legs(v,0),(length+legs(v,0))/2.4,done
    orig_end,_,_=replay(start)
    depart=max(start,orig_end-180.) if free else start
    end,km,times=replay(depart)
    check(depart<=latest+1e-7 and end<=min(960,depart+180)+1e-7,'end')
    return dict(km=km,earliest=start,latest=latest,depart=depart,back=end,shift=depart-start,late=times,orders=path)
def verify_free(s,contract,paths,required,free=True):
    details=[route(s,contract,p,free) for p in paths]
    check(sorted(k for q in details for k in q['late'])==sorted(required),'same service')
    return details
def explore(exe,s,b,r,k,budget,seed,free):
    o=needed(r)
    info=[len(r['cargo'])]
    for p in r['cargo']:info.extend([len(p),*p])
    a=' '.join(map(str,[seed+s.i,len(o),k,budget,*o,send(s,b),*info]))
    ts=time.monotonic()
    z=iter(subprocess.run([str(exe)],text=True,input=a+'\n',capture_output=True,check=True).stdout.split())
    calls,at,km,missed,n=int(next(z)),int(next(z)),float(next(z)),int(next(z)),int(next(z))
    paths=[[int(next(z)) for j in range(int(next(z)))] for _ in range(n)]
    check(not list(z) and (n==k if at>=0 else n==0),'reply')
    details=verify_free(s,b['limits'],paths,o,free) if paths else []
    if n:check(abs(sum(t['km'] for t in details)-km)<1e-7,'km')
    return dict(i=s.i,free=free,seed=seed+s.i,steps=budget,orders=o,k=k,at=at,km=km if n else None,
        calls=calls,missed=missed,seconds=time.monotonic()-ts,details=details)
if __name__=='__main__':
    out=fresh(sys.argv[1])
    sel=list(map(int,sys.argv[3:]))
    items={s.i:(s,b,g,p,t) for s,b,g,p,t in dataset() if s.i in sel}
    with tempfile.TemporaryDirectory() as tmp:
        for what in ('free','first'):
            exe=Path(tmp)/what
            src=build(exe,what)
            for i in sel:
                s,b,g,p,t=items[i]
                w=explore(exe,s,{**b,'limits':t},g[0],2,int(sys.argv[2]),26122321,what=='free')
                write(out/f'{what}_{i}.json',dict(**w,src=src,maxkm=p['extra_km']))
                print(what,i,w['km'],w['missed'],w['seconds'],flush=True)
