"""Replay priority generation with stored on-time scores only. No neural inference."""
import random,sys
from dataio import Archive, rows, check, digest, output, table, E
CODE=E/'wtc_shared_decoder_20261221'
sys.path.insert(0,str(CODE))
import experiment as ex

def inspect(r):
    n,i,m,j=[r[k] for k in ('n','i','method','repeat')]
    shared,seed=ex.seeds(n,i,j,m,False)
    check((shared,seed)==(r['init_seed'],r['seed']),'seeds')
    trace=[item for item in r['trace'] if item[0]<=r['cap_s']*10**9]
    priority={}
    seen={}
    pos=repeat=redundant=0
    initial_new=novel_tail=0
    def recorded(order):
        nonlocal pos,repeat,redundant,initial_new,novel_tail
        if pos==len(trace):
            return None
        t,v,num,h=trace[pos]
        key=tuple(order)
        if pos==0:
            check(digest(key)==r['init_sha'],'init')
        if key in priority:
            check(priority[key]==h,'inconsistent route',n,i,m,j,pos)
            repeat+=1
        elif h in seen:
            redundant+=1
        if h in seen:
            check(seen[h]==(v,num),'inconsistent score',n,i,m,j,pos)
        else:
            initial_new+=pos<8
            novel_tail+=pos>=len(trace)//2
        priority[key]=h
        seen[h]=(v,num)
        pos+=1
        return v
    stats=ex.pilot.search(m,n,random.Random(seed),shared,recorded)
    check(stats==r['stats'] and len(seen)==r['unique'] and len(trace)==pos==repeat+redundant+len(seen),'accounting')
    return dict(submitted=pos,unique=len(seen),priority_repeat=repeat,new_priority_old_route=redundant,
                first8=initial_new,tail_novel=novel_tail,tail_count=pos-pos//2,
                no_novel_tail=int(not novel_tail),full_init=int(pos>=8))

def main(out):
    a=Archive()
    for p in (CODE/'pilot.py',CODE/'experiment.py'):
        a.inv.verify(p)
    check(ex.pilot.POP==8,'GA')
    result=[]
    totals=[]
    for n in (25,50,100,200):
        for m in ('GA','SA'):
            group=[]
            for k,path in sorted(a.files.items()):
                size,i,method,j=k
                if size==n and m==method and (n,i) in a.complete:
                    data=inspect(a.inv.read(path))
                    result.append(dict(n=n,i=i,method=m,repeat=j,**data))
                    group.append(data)
            total={k:sum(s[k] for s in group) for k in group[0]}
            check(len(group)==5*sum(s==n for s,i in a.complete),'coverage')
            print(n,m,len(group),*total.values(),flush=True)
            totals.append(dict(n=n,method=m,runs=len(group),**total))
    table(out/'runs.csv',result)
    table(out/'summary.csv',totals)

if __name__=='__main__':
    main(output(sys.argv[1]))
