"""Cross-check all per-scenario partitions against the separately evaluated route means."""
import csv
import math
import sys
from collections import Counter
from verify import HERE, check, table

def read(folder,name):
    with (folder/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def reconcile(folder):
    means={(r['n'],r['i'],r['method']):r for r in read(folder,'cases')}
    rows=read(folder,'paired_orders')
    check(len(means)*2==len(rows)*3,'pair count')
    for t in rows:
        x=means[t['n'],t['i'],'DRL']
        y=means[t['n'],t['i'],t['baseline']]
        def test(field,a,b,sign=1):
            observed=float(x[field])-float(y[field])
            expected=float(t[a])+sign*float(t[b])
            check(math.isclose(observed,expected,abs_tol=1e-6),t['i'],field)
        test('pax','pax_drl_only','pax_other_only',-1)
        test('cargo','cargo_drl_only','cargo_other_only',-1)
        test('ontime_cargo','delta_ontime_common','delta_ontime_unique')
        test('ontime_cargo','delta_ontime_mixed','delta_ontime_pure')
        test('cargo_late_min','delta_late_min_common','delta_late_min_unique')
    overlaps=read(folder,'overlap')
    check(len(overlaps)==len(means)//3*11,'overlap count')
    exceptions=[]
    for r in overlaps:
        check(int(r['legacy_count'])==int(r['positive_distance'])+int(r['stationary_only']),'overlap')
        if int(r['stationary_only']):
            exceptions.append(r)
    counts=Counter((r['n'],r['method']) for r in exceptions)
    print('matched route plans:',len(overlaps),'affected plans:',len(exceptions),
          'affected order occurrences:',sum(int(r['stationary_only']) for r in exceptions),
          'affected cases:',len({(r['n'],r['i']) for r in exceptions}),counts)
    table(folder/'stationary_only.csv',exceptions)


if __name__=='__main__':
    reconcile(HERE/sys.argv[1])

