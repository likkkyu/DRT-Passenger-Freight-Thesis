import sys,time,ctypes as ct
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'thesis_static_people_20261222'))
from order import source
from people import *
from verify import check
def allcases():
    for s,runs in source():
        for t,rs in runs.items():yield ('formal',)+t,s,rs
    from extra import cases,torch,identity
    new=read(checked(G,'input/manifest.json'))
    with tarfile.open(checked(B,'snapshot_models.tar.gz'))as tar:
        for n,epochs in [(100,[10,9]),(200,[6,7])]:
            for i,x in enumerate(cases(checked(B,f'n{n}_samples.pt'))):
                for e in epochs:
                    row,=json.load(tar.extractfile(f'pairs/n{n}/e{e}_{i:02d}.json'))['rows']
                    yield ('dev32',n,i,'e'+str(e),0),x,split(row['actions'],n)
            inputs=torch.load(checked(G,f'input/n{n}.pt'),map_location='cpu',weights_only=True)
            for i,s in enumerate(inputs[:12]):
                x={k:v.tolist()for k,v in s.items()if torch.is_tensor(v)}
                for j in range(4):
                    d=read(checked(G,f'w{i%3}/r{n}_{i:02d}_{j}.json'))
                    assert not d['error'] and d['id']==identity(x)==new['inputs'][str(n)]['ids'][i]
                    if d['variant']=='base':
                        yield ('new12',n,i,'e'+str(d['e']),0),x,split(d['trace']['actions'][0],n)
def bind(file):
    f=ct.CDLL(str(Path(file).resolve())).solve
    a=ct.POINTER(ct.c_double);f.argtypes=[ct.c_int,ct.c_int,a,a,a,ct.POINTER(ct.c_int),a]
    return f
CAP=300000
def solve(fn,s,r,ref,threshold=99.):
    n=len(s['loc'])//2;l=len(r)
    if not ref['members']:return 0,0,[[0.,0.,0,None]]*6
    xy=[s['depot']]+s['loc'];tw=s['time_windows']
    data=[]
    for j in r:
        data.extend([tw[j-1][0]*60,tw[j-1][1]*60,ref['time'][j]*60,
            round(s['demand_passenger'][j-1]*15),round(s['demand_cargo'][j-1]*20),
            0 if j<=n else r.index(j-n)+1,int(j in ref['co'])])
    nodes=[0]+r
    dd=[10*math.dist(xy[a],xy[b])for a in nodes for b in nodes]
    asd=lambda x:(ct.c_double*len(x))(*x)
    args=asd([ref['dep']*60,ref['ret']*60,ref['km'],ref['en'],threshold,0])
    out=(ct.c_int*(6*l))();scores=(ct.c_double*18)()
    states=fn(l,CAP,asd(data),asd(dd),args,out,scores)
    assert states>0,(l,r)
    best=[]
    for i in range(6):
        t,m,c=scores[3*i:3*i+3]
        if threshold<50 and i!=2:best.append(None);continue
        assert c>=0,(i,states,l,r)
        u=[nodes[v] for v in out[i*l:(i+1)*l]]
        # Same event order can still have changed freight pickup times.
        best.append([t,m,int(c),u if u!=r else None])
    return states,int(args[-1]),best
def main(out,so):
    out.mkdir();start=time.process_time();fn=bind(so)
    with gzip.open(out/'solutions.jsonl.gz','xt',compresslevel=2)as f:
        for j,(tag,s,trips)in enumerate(allcases()):
            runs=[];refs=[]
            for r in trips:
                q=check(s,r);refs.append(q)
                states,num,best=solve(fn,s,r,q)
                runs.append([states,num,best])
            peak=max(z[2][5][1]for z in runs)
            for (it,(r,q,row))in enumerate(zip(trips,refs,runs)):
                states,num,b=row;secondary=0
                if b[2][1]>peak+1e-9:
                    secondary,_,u=solve(fn,s,r,q,peak)
                    b.append(u[2])
                else:b.append(b[2])
                row.append(secondary)
            f.write(json.dumps([tag,runs],separators=(',',':'))+'\n')
            if j%1100==1099:print(tag,round(time.process_time()-start,1),flush=True)
    print(j+1,round(time.process_time()-start,1),flush=True)
if __name__=='__main__':main(D/sys.argv[1],sys.argv[2])
