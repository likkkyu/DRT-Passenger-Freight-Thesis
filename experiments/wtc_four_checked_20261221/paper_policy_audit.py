"""Recompute WTC Table 4 decisions from saved actions only.

Run from the project root with --out NEW_DIRECTORY. Add --drl-dir RAW
to check all 260 new DRL records and substitute them for the archived DRL
actions in the N100/N200 decision replay. No mixed-source runtime estimates.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1] / 'wtc_four_20261221'
sys.path.insert(0, str(BASE))
import protocol as p

PAPER = p.ROOT / 'wtc2027_zh/版本A_客运全覆盖与按需补排_20261221/核验/calc'
ARMS = ('TW', 'NN', 'DRL')
TARGETS = (98, 99, 100)
ARCHIVE = 'archive'
RERUN = 'archived_rules_with_rerun_drl'


def expect(value, target, where):
    if isinstance(target, float):
        if math.isclose(float(value), target, rel_tol=1e-10, abs_tol=1e-8):
            return
    elif value == target:
        return
    raise ValueError(f'{where}: got {value!r}, expected {target!r}')


def write_csv(path, rows):
    with path.open('x', encoding='utf-8-sig', newline='') as dest:
        writer = csv.DictWriter(dest, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def csv_index(filename, keys):
    result = {}
    with (PAPER / filename).open(encoding='utf-8-sig', newline='') as stream:
        for record in csv.DictReader(stream):
            key = tuple(int(record[k]) if k in ('n', 'i', 'h') else record[k] for k in keys)
            if key in result:
                raise ValueError(f'{filename}: duplicate {key}')
            result[key] = record
    return result


def archived(n, data, profile, inputs):
    path = p.TIMING / f'times{n}.jsonl'
    index = p.read(p.DATA / 'index.json')
    expect(p.sha(path), index['history']['archive'][str(n)], path)
    inputs[str(path.relative_to(p.ROOT))] = p.sha(path)
    groups = [{} for _ in data]
    for record in map(json.loads, path.read_text(encoding='utf-8').splitlines()):
        i, name = record['i'], record['arm']
        if not 0 <= i < len(data) or name not in ARMS or name in groups[i]:
            raise ValueError(f'{path}: invalid or duplicate i={i}, arm={name}')
        row = data[i]
        key = (n, i, name)
        expect((record['n'], record['scenario'], record['status']), (n, row['scenario'], 'ok'), key)
        actions, calls = record['actions'], record['cumulative']
        expect((len(calls), sorted(calls), calls[-1]), (len(actions), calls, record['calls']), key)
        audit = p.replay(row['sample'], actions, n, profile)
        expect(record['audit'], audit, key)
        if name == 'DRL':
            ref = row['reference']
            expect((audit['plan_sha'], audit['total'], record['calls']),
                   (ref['plan_sha'], ref['total'], ref['calls']), key)
        groups[i][name] = record
    for i, group in enumerate(groups):
        expect(set(group), set(ARMS), (n, i))
    return groups


def check_rerun(path, row, old, profile, manifest):
    rec = p.read(path)
    audit = p.validate(rec, row, 'DRL', 0, profile, manifest)
    check = dict(n=row['n'], i=row['i'], scenario=row['scenario'], file_sha=p.sha(path),
                 archived_plan=old['audit']['plan_sha'], rerun_plan=audit['plan_sha'],
                 actions_match=rec['actions'] == old['actions'],
                 calls_match=rec['stats']['calls'] == old['calls'],
                 audit_match=old['audit'] == audit, crosscheck_error=rec.get('crosscheck_error', ''))
    return rec, check


def passed(audit, threshold):
    # Use integer counts. Rounding a displayed service percentage can change this decision.
    return audit['passenger'] * 100 >= threshold * audit['pn']


def choose(group, threshold, names):
    def rank(name):
        audit = group[name]['audit']
        ok = passed(audit, threshold)
        return (not ok, 0 if ok else -audit['passenger'], -audit['ontime_cargo'],
                audit['trips'], audit['km'], ARMS.index(name))
    return min(names, key=rank)


def count_before_limit(record, row, n, profile):
    # Only complete, returned trips count. Mark the residual orders unserved.
    end = max((j + 1 for j, (a, c) in enumerate(zip(record['actions'], record['cumulative']))
               if a == 0 and c <= 200*n), default=0)
    prefix = record['actions'][:end]
    residual = n - sum(n < a <= 2*n+1 for a in prefix)
    audit = p.replay(row['sample'], prefix + [2*n+1]*residual, n, profile)
    return audit['passenger'], audit['trips']


def decision(group, n, i, h, source, references, limited):
    base = choose(group, h, ARMS[:2])
    a = group[base]['audit']
    trigger = not passed(a, h)
    path = ARMS if trigger else ARMS[:2]
    chosen = choose(group, h, path)
    b = group[chosen]['audit']
    drl = group['DRL']['audit']
    expect(passed(b, h), passed(a, h) or passed(drl, h), (n, i, h))
    result = dict(source=source, n=n, i=i, h=h, scenario=group['DRL']['scenario'], pn=a['pn'],
                  TW_pass=passed(group['TW']['audit'], h), NN_pass=passed(group['NN']['audit'], h),
                  DRL_pass=passed(drl, h), rule_choice=base, rule_pass=passed(a, h),
                  triggered=trigger, selected=chosen, policy_pass=passed(b, h),
                  rescued=trigger and passed(b, h), delta_passengers=b['passenger']-a['passenger'],
                  delta_cargo=b['cargo']-a['cargo'], delta_otf=b['ontime_cargo']-a['ontime_cargo'],
                  delta_trips=b['trips']-a['trips'], delta_km=b['km']-a['km'],
                  serial_estimate_s='', archived_cap_rescued='')
    if source == ARCHIVE:
        for policy, name, names in [('A', base, ARMS[:2]), ('B', chosen, path)]:
            key = n, h, i, policy
            ref = references[key]
            s = group[name]['audit']
            fields = dict(scenario=result['scenario'], selected=name, path='>'.join(names),
                          pn=s['pn'], pass100=100*int(passed(s, h)), passengers=s['passenger'],
                          cargo=s['cargo'], otf=s['ontime_cargo'], trips=s['trips'], km=s['km'],
                          totalpct=100*s['total']/n, paxpct=100*s['passenger']/s['pn'],
                          calls=sum(group[m]['calls'] for m in names),
                          seconds=math.fsum(group[m]['seconds'] for m in names))
            for k, value in fields.items():
                expect(ref[k] if isinstance(value, str) else float(ref[k]), value, (*key, k))
        result['serial_estimate_s'] = fields['seconds']
        if h == 100:
            result['archived_cap_rescued'] = trigger and limited == a['pn']
    return result


def summarize(rows, reference):
    first = rows[0]
    source, n, h = (first[k] for k in ('source', 'n', 'h'))
    def total(k):
        return sum(r[k] for r in rows)
    hits = total('triggered')
    rescued = total('rescued')
    info = dict(source=source, n=n, h=h, cases=len(rows), TW_pass=total('TW_pass'),
                NN_pass=total('NN_pass'), DRL_pass=total('DRL_pass'), rule_pass=total('rule_pass'),
                policy_pass=total('policy_pass'), triggered=hits, rescued=rescued,
                success_pct=100*rescued/hits if hits else '', selected_drl=sum(r['selected']=='DRL' for r in rows),
                archived_cap_rescued='', archived_cap_success_pct='', serial_estimate_s='')
    for k in ('delta_passengers', 'delta_cargo', 'delta_otf', 'delta_trips', 'delta_km'):
        info[k + '_per_case'] = total(k)/len(rows)
    if source == ARCHIVE:
        if h == 100:
            info['archived_cap_rescued'] = total('archived_cap_rescued')
            info['archived_cap_success_pct'] = 100*info['archived_cap_rescued']/hits
        info['serial_estimate_s'] = total('serial_estimate_s')/len(rows)
        a, b = (reference[n,h,code] for code in 'AB')
        expect(float(a['pass100']), info['rule_pass']*100/len(rows), (n,h,'A'))
        expect(float(b['pass100']), info['policy_pass']*100/len(rows), (n,h,'B'))
        expect(float(b['seconds']), info['serial_estimate_s'], (n,h,'serial'))
        for metric in ('passengers','cargo','otf','trips','km'):
            expect(float(b[metric])-float(a[metric]),info[f'delta_{metric}_per_case'],(n,h,metric))
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--drl-dir', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error('Use a new output path to preserve earlier audits.')
    if args.drl_dir:
        paths = {(n,i):args.drl_dir/str(n)/f'{i:03d}.json' for n in p.SIZES for i in range(p.ORIGINAL[n])}
        missing = [str(file) for file in paths.values() if not file.is_file()]
        if missing:
            parser.error(f'Incomplete DRL cohort: missing {len(missing)}/{len(paths)}. First missing: {missing[0]}')
    manifest = p.verify_inputs()
    references = csv_index('cases.csv', ('n', 'h', 'i', 'policy'))
    summary = csv_index('summary.csv', ('n', 'h', 'policy'))
    cap_reference = csv_index('replay.csv', ('n', 'i'))
    inputs = {str((PAPER/k).relative_to(p.ROOT)):p.sha(PAPER/k) for k in ('cases.csv', 'summary.csv', 'replay.csv')}
    details, summaries, checks = [], [], []
    differences = 0
    for n in p.SIZES:
        data = p.dataset(n)[:p.ORIGINAL[n]]
        profile = p.config(n)['profile']
        groups = archived(n, data, profile, inputs)
        reruns = []
        limited = []
        for i, group in enumerate(groups):
            if args.drl_dir:
                fresh, status = check_rerun(paths[n,i], data[i], group['DRL'], profile, manifest)
                checks.append(status)
                reruns.append(dict(group, DRL=fresh))
            if n in (100,200):
                count, trips = count_before_limit(group['DRL'], data[i], n, profile)
                ref = cap_reference[n,i]
                expect((data[i]['scenario'], count, trips), (ref['scenario'],int(ref['p_cap']),int(ref['returned_cap'])),(n,i))
                limited.append(count)
        if n not in (100,200):
            continue
        for h in TARGETS:
            baseline = [decision(g,n,i,h,ARCHIVE,references,limited[i]) for i,g in enumerate(groups)]
            details.extend(baseline)
            summaries.append(summarize(baseline, summary))
            if reruns:
                hybrid = [decision(g,n,i,h,RERUN,references,None) for i,g in enumerate(reruns)]
                details.extend(hybrid)
                summaries.append(summarize(hybrid, summary))
                for a,b in zip(baseline, hybrid):
                    if any(a[k]!=b[k] for k in a if k not in ('source','archived_cap_rescued','serial_estimate_s')):
                        differences += 1
    errors = sum(not (r['actions_match'] and r['calls_match'] and r['audit_match']) or
                 bool(r['crosscheck_error']) for r in checks)
    result = dict(status='review' if errors or differences else 'ok', inputs=inputs, manifest=manifest,
                  script_sha256=p.sha(Path(__file__)), archived_plans=sum(p.ORIGINAL.values())*3,
                  rerun_plans=len(checks), rerun_errors=errors, policy_differences=differences,
                  note='仅复核存档动作。archive 使用原三法。archived_rules_with_rerun_drl 只替换 DRL，'
                       '不合并新旧计时。200N 限次只对原轨迹复算。未触发时成功率留空。')
    args.out.mkdir(parents=True)
    write_csv(args.out/'decisions.csv', details)
    write_csv(args.out/'summary.csv', summaries)
    if checks:
        write_csv(args.out/'drl_checks.csv', checks)
    p.write(args.out/'status.json', result)
    for s in summaries:
        print(s['source'], s['n'], s['h'], s['rule_pass'], '->', s['policy_pass'],
              'rescued', s['rescued'], '/', s['triggered'], 'capped', s['archived_cap_rescued'])
    if errors or differences:
        raise SystemExit(f'Inspect {args.out}: {errors} DRL discrepancies and {differences} decision discrepancies.')


if __name__ == '__main__':
    main()
