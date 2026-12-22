"""Repeat the drop witness with a no-later delivery requirement for every parcel."""
import sys, json, math
from dataio import Archive, verify_both, table, check, output, D, rows, digest
from drop_check import alternatives
from audit_changes import visits

def strict(x,n,seq,p):
    a,orig=verify_both(x,n,seq,p)
    start=0
    trial=[]
    improved=[]
    for end,node in enumerate(seq):
        if node==2*n+1:
            check(start==end,'reject')
            start=end+1
            trial.append(node)
        elif node==0:
            path=seq[start:end]
            options=[]
            before=visits(x,n,path)
            for ranks,candidate,move,valid in alternatives(x,n,path):
                if valid and all(t<=before[k][1] for k,(r,t) in visits(x,n,candidate).items() if k>n):
                    options.append((ranks,candidate,move))
            if options:
                rank,path,(k,j,h)=max(options)
                improved.append((start+j+1,start+h+1,k))
            trial.extend(path+[0])
            start=end+1
    check(len(trial)==len(seq),'length')
    if not improved:
        return None
    b,ref=verify_both(x,n,trial,p)
    old=visits(x,n,seq)
    new=visits(x,n,trial)
    check(old.keys()==new.keys(),'coverage')
    for k,(r,t) in old.items():
        s,u=new[k]
        check(r==s,'trip')
        if x['node_type'][k-1]:
            check(u==t,'pax')
        elif k>n:
            check(u<=t,'delivery')
    check(all(orig[k]==ref[k] for k in ('departures','ride_minutes','pax','cargo','rejected_ids','trips')),'identity')
    check(all(t<=s for s,t in zip(orig['returns'],ref['returns'])) and b['km']<=a['km']+1e-7,'resource')
    check(b['ontime_cargo']>a['ontime_cargo'] and b['cargo_late_min']<a['cargo_late_min'],'change')
    return dict(original=digest(seq),actions=trial,moves=improved,audit=b,gain=b['ontime_cargo']-a['ontime_cargo'],
                minutes=a['cargo_late_min']-b['cargo_late_min'],km=a['km']-b['km'],energy=a['energy']-b['energy'])

def main(out):
    arc=Archive()
    full={(int(r['n']),int(r['i'])):int(r['gain']) for r in rows(D/'drop_a/cases.csv') if r['source']=='formal'}
    totals=[]
    with (out/'witnesses.jsonl').open('x') as f:
        for n in [25,50,100,200]:
            p=arc.config(n)['profile']
            group=[]
            for i,x in arc.scenarios(n):
                upper=full.pop((n,i))
                if upper:
                    w=strict(x,n,arc.winner(n,i)['actions'],p)
                    if w:
                        check(w['gain']<=upper,'nesting')
                        print(json.dumps(dict(n=n,i=i,**w),separators=(',',':')),file=f)
                        group.append(w)
            totals.append(dict(n=n,improved=len(group),more_energy=sum(w['energy']<0 for w in group),
                             **{k:sum(w[k] for w in group) for k in ('gain','minutes','km','energy')}))
            print(totals[-1],flush=True)
    check(not full,'missing')
    table(out/'summary.csv',totals)

if __name__=='__main__':
    main(output(sys.argv[1]))
