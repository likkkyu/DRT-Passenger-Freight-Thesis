import run as engine
from run import *
def main(out,prev,so,limit,previous):
    out.mkdir();start=time.process_time();fn=bind(so);engine.CAP=limit;assert solve.__globals__["CAP"]==limit;rep=[]
    with gzip.open(prev/'solutions.jsonl.gz')as prior,gzip.open(out/'solutions.jsonl.gz','xt',compresslevel=2)as f:
        for j,(tag,s,trips)in enumerate(allcases()):
            raw=next(prior)
            t,runs=json.loads(raw)
            assert tuple(t)==tag and len(trips)==len(runs)
            if all(max(z[0],z[3])<previous for z in runs):
                f.write(raw.decode());continue
            refs=[check(s,r)for r in trips]
            for i,(r,q,z)in enumerate(zip(trips,refs,runs)):
                if z[0]>=previous:
                    states,num,best=solve(fn,s,r,q)
                    rep.append(dict(tag=tag,trip=i,initial=z[0],inverted=int(z[2][0][0]<z[2][1][0]-1e-7),states=states,cut=int(states>=limit)))
                    runs[i]=[states,num,best,0]
                    if len(rep)%25==0:print(len(rep),max(a['states']for a in rep),round(time.process_time()-start,1),flush=True)
            peak=max(z[2][5][1]for z in runs)
            for i,(r,q,row)in enumerate(zip(trips,refs,runs)):
                states,num,b,second=row;b=b[:6];secondary=0
                if b[2][1]>peak+1e-9:
                    secondary,_,u=solve(fn,s,r,q,peak);b.append(u[2])
                else:b.append(b[2])
                runs[i]=[states,num,b,secondary]
            f.write(json.dumps([tag,runs],separators=(',',':'))+'\n')
        assert next(prior,None)is None
    if rep:table(out/'rerun.csv',rep)
    print(len(rep),sum(a['cut']for a in rep),round(time.process_time()-start,1),flush=True)
if __name__=='__main__':main(D/sys.argv[1],D/sys.argv[2],sys.argv[3],int(sys.argv[4]),int(sys.argv[5]))
