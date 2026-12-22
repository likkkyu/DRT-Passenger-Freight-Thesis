"""Recompute the three service contrasts directly from archived counts."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'grid_formal_20261123/analysis/instance_results.csv'
with SOURCE.open(encoding='utf-8-sig') as handle:
    rows = list(csv.DictReader(handle))
with (HERE / 'paired_contrasts.csv').open(encoding='utf-8-sig') as handle:
    results = [r for r in csv.DictReader(handle) if r['primary_family']=='True']
seeds = json.loads((HERE.parent / 'grid_formal_20261123/protocol.json').read_text())['instance_seeds']
pairs = {'cap_6_to_9':((60,6),(60,9)), 'cap_9_to_12':((60,9),(60,12)),
         'ratio_30_to_90':((30,9),(90,9))}
checks = []
indices = np.random.default_rng(20261202).integers(0,32,size=(100000,32),dtype=np.int32)
for result in results:
    before,after = pairs[result['contrast']]
    difference = []
    for seed in seeds:
        means = []
        for ratio,cap in [before,after]:
            group = [r for r in rows if int(r['ratio'])==ratio and int(r['cap'])==cap
                     and int(r['instance_seed'])==seed and r['method']=='neural' and r['phase']=='hybrid']
            assert len(group)==3 and len({r['training_seed'] for r in group})==3
            means.append(sum(int(r['served']) for r in group)/3*2)
        difference.append(means[1]-means[0])
    values = np.asarray(difference)
    distribution = values[indices].mean(axis=1)
    expected = [values.mean(),*np.quantile(distribution,[.025,.975,.05/6,1-.05/6])]
    actual = [float(result[k]) for k in ['difference','ci95_low','ci95_high','bonferroni_low','bonferroni_high']]
    assert np.allclose(expected,actual,rtol=0,atol=1e-9),(expected,actual)
    checks.append(dict(contrast=result['contrast'],difference=expected[0],intervals=expected[1:]))
manifest=json.loads((HERE/'analysis_manifest.json').read_text())
for name,digest in manifest['output_sha256'].items():
    assert hashlib.sha256((HERE/name).read_bytes()).hexdigest()==digest,name
out=dict(status='PASS',method='independent count-level paired differences and direct indexed means',
         checks=checks,source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
         inference='post-hoc, conditional on fixed models and archived search runs; correction family limited to three contrasts')
(HERE/'INDEPENDENT_REVIEW.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,ensure_ascii=False,indent=2))
