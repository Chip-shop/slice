#!/usr/bin/env python3
"""Six serial, solver-free measurements using exactly the existing 512 binaries."""
from datetime import datetime, timezone
from pathlib import Path
import csv
import hashlib
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import time

BASE = Path(__file__).resolve().parent
CONFIG = json.loads((BASE / 'series-config.json').read_text())
CODE = Path(CONFIG['source_worktree'])
KIT = CODE / 'benchmark/plena-scaling'
WORK = Path(CONFIG['workspace'])
APP = Path('/sys/fs/cgroup/user.slice/user-1038.slice/user@1038.service/app.slice')
FULL = Path('/home/leiqi/plena-experiment/full-1115-e6e8ca8')
SIZES = (8, 16, 32, 64, 128, 256)
STATE = dict(status='starting', phase='preflight', started_utc=datetime.now(timezone.utc).isoformat(),
             sizes=list(SIZES), generation_threads=32, memory_cap_bytes=1000000000000,
             timeout_s=None, source_commit=CONFIG['veval_source_commit'], runs={})
if (BASE / 'status.json').exists():
    STATE = json.loads((BASE / 'status.json').read_text())
stopping = False


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temp.replace(path)


def publish_state():
    STATE['updated_utc'] = utc()
    save(BASE / 'status.json', STATE)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def stop(_sig, _frame):
    global stopping
    stopping = True


for sig in (signal.SIGTERM, signal.SIGINT):
    signal.signal(sig, stop)


def own_full_units():
    return list(APP.glob('pfr-plena-*.service')) + list(APP.glob('pfr-coral-*.service'))


def cpu_sample(seconds=5):
    def read():
        v=list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        return sum(v), v[3]+v[4]
    a=read();time.sleep(seconds);b=read()
    return 100*(1-(b[1]-a[1])/max(1,b[0]-a[0]))


def wait_quiet(out, stage):
    STATE.update(status='waiting', phase='waiting-for-quiet-host')
    publish_state()
    while not stopping:
        assert int((APP / 'memory.max').read_text()) == 1000000000000
        busy=cpu_sample()
        active=[p.name for p in own_full_units()]
        probe=dict(utc=utc(), stage=stage, host_cpu_busy_pct=busy, loadavg=os.getloadavg(),
                   active_full_units=active, host_cpu_admission_max_busy_pct=50.0)
        with (out / 'admission.jsonl').open('a') as f:
            f.write(json.dumps(probe)+'\n')
        if not active and busy <= 50.0:
            return probe
        print(utc(), 'waiting for quiet host', probe, flush=True)
        time.sleep(15)
    raise InterruptedError('Stopped while waiting for a quiet host')


def inspect(unit):
    args=['systemctl','--user','show',unit]
    for key in ('MainPID','ActiveState','SubState','Result','ExecMainStatus','ControlGroup','MemoryPeak','CPUUsageNSec'):
        args += ['-p',key]
    return dict(x.split('=',1) for x in subprocess.check_output(args,text=True).splitlines() if '=' in x)


def capture_commands(out, size):
    d=WORK / f'work/size{size}'
    files=list(d.glob('.lower-prepare-*/commands/*/command.json'))
    files+=list((d/'lowered').glob('.generate/commands/*/command.json'))
    for p in files:
        try: j=json.loads(p.read_text())
        except (OSError, ValueError):continue
        target=out/'command-receipts';target.mkdir(exist_ok=True)
        save(target/(p.parent.name+'.json'),j)


