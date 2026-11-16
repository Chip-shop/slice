#!/usr/bin/env python3
"""Run only the two requested tops, serially, while existing formal jobs continue."""
from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import signal
import subprocess
import time

ROOT=Path(__file__).resolve().parent
RUNS=('coral-rvvcore-7b4acab5-r1','coral-rvv-backend-7b4acab5-r1')
APP=Path('/sys/fs/cgroup/user.slice/user-1038.slice/user@1038.service/app.slice')
STATE=dict(status='running',started_utc=datetime.now(timezone.utc).isoformat(),runs={},
           deadline_utc='2026-11-16T22:00:00Z',existing_formal_jobs_interrupted=False)
if (ROOT/'status.json').exists():
    STATE=json.load(open(ROOT/'status.json'))
    STATE['status']='running'
stopping=False


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(path,value):
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(value,indent=2)+'\n')
    temp.replace(path)


def publish_state():
    STATE['updated_utc']=utc()
    save(ROOT/'status.json',STATE)


def stop(_sig,_frame):
    global stopping
    stopping=True


for sig in (signal.SIGTERM,signal.SIGINT):
    signal.signal(sig,stop)


def inspect(unit):
    args=['systemctl','--user','show',unit]
    for key in ('LoadState','MainPID','ActiveState','SubState','Result','ExecMainStatus','MemoryPeak','MemoryCurrent','ControlGroup','CPUUsageNSec'):
        args+=['-p',key]
    return dict(x.split('=',1) for x in subprocess.check_output(args,text=True).splitlines() if '=' in x)


def start(out,stage):
    name=out.name
    unit=('ai-netlist-' if stage=='mapping' else 'ai-hierarchy-')+name+'-20261116.service'
    m=json.load(open(out/'manifest.json'))
    cmd=['systemd-run','--user','--unit='+unit,'--slice=app.slice',
         '-p','Type=exec','-p','RemainAfterExit=yes','-p','MemoryAccounting=yes',
         '-p','MemoryMax=1000000000000','-p','MemorySwapMax=0','-p','Nice=10',
         '-p','LimitCORE=0','-p','OOMScoreAdjust=1000','-p','OOMPolicy=stop',
         '-p','TasksMax=128','-p','RuntimeMaxSec=infinity',
         '-p','StandardOutput=append:'+str(out/('worker.log' if stage=='mapping' else 'hierarchy.log')),
         '-p','StandardError=append:'+str(out/('worker.log' if stage=='mapping' else 'hierarchy.log'))]
    if stage=='mapping':
        cmd+=['/usr/bin/python3',str(out/'driver.py'),str(out)]
    else:
        cmd+=[m['yosys'],'-Q','-T','-m',m['slang_plugin'],'-s',str(out/'hierarchy.ys')]
    save(out/('systemd-command.json' if stage=='mapping' else 'hierarchy-command.json'),cmd)
    subprocess.run(cmd,check=True)
    return unit


def wait(out,unit,stage):
    while True:
        info=inspect(unit)
        STATE['runs'][out.name][stage]=info
        STATE['phase']=stage
        STATE['current_run']=out.name
        STATE['app_memory_bytes']=int((APP/'memory.current').read_text())
        publish_state()
        if info.get('LoadState')!='loaded' or int(info.get('MainPID') or 0)==0:
            save(out/('systemd-final.json' if stage=='mapping' else 'hierarchy-systemd-final.json'),info)
            return info.get('Result')=='success' and info.get('ExecMainStatus')=='0'
        if stopping:
            subprocess.run(['systemctl','--user','stop',unit],check=False)
            raise InterruptedError('Only the new sizing job stopped at user request')
        time.sleep(5)


