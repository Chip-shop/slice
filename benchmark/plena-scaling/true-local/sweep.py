#!/usr/bin/env python3
"""Shared inventory/results for the two gala sweeps. No lowering is performed."""
import csv, json
from pathlib import Path
from extract_subtree import extract

SIZES=[8,16,32,64,128,256,512]
TOP='data_flow_control$plena.data_flow_init'
FIELDS=['size','object','AND','NOT','flipflop_bits','memory_bits','check_s','peak_gb',
        'gate_s','gate_peak_gb','extraction_s','check_status','module_count','module_lines','line_count_changed','process_lowering','residual_cells']

def design(root,size):
    p=Path(root).resolve()/f'size{size}/netlist/design.v'
    if not p.is_file():raise FileNotFoundError(p)
    return p

def subtree(root,size,out):
    src=design(root,size);p=Path(out).resolve()/f'size{size}/subtree/design.v';meta=p.with_suffix('.v.json')
    if not p.exists():data=extract(src,TOP,p)
    else:
        data=json.loads(meta.read_text())
        assert data['source']==str(src) and data['top']==TOP
        assert data['source_bytes']==src.stat().st_size and data['source_mtime_ns']==src.stat().st_mtime_ns,'source changed; use a fresh output directory'
    data['expected_module_count']=3
    data['module_count_matches_expected']=data['module_count']==3
    data['expected_module_lines']=5359
    data['line_count_changed']=data['module_lines']!=5359
    meta.write_text(json.dumps(data,indent=2)+'\n')
    if not data['module_count_matches_expected'] or data['line_count_changed']:
        print(f"NOTICE size {size}: modules={data['module_count']}, module_lines={data['module_lines']}",flush=True)
    return p,data

def collect(out,sizes):
    out=Path(out).resolve();rows=[]
    for size in sizes:
        for obj in ('data_flow_init','full_chip'):
            row=dict.fromkeys(FIELDS,'');row.update(size=size,object=obj)
            gate=out/f'size{size}/gates-{obj}/result.json'
            check=out/f'size{size}/check/metrics.json'
            if gate.exists():
                g=json.loads(gate.read_text())
                row.update({k:g[k] for k in ('AND','NOT','flipflop_bits','memory_bits')})
                row.update(gate_s=g['resources']['wall_s'],gate_peak_gb=g['resources']['maxrss_kb']/2**20,
                           process_lowering=g.get('process_lowering','proc'),
                           residual_cells=json.dumps(g['residual_cells'],sort_keys=True))
            if obj=='data_flow_init':
                meta=out/f'size{size}/subtree/design.v.json'
                if meta.exists():
                    m=json.loads(meta.read_text());row.update(module_count=m['module_count'],module_lines=m['module_lines'],extraction_s=m['extraction_s'],line_count_changed=m.get('line_count_changed',m['module_lines']!=5359))
                if check.exists():
                    c=json.loads(check.read_text());row.update(check_s=c['wall_s'],peak_gb=c['maxrss_kb']/2**20,check_status=c['sby_verdict'])
            if gate.exists() or (obj=='data_flow_init' and check.exists()):rows.append(row)
    out.mkdir(parents=True,exist_ok=True)
    with (out/'results.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
    return rows
