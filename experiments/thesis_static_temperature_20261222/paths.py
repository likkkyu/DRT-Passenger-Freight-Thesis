"""Fixed-count path audit. A changed acceptance decision censors all later counterfactual scores."""
from pathlib import Path
import sys,json,math,random,collections,csv,time,hashlib
D=Path(__file__).resolve().parent
E=D.parent;ROOT=E.parent
F=E/'thesis_static_reassign_20261222/full_a'
sys.path.insert(0,str(E/'wtc_shared_decoder_20261221'))
import experiment as ex
from dev import ARMS
if not __debug__:raise RuntimeError('assertions required')
def fresh():
    out=D/sys.argv[1];assert out.parent==D;out.mkdir();return out
def rows(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def table(p,data):
    with p.open('x',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def source():
    index=read(F/'inputs.json')
    for k,h in ex.source_hashes().items():assert index[k]==h
    assert ex.pilot.POP==8 and ex.pilot.T0==50 and ex.pilot.COOLING==.995
    data={(int(r['n']),int(r['i']),r['method'],int(r['repeat'])):r for r in rows(F/'runs.csv') if r['method']!='DRL'}
    for name,h in sorted(index.items()):
        f=ROOT/name
        if f.parent.parent.name!='raw' or not f.parent.name.isdigit() or len(f.stem.split('_'))!=3:continue
        i,m,j=f.stem.split('_')
        if m not in ['GA','SA']:continue
        n=int(f.parent.name);key=n,int(i),m,int(j)
        a=data.pop(key)
        raw=f.read_bytes();assert hashlib.sha256(raw).hexdigest()==h
        r=json.loads(raw)
        assert tuple(r[k] for k in ('n','i','method','repeat'))==key and not r['development']
        assert r['scenario']==a['scenario'] and r['best']['audit']['plan_sha']==a['plan_sha']
        r['device']=a['device']
        yield r
    assert not data
def eligible(r):
    z=[u for u in r['trace'] if u[0]<=r['cap_s']*10**9]
    assert len(z)==r['completed'] and len(z)>0
    q=min(z,key=lambda v:v[1])
    assert q[0]==r['best']['submit_ns'] and q[3]==r['best']['audit']['plan_sha'][:20]
    return z
def header(r):return {k:r[k]for k in ['n','i','method','repeat','device']}
def ordering(r,seq):
    # For all eligible pairs, the higher completion count ranks strictly better at the original penalty.
    n=r['n'];bins=collections.defaultdict(list);best=min(seq,key=lambda q:q[1])
    for j,(_,v,s,h)in enumerate(seq):
        bins[s].append(v-575*(n-s))
    levels=sorted(bins);bounds=[]
    for c1,c2 in zip(levels,levels[1:]):
        bounds.append((max(bins[c2])-min(bins[c1]))/(c2-c1))
    rb=best[1]-575*(n-best[2])
    assert best[2]==levels[-1]
    cut=max(((rb-min(bins[u]))/(best[2]-u) for u in levels[:-1]),default=0.)
    guard=max(bounds,default=0.)
    assert guard<575 and cut<=guard+1e-9
    return dict(**header(r),count=len(seq),levels=len(levels),first=seq[0][2],best=best[2],first_pos=seq.index(best),max_gain=best[2]-seq[0][2],
                winner_boundary=cut,rank_boundary=guard,secondary_max=max(map(max,bins.values())),secondary_min=min(map(min,bins.values())))
grid={'small':ARMS['small'],'one':1.,'ten':10.,'ref':50.,'hundred':100.,'large':ARMS['large'],'hot':575/math.log(2)}
prices=[1,10,50,100,250,400,500,575,750]
def anneal(r,seq,events):
    n=r['n'];seed=r['seed'];rng=random.Random(seed)
    order=ex.pilot.initial(n,r['init_seed'])
    assert digest(order)==r['init_sha']
    cur=seq[0];temp=50.;lower=0.;upper=math.inf;floor=0.
    tf={k:0 for k in grid};pf={k:0 for k in prices}
    cnt=collections.Counter();info=header(r)
    shadow=hashlib.sha256()
    shadow.update(bytes(str(order),'ascii'))
    for j,z in enumerate(seq[1:],1):
        nxt=ex.pilot.swap(order,rng)
        shadow.update(bytes(str(nxt),'ascii'))
        dc=cur[2]-z[2] # positive denotes extra unserved orders
        d=z[1]-cur[1]
        assert not dc or dc*d>0
        category='loss' if dc>0 else 'gain' if dc<0 else 'up' if d>0 else 'down' if d<0 else 'tie'
        u=rng.random() if d>=0 else None
        assert u is None or u>0
        prob=1. if d<=0 else math.exp(-d/temp)
        take=u is None or u<prob
        cnt[category]+=1
        if take:cnt['a_'+category]+=1
        if cur[3]==z[3]:
            assert d==0 and dc==0
            cnt['same_plan']+=1
        if d>0:
            critical=d/(-math.log(u))*(50./temp)
            if take:lower=max(lower,critical)
            else:upper=min(upper,critical)
            if dc:
                assert not take
                floor=max(floor,575+(-math.log(u)*temp-d)/dc)
                cnt['expected_loss']+=prob;cnt['one_loss']+=dc==1
            else:cnt['expected_up']+=prob
            for label,t in grid.items():
                if tf[label]==0 and (u<math.exp(-d/max(t*(temp/50),1e-6)))!=take:tf[label]=j
            events.append((n,r['i'],r['repeat'],j,dc,d,temp,u,prob,int(take),critical))
        if dc:
            if d<0:floor=max(floor,575-d/dc)
            for price in prices:
                new=d+(price-575)*dc
                if pf[price]:continue
                # Sign determines whether pilot.search consumes a uniform draw at all.
                if ((new<0)!=(d<0)) or (new>=0 and (u<math.exp(-new/temp))!=take):pf[price]=j
        if take:order=nxt;cur=z
        temp*=.995
    assert lower<50<=upper and floor<575 and not tf['ref'] and not pf[575]
    pos=0;reference=hashlib.sha256()
    def feed(a):
        nonlocal pos
        if pos==len(seq):return None
        reference.update(bytes(str(a),'ascii'))
        v=seq[pos][1];pos+=1
        return v
    stat=ex.pilot.search('SA',n,random.Random(seed),r['init_seed'],feed)
    assert pos==len(seq) and stat==r['stats'] and shadow.digest()==reference.digest()
    assert stat['accepted']==sum(cnt['a_'+t]for t in ('up','down','gain','loss','tie')) and stat['changed']==stat['accepted']-cnt['tie']
    assert stat['proposals']==len(seq)-1 and not cnt['a_loss'] and cur[2]==max(z[2]for z in seq)
    keys='loss one_loss gain up down tie a_loss a_up same_plan expected_loss expected_up'.split()
    return dict(**info,proposals=len(seq)-1,**{k:cnt[k]for k in keys},lower=lower,upper=upper,p_floor=floor,end_temp=temp,
        end_score=cur[1],best_score=min(z[1]for z in seq),same_best=cur[3]==r['best']['audit']['plan_sha'][:20],
        order_chain=reference.hexdigest(),**{'T_'+k:v for k,v in tf.items()},**{'P_'+str(k):v for k,v in pf.items()})
def main(out):
    import gzip
    bounds=[];paths=[]
    with gzip.open(out/'deterioration.csv.gz','xt',compresslevel=2,newline='')as f:
        writer=csv.writer(f);writer.writerow('n i repeat j fewer delta T u probability taken boundary'.split())
        for count,r in enumerate(source(),1):
            seq=eligible(r);bounds.append(ordering(r,seq))
            if r['method']=='SA':
                events=[]
                paths.append(anneal(r,seq,events));writer.writerows(events)
            if count%2000==0:print(count,len(paths),flush=True)
    assert len(bounds)==8000 and len(paths)==4000
    table(out/'bound.csv',bounds);table(out/'paths.csv',paths)
    print('Done',len(bounds),len(paths))
if __name__=='__main__':main(fresh())
