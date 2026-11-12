#!/usr/bin/env python3
"""Use the original manual-local request/spec, changing only design and output paths."""
import argparse, hashlib, json, os, re, shutil, subprocess
from pathlib import Path
from count_gates import wait_memory
from sweep import SIZES,subtree,collect

def references(argument,sizes):
    directory=Path(argument)
    if not directory.is_dir():
        paths={n:Path(argument.format(size=n)).resolve() for n in sizes}
    else:
        found={n:[] for n in sizes}
        for p in directory.rglob('request.json'):
            r=json.loads(p.read_text())
            if r.get('label')!='m_mm__read_orientation' or r.get('prepare_only'):continue
            if Path(r.get('product','')).name!='local_spec.sv':continue
            ns={int(m[1]) for f in r.get('design_files',[]) for m in re.finditer(r'(?:^|/)size(\d+)(?:/|$)',f)}
            if len(ns)==1:
                n=next(iter(ns))
                if n in found:found[n].append(p.resolve())
        for n,ps in found.items():
            if len(ps)!=1:raise ValueError(f'size {n}: need exactly one original request, found {ps}; pass an explicit filename pattern')
        paths={n:ps[0] for n,ps in found.items()}
    for p in paths.values():
        if not p.is_file():raise FileNotFoundError(p)
    return paths

def rewrite_request(original,subtree_file,work):
    modified=json.loads(json.dumps(original))
    modified['design_files']=[str(Path(subtree_file).resolve())]
    modified['work_dir']=str(Path(work).resolve())
    changed={k for k in set(original)|set(modified) if original.get(k)!=modified.get(k)}
    assert changed<= {'design_files','work_dir'}
    return modified,changed

def check(reference,netlist_root,size,out,engine,minimum):
    reference=Path(reference).resolve();original=json.loads(reference.read_text())
    if original.get('prepare_only'):raise ValueError('reference request is prepare-only, not a solve')
    if original.get('label')!='m_mm__read_orientation':raise ValueError('wrong reference property')
    # Preserve the original native/product module identifier; it need not use
    # the raw DUT's escaped type name (the reference can name its wrapper).
    product=Path(original['product'])
    if not product.is_absolute():raise ValueError('reference product must use its original absolute path')
    if product.name!='local_spec.sv':raise ValueError('expected original local_spec.sv')
    spec_hash=hashlib.sha256(product.read_bytes()).hexdigest()
    reference_hash=hashlib.sha256(reference.read_bytes()).hexdigest()
    engine_hash=hashlib.sha256(Path(engine).resolve().read_bytes()).hexdigest()
    sub,meta=subtree(netlist_root,size,out)
    work=Path(out).resolve()/f'size{size}/check';work.mkdir(parents=True,exist_ok=True)
    if (work/'metrics.json').exists():
        cached=json.loads((work/'metrics.json').read_text())
        assert cached['sby_verdict'] in ('proved','proved-by-induction'),'cached check did not prove'
        assert cached['local_spec_sha256']==spec_hash and cached['reference_request_sha256']==reference_hash
        assert cached['engine_sha256']==engine_hash and cached['subtree_sha256']==meta['sha256']
        return
    if (work/'request.json').exists():raise ValueError('incomplete existing check; inspect without overwriting '+str(work))
    modified,changed=rewrite_request(original,sub,work)
    assert modified['product']==original['product']
    (work/'reference-request.json').write_text(json.dumps(original,indent=2)+'\n')
    (work/'request.json').write_text(json.dumps(modified,indent=2)+'\n')
    (work/'request-diff.json').write_text(json.dumps({'reference':str(reference),'changed_fields':sorted(changed),
          'local_spec_sha256':spec_hash,'subtree':meta,'engine_settings_unchanged':True},indent=2)+'\n')
    wait_memory(minimum)
    cmd=['/usr/bin/time','-f','{"wall_s":%e,"maxrss_kb":%M}','-o',str(work/'resources.json'),
         'nice','-n',str(max(0,10-os.getpriority(os.PRIO_PROCESS,0))),str(Path(engine).resolve()),'cell','--request',str(work/'request.json')]
    (work/'command.json').write_text(json.dumps(cmd,indent=2)+'\n')
    with (work/'engine.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
    assert hashlib.sha256(product.read_bytes()).hexdigest()==spec_hash
    receipt=json.loads((work/'cell.json').read_text());verdict=receipt['sby_verdict']
    metrics=json.loads((work/'resources.json').read_text());metrics.update(sby_verdict=verdict,reference=str(reference),local_spec_sha256=spec_hash,
        reference_request_sha256=reference_hash,engine_sha256=engine_hash,subtree_sha256=meta['sha256'])
    (work/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    if verdict not in ('proved','proved-by-induction'):raise ValueError('true-local check did not prove: '+verdict)

def main():
    os.nice(max(0,10-os.getpriority(os.PRIO_PROCESS,0)))
    ap=argparse.ArgumentParser();ap.add_argument('--netlist-root',required=True);ap.add_argument('--requests',required=True,help='original manual-local directory or filename pattern with {size}')
    ap.add_argument('--out',required=True);ap.add_argument('--sizes',nargs='+',type=int,default=SIZES)
    ap.add_argument('--consflow-sby',required=True);ap.add_argument('--min-free-gib',type=float,default=40)
    a=ap.parse_args()
    # Validate all references before starting any check; never guess among repeats.
    refs=references(a.requests,a.sizes)
    for n in a.sizes:
        check(refs[n],a.netlist_root,n,a.out,a.consflow_sby,a.min_free_gib)
        collect(a.out,a.sizes)
        print(f'size {n}: true-local check complete; results.csv updated',flush=True)

if __name__=='__main__':main()
