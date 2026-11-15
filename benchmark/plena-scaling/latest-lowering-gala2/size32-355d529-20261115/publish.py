#!/usr/bin/env python3
"""Save each completed measurement and the seven-size table, then push results only."""
from pathlib import Path
import csv
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys

BASE=Path(__file__).resolve().parent
OUT=Path(sys.argv[1])
REPO=Path('/home/leiqi/Veval-results')
CONFIG=json.load(open(OUT/'experiment.json'))
STATE=json.load(open(OUT/'status.json'))
VAL=json.load(open(OUT/'bundle-validation.json')) if (OUT/'bundle-validation.json').exists() else {}
STAGES=STATE['stages']


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def peak(stage):
    value=STAGES.get(stage,{}).get('peak_cgroup_bytes')
    return value/2**30 if value is not None else ''


def loads():
    result={}
    for stage in ('netlist','lowering'):
        p=OUT/(stage+'-host-load.jsonl')
        if not p.exists():continue
        data=[json.loads(x) for x in p.read_text().splitlines() if x.strip()]
        busy=[];external=[]
        for a,b in zip(data,data[1:]):
            dt=b['monotonic']-a['monotonic']
            total=b['host_total_jiffies']-a['host_total_jiffies']
            if dt<=0 or total<=0:continue
            value=100*(1-(b['host_idle_jiffies']-a['host_idle_jiffies'])/total)
            own=(b['app_cpu_usec']-a['app_cpu_usec'])/1e6/dt/(os.cpu_count() or 128)*100
            busy.append(value);external.append(max(0,value-own))
        if busy:
            result[stage]=dict(host_busy_mean_pct=sum(busy)/len(busy),host_busy_max_pct=max(busy),
                               external_busy_mean_pct=sum(external)/len(external),
                               external_busy_max_pct=max(external),samples=len(busy),
                               host_busy_over_90_samples=sum(x>90 for x in busy))
    return result


load=loads()
(OUT/'host-load-summary.json').write_text(json.dumps(load,indent=2)+'\n')
row=dict(size=STATE['size'],status=STATE['status'],veval_commit=CONFIG['veval_source_commit'],
         generation_threads=32,memory_cap_bytes=1000000000000,timeout_s='',
         netlist_wall_s=STAGES.get('netlist',{}).get('wall_s',''),netlist_peak_gib=peak('netlist'),
         lowering_cli_wall_s=STAGES.get('lowering',{}).get('wall_s',''),lowering_cli_peak_gib=peak('lowering'),
         bundle_generation_wall_s=VAL.get('bundle_manifest',{}).get('wall_s',''),
         source_assertions=VAL.get('source_kinds',{}).get('assert',''),
         source_assumptions=sum(VAL.get('source_kinds',{}).get(k,0) for k in ('assume','assumption','reset-contract')) if VAL else '',
         check_templates=VAL.get('check_templates',''),instance_count=VAL.get('instances',''),
         sqlite_bytes=VAL.get('database_bytes',''),solver_checks_run=False,own_heavy_overlap=False,
         lowering_external_cpu_mean_pct=load.get('lowering',{}).get('external_busy_mean_pct',''),
         lowering_external_cpu_peak_pct=load.get('lowering',{}).get('external_busy_max_pct',''),
         reason=STATE.get('error',''))
