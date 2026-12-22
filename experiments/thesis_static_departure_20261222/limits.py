"""Run gate setup in this process. Reuse the same reconstructed clean depot."""
from pathlib import Path
source=Path(__file__).with_name('gate.py').read_text()
exec(source[:source.index('for n in (100,200):')].replace("sys.argv[1:]","sys.argv[1:4]"))
with (Path(sys.argv[4])/'gates.csv').open(encoding='utf-8-sig')as f:
    early={tag(r) for r in csv.DictReader(f) if int(r['stopped'])<int(r['k'])}
ref=lazy.reference
old=ref.Problem.search
def prune(self,s,budget):
    # A direct visit supplies a lower bound on arrival. No detour can arrive earlier.
    need=4-s.completed-s.status.count(1)
    if need>0 and sum(v==0 and s.now+self.travel[s.node][i+1]<=self.tw[i+1][1]+1e-9 for i,v in enumerate(s.status))<need:
        return None
    for i,flag in enumerate(s.status):
        if flag!=1:continue
        j=i+1;k=j+self.n
        st=max(s.now+self.travel[s.node][k],self.tw[k][0])
        if self.types[j]==1 and st-s.pickup_finish[i] > min(self.ride,self.travel[j][k]+self.excess)+1e-9:return None
        if st+self.service+self.travel[k][0]>min(self.end,s.departure+self.trip)+1e-9:return None
    return old(self,s,budget)
def counted(self,s,budget):
    count[0]+=1
    if count[0]>ref.MAX_SEARCH_NODES:return None
    return prune(self,s,budget)
def trial2(st,seq):
    logs=[]
    for i,v in enumerate(seq):
        mask=st.get_mask()
        if mask[0,0,v]:return i,'base',logs
        count[0]=0
        before=ref.STATS.copy()
        ok=st._hard4_certify_one(0,v,mask)
        logs.append([v,ref.STATS['search_nodes']-before['search_nodes'],count[0],ref.STATS['verification_failures']-before['verification_failures']])
        if not ok:return i,'certificate',logs
        st=st.update(torch.tensor([v]),current_mask=mask)
    return len(seq),'pass',logs
count=[0]
def tests(root,z,u,t):
    for method,fn,cap in [('default',old,2000),('higher',old,200000),('filtered',counted,2000)]:
        ref.Problem.search=fn;ref.MAX_SEARCH_NODES=cap
        for name,seq in [('original',t),('legal',json.loads(u['any_route'])+[0])]:
            lazy.clear()
            i,why,log=trial2(root,seq)
            assert name!='original' or i<=int(u['any_k'])
            rows.append(dict(**{k:z[k]for k in ('n','e','i','draw')},method=method,name=name,k=int(u['any_k']),stopped=i,why=why,
                peak=max((max(a[1:3])for a in log),default=0),verify_fail=sum(a[-1]for a in log),log=json.dumps(log)))
loop=source[source.index('for n in (100,200):'):source.index("        u=cases[tag(z)]")]
exec(loop.replace('not in cases','not in early')+'        tests(root,z,cases[tag(z)],trips[-1])')
table(out,'details',rows)
