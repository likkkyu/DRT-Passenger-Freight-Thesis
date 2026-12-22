from run import *
sys.path.insert(0,str(F))
import progress as a
def main(out):
    out.mkdir();inp=a.Inputs()
    profiles,samples,paper=a.config_check(inp)
    first={}
    raw=read(checked(F,'full_a/inputs.json'))
    for name,h in raw.items():
        p=ROOT/name
        if p.parent.parent.name!='raw' or not p.parent.name.isdigit()or len(p.stem.split('_'))!=3:continue
        i,m,j=p.stem.split('_')
        if m not in ('GA','SA')or int(i)>=20 or int(j):continue
        r=inp.read(p);assert inp.used[name]==h
        first[int(p.parent.name),int(i),m,0]=(r['init_seed'],r['init_sha'],r['trace'][0],r['seed'])
    assert len(first)==160
    base=a.SPLIT/'progress_1222_1820'
    s=base/'scip_long_1221'
    status=inp.read(s/'status.json')
    data=a.scip_check(inp,s,samples,profiles,first)
    inp.verify(base/'scip_formal.csv')
    df={(int(z['n']),int(z['i'])):z for z in rows(base/'scip_formal.csv')}
    for z in data:
        y=df.pop((z['n'],z['i']))
        assert z['init_checks']==2 and z['status']==y['status'] and int(y['served'])==z['total'] and abs(z['J']-float(y['J']))<.02
    assert not df and status['completed']['formal']==len(data)
    table(out/'scip.csv',data);(out/'files.json').write_text(json.dumps(inp.used,sort_keys=True,indent=1))
    for n in a.SIZES:
        g=[z for z in data if z['n']==n]
        print(n,Counter(x['status']for x in g),sum(x['recorded_plans']for x in g),sum(x['J']<x['initial_J']-.02 for x in g),sum(x['total']>x['initial']for x in g))
if __name__=='__main__':main(D/sys.argv[1])