def run_stage(out, record, stage):
    size=record['size']
    probe=wait_quiet(out,stage)
    unit=f'plena-lower-series-355d529-n{size}-{stage}-{record["date"]}.service'
    cmd=['systemd-run','--user','--unit='+unit,'--slice=app.slice',
         '-p','Type=exec','-p','RemainAfterExit=yes','-p','MemoryAccounting=yes',
         '-p','MemoryMax=1000000000000','-p','MemorySwapMax=0','-p','OOMPolicy=stop',
         '-p','OOMScoreAdjust=1000','-p','LimitCORE=0','-p','Nice=10','-p','TasksMax=4096',
         '-p','RuntimeMaxSec=infinity','-p','TimeoutStopSec=30s',
         '-p','StandardOutput=append:'+str(out/(stage+'.log')),
         '-p','StandardError=append:'+str(out/(stage+'.log')),
         '/usr/bin/python3',str(BASE/'worker.py'),str(out),stage]
    save(out/(stage+'-systemd-command.json'),cmd)
    subprocess.run(cmd,check=True)
    record['stages'][stage]=dict(unit=unit,status='running',admission=probe)
    STATE.update(status='running',phase=stage,current_size=size)
    publish_state();save(out/'status.json',record)
    while True:
        p=inspect(unit)
        snap=dict(unit=unit,properties=p,status='running',admission=probe)
        cg=p.get('ControlGroup')
        if cg:
            g=Path('/sys/fs/cgroup')/cg.lstrip('/')
            for name in ('memory.current','memory.peak','memory.events','cpu.stat'):
                if (g/name).exists():snap[name]=(g/name).read_text().strip()
        final=out/(stage+'-resources-final.json')
        if final.exists():
            r=json.loads(final.read_text());snap.update(exact_resources=r,wall_s=r['wall_s'],
                                                      peak_cgroup_bytes=int(r['memory.peak']))
        elif p.get('MemoryPeak','').isdigit():
            snap['peak_cgroup_bytes']=int(p['MemoryPeak'])
        if int(p.get('MainPID') or 0)==0:
            snap['status']='finished' if p.get('Result')=='success' and p.get('ExecMainStatus')=='0' else 'failed'
        record['stages'][stage]=snap
        if stage=='lowering':capture_commands(out,size)
        save(out/'status.json',record);publish_state()
        if snap['status']!='running':
            save(out/(stage+'-systemd-final.json'),snap)
            return snap
        if stopping:
            subprocess.run(['systemctl','--user','stop',unit],check=False)
            raise InterruptedError('Measurement stopped by user')
        time.sleep(5)


def setup_case(size):
    for rel,digest in CONFIG['spec_hashes'].items():
        assert sha(KIT/'specs'/rel)==digest,rel
    for name,digest in CONFIG['expected_generation_tools'].items():
        path=Path('/home/leiqi/.local/bin/ltl2tgba') if name=='ltl2tgba' else Path('/home/leiqi/.local/oss-cad-suite/bin/yosys') if name=='yosys' else CODE/'build-gcc12'/name
        assert sha(path)==digest,str(path)
    date=datetime.now(timezone.utc).strftime('%Y%m%d')
    name=f'size{size}-355d529-{date}'
    out=BASE/name;out.mkdir(exist_ok=False)
    d=WORK/f'work/size{size}'
    cfg=dict(CONFIG,size=size,output=str(out),lowered_dir_name='lowered',
             lowering_input_dir_name='lowering-input',date=date,own_heavy_jobs_overlap=False)
    save(out/'experiment.json',cfg)
    old=Path('/home/leiqi/plena-experiment/lowering512-355d529-20261115-r2')
    env=(old/'env.sh').read_text().replace('/var/tmp/plena-lower512-355d529-20261115-leiqi',str(WORK))
    (out/'env.sh').write_text(env)
    prepare=(old/'prepare_lowering_input.py').read_text()
    prepare=prepare.replace("Path(__file__).resolve().parent",f"Path({str(out)!r})")
    prepare=prepare.replace(" / 'work/size512'", " / ('work/size' + str(EXPERIMENT['size']))")
    (out/'prepare_lowering_input.py').write_text(prepare)
    (out/'netlist.sh').write_text(f'#!/usr/bin/env bash\nset -euo pipefail\nsource {out}/env.sh\nexec /usr/bin/time -v -o {out}/netlist.time.txt bash {KIT}/scripts/gen_netlist.sh {size}\n')
    (out/'lowering.sh').write_text(f'#!/usr/bin/env bash\nset -euo pipefail\nsource {out}/env.sh\n/usr/bin/python3 {out}/prepare_lowering_input.py\nexec /usr/bin/time -v -o {out}/lowering.time.txt {CODE}/build-gcc12/veval lower {d}/lowering-input/task.sby --out {d}/lowered -j 32\n')
    return out,dict(size=size,date=date,status='running',started_utc=utc(),stages={},
                    output=str(out),destination='benchmark/plena-scaling/latest-lowering-gala2/'+name)


