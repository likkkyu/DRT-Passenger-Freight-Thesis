"""Read-only view of the Dec 22 evidence lock. Run from project root, with -B."""
import csv
import gzip
import json
from pathlib import Path
import sys

D=Path(__file__).resolve().parent
E=D.parent
ROOT=E.parent
PREV=E/'thesis_static_evidence_20261222'
sys.path.insert(0,str(PREV))
from verify import Inputs, F, table, check, digest, sha, Scenario, evaluate, legacy, replay

def rows(file):
    with file.open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


class Archive:
    def __init__(self,folder=PREV/'initial'):
        self.directory=folder
        self.inv=Inputs(folder/'inputs.json')
        self.files={}
        for name in self.inv.lock:
            path=ROOT/name
            if path.parent.parent.name=='raw' and path.parent.name.isdigit() and len(path.stem.split('_'))==3:
                i,m,j=path.stem.split('_')
                key=int(path.parent.name),int(i),m,int(j)
                check(key not in self.files,key)
                self.files[key]=path
        self.complete={(int(r['n']),int(r['i'])):r['scenario'] for r in rows(folder/'cases.csv')}
        self.index=self.inv.read(F/'index.json')

    def scenarios(self,n):
        inp=F/f'n{n}.jsonl.gz'
        self.inv.verify(inp)
        with gzip.open(inp,'rt') as stream:
            for x in map(json.loads,stream):
                i=x['i']
                if (n,i) not in self.complete:
                    continue
                check(self.complete[n,i]==x['scenario']==digest(x['sample']),'changed input',i)
                yield i,x['sample']

    def winner(self,n,i,m='DRL',j=0):
        r=self.inv.read(self.files[n,i,m,j])
        check(r['scenario']==self.complete[n,i] and
              digest(r['best']['actions'])==r['best']['audit']['plan_sha'],'bad record')
        return r['best']

    def config(self,n):
        return self.inv.read(ROOT/self.index['config'][str(n)])


def verify_both(x,n,seq,p):
    a=replay(x,seq,n,p)
    b=evaluate(x,seq,Scenario(n,(n+5)//6))
    for u,v in [('passenger','pax'),('cargo','cargo'),('ontime_cargo','cargo_ontime'),
                ('km','km'),('energy','energy_kwh'),('cargo_late_min','cargo_late_min'),('trips','trips')]:
        check(abs(a[u]-b[v])<1e-6,u)
    check(abs(legacy(b,p)-a['objective'])<1.e-6,'J')
    return a,b


def output(tag):
    d=D/tag
    check(d.parent==D and not d.exists(),'choose empty output name')
    d.mkdir()
    return d

