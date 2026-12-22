"""Describe K sensitivity without fitting a fleet size on the test set."""
import csv
from statistics import mean
from model import require
from protocol import D, ROOT, sha

def rows():
    archive=ROOT/'wtc2027_zh/核验_每档200例_20261221/caps.csv'
    with archive.open(encoding='utf-8-sig') as f:
        data=list(csv.DictReader(f))
    cells={(int(r['cap']),int(r['i'])):r for r in data}
    require(len(data)==len(cells)==1400, 'pairing')
    for cap in range(6,13):
        group=[cells[cap,i] for i in range(200)]
        def delta(field):
            return [int(r[field])-int(cells[9,i][field]) for i,r in enumerate(group)]
        for i,r in enumerate(group):
            require(int(r['trips'])<=cap and (r['pn'],r['cn'])==
                    (cells[9,i]['pn'],cells[9,i]['cn']),'not paired')
        yield dict(cap=cap,mean_completed=mean(int(r['total']) for r in group),
                   all_passenger_cases=sum(r['pn']==r['passenger'] for r in group),
                   mean_unserved_pax=mean(int(r['pn'])-int(r['passenger']) for r in group),
                   mean_ontime_cargo=mean(int(r['ontime_cargo']) for r in group),
                   mean_used=mean(int(r['trips']) for r in group),
                   more_pax_than_9=sum(t>0 for t in delta('passenger')),
                   fewer_pax_than_9=sum(t<0 for t in delta('passenger')),
                   higher_total_than_9=sum(t>0 for t in delta('total')),
                   lower_total_than_9=sum(t<0 for t in delta('total')),
                   sha256=sha(archive))

if __name__=='__main__':
    result=list(rows())
    with (D/'capacity.csv').open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=result[0])
        writer.writeheader()
        writer.writerows(result)
