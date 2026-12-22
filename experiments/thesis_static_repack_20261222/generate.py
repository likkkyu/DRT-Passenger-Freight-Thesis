"""Adapt only a private in-memory copy of the 50-order insertion diagnostic; compile in an ephemeral directory."""
import sys,time,tempfile,subprocess,re,platform
from pathlib import Path
D=Path(__file__).resolve().parent
A=D.parent/'thesis_static_reservations_20261222'
sys.path.insert(0,str(A))
from anchor import *
D=Path(__file__).resolve().parent; A=D.parent/"thesis_static_reservations_20261222"
from keep import B,schedule
from contextlib import contextmanager
if not __debug__:raise RuntimeError('assertions required')
def fresh():
    out=D/sys.argv[1];assert out.parent==D;out.mkdir();return out
def locked():
    for p,h in manifest(A).items():assert sha(A/p)==h,p
    for p,h in read(B/'inputs.json').items():assert sha(ROOT/p)==h
    for n,i,key,x,_ in pairs():
        b=read(B/f'{n}_{i:02d}.json')
        assert key==b['id']
        yield n,i,x,b
SRC=E/'thesis_static_pure_check_20261222/witness.cpp'
def cpp():
    assert manifest(SRC.parent)[SRC.name]==sha(SRC)
    t=SRC.read_text()
    i=t.index('    double dep=');j=t.index('    int b=0',i)
    k=t.index('        if(z>hi',j);h=t.index('    if(z>min(960.',k)
    l=t.index('\n}',h)
    t=t[:i]+'    double latest=960,z=600,km=0,w=0,raw=0;\n'+t[j:k]+'''        raw+=2.4*d[b][a];latest=min(latest,hi[a]-raw);raw+=3;
'''+t[k:h]+'''    raw+=2.4*d[b][0];
    if(z>960+1e-10||latest<600-1e-10||max(raw,z-latest)>180+1e-10)return {-1,0,0};
    return {km,min(w,max(0.,z-latest-raw)),max(raw,z-latest)};'''+t[l:]
    t=t.replace('1e-9','1e-10').replace('[101]','[401]').replace('i<=100','i<=2*N')
    t=re.sub(r'\b50\b','N',t).replace('double d[','int N; double d[')
    t=t.replace('while(cin>>seed','while(cin>>N>>seed').replace('for(auto &r:d)for(auto &x:r)cin>>x;', 'for(int a=0;a<=2*N;++a)for(int b=0;b<=2*N;++b)cin>>d[a][b];')
    t=t.replace('State best{','map<Path,pair<double,Path>> pool; State best{')
    t=t.replace('rebuild(cand);','''rebuild(cand);
            for(auto &p:cand.p)if(p.size()>=8){
                Path key;double km=0;int prev=0;
                for(int a:p){if(a<=N)key.push_back(a);km+=d[prev][a];prev=a;}
                km+=d[prev][0];sort(key.begin(),key.end());
                auto it=pool.find(key);
                if(it==pool.end()||km<it->second.first)pool[key]={km,p};
            }''')
    t=t.replace('cout<<endl;', '''cout<<" "<<pool.size();
        for(auto &it:pool){auto &p=it.second.second;cout<<" "<<p.size();for(int a:p)cout<<" "<<a;}
        cout<<endl;''')
    assert 'id+50' not in t and 'i<=2*N' in t
    return '#include <map>\n'+t
@contextmanager
def compiler(out):
    src=out/'pool.cpp';src.write_text(cpp())
    with tempfile.TemporaryDirectory()as tmp:
        exe=Path(tmp)/'pool'
        flags=['clang++','-std=c++17','-O3','-Wall','-Wextra','-Werror','-pedantic']
        subprocess.run(flags+[str(src),'-o',str(exe)],check=True)
        write(out/'compiler.json',dict(flags=flags,sha=sha(src),base=sha(SRC),platform=platform.platform(),version=subprocess.check_output(['clang++','--version'],text=True)))
        yield exe
def cargo(n,x,b):
    deadlines={}
    for r in b['extra']:
        _,_,s=schedule(x,n,r)
        for k in r:
            if k>n:deadlines[k]=max(x['time_windows'][k-1][1],s[k])
    return deadlines
def inp(n,x,b):
    hi=cargo(n,x,b)
    data=[600,960,0]
    for j,(lo,cap)in enumerate(x['time_windows'],1):
        data.extend([lo*60,hi.get(j,cap)*60,round(20*x['demand_cargo'][j-1])])
    xy=[x['depot']]+x['loc']
    data.extend(math.dist(a,v)*10 for a in xy for v in xy)
    return data
def solve(exe,n,seed,k,steps,params,rr):
    ids=sorted(a for r in rr for a in r if a<=n)
    if len(ids)<k*4 or k<1:return dict(seed=seed,k=k,steps=0,skipped=True,secs=0,calls=0,paths=[],found=[],when=-1)
    assert len(rr)>=k and all(len(r)>=8 for r in rr)
    seq=[n,seed,len(ids),k,steps,*ids,*params,len(rr)]
    for r in rr:seq.extend([len(r),*r])
    text=' '.join(map(str,seq))+'\n';t=time.monotonic()
    v=iter(subprocess.run([str(exe)],text=True,input=text,capture_output=True,check=True).stdout.split())
    secs=time.monotonic()-t
    def take():return int(next(v))
    def group():return [[take()for j in range(take())]for _ in range(take())]
    calls,when,cost,miss=take(),take(),float(next(v)),take()
    found=group();paths=group();assert next(v,None)is None
    assert (not found and when<0)or(len(found)==k and sorted(a for r in found for a in r if a<=n)==ids)
    return dict(seed=seed,k=k,steps=steps,secs=secs,skipped=False,calls=calls,when=when,miss=miss,cost=cost,found=found,paths=paths)
def main(out):
    t=time.monotonic();log=[]
    previous={(r['n'],r['i']):r for r in read(A/'efficient_a/choices.json')}
    with compiler(out)as exe:
        for n,i,x,b in locked():
            params=inp(n,x,b);base=b['extra'];v=previous[n,i]
            assert len(v['left'])==len(base)
            jobs=[]
            for diff in [1,2]:
                seed=261222200+1000*n+10*i+diff
                for tag,rr in [('pure',base),('share',v['left'])]:
                    r=solve(exe,n,seed,len(base)-diff,225,params,rr)
                    jobs.append(dict(arm=tag,diff=diff,**r))
                    log.append(dict(n=n,i=i,diff=diff,arm=tag,unique=len(r['paths']),**{a:q for a,q in r.items()if a not in ['paths','found']}))
            write(out/f'{n}_{i:02d}.json',dict(id=b['id'],jobs=jobs))
            print(n,i,round(time.monotonic()-t,2),[r['when']for r in jobs],flush=True)
    table(out/'jobs.csv',log)
if __name__=='__main__':main(fresh())
