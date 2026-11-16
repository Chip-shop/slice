#!/usr/bin/env python3
"""Append new boundary measurements in a new snapshot; preserve every old snapshot."""
from pathlib import Path
from datetime import datetime,timezone
import csv
import fcntl
import hashlib
import json
import shutil
import subprocess
from annotate_findings import annotate

ROOT=Path(__file__).resolve().parent
REPO=Path('/home/leiqi/Veval-results')
OLD=REPO/'benchmark/ai-hardware-sizing/gala2-20261114-171926'
DATA=REPO/'benchmark/ai-hardware-sizing'


def read(p):
    with p.open() as f:return list(csv.DictReader(f))


def write(p,rows):
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


new=read(ROOT/'results.csv')
for r in new:
    out=ROOT/'runs'/r['run']
    m=json.load(open(out/'manifest.json'))
    r['notes']='Verified benchmark RVV integer subset, VLEN_128, no FP; same AIG sizing flow as old VME sample, different and explicitly named boundary.'
    boundary=dict(top=m['top'],source_rtl_modified=False,
                  backend_has_parameter_overrides_in_parent=False,
                  parent_trap_valid_rvs2rvv_tied_zero=True,
                  source_reference='hdl/verilog/rvv/design/RvvCore.sv:230-240,276')
    if m['top']=='rvv_backend':
        r['boundary']+=' Standalone top-level inputs remain ports, including trap_valid_rvs2rvv; RvvCore ties that signal to zero. No parent tie-offs were added to this standalone measurement.'
        boundary['parent_tie_offs_applied_to_measurement']=False
    else:
        r['boundary']+=' Upstream RvvCore parent connections and tie-offs are included as written.'
        boundary['parent_tie_offs_applied_to_measurement']=True
    (out/'boundary-observations.json').write_text(json.dumps(boundary,indent=2)+'\n')
    r['source_commit_date']='2026-04-23'
    count=out/'hierarchy-count.json'
    if count.exists():
        h=json.load(open(count))
        r.update(module_instances_including_root=h['module_instances_including_root'],
                 module_instances_excluding_root=h['module_instances_excluding_root'],
                 module_count_method=h['method'])
    else:
        r.update(module_instances_including_root='',module_instances_excluding_root='',
                 module_count_method='pending or separate hierarchy observation failed; see evidence')
    r['task_commit']=m['task_commit']
    findings=annotate(out)
    if findings is not None:
        r['structural_check_notes']=findings['explanation']

