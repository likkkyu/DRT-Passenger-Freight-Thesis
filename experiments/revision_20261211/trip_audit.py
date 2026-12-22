"""Account for trip overruns at the start of the final return leg."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys
import numpy as np

folder = Path(__file__).resolve().parent
source = folder.parents[1] / 'thesis_research_20261107'
sys.path.insert(0, str(source))
from audit_dynamic_events import TIME_TOL, EPS
from run_dynamic_stochastic_epoch import C, PROFILE, ThresholdEngine, fingerprints

samples, _ = fingerprints(source / 'dynamic_stochastic_epoch_formal_20261128/cases.pt')
summary = {}
paired = []
for arm in ['D1-SP', 'D2-SP']:
    counts = Counter()
    per_run = []
    rides = []
    extremes = []
    excess = []
    for i, sample in enumerate(samples):
        engine = ThresholdEngine(sample, C, PROFILE, 4, vehicles=9)
        for j in range(30):
            before = counts.copy()
            d = json.loads((folder / f'scenario_{i}_{j}.json').read_text())
            row = d['results'][arm]
            groups = defaultdict(list)
            for event in row['log']:
                if 'trip' in event and event['event'] in {'trip_start','accept','leg_start','service','return_leg_start','return'}:
                    groups[event['trip']].append(event)
            assert len(groups) == row['trips']
            for trip, events in groups.items():
                def only(kind):
                    value, = [e for e in events if e['event'] == kind]
                    return value
                start = only('trip_start')['time']
                end = only('return')['time']
                leg = only('return_leg_start')
                assert abs(end - leg['time'] - leg['actual_travel']) < EPS
                duration = end - start
                long = duration > 180 + TIME_TOL
                predicted = leg['time'] + leg['nominal_travel'] - start > 180 + TIME_TOL
                counts['trips'] += 1
                counts['late_return'] += end > 360 + TIME_TOL
                counts['overrun'] += long
                counts['anticipated'] += predicted and long
                counts['recovered'] += predicted and not long
                counts['last_leg'] += long and not predicted
                if long:
                    excess.append(duration - 180)
                services = {e['node']:e for e in events if e['event']=='service'}
                accepted = {e['order'] for e in events if e['event']=='accept'}
                assert set(services) == accepted | {v+50 for v in accepted}
                for n in accepted:
                    pick, drop = services[n], services[n+50]
                    closed = drop['finish'] <= 360 + EPS
                    counts['accepted'] += 1
                    counts['closed'] += closed
                    window_ok = (pick['start'] <= (float(sample['time_windows'][n-1,1])-10)*60 + TIME_TOL
                                 and drop['arrival'] <= (float(sample['time_windows'][n+49,1])-10)*60 + TIME_TOL)
                    if d['types'][n-1] == 1:
                        ride = drop['start'] - pick['finish']
                        limit = min(70, engine.distance[n][n+50]*60/engine.c['VEHICLE_SPEED'] + 30)
                        rides.append(ride)
                        extremes.append((ride-limit, i, j, trip, n, ride, limit))
                        counts['ride_fail'] += ride > limit + TIME_TOL
                        counts['joint'] += closed and window_ok and ride <= limit + TIME_TOL
                    else:
                        counts['freight_closed'] += closed
                        counts['freight_ok'] += closed and window_ok
                        counts['joint'] += closed and window_ok
                        if d['rel'][str(n)] > EPS and closed:
                            counts['dynamic_freight'] += 1
                            counts['dynamic_freight_ok'] += window_ok
            per_run.append([counts[key]-before[key] for key in (
                'freight_closed','freight_ok','dynamic_freight','dynamic_freight_ok')])
    paired.append(np.array(per_run).reshape(16,30,4))
    summary[arm] = dict(counts=counts, ride_quantiles=np.percentile(rides,[50,95,100]).tolist(),
                        overrun_quantiles=np.percentile(excess,[50,95,100]).tolist(),
                        worst_ride=max(extremes))
rng = np.random.default_rng(261211)
cases = rng.integers(16, size=(10000,16,1))
copies = rng.integers(30, size=(10000,16,30))
diff = paired[1] - paired[0]
summary['freight_change'] = dict(mean=diff.mean((0,1)).tolist(),
    interval=np.percentile(diff[cases,copies].mean((1,2)),[2.5,97.5],axis=0).tolist())
print(json.dumps(summary,indent=2))
(folder / 'trip_audit.json').write_text(json.dumps(summary,indent=2))
