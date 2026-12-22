"""Recompute historical summaries from the indexed raw files and inspect archived trips."""
from pathlib import Path
import csv
import hashlib
import json
from collections import defaultdict

HERE = Path(__file__).resolve().parent
INDEX = HERE.parents[1] / 'wtc2027_zh' / '模型与图表审修_20261218' / 'static_sources.csv'


def completed_pairs(nodes, size):
    pickups = set()
    delivered = set()
    for node in nodes:
        assert 1 <= node <= size*2
        if node <= size:
            assert node not in pickups
            pickups.add(node)
        else:
            order = node-size
            assert order in pickups and order not in delivered
            delivered.add(order)
    return len(delivered)


def main():
    groups=defaultdict(list)
    with INDEX.open() as file:
        for record in csv.DictReader(file):
            n=int(record['N'])
            path=INDEX.parent / record['file']
            assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
            result=json.loads(path.read_text())
            if n not in (100,200):
                continue
            method=record['method']
            cases=int(record['cases'])
            if method=='DRL':
                item=result['aggregate']
                assert result['run']['num_samples']==cases and result['run']['graph_size']==n
                passenger_errors=round(cases*item['passenger_excess_ride_time_violations_mean'])
                short=None
                service=item['service_rate_mean']
                residual=round(cases*item['unfulfilled_orders_mean'])
            else:
                assert cases == len(result['results'])
                short=0
                passenger_errors=residual=completed=0
                for case in result['results']:
                    counts=[completed_pairs(route,n) for route in case['routes'] if route]
                    assert sum(counts)==case['completed_orders']
                    short+=int(any(c<4 for c in counts))
                    residual+=case['unfulfilled_orders']
                    passenger_errors+=case['passenger_excess_ride_time_violations']
                    completed+=sum(counts)
                service=completed/(n*cases)
            assert abs(service*100-float(record['service_pct']))<1e-6
            assert abs(100*residual/n/cases-float(record['residual_pct']))<1e-6
            groups[n,method].append((cases,service,short,passenger_errors,residual))
    assert len(groups)==6
    with (HERE/'static_audit.csv').open('w') as output:
        writer=csv.writer(output)
        writer.writerow(['N','method','cases','service_pct','cases_with_short_trips','excess_ride_violations','residual_orders','residual_pct'])
        for (n,method), records in groups.items():
            cases=sum(r[0] for r in records)
            service=100*sum(r[0]*r[1] for r in records)/cases
            short=None if method=='DRL' else sum(r[2] for r in records)
            errors=sum(r[3] for r in records)
            residual=sum(r[4] for r in records)
            writer.writerow([n,method,cases,round(service,6),short,int(errors),int(residual),100*residual/n/cases])


if __name__=='__main__':
    main()