def validate_netlist(out,size):
    d=WORK/f'work/size{size}'
    assert (d/'netlist/design.v').stat().st_size>0
    conf=(d/'rtl/src/definitions/configuration.svh').read_text()
    for key in ('MLEN','VLEN'):
        assert re.search(r'localparam\s+'+key+r'\s*=\s*'+str(size)+r'\s*;',conf)
    stats=next(csv.DictReader(open(d/'netlist/stats.csv')))
    assert int(stats['size'])==size
    save(out/'netlist-identity.json',dict(path=str(d/'netlist/design.v'),
          bytes=(d/'netlist/design.v').stat().st_size,sha256=sha(d/'netlist/design.v'),stats=stats))


def validate_bundle(out,size):
    bundle=WORK/f'work/size{size}/lowered'
    manifest=json.loads((bundle/'manifest.json').read_text())
    assert manifest['generation_threads']==32
    assert manifest['generation_tools']==CONFIG['expected_generation_tools']
    for item in manifest['inputs']:
        assert sha(bundle/item['path'])==item['sha256']
    dbpath=bundle/'lowering.sqlite'
    with sqlite3.connect('file:'+str(dbpath)+'?mode=ro',uri=True) as db:
        assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
        assert db.execute("SELECT value FROM metadata WHERE key='bundle.complete'").fetchone()[0]=='1'
        kinds=dict(db.execute('SELECT kind,count(*) FROM source_properties GROUP BY kind'))
        assert kinds.get('assert')==123,kinds
        assert sum(kinds.get(k,0) for k in ('assume','assumption','reset-contract'))==9,kinds
        templates=db.execute('SELECT count(*) FROM check_templates').fetchone()[0]
        instances=db.execute('SELECT count(*) FROM instances').fetchone()[0]
        props=db.execute('SELECT entry,kind,status,reason FROM source_properties ORDER BY entry').fetchall()
    with (out/'source-properties.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['entry','kind','status','reason']);w.writerows(props)
    save(out/'bundle-validation.json',dict(bundle=str(bundle),source_kinds=kinds,
          check_templates=templates,instances=instances,sqlite_quick_check='ok',input_hashes_verified=True,
          database_bytes=dbpath.stat().st_size,database_sha256=sha(dbpath),bundle_manifest=manifest))


def run():
    subprocess.run(['git','diff','--quiet','HEAD','--'],cwd=CODE,check=True)
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=CODE,text=True).strip()==CONFIG['veval_source_commit']
    for size in SIZES:
        if stopping:raise InterruptedError('Series stopped by user')
        assert str(size) not in STATE['runs'],'Use the recorded directories for an explicit resume; never overwrite a run'
        out,record=setup_case(size)
        STATE['runs'][str(size)]=record;publish_state()
        print(utc(),'START',size,flush=True)
        try:
            for stage in ('netlist','lowering'):
                value=run_stage(out,record,stage)
                if value['status']!='finished':
                    raise RuntimeError(stage+' failed: '+str(value['properties']))
                if stage=='netlist':validate_netlist(out,size)
            STATE['phase']='validating-bundle';publish_state()
            validate_bundle(out,size)
            record['status']='finished'
        except InterruptedError:
            record['status']='cancelled_by_user';raise
        except Exception as e:
            record.update(status='failed',error=repr(e))
        finally:
            capture_commands(out,size)
            record['finished_utc']=utc()
            save(out/'status.json',record);publish_state()
        for attempt in range(3):
            r=subprocess.run(['/usr/bin/python3',str(BASE/'publish.py'),str(out)])
            if r.returncode==0:break
            time.sleep(10)
        record['publication_status']='pushed' if r.returncode==0 else 'failed-pending-retry'
        publish_state()
        print(utc(),'END',size,record['status'],record['publication_status'],flush=True)
        for stage in record['stages'].values():
            subprocess.run(['systemctl','--user','stop',stage['unit']],check=False)
    STATE.update(status='finished',phase='complete',finished_utc=utc())
    publish_state()
    subprocess.run(['/usr/bin/python3',str(BASE/'resume_full.py')],check=True)


try:
    run()
except InterruptedError as e:
    STATE.update(status='cancelled_by_user',error=str(e));publish_state()
except Exception as e:
    STATE.update(status='failed',error=repr(e));publish_state();raise