with (OUT/'results.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerow(row)
report=[
    f'PLENA N={STATE["size"]}: main 355d529, serial lowering only\n',
    '机器 gala2；工具为 512 那次同一份已构建二进制，未重新构建或修改工具源码。\n',
    '相同 RTL 模板、六份规范、123 条 assertion、9 条 assumption 上下文；仅 MLEN=VLEN=N。\n',
    '命令 veval lower task.sby --out lowered -j 32；32 是 worker 上限，不保证所有阶段均并行。\n',
    '每个尺寸依次进行 netlist、lowering、产物校验、Git 发布；本账号全量实验已暂停，不运行求解。\n',
    '内存为服务整个 cgroup 的 kernel memory.peak，包含子进程和小型记录器；swap=0；所有实验共享 1,000,000,000,000 字节硬上限；无 lowering 超时。\n',
    'netlist_wall_s 单列网表；lowering_cli_wall_s 包含完整 lower 调用及其 source-preparation、transport、jobs、保存 bundle（与 512 相同的记录器口径）。\n',
    '沿用 512 的 Nice=10，无 CPU affinity 或 CPU 时间限额，Release/GCC12，OSS CAD Suite 2025-06-04，Spot 2.15.1。\n',
    '预先停掉本账号其他重任务；每阶段开测前 CPU 忙碌度需不高于 50%，否则等待。其他用户负载仍会采样记录，报告不声称服务器独占。\n',
    '已知环境兼容措施沿用 512：插件源码未改，以 glibc 2.35 开发头文件构建；二进制哈希逐项一致。旧 native_runtime 批量取消测试失败已在 512 报告记录；本次不重复构建或测试，不执行批量求解。\n',
    '旧 512 的 lowering 曾与全量实验重叠；七尺寸表中 own_heavy_overlap=True 单列标注，未悄悄重测或将旧版 6c6fbfa 的数字混入。\n',
    '结果：'+json.dumps(row,ensure_ascii=False)+'\n',
    '环境负载：'+json.dumps(load,ensure_ascii=False)+'\n',
    '数据库和输入留在服务器；Git 仅提交 CSV、报告、哈希、命令及小型回执。旧 SMT2 档案保留。\n',
]
(OUT/'REPORT.txt').write_text(''.join(report))


def update_summary(root):
    old=root/'size512-355d529-20261115-r2/results.csv'
    prior=next(csv.DictReader(open(old)))
    prior.update(own_heavy_overlap=True,reason='Existing 512 run overlapped gala-full-1115 during 17:56:52–21:09:32 UTC on 2026-11-15; retained as requested.')
    rows=[]
    for size in (8,16,32,64,128,256):
        paths=sorted(root.glob(f'size{size}-355d529-*/results.csv'))
        r=next(csv.DictReader(open(paths[-1]))) if paths else dict(size=size,status='pending',veval_commit=CONFIG['veval_source_commit'],generation_threads=32)
        rows.append(r)
    rows.append(prior)
    fields=list(dict.fromkeys(k for r in rows for k in r))
    path=root/'lowering-355d529-j32-summary-20261115.csv'
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    note=root/'lowering-355d529-j32-summary-20261115.REPORT.txt'
    note.write_text('七尺寸 lowering 汇总；所有点 main 355d529，-j32，完整 123 assertions / 9 assumptions，上限 1 TB，无 lowering 超时。\n'
                    '8–256 按尺寸串行，全量检查暂停；没有求解。pending 不是零开销，失败不是成功数据。\n'
                    '已有 512 的记录按用户要求复用；它曾与全量实验重叠，own_heavy_overlap=True，画时间曲线时需注明此差异。\n'
                    '图注应注明 lowering 整个规范一次，以及 -j32；求解时间仍是每条性质。\n')
    return path,note


with Path('/home/leiqi/plena-experiment/results-publish.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    assert subprocess.check_output(['git','branch','--show-current'],cwd=REPO,text=True).strip()=='plena-scaling-results'
    assert not subprocess.check_output(['git','diff','--cached','--name-only'],cwd=REPO,text=True).strip()
    remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/plena-scaling-results'],cwd=REPO,text=True).split()[0]
    subprocess.run(['git','fetch','origin',remote],cwd=REPO,check=True)
    subprocess.run(['git','merge','--ff-only',remote],cwd=REPO,check=True)
    dest=REPO/STATE['destination'];dest.mkdir(parents=True,exist_ok=True)
    for p in OUT.rglob('*'):
        if p.is_file() and p.stat().st_size<=2*1024*1024 and p.suffix not in ('.pyc',):
            target=dest/p.relative_to(OUT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
    for name in ('worker.py','series.py','publish.py','resume_full.py'):
        shutil.copy2(BASE/name,dest/name)
    for name in ('netlist','lowering'):
        log=OUT/(name+'.log')
        if log.exists():
            with log.open('rb') as f:
                f.seek(max(0,log.stat().st_size-12000))
                (dest/(name+'-log-tail.txt')).write_text(f.read().decode(errors='replace'))
    artifacts=sorted(p for p in dest.rglob('*') if p.is_file() and p.name!='SHA256SUMS')
    (dest/'SHA256SUMS').write_text(''.join(sha(p)+'  '+str(p.relative_to(dest))+'\n' for p in artifacts))
    paths=[dest,*update_summary(REPO/'benchmark/plena-scaling/latest-lowering-gala2')]
    rel=[str(p.relative_to(REPO)) for p in paths]
    subprocess.run(['git','add','-f','--',*rel],cwd=REPO,check=True)
    staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=REPO,text=True).splitlines()
    assert all(any(x==p or x.startswith(p+'/') for p in rel) for x in staged)
    if staged:
        subprocess.run(['git','-c','user.name=Codex','-c','user.email=codex@openai.com','commit','--quiet',
                        '-m',f'Record serial PLENA{STATE["size"]} lowering with main 355d529 and j32'],cwd=REPO,check=True)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
    subprocess.run(['git','push','origin','HEAD:plena-scaling-results'],cwd=REPO,check=True)
    actual=subprocess.check_output(['git','ls-remote','origin','refs/heads/plena-scaling-results'],cwd=REPO,text=True).split()[0]
    assert actual==commit
    (OUT/'publication.json').write_text(json.dumps(dict(status='pushed',commit=commit,remote_verified=True,path=STATE['destination']),indent=2)+'\n')
    print('Published',STATE['size'],commit,flush=True)
