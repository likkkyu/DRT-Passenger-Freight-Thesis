"""Separate archived development, new independent diagnostics and the exceptional formal case."""
from readback import *
def rows(f):
    with f.open(encoding='utf-8-sig')as stream:return list(csv.DictReader(stream))
def main(out,res,extra):
    out.mkdir();trends=[];changes=[]
    old=E/'thesis_pair_20261221'
    key=lambda r:(int(r['n']),r['model'],int(r['i']))
    dev={key(r):r for r in rows(file(old,'final/routes.csv'))}
    for r in rows(file(old,'final/sharing.csv')):
        assert r['case']==dev[key(r)]['case']
        dev[key(r)].update(r)
    for n,(a,b)in W.items():
        for j in rows(res/'contrasts.csv'):
            if int(j['n'])!=n or j['first']!=str(a)+'_base' or j['second']!=str(b)+'_base':continue
            k=j['metric']
            if k not in dev[n,'e'+str(a),0]:continue
            delta=[float(dev[n,f'e{b}',i][k])-float(dev[n,f'e{a}',i][k]) for i in range(32)]
            trends.append(dict(n=n,ref=a,other=b,metric=k,dev32=np.mean(delta),new12=float(j['mean']),
                new_low=j['low'],new_high=j['high'],same_direction=np.sign(np.mean(delta))==np.sign(float(j['mean']))))
    table(out/'epochs.csv',trends)
    d=read(extra/'device.json')
    f=file(E/'thesis_static_reassign_20261222','stats_a/formal_scene.csv')
    data={(r['method'],int(r['i'])):r for r in rows(f) if int(r['n'])==200}
    assert len(data)==600
    for name in ['GA','SA']:
        for k,h in [('total','total'),('pax','passenger'),('cargo','cargo'),('ontime_cargo','ontime_cargo'),('trips','trips'),('km','km'),('energy','energy'),('cargo_late_min','cargo_late_min')]:
            a=float(d['amd']['audit'][h]);b=float(d['intel']['audit'][h])
            assert abs(a-float(data['DRL',52][k]))<1e-6
            diff=[float(data['DRL',i][k])-float(data[name,i][k])for i in range(200)]
            base=np.mean(diff)
            changes.append(dict(method=name,metric=k,official=base,exclude52=(sum(diff)-diff[52])/199,
                intel_sensitivity=base+(b-a)/200,diagnostic_shift=(b-a)/200))
    table(out/'exception.csv',changes)
if __name__=='__main__':main(*(P/z for z in sys.argv[1:]))