with Path('/home/leiqi/plena-experiment/results-publish.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    assert subprocess.check_output(['git','branch','--show-current'],cwd=REPO,text=True).strip()=='plena-scaling-results'
    assert not subprocess.check_output(['git','diff','--cached','--name-only'],cwd=REPO,text=True).strip()
    remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/plena-scaling-results'],cwd=REPO,text=True).split()[0]
    subprocess.run(['git','fetch','origin',remote],cwd=REPO,check=True)
    subprocess.run(['git','merge','--ff-only',remote],cwd=REPO,check=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    dest=DATA/('gala2-rvvcore-'+stamp)
    shutil.copytree(OLD,dest)
    write(dest/'sizes.csv',read(OLD/'sizes.csv')+new)
    write(dest/'results.csv',read(OLD/'results.csv')+new)
    for r in new:
        source=ROOT/'runs'/r['run']
        target=dest/'evidence'/r['run'];target.mkdir(parents=True)
        for p in source.iterdir():
            if p.is_file() and p.name not in ('coarse.v','mapped.v'):
                shutil.copy2(p,target/p.name)
    prep=dest/'preparation/rvvcore-20261116';prep.mkdir(parents=True,exist_ok=True)
    previous=prep/'previous-snapshot-metadata';previous.mkdir()
    for name in ('SNAPSHOT.json','SHA256SUMS'):
        shutil.copy2(OLD/name,previous/name)
    (previous/'README.txt').write_text('These two unchanged files describe the previous snapshot '+OLD.name+'. Their paths and checksums refer to that original snapshot, not this extended snapshot. The current root SHA256SUMS and SNAPSHOT.json describe this new snapshot.\n')
    for name in ('source-validation.json','status.json','pipeline.py','publish.py','collect.py','annotate_findings.py'):
        if (ROOT/name).exists():shutil.copy2(ROOT/name,prep/name)
    task=Path('/home/leiqi/Veval-task-rvvcore-20261116/benchmark/ai-hardware-sizing')
    shutil.copy2(task/'TASK-rvvcore-20261116.md',prep/'TASK-rvvcore-20261116.md')
    shutil.copy2(task/'rvvcore-sources.sha256',prep/'rvvcore-sources.sha256')
    patch=Path('/home/leiqi/Veval-task-rvvcore-20261116/benchmark/coral-npu/rtl/0001-rvv_backend_mul_unit.patch')
    shutil.copy2(patch,prep/patch.name)
    for d in ROOT.glob('frontend-probe*'):
        for p in d.iterdir():
            if p.is_file():
                q=prep/d.name/p.name;q.parent.mkdir(exist_ok=True);shutil.copy2(p,q)
    methods=dest/'METHODS.txt'
    with methods.open('a') as f:
        f.write('\n2026-11-16 benchmark RvvCore follow-up, task 02389bca\n'
                'Append only the two requested Coral boundaries; previous rows/snapshots remain unchanged.\n'
                'Source commit 7b4acab5c574859e715af07923e2cab7565d4270, required existing mul_unit patch, VLEN_128 only, no ZVE32F_ON; all 70 source/header hashes match the supplied craftm list.\n'
                'The exact archived VME driver is reused with only the input file-list path and requested macro changes. All read_slang flags, generic synthesis/mapping, state/logic counting, final CHECK and retention are otherwise identical.\n'
                'The 61 SV files are organized in an include-only compilation unit, with the unmodified addsub file before alu_unit to expose its PIPE_DATA_t declaration. Same source set and bytes, no added hardware. sources.f, compiler-input.f and read_all.sv preserve the exact organization. Frontend probe failures are retained.\n'
                'Gate import retains the old default flattening. Module instances are counted in a separate same-source/frontend elaboration using --keep-hierarchy, then hierarchy -check; proc; stat before flatten. User-module occurrences are recursively expanded, weighted by multiplicity; root-inclusive and root-exclusive counts are both reported. Primitive logic/state cells are not module instances. This observation does not change the gate-count flow.\n'
                'Both new workers share the existing app.slice 1e12-byte cap with ongoing Coral verification; swap zero, one new sizing job at a time, no interruption of existing work. Times are diagnostic.\n')
        f.write('The RvvCore hierarchy observation reports 1,305 module instances including the root (1,304 excluding it), compared with the paper\'s old 1,479. These are the measured values under the documented frontend and counting method; no result was adjusted to match the paper.\n'
                'The rvv_backend measurement is a standalone top: its input ports remain ports. In the unmodified RvvCore parent, trap_valid_rvs2rvv is tied to zero; the standalone run does not add that parent tie-off. The boundary observations are included with each new run.\n'
                'Final structural CHECK findings are described separately in each new evidence/structural-check-details.json and the report. Complete AIG mapping does not mean structural CHECK passed. No RTL fixes or tie-offs were applied.\n')
    report=dest/'RVVCORE-REPORT.txt'
    lines=['Coral verification-benchmark size follow-up, gala2\n']
    for r in new:
        lines.append(json.dumps({k:r.get(k) for k in ['design','run','status','and2','inverters','flipflop_bits','latch_bits','memory_bits','module_instances_including_root','module_instances_excluding_root','structural_check_passed','structural_check_problems','structural_check_notes','complete_logic_mapping','peak_cgroup_bytes','wall_s']},ensure_ascii=False)+'\n')
    report.write_text(''.join(lines))
    app=Path('/sys/fs/cgroup/user.slice/user-1038.slice/user@1038.service/app.slice')
    snapshot=dict(utc=datetime.now(timezone.utc).isoformat(),branch='plena-scaling-results',
                  task_commit='02389bca2ad09723368c4d81d9e8b8e28d345e95',
                  previous_snapshot=OLD.name,previous_campaign_records_preserved=True,
                  source_data_root=str(ROOT),new_runs=[{k:r.get(k) for k in ('design','run','status','and2','structural_check_problems')} for r in new],
                  new_boundaries_not_new_design_families=True,
                  total_results_rows=len(read(dest/'results.csv')),
                  results_csv_sha256=sha(dest/'results.csv'),sizes_csv_sha256=sha(dest/'sizes.csv'),
                  source_new_results_csv_sha256=sha(ROOT/'results.csv'),
                  shared_experiment_slice={n:(app/n).read_text().strip() for n in ('memory.current','memory.max','memory.swap.max')},
                  existing_formal_jobs_interrupted=False,
                  legacy_campaign_metadata_scope='Other unchanged campaign metadata and REPORT.txt describe the earlier 14-family campaign; RVVCORE-REPORT.txt describes this follow-up.')
    (dest/'SNAPSHOT.json').write_text(json.dumps(snapshot,indent=2)+'\n')
    latest=DATA/'LATEST.txt'
    latest.write_text('Latest data snapshot: '+dest.name+'/\n'
                      'New follow-up: Coral NPU RvvCore and standalone rvv_backend at upstream 7b4acab5, VLEN_128 integer subset.\n'
                      'Earlier 14-family campaign rows are preserved; these are two additional boundaries of the Coral family, not two new design families.\n'
                      'Main metric: AIG AND2; storage and structural findings are separate. See RVVCORE-REPORT.txt and evidence/.\n')
    # Re-read and compare old rows after extending the schema: never rewrite old values.
    for filename in ('sizes.csv','results.csv'):
        before=read(OLD/filename);after=read(dest/filename)
        assert all(all(a[k]==v for k,v in b.items()) for b,a in zip(before,after))
    manifest=dest/'RVVCORE-SHA256SUMS'
    files=sorted([p for p in (dest/'preparation/rvvcore-20261116').rglob('*') if p.is_file()]+
                 [p for r in new for p in (dest/'evidence'/r['run']).rglob('*') if p.is_file()])
    manifest.write_text(''.join(sha(p)+'  '+str(p.relative_to(dest))+'\n' for p in files))
    # Regenerate the checksum inventory for this new snapshot, retaining the old
    # inventory only as explicitly scoped previous-snapshot evidence above.
    checksum=dest/'SHA256SUMS'
    all_files=sorted(p for p in dest.rglob('*') if p.is_file() and p!=checksum)
    checksum.write_text(''.join(sha(p)+'  '+str(p.relative_to(dest))+'\n' for p in all_files))
    expected={name:digest for digest,name in (line.split('  ',1) for line in checksum.read_text().splitlines())}
    for p in all_files:
        assert sha(p)==expected[str(p.relative_to(dest))]
    rel=[str(dest.relative_to(REPO)),str(latest.relative_to(REPO))]
    subprocess.run(['git','add','-f','--',*rel],cwd=REPO,check=True)
    staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=REPO,text=True).splitlines()
    assert staged and all(any(x==p or x.startswith(p+'/') for p in rel) for x in staged)
    subprocess.run(['git','-c','user.name=Codex','-c','user.email=codex@openai.com','commit','--quiet',
                    '-m','Record verification-benchmark RvvCore AIG sizing follow-up'],cwd=REPO,check=True)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
    subprocess.run(['git','push','origin','HEAD:plena-scaling-results'],cwd=REPO,check=True)
    actual=subprocess.check_output(['git','ls-remote','origin','refs/heads/plena-scaling-results'],cwd=REPO,text=True).split()[0]
    assert actual==commit
    receipt=dict(status='pushed',commit=commit,snapshot=str(dest.relative_to(REPO)),remote_verified=True)
    (ROOT/'publication.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt),flush=True)
