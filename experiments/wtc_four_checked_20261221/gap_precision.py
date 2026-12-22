"""High-precision route clock for any nonzero float32 tensor penalty flags."""
from decimal import Decimal as D, localcontext
from gap_check import DEST, OUT
from protocol import read, write, dataset, record_path, sys


def trip_margins(s, seq, n):
    xy=[list(map(D,point)) for point in [s['depot']]+s['loc']]
    tw=[list(map(D,window)) for window in s['time_windows']]
    def drive(a,b):
        return sum((x-y)**2 for x,y in zip(xy[a],xy[b])).sqrt()*10/25
    prev=0
    opened={}
    margins=[]
    for v in seq:
        if v==2*n+1:
            assert not prev and not opened
            continue
        dt=drive(prev,v)
        if not prev:
            depart=t=max(D(10),tw[v-1][0]-dt)
        arrive=t+dt
        prev=v
        if v==0:
            assert not opened
            margins.append(dict(duration_s=float((arrive-depart)*3600),
                                trip_margin_s=float((3+depart-arrive)*3600),
                                day_margin_s=float((16-arrive)*3600)))
            continue
        begin=max(arrive,tw[v-1][0])
        t=begin+D('0.05')
        if v<=n:
            assert begin<=tw[v-1][1]
            opened[v]=t
        else:
            ride=begin-opened.pop(v-n)
            if s['node_type'][v-1]:
                assert ride<=min(D(70)/60,drive(v-n,v)+D('0.5'))
                assert arrive<=tw[v-1][1]
    assert not prev and not opened
    return margins


def main(n):
    with localcontext() as ctx:
        ctx.prec=45
        rows=dataset(n)
        results=[]
        for flag in read(OUT/f'tensor_flags_{n}.json'):
            i,m,r=flag['i'],flag['method'],flag['repeat']
            if m=='Initial':
                seq=read(record_path(DEST,n,i,'GA',0))['initial_actions']
            elif m=='DRL_order_insert':
                seq=read(OUT/f'rebuilt_{n}.json')[i]['actions']
            else:
                seq=read(record_path(DEST,n,i,m,r))['actions']
            margins=trip_margins(rows[i]['sample'],seq,n)
            assert min(min(x['day_margin_s'],x['trip_margin_s']) for x in margins)>=0
            results.append(dict(**flag,decimal_precision=ctx.prec,trips=margins,
               tensor_overrun_s=flag['value']*3600/200 if flag['key']=='trip_overtime_penalty' else None))
        write(OUT/f'precision_{n}.json',results)
        print(results)


if __name__=='__main__':
    main(int(sys.argv[1]))
