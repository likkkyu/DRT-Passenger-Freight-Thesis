from cover import *
def main(out):
    s=Source();data=[];counts=collections.Counter()
    potential=collections.defaultdict(list)
    for q in json.loads((D/'screen_a/potential.json').read_text()):
        potential[q['batch'],q['n'],q['i'],q['m'],q['j'],q['mode']].append(q['trip']-1)
    with gzip.open(out/'solutions.jsonl.gz','xt') as dest:
        for meta,b,rs in scenarios(s):
            for kind in ['allow_','empty_']:
                possible=potential.get((*meta.values(),kind+'punctual'),[])
                if not possible:continue
                for bel in ['pick','drop']:
                    mode=kind+bel;solo=[];active=[];edges={}
                    for j in possible:
                        r=rs[j]
                        for a in r.l:
                            k=a-r.n;edges[k]={}
                            for i,z in enumerate(rs):
                                if not z.mixed:continue
                                v=[o for o in z.insert(k)if qualify(r,k,o,mode)]
                                if v:edges[k][i]=v
                        if all(edges[a-r.n]for a in r.l):active.append(j)
                    for j in range(1,len(active)+1):
                        for donors in itertools.combinations(active if j==1 else solo,j):
                            best=solve(rs,donors,edges,mode,counts)
                            if j==1 and best:solo.append(donors[0])
                            name=dict(**meta,mode=mode,deleted=' '.join(str(k+1)for k in donors),number=j)
                            balanced=[v for v in best if v.km<=1e-8 and v.e<=1e-8]
                            report=dict(**name,feasible=int(bool(best)),resource=int(bool(balanced)),front=len(best))
                            if best:
                                witness=evidence(rs,donors,(balanced or best)[0],mode,b,s.profiles[meta['n']])
                                print(json.dumps({**name,**witness},separators=(',',':')),file=dest)
                                report.update({k:v for k,v in witness.items()if k not in ('orig','plan','actions')})
                            data.append(report)
    cols=dict.fromkeys((k for row in data for k in row),'')
    table(out/'covers.csv',[cols|r for r in data]);print(len(data),counts)
if __name__=='__main__':main(fresh())
