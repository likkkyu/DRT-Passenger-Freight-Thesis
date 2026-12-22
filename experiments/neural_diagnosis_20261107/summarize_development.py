"""All-candidate descriptive development summary; no held-out or p-value claims."""
import csv, hashlib, json, statistics
from collections import defaultdict
from pathlib import Path

P = Path(__file__).resolve().parent
ROOT = P.parents[1]


def main():
    groups = defaultdict(list)
    sources = {}
    def read(file):
        sources[str(file.relative_to(ROOT))] = hashlib.sha256(file.read_bytes()).hexdigest()
        return json.loads(file.read_text())
    for block, suffix in [('development', 'dev4'), ('followup', 'followup4')]:
        for variant in ['fast_native', 'fast_service']:
            directory = P / f'{variant}_{suffix}_v1'
            assert read(directory / 'report.json')['status'] == 'completed'
            for file in sorted(directory.glob('*_*.json')):
                data = read(file)
                for r in data['rows']:
                    assert not r['audit']['violations'] and not r['audit']['unfulfilled']
                    groups[(variant, data['model']['policy'], 'none')].append(dict(
                        block=block, instance=r['instance'], seed=data['model']['seed'],
                        completed=r['audit']['completed'], J=r['objective'], seconds=r['inference_seconds']))
        folder = 'matched_postprocess_dev4_v1' if block == 'development' else 'matched_postprocess_followup4_v1'
        d = read(P / folder / 'report.json')
        assert d['status'] == 'passed' and len(d['rows']) == 52
        for r in d['rows']:
            s = r['start']
            for stage in ['repair', 'short_LNS']:
                a = r[stage]
                assert not a['audit']['violations'] and not a['audit']['unfulfilled']
                groups[(s['method'], s['policy'], stage)].append(dict(
                    block=block, instance=s['instance'], seed=s['seed'],
                    completed=a['audit']['completed'], J=a['cost']['objective'],
                    seconds=a['phase_sum_seconds']))
            if s['method'] == 'strict_insertion':
                groups[('strict_insertion', None, 'none')].append(dict(
                    block=block, instance=s['instance'], seed=None,
                    completed=r['initial_cost']['completed'], J=r['initial_cost']['objective'],
                    seconds=s['initial_seconds']))
    rows = []
    for (method, policy, postprocess), values in groups.items():
        seeds = sorted({r['seed'] for r in values if r['seed'] is not None})
        per_seed = []
        for seed in seeds:
            v = [r for r in values if r['seed'] == seed]
            assert len(v) == 8
            per_seed.append(dict(seed=seed, service_percent=statistics.mean(r['completed'] for r in v)*2,
                                 mean_J=statistics.mean(r['J'] for r in v)))
        rows.append(dict(method=method, policy=policy, postprocess=postprocess,
                         plans=len(values), unique_instances=8, training_seeds=len(seeds),
                         service_percent=statistics.mean(r['completed'] for r in values)*2,
                         mean_J=statistics.mean(r['J'] for r in values),
                         mean_seconds=statistics.mean(r['seconds'] for r in values),
                         time_definition='measured algorithm' if postprocess == 'none' else 'phase sums, NOT integrated latency',
                         per_seed=per_seed, observations=values))
    report = dict(status='passed', scope='Two fixed OLD development blocks, eight N50 instances, six unchanged checkpoints. Descriptive method development, not independent confirmation.',
                  training_replication='Three checkpoint seeds per neural arm, shared eight instances. No p-values, no pseudo-replication.',
                  wall_clock_search='0.5-second LNS is time-bounded and may vary by host/load; do not claim deterministic repeated results.',
                  rows=rows, evidence_sha256=sources)
    (P / 'DEVELOPMENT_ANALYSIS.json').write_text(json.dumps(report, indent=2))
    fields = ['method', 'policy', 'postprocess', 'plans', 'unique_instances', 'training_seeds', 'service_percent', 'mean_J', 'mean_seconds', 'time_definition']
    with (P / 'DEVELOPMENT_SUMMARY.csv').open('w') as f:
        writer = csv.DictWriter(f, fieldnames=fields);writer.writeheader()
        writer.writerows({k:r[k] for k in fields} for r in rows)
    for r in rows:
        print(r['method'], r['policy'], r['postprocess'], round(r['service_percent'], 4), round(r['mean_J'], 4), round(r['mean_seconds'], 3))


if __name__ == '__main__':
    main()
