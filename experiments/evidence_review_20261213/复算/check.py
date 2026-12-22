"""离线复算，Python 3.9 及以上，无需安装第三方包。"""
from itertools import permutations
from pathlib import Path
from collections import defaultdict
from math import fsum
import csv,gzip,json
HERE=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError('请勿使用 -O 禁用断言')

# 以 10:00 为 0 分钟。四单均为单位需求，1、3 为客单。所有异点间耗时 4 分钟。
def replay(seq, leg=4, window=360, third_limit=360, demand=(1,1,1,1), verbose=False):
    onboard={};done=set();t=0;loads=[0,0]
    if len(seq)!=8:return False
    for node in seq:
        t+=4
        order=(node-1)%4+1
        kind=(order-1)%2
        if node<=4:
            if node in done or node in onboard or t>window or (node==3 and t>third_limit):return False
            loads[kind]+=demand[order-1]
            onboard[node]=t+3
            if loads[0]>15 or loads[1]>20 or len(onboard)>6:return False
        else:
            if order not in onboard:return False
            ride=t-onboard.pop(order)
            if kind==0 and ride>min(70,4+30):return False
            loads[kind]-=demand[order-1]
            done.add(order)
        if verbose:print(f'节点 {node}  开始 {t:2}  作业后 {t+3:2}  客舱 {loads[0]}  货舱 {loads[1]}')
        t+=3
    return not onboard and len(done)>=4 and t+leg<=180 and t+leg<=360

def four():
    seq=(1,5,2,6,3,7,4,8)
    assert replay(seq,verbose=True)
    assert replay(seq,leg=124) and not replay(seq,leg=125)
    assert not replay(seq,window=3) and not replay(seq[:-2])
    assert not replay(seq,demand=(16,1,1,1)) and not replay(seq,demand=(1,21,1,1))
    print('返场 11:00，最早再次出发 11:05')
    count=ordered=valid=free=after=promise=0
    for a in permutations(range(1,9)):
        count+=1
        paired=all(a.index(i)<a.index(i+4) for i in range(1,5))
        ordered+=paired
        ok=replay(a)
        assert ok==(paired and all(a.index(i+4)-a.index(i)<=5 for i in (1,3)))
        valid+=ok
        if a[:2]==(1,5):
            free+=1;after+=ok
            promise+=replay(a,third_limit=37)
    assert (count,ordered,valid,free,after,promise)==(40320,2520,1992,720,90,72)
    print('排列、先取后送、可行、冻结剩余、冻结后可行、加入承诺后可行',count,ordered,valid,free,after,promise)

def six():
    rows=defaultdict(dict);metrics={};out={str(i):{} for i in range(20,24)}
    with gzip.open(HERE/'observations.csv.gz','rt',encoding='utf-8') as f:
        for x in csv.DictReader(f):
            key=x['arm'],int(x['reserve']);idx=int(x['scene']),int(x['rep'])
            assert idx not in rows[key]
            rows[key][idx]=x
    assert len(rows)==10
    for (arm,r),data in sorted(rows.items()):
        base=rows[arm[0]+'1',0]
        assert data.keys()==base.keys()==rows['A1',0].keys()
        assert set(data)=={(i,j) for i,k in data for j in range(30)}
        assert all(all(t[k]==base[i][k]==rows['A1',0][i][k] for k in ['pax','trip','demand']) for i,t in data.items())
        n=len(data)
        def total(k):return sum(int(x[k]) for x in data.values())
        assert (n,total('pax'),total('trip'),total('demand'))==(960,28740,5130,18870)
        def diff(k):return fsum(float(x[k])-float(base[i][k]) for i,x in data.items())/n
        q,d=total('cargo'),total('both')
        km,dt,ot=map(diff,['km','duration','overtime'])
        extra=km+13.4*ot
        income=8*q/n-extra;paid=8*d/n-extra
        rate=100*total('overtime')/total('trip')
        metrics[arm,r]=q,d,km,ot,income,paid
        if r==0:
            out['20'][arm]=[q,d,q/n,d/n]
            rides=sorted(float(v) for x in data.values() for v in x['ride_minutes'].split())
            assert len(rides)==total('pax')
            k,f=divmod((len(rides)-1)*95,100)
            p95=rides[k]+(rides[k+1]-rides[k])*f/100
            out['21'][arm]=[rate,100*total('either')/total('pax'),100*total('own5')/total('pax'),p95]
            out['22'][arm]=[km,dt,income,paid]
        else:
            assert r==10
            out['23'][arm]=[d/n,rate,income,paid]
    pub=json.loads((HERE/'published.json').read_text(encoding='utf-8'));checked=0
    assert pub.keys()==out.keys()
    for t,g in out.items():
        print('表6-'+t)
        assert g.keys()==pub[t].keys()
        for a,values in g.items():
            print(a,*[round(v,5) for v in values])
            assert len(values)==len(pub[t][a])==4
            for v,s in zip(values,pub[t][a]):
                digits=len(s.partition('.')[2])
                assert f'{v:.{digits}f}'==s.replace('−','-'),(t,a,v,s)
                checked+=1
    assert checked==88
    q,d,km,ot,full,paid=[x-y for x,y in zip(metrics['B3',0],metrics['B2',0])]
    assert (q,d)==(-110,-24) and abs((paid-full)-8*86/960)<1e-9
    print('B3−B2 交付和达标总量差、每次增程和超时趟数差、交付和双窗收支差',q,d,km,ot,full,paid)
    print('表中数值相符',checked)
if __name__=='__main__':four();six()
