#!/usr/bin/env python3
"""Collect every finished run under work/size*/runs into results.csv and sizes.csv.
usage: python3 scripts/collect.py        (run from the bundle root)"""
import csv, glob, json, os, re

kit = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
root = os.environ.get('PLENA_WORKSPACE', kit)
groups = {}
for name in ('properties-decode-all.csv', 'properties.csv'):
    groups.update({(r['spec_top'], r['label']): r['group'] for r in csv.DictReader(open(os.path.join(kit, name)))})
origins = {label: top for top, label in groups}

def stage_name(argv):
    a = [os.path.basename(argv[0])] + argv[1:3]
    if a[0] == 'veval' and len(a) > 1:
        return {'transport': 'lowering', '__check-source': 'source'}.get(a[1], a[1])
    return {'consflow_jobs': 'jobs', 'consflow_engine': 'engine', 'consflow_qualify': 'qualify',
            'consflow_replay': 'replay', 'sby': 'sby-setup'}.get(a[0], a[0])

rows = []
for run in sorted(glob.glob(os.path.join(root, 'work', 'size*', 'runs', '*'))):
    if not os.path.exists(os.path.join(run, 'DONE')):
        continue
    size = int(re.search(r'size(\d+)', run).group(1))
    parts = os.path.basename(run).split('.')
    top, label, strategy = parts[0], parts[1], parts[2]
    engine = parts[3] if len(parts) > 3 else 'kind'
    row = {'size': size, 'group': groups.get((top, label), ''), 'spec_top': top, 'label': label, 'strategy': strategy, 'engine': engine,
           'exit_code': open(os.path.join(run, 'exit_code')).read().strip(),
           'total_wall_s': open(os.path.join(run, 'total_wall_s')).read().strip()}
    cj = os.path.join(run, 'result', 'check.json')
    if os.path.exists(cj):
        c = json.load(open(cj))
        row.update(check_status=c.get('status'), capped=c.get('capped'), reason=c.get('reason') or '',
                   check_s=round(c.get('backend_wall_s') or 0, 1), active_s=round(c.get('active_s') or 0, 1))
        for p in c.get('properties', []):
            if p.get('status') in ('not-selected', 'assume-only'):
                continue
            row['status'] = p.get('status')
            att = p.get('attempts') or []
            if att:
                row['instance'] = att[-1].get('instance', '')
                row['attempts'] = len(att)
                row['engine_verdict'] = att[-1].get('verdict') or ''
                r = att[-1].get('reason')
                row['engine_receipt'] = (r.get('text') if isinstance(r, dict) else str(r or ''))[:160]
    stages = {}
    for d in glob.glob(os.path.join(run, 'result', 'commands', '*')):
        try:
            j = json.load(open(os.path.join(d, 'command.json')))
        except Exception:
            continue
        s = stages.setdefault(stage_name(j['argv']), [0.0, 0])
        s[0] += float(j.get('wall_s') or 0)
        try: s[1] = max(s[1], int(j.get('memory_peak_bytes') or 0))
        except (TypeError, ValueError): pass
    for name in ('source', 'lowering', 'jobs', 'engine'):
        w, m = stages.get(name, (0, 0))
        row[f'{name}_s'] = round(w, 1)
        row[f'{name}_peak_gb'] = round(m / 2**30, 2)
    rows.append(row)

for table in sorted(glob.glob(os.path.join(root, 'work', 'size*', 'checks', '*', 'results.csv'))):
    size = int(re.search(r'size(\d+)', table).group(1))
    run = os.path.dirname(table)
    for check in csv.DictReader(open(table)):
        label = check['source_entry'].rsplit('.', 1)[-1]
        top = origins.get(label, 'plena_scaling_spec')
        strategy, engine = check['selection'], check['method']
        rows.append(dict(size=size, group=groups.get((top, label), ''), spec_top=top,
            label=label, strategy=strategy, engine=engine, status=check['status'],
            engine_verdict=check['verdict'], check_s=check['wall_s'], engine_s=check['engine_s'],
            engine_peak_gb=float(check['peak_bytes'])/2**30 if check['peak_bytes'] else '',
            instance=check['instance'], attempts=1, reason=check['reason'],
            raw_status=check['raw_status'], bundle_key=check['bundle_key'],
            result_scope='local engine answer; source qualification not run', lowering_s=0))

cols = ['size', 'group', 'spec_top', 'label', 'strategy', 'engine', 'status', 'engine_verdict', 'check_s', 'engine_s', 'engine_peak_gb',
        'lowering_s', 'lowering_peak_gb', 'source_s', 'source_peak_gb', 'jobs_s', 'jobs_peak_gb', 'active_s',
        'total_wall_s', 'capped', 'reason', 'check_status', 'instance', 'attempts', 'engine_receipt', 'exit_code',
        'raw_status', 'bundle_key', 'result_scope']
with open(os.path.join(root, 'results.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
print(f'{len(rows)} runs -> results.csv')

sizes = []
for st in sorted(glob.glob(os.path.join(root, 'work', 'size*', 'netlist', 'stats.csv')), key=lambda p: int(re.search(r'size(\d+)', p).group(1))):
    sizes += list(csv.DictReader(open(st)))
if sizes:
    with open(os.path.join(root, 'sizes.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(sizes[0].keys())); w.writeheader(); w.writerows(sizes)
    print(f'{len(sizes)} sizes -> sizes.csv')
for r in rows:
    print(r['size'], r['strategy'], r['engine'], r['label'], 'status', r.get('status'), 'engine', r.get('engine_verdict'), r.get('check_s'), 's; lowering', r.get('lowering_s'), 's')