def check_flow(out):
    old=Path('/home/leiqi/Veval-results/benchmark/ai-hardware-sizing/gala2-20261114-171926/evidence/coral-vme-core-fbc6d2d')
    top=json.load(open(out/'manifest.json'))['top']
    reference=(old/'measure.ys').read_text()
    original_runtime=Path(json.load(open(old/'command.json'))[-1]).parent
    reference=reference.replace(str(original_runtime),str(out)).replace('VmeCoreMiniAxi',top)
    reference=reference.replace(' -DSYNTHESIS','').replace(str(out/'sources.f'),str(out/'compiler-input.f'))
    assert (out/'measure.ys').read_text()==reference,'Unexpected size-flow change'
    save(out/'flow-equivalence.json',dict(mapping_passes_identical=True,frontend_flags_identical=True,
         differences=['top','input file-list path and include-only compilation-unit organization',
                      'requested define VLEN_128 in place of old explicit SYNTHESIS'],
         original_measurement='coral-vme-core-fbc6d2d',source_rtl_changed=False,
         hierarchy_count_is_a_separate_observation=True))


def count_hierarchy(out):
    top=json.load(open(out/'manifest.json'))['top']
    raw=json.load(open(out/'hierarchy-stat.json'))
    modules={k.lstrip('\\'):v for k,v in raw['modules'].items()}
    visited=set()
    @lru_cache(None)
    def count(name):
        visited.add(name)
        return 1+sum(n*count(kind.lstrip('\\')) for kind,n in modules[name]['num_cells_by_type'].items()
                     if kind.lstrip('\\') in modules)
    total=count(top)
    assert total>1,('Expected source hierarchy, not only the flattened root',top,total)
    item=dict(top=top,module_instances_including_root=total,module_instances_excluding_root=total-1,
              reachable_module_definition_count=len(visited),
              method='Separate elaboration of the same checked sources/macros with the same frontend plus --keep-hierarchy; hierarchy -check; proc; stat before flatten. Recursively sum every user-module cell occurrence, weighted by multiplicity. Exclude primitive Yosys operator/FF/memory cells. Root included/excluded reported explicitly. Does not modify the gate-count pass sequence.')
    save(out/'hierarchy-count.json',item)


try:
    assert int((APP/'memory.max').read_text())==1000000000000
    for name in RUNS:
        out=ROOT/'runs'/name
        STATE['runs'].setdefault(name,dict(status='running',started_utc=utc()))
        publish_state()
        unit='ai-netlist-'+name+'-20261116.service'
        if inspect(unit).get('LoadState')!='loaded':
            unit=start(out,'mapping')
        mapping_ok=wait(out,unit,'mapping')
        if mapping_ok:
            check_flow(out)
            assert json.load(open(out/'result.json'))['input_hashes_verified']
            hierarchy_unit=start(out,'hierarchy')
            if wait(out,hierarchy_unit,'hierarchy'):
                count_hierarchy(out)
            else:
                save(out/'hierarchy-error.json',dict(reason='Separate keep-hierarchy elaboration failed; original AIG size data remains unchanged.'))
            log=out/'hierarchy.log'
            if log.exists() and log.stat().st_size>1024*1024:
                original=hashlib.sha256(log.read_bytes()).hexdigest()
                subprocess.run(['zstd','-q','-3','-T1','--keep',str(log)],check=True)
                decoded=subprocess.check_output(['zstd','-qdc',str(log)+'.zst'])
                assert hashlib.sha256(decoded).hexdigest()==original
                save(out/'hierarchy-log-retention.json',dict(sha256=original,bytes=log.stat().st_size,archive=log.name+'.zst'))
                log.unlink()
            STATE['runs'][name]['status']='finished' if (out/'hierarchy-count.json').exists() else 'size-finished-hierarchy-failed'
        else:
            STATE['runs'][name]['status']='failed'
        STATE['runs'][name]['finished_utc']=utc()
        publish_state()
        subprocess.run(['/usr/bin/python3',str(ROOT/'collect.py')],check=True)
        for attempt in range(3):
            p=subprocess.run(['/usr/bin/python3',str(ROOT/'publish.py')])
            if p.returncode==0:break
            time.sleep(10)
        STATE['runs'][name]['publication']='pushed' if p.returncode==0 else 'failed'
        publish_state()
        subprocess.run(['systemctl','--user','stop',unit],check=False)
    STATE.update(status='finished',phase='complete',finished_utc=utc())
    publish_state()
except InterruptedError as e:
    STATE.update(status='cancelled_by_user',error=str(e));publish_state()
except Exception as e:
    STATE.update(status='failed',error=repr(e));publish_state();raise
