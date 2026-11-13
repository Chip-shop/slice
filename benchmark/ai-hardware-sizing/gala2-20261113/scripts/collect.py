#!/usr/bin/env python3
"""Collect all attempts, retaining failed attempts and exact measurement boundaries."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDS = ['design', 'run', 'status', 'commit', 'snapshot_year', 'paper_year', 'reported_code_year',
          'top', 'boundary', 'config', 'and2', 'inverters', 'flipflop_bits', 'latch_bits', 'memory_bits',
          'complete_logic_mapping', 'residual_cells', 'coarse_netlist_bytes', 'mapped_netlist_bytes',
          'frontend', 'structural_check_problems', 'mapping_completed', 'final_check_completed',
          'size_status', 'metadata_cells', 'raw_residual_cells', 'peak_cgroup_bytes',
          'wall_s', 'peak_rss_kib', 'raw_netlists_deleted', 'failure_detail']


def collect():
    rows = []
    for p in sorted((ROOT / 'runs').glob('*')):
        if not (p / 'manifest.json').exists():
            continue
        m = json.loads((p / 'manifest.json').read_text())
        s = json.loads((p / 'status.json').read_text()) if (p / 'status.json').exists() else {'status': 'prepared'}
        r = json.loads((p / 'result.json').read_text()) if (p / 'result.json').exists() else {}
        partial = not r and (p / 'partial-result.json').exists()
        if partial:
            r = json.loads((p / 'partial-result.json').read_text())
        row = dict(design=m['design'], run=p.name, status=s['status'], commit=m['commit'],
                   snapshot_year=m['measurement_snapshot_year'], paper_year=m.get('paper_year_from_inventory', m.get('paper_year')),
                   reported_code_year=m.get('reported_code_year_from_inventory', m.get('initial_release_commit_year')),
                   top=m['top'], boundary=m['boundary'], config=json.dumps(m.get('config'), ensure_ascii=False),
                   wall_s=r.get('wall_s', s.get('wall_s')), raw_netlists_deleted=(p / 'cleanup.json').exists())
        for k in ('and2', 'inverters', 'flipflop_bits', 'latch_bits', 'memory_bits', 'complete_logic_mapping'):
            row[k] = r.get(k)
        row['frontend'] = r.get('frontend', m.get('frontend', 'slang'))
        row['structural_check_problems'] = r.get('structural_check_problems')
        if row['structural_check_problems'] is None and (p / 'validation.json').exists():
            row['structural_check_problems'] = json.loads((p / 'validation.json').read_text()).get('structural_check_problems')
        if r:
            raw = r['residual_cells']
            metadata = {k:v for k,v in raw.items() if k == '$scopeinfo'}
            residual = {k:v for k,v in raw.items() if k != '$scopeinfo'}
            row['metadata_cells'] = json.dumps(metadata)
            row['raw_residual_cells'] = json.dumps(raw)
            row['residual_cells'] = json.dumps(residual)
            row['complete_logic_mapping'] = not residual
            row['mapping_completed'] = True
            row['final_check_completed'] = not partial
            row['size_status'] = 'check_incomplete_oom' if partial else 'partial_logic_mapping' if residual else 'structural_issues' if row['structural_check_problems'] else 'complete' if row['structural_check_problems'] == 0 else 'check_unknown'
            row['coarse_netlist_bytes'] = r['netlist_files']['coarse.v']['bytes']
            row['mapped_netlist_bytes'] = r['netlist_files']['mapped.v']['bytes']
        if (p / 'systemd-final.json').exists():
            sj = json.loads((p / 'systemd-final.json').read_text())
            row['peak_cgroup_bytes'] = sj.get('peak_sample_bytes')
        if (p / 'resources.json').exists():
            resources = json.loads((p / 'resources.json').read_text())
            row['peak_cgroup_bytes'] = resources.get('memory.peak', row.get('peak_cgroup_bytes'))
        if (p / 'time.txt').exists():
            for line in (p / 'time.txt').read_text().splitlines():
                if 'Maximum resident set size (kbytes):' in line:
                    row['peak_rss_kib'] = int(line.rsplit(':', 1)[1])
        if s['status'] == 'failed' and (p / 'stdout.log').exists():
            with (p / 'stdout.log').open('rb') as f:
                f.seek(max(0, (p / 'stdout.log').stat().st_size - 10000))
                lines = f.read().decode(errors='replace').splitlines()
            row['failure_detail'] = ' | '.join(line for line in lines if 'error:' in line.lower() or 'exception:' in line.lower())[-1500:]
        rows.append(row)
    tmp = ROOT / 'results.csv.tmp'
    with tmp.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(ROOT / 'results.csv')
    print('Results:', len(rows), 'attempts;', sum(r['status'] == 'finished' for r in rows), 'finished')


if __name__ == '__main__':
    collect()
