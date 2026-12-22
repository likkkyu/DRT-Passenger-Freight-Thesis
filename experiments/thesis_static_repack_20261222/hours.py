from conclude import *
def main(out):
    rows0=[]
    lookup={(v['n'],v['i']):v for v in read(D/'caps_a/plans.json')}
    for n,i,x,b in locked():
        a,q=final_data(n,i,'final');base=q['groups']['pure']
        def duty(sel):
            r=[a['pool'][k]for k in sel]
            return sum(60*(v['ret']-v['dep'])for v in r if v['host']<0)
        for label,ids in lookup[n,i]['chosen'].items():
            r=[a['pool'][j]for j in ids]
            extra=[(z['ret']-b['pax']['returns'][z['host']])*60 for z in r if z['host']>=0]
            assert min(extra,default=0)>-1.e-7
            reduced=duty(base['idx'])-duty(ids)
            v=assess(a,ids)
            rows0.append(dict(n=n,i=i,cap=label,extended=sum(v>1e-7 for v in extra),bus_min=sum(extra),max_min=max(extra,default=0.),
                freed_truck_min=reduced,net_min=reduced-sum(extra),saved=base['trips']-v['trips'],km=base['km']-v['km'],kwh=base['energy']-v['energy']))
    table(out/'duty.csv',rows0)
if __name__=='__main__':main(fresh())
