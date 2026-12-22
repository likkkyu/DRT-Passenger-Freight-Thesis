from conclude import *
def main(out):
    records=[];threshold=[];witness=[];t=time.monotonic()
    with build()as exe:
        for n,i,x,b in locked():
            a,q=final_data(n,i,'final');base=q['groups']['pure'];common=q['groups']['guard']
            def shift(z):return max(0.,(z['ret']-b['pax']['returns'][z['host']])*60) if z['host']>=0 else 0.
            shifts=[shift(z)for z in a['pool']]
            options=sorted(set([0.]+shifts));cache={};saved={}
            def answer(cap):
                keep=[j for j,v in enumerate(shifts)if v<=cap+1.e-7]
                if len(keep)in cache:return cache[len(keep)]
                if max(shifts[j]for j in common['idx'])<=cap+1e-7:row=common
                else:
                    d=dict(a,pool=[a['pool'][j]for j in keep])
                    r=run(d,exe)
                    assert not any(v['partial']for v in r['logs'].values())
                    assert [keep[j]for j in r['groups']['pure']['idx']]==base['idx']
                    row=r['groups']['guard']
                    row['idx']=[keep[j]for j in row['idx']]
                    row['late']={str(k):v for k,v in row['late'].items()}
                assert max(shifts[j]for j in row['idx'])<=cap+1e-7
                cache[len(keep)]=row
                return row
            last=base
            for cap in [0,5,10,15,20,30,60,180]:
                z=answer(cap);m,items=replay.check(n,i,x,b,a['pool'],z)
                assert z['trips']<=last['trips'] and (z['trips']<last['trips']or z['km']<=last['km']+1.e-6)
                assert m['peak_shift']<=cap+1.e-6
                last=z
                records.append(dict(n=n,i=i,cap=cap,moved=z['moved'],co=z['co'],trips=z['trips'],saved=base['trips']-z['trips'],
                    km=base['km']-z['km'],kwh=base['energy']-z['energy'],timely=z['timely']-base['timely'],peak_shift=m['peak_shift']))
                saved[cap]=z['idx']
            if common['trips']<base['trips']:
                left=-1;right=len(options)-1
                while right>left+1:
                    mid=(left+right)//2
                    if answer(options[mid])['trips']<=common['trips']:right=mid
                    else:left=mid
                chosen=answer(options[right]);assert chosen['trips']==common['trips']
                if left>=0:assert answer(options[left])['trips']>common['trips']
                metrics,_=replay.check(n,i,x,b,a['pool'],chosen)
                threshold.append(dict(n=n,i=i,required=options[right],earlier=options[left]if left>=0 else -1,actual=metrics['peak_shift'],
                    saved=base['trips']-chosen['trips'],km=base['km']-chosen['km'],moved=chosen['moved'],co=chosen['co']))
                saved['threshold']=chosen['idx']
            witness.append(dict(n=n,i=i,chosen=saved))
            if i%8==0:print(n,i,round(time.monotonic()-t,1),flush=True)
    table(out/'caps.csv',records);table(out/'threshold.csv',threshold);write(out/'plans.json',witness)
if __name__=='__main__':main(fresh())
