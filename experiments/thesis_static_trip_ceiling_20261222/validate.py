"""Read only archived inputs and the new witness file.
Time arithmetic in minutes. Check explicit service, ID, load and resource constraints.
Use the reverse solver to test the possibility of improving on the primary count."""
from core import *
from collections import defaultdict
EPS=2.e-8

def timeline(x,n,path,proof=None,prior=None):
    seq=proof['path'] if proof else path
    types=x['node_type']
    win=x['time_windows']
    def passenger(k):return types[k-1]==1
    def required(a):return passenger(a) or (a<=n and proof['phase']=='A')
    if proof:
        check(len(proof['starts'])==len(seq) and sorted(seq)==sorted(path) and proof['old']==path,'stations')
        check([k for k in path if required(k)]==[k for k in seq if required(k)],'sequence')
    def xy(k):return x['loc'][k-1] if k else x['depot']
    def km(a,b):return 10*math.hypot(xy(a)[0]-xy(b)[0],xy(a)[1]-xy(b)[1])
    begin=prior['begin'] if proof else max(600.,60*win[seq[0]-1][0]-2.4*km(0,seq[0]))
    t=begin
    stops={}
    travel=power=0.
    passengers=kg=p=0
    active=set()
    freight={}
    for i,a in enumerate(seq):
        seg=km(p,a)
        travel+=seg
        power+=seg*(.18+.000018*(65*passengers+kg))
        t+=seg*2.4
        lo,hi=win[a-1]
        start=max(t,lo*60)
        if proof:
            if passenger(a):
                check(start<=prior['time'][a]+EPS,'passenger late')
                start=prior['time'][a]
            check(abs(start-proof['starts'][i]*60)<EPS,'service')
        if a<=n:
            check(start<=hi*60+EPS and a not in active,'pickup')
            active.add(a)
        else:
            active.remove(a-n)
            if passenger(a):
                check(start<=hi*60+EPS and start-stops[a-n]-3<=min(70,30+2.4*km(a-n,a))+EPS,'ride')
            else:
                freight[a-n]=max(0.,start-hi*60)
                if proof and proof['phase']!='C':check(start<=prior['time'][a]+EPS,'postponed')
        stops[a]=start
        passengers+=round(x['demand_passenger'][a-1]*15)
        kg+=round(x['demand_cargo'][a-1]*20)
        check(len(active)<=6 and 0<=passengers<=15 and 0<=kg<=20,'capacity')
        t=start+3
        p=a
    check(kg==passengers==0 and not active and len(stops)==len(seq)>=8,'terminal')
    travel+=km(p,0)
    power+=.18*km(p,0)
    t+=2.4*km(p,0)
    check(t<=min(begin+180,960)+EPS,'end')
    late={k for k,v in freight.items() if v>EPS}
    if proof:
        check(abs(proof['depart']*60-begin)<EPS and abs(proof['end']*60-t)<EPS,'depot')
        check(late-prior['late']==set(proof['lost_ids']) and prior['late']-late==set(proof['recovered_ids']),'delta')
        if proof['phase']!='C':check(t<=prior['end']+EPS and travel<=prior['length']+EPS,'resources')
        for k,v in [('km_delta',travel-prior['length']),('energy_delta',power-prior['power']),
                    ('fewer_minutes',prior['minutes']-sum(freight.values()))]:
            check(abs(proof[k]-v)<EPS,'ledger',k)
    return dict(time=stops,length=travel,power=power,end=t,begin=begin,late=late,minutes=sum(freight.values()))

def reverse(x,n,path,z,goals):
    msg=[len(path),z['begin'],z['end'],z['length'],*goals]
    points=[x['depot']]
    for a in path:
        loc=a-1
        msg.extend([1 if a<=n else -1,round(15*x['demand_passenger'][loc]),round(20*x['demand_cargo'][loc]),
            loc%n,*(60*t for t in x['time_windows'][loc]),z['time'][a]])
        points.append(x['loc'][loc])
    msg.extend(10*math.hypot(u[0]-v[0],u[1]-v[1]) for u in points for v in points)
    return ' '.join(map(str,msg))

def inspect_all(exe,d,source,out):
    wmap=defaultdict(dict)
    with (d/'witnesses.jsonl').open() as f:
        for line in f:
            w=json.loads(line)
            g=wmap[w['n'],w['i'],w['method'],w['rep'],w['trip']]
            check(w['phase'] not in g,'duplicate')
            g[w['phase']]=w
    stats={(int(r['n']),int(r['i']),r['method'],int(r['rep']),r['phase']):r for r in rows(d/'runs.csv')}
    by_case=[]
    for itr,(n,i,x,arms) in enumerate(cases(source)):
        tests={}
        counts=Counter()
        for (m,j),r in arms.items():
            v=Counter()
            for h,p in enumerate(trips(n,r['actions'])):
                counts['trips']+=1
                changes=wmap.pop((n,i,m,j,h),{})
                b=timeline(x,n,p)
                if not b['late']:check(not changes,'unnecessary')
                values=[]
                v['late']+=len(b['late'])
                for phase in PHASES:
                    if phase in changes:
                        counts['checked']+=1
                        z=timeline(x,n,p,changes[phase],b)
                    else:z=b
                    values.append(len(z['late']))
                    v[phase]+=len(b['late'])-len(z['late'])
                    v[phase+'saved']+=b['minutes']-z['minutes']
                check(len(b['late'])>=values[0]>=values[1]>=values[2],'nesting')
                if b['late']:
                    k=tuple(p)
                    if k in tests:check(tests[k][0]==values,'inconsistent')
                    else:tests[k]=values,b
            for phase in PHASES:
                row=stats.pop((n,i,m,j,phase))
                check(v['late']==int(row['late']) and v[phase]==int(row['gain']) and
                       abs(v[phase+'saved']-float(row['fewer_minutes']))<1e-6,'totals')
        if tests:
            q='\n'.join(reverse(x,n,k,b,vals) for k,(vals,b) in tests.items())+'\n'
            run=subprocess.run([exe],input=q,text=True,capture_output=True,check=True)
            lines=run.stdout.splitlines()
            check(len(lines)==len(tests),'count')
            for k,line in zip(tests,lines):
                ans=list(map(int,line.split()))
                check(len(ans)==6 and not any(ans[::2]),'better within enlarged tolerance',n,i,k,tests[k][0],line)
                counts['calls']+=sum(ans[1::2])
                counts['nontrivial']+=sum(v>0 for v in ans[1::2])
        by_case.append(dict(n=n,i=i,trips=counts['trips'],unique_late=len(tests),checked=counts['checked'],
                            nontrivial=counts['nontrivial'],calls=counts['calls']))
        if itr%50==0:print(itr,n,i,len(wmap),flush=True)
    check(not wmap and not stats,'missing')
    table(out/'certificates.csv',by_case)
    print({k:sum(v[k] for v in by_case) for k in by_case[0] if k not in ('n','i')})

if __name__=='__main__':
    freeze()
    d=P/sys.argv[1]
    src=json.loads((d/'meta.json').read_text())['source']
    with tempfile.TemporaryDirectory() as td:
        exe=Path(td)/'back'
        subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off',str(P/'reverse.cpp'),'-o',str(exe)],check=True)
        inspect_all(exe,d,src,output(sys.argv[2]))
