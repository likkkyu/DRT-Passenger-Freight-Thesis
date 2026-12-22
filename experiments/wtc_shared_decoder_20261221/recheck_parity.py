"""Compare the network and permutation-decoder path using identical logits."""
import csv
import sys
from pathlib import Path
from experiment import ROOT,CAL,read,config,setup,inputs,pilot
from formal_report import csv_file

def main(out):
    d,_=inputs()
    paper={int(r['n']):r for r in csv.DictReader(
        (ROOT/'wtc2027_zh/核验_每档200例_20261221/training.csv').open(encoding='utf-8-sig'))}
    checks=[]
    for n in (25,50,100,200):
        cfg=config(n)
        model,profile,kwargs=setup(d,n)
        assert cfg['model']['sha256']==paper[n]['sha256'] and cfg['model']['path']==paper[n]['model']
        for row in read(CAL/f'data_{n}.json')[:2]:
            with d.torch.no_grad():
                result=pilot.warm_check(d,model,row,kwargs,profile)
            result.update(n=n,i=row['i'],scenario=row['scenario'],model_sha=cfg['model']['sha256'])
            checks.append(result)
            print('parity',n,row['i'],result['actions'],result['calls'],flush=True)
        csv_file(out,checks)

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
