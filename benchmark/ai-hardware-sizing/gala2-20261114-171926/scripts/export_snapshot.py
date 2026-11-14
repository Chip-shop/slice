#!/usr/bin/env python3
"""Export small auditable data, without source trees or generated netlists."""
import csv
import argparse
import datetime
import hashlib
import json
import platform
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,default=Path('/home/leiqi/Veval-results/benchmark/ai-hardware-sizing/gala2-20261113'))
OUT=parser.parse_args().out
assert not OUT.exists(), 'Do not overwrite an exported snapshot'
OUT.mkdir(parents=True)

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')

def copy(src,dst):
    assert src.is_file(),src
    assert src.stat().st_size < 10*1024*1024, ('Unreasonably large snapshot input',src)
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dst)

def properties(unit):
    t=subprocess.check_output(['systemctl','--user','show',unit,'-p','ActiveState','-p','SubState','-p','ControlGroup','-p','MemoryCurrent','-p','MemoryPeak','-p','MemoryMax','-p','MemorySwapMax'],text=True)
    return dict(l.split('=',1) for l in t.splitlines() if '=' in l)

subprocess.run(['/usr/bin/python3',str(ROOT/'collect.py')],check=True)
copy(ROOT/'results.csv',OUT/'results.csv')
rows=list(csv.DictReader((OUT/'results.csv').open()))
inventory=json.loads((ROOT/'inventory-first14.json').read_text())
primary_path=ROOT/'primary-runs.json'
primary=json.loads(primary_path.read_text()) if primary_path.exists() else {}
notes={
 'OpenEye':'网表已统计；最终 CHECK 报 576 项结构问题，包含未驱动信号。保留告警，不修 RTL。',
 'DnnWeaver v2':'映射、stat 和 Verilog 输出已完成；最终 CHECK 达到该新任务的 64 GiB cgroup 上限后被杀。状态保持 failed，规模为恢复的部分结果；未触及 1 TB 总上限。',
 'NE16':'旧依赖组合有端口不兼容；已固定 hwpe-stream v1.6.4 并排队重试。',
 'NEureka':'原始 PE_H/PE_W 默认值 -1 是占位值；按上游测试实例选 4x4，已排队重试。',
 'NVDLA':'首轮未找到头文件；已修正测量驱动的 include 参数引用方式并排队重试。',
 'Coral NPU':'测完整 scalar/vector/matrix VmeCoreMiniAxi，含 8 KiB ITCM 和 32 KiB DTCM；当前还在综合。',
 'PLENA':'本公开 commit 的默认 MLEN=VLEN=8；不同于既有 PLENA 512 baseline，按默认 8x8 排队。',
 'Gemmini':'Chipyard/Gemmini 硬件展开已成功；正在处理 firtool 线程限制并生成 RTL。只统计 Gemmini 模块边界。',
 'RedMulE':'32x32 FP16 配置的兼容性重试正在测量；所有任务共享 1 TB 内核硬上限，当前 worker 可用这一共享额度。',
}
gemmini_lower=ROOT/'preparation/gemmini/lower-status.json'
gemmini_rtl_ready=gemmini_lower.exists() and json.loads(gemmini_lower.read_text()).get('status')=='finished'
if gemmini_rtl_ready:
    notes['Gemmini']='Chipyard 硬件展开与 RTL 生成已成功，已排队统计 Gemmini 加速器模块边界。'
selected=[]
for item in inventory['candidates']:
    candidates=[r for r in rows if r['design']==item['name']]
    requested=primary.get(item['name'])
    if requested:
        candidates=[r for r in candidates if r['run']==requested['run']]
        assert len(candidates)==1, ('Requested primary run missing',item['name'],requested)
    data=[r for r in candidates if r.get('and2')]
    if data:
        def quality(r):
            return ({'complete':4,'structural_issues':3,'check_incomplete_oom':2,'partial_logic_mapping':1}.get(r.get('size_status'),0),r['run'])
        row=dict(max(data,key=quality))
    elif candidates:
        def created(r):
            return json.loads((ROOT/'runs'/r['run']/'manifest.json').read_text()).get('created_utc','')
        row=dict(max(candidates,key=created))
        row['size_status']=row['status']
    else:
        row={k:'' for k in rows[0]}
        row.update(design=item['name'],status='preparation',size_status='preparation',commit=item['source_snapshot_commit'],snapshot_year=item['source_snapshot_commit_date'][:4],paper_year=item.get('paper_year'),reported_code_year=item.get('reported_code_year'),boundary=item['boundary'])
    if row.get('and2'):
        row['notes'] = ('OOM 前已经完成映射和网表输出的部分统计；最终 CHECK 在该任务 64 GiB 上限被杀，整体仍记 OOM。' if row['size_status']=='check_incomplete_oom' else
                        '最终 CHECK 报 '+str(row['structural_check_problems'])+' 项结构问题；保留告警，未修 RTL。' if row['size_status']=='structural_issues' else
                        '映射完成，最终结构检查 0 项问题；原始配置和边界见本行及 evidence/。')
    elif row['status']=='cancelled_by_user':
        row['notes']='按用户要求停止，未完成最终 AIG 规模统计；不计作成功或 OOM。停止前阶段、耗时与资源见 cancellation.json。'
    elif row['status']=='failed':
        row['notes']='编译或展开失败，尚无规模数据。详细错误见 results.csv 与 evidence/；未修原始 RTL。'
    else:
        row['notes']=requested.get('note','') if requested else notes.get(item['name'],'已准备，等待串行测量。')
    if row.get('preexisting_compatibility_edits') == 'True':
        row['notes']='来源变体：'+row['source_variant']+'。兼容修改已随旧实验包提供，本次未新改 RTL；实际来源和 commit 见 source_repository/commit。'+row['notes']
    selected.append(row)
assert len(selected)==14
fields=list(rows[0])+['notes']
with (OUT/'sizes.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(selected)
extras=[dict(r,summary_role='supplementary configuration; not the requested primary sample')
        for r in rows if r.get('and2') and r['design'] in primary and r['run']!=primary[r['design']]['run']]
if extras:
    with (OUT/'supplementary-configurations.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])+['summary_role']);w.writeheader();w.writerows(extras)
if primary_path.exists():copy(primary_path,OUT/'primary-runs.json')

for name in ['inventory-first14.json','checkout-status.json','limits-and-retention.json','METHODS.txt','campaign-status.json']:
    copy(ROOT/name,OUT/name)
if (ROOT/'year-policy.json').exists():
    copy(ROOT/'year-policy.json',OUT/'year-policy.json')
if (ROOT/'CLOSURE.json').exists():
    copy(ROOT/'CLOSURE.json',OUT/'CLOSURE.json')
if (ROOT/'resource-policy-20261114-shared1tb.json').exists():
    copy(ROOT/'resource-policy-20261114-shared1tb.json',OUT/'RESOURCE-POLICY-UPDATE.json')
for name in ['measure.py','prepare_case.py','collect.py','campaign.py','export_snapshot.py','watch_followups.py','publish_when_finished.py']:
    copy(ROOT/name,OUT/'scripts'/name)

small=['manifest.json','status.json','result.json','partial-result.json','stat.json','coarse-stat.json','validation.json','cleanup.json','resources.json','systemd-final.json','systemd-command.json','command.json','measure.ys','sources.f','time.txt','driver.py','Bender.lock','Bender.local','Bender.yml','parallel-start.json','resource-policy-change.json','cancellation.json','cancellation-cleanup.json','log-tail.txt']
for row in rows:
    src=ROOT/'runs'/row['run'];dst=OUT/'evidence'/row['run']
    for name in small:
        if (src/name).exists():copy(src/name,dst/name)
    if row.get('and2'):
        for stem in ['yosys.log','state.rtlil']:
            p=src/(stem+'.zst')
            if p.exists():copy(p,dst/p.name)
            elif (src/stem).exists():copy(src/stem,dst/stem)
    elif (src/'stdout.log').exists():
        p=src/'stdout.log'
        with p.open('rb') as f:
            f.seek(max(0,p.stat().st_size-12000));excerpt=f.read().decode(errors='replace')
        (dst/'log-tail.txt').write_text(excerpt)

for name in ['maeri','opengemm','tensil','coral','gemmini','ne16-v164','neureka','redmule','plena','plena-frozen','nvdla','core-et']:
    src=ROOT/'preparation'/name
    for p in sorted(src.glob('*')):
        if p.is_file() and (p.name.endswith('.json') or p.name in ['generator.log','generator.log.java21','generator-time.txt','lower.log','lower-time.txt']):
            if p.stat().st_size<1024*1024:copy(p,OUT/'preparation'/name/p.name)
    if name=='core-et':
        for attempt in ['sv2v-r2','sv2v-plic-r1']:
            for p in (src/attempt).glob('*'):
                if p.is_file() and p.suffix in ('.json','.txt') and p.stat().st_size<1024*1024:
                    copy(p,OUT/'preparation'/name/attempt/p.name)
copy(ROOT/'preparation/yosys-scopeinfo-evidence.txt',OUT/'tool-provenance/yosys-scopeinfo-evidence.txt')
plugin_source=Path('/home/leiqi/Veval/experiment/slang-build/source')
plugin=Path('/home/leiqi/Veval/experiment/slang-build/build-gcc12/slang.so')
patch=subprocess.check_output(['git','diff','--binary','HEAD'],cwd=plugin_source)
(OUT/'tool-provenance/yosys-slang-existing.patch').write_bytes(patch)
tool={
 'yosys_version':subprocess.check_output(['/home/leiqi/.local/oss-cad-suite/bin/yosys','-V'],text=True).strip(),
 'oss_cad_suite_release':'2025-06-04',
 'slang_source_base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=plugin_source,text=True).strip(),
 'slang_source_status':subprocess.check_output(['git','status','--short'],cwd=plugin_source,text=True),
 'slang_existing_patch_sha256':hashlib.sha256(patch).hexdigest(),
 'slang_plugin_sha256':digest(plugin),
 'slang_note':'Existing server build used for all slang cases. Base commit has pre-existing local patches, archived here; no source edits were made by this sizing experiment.',
 'bender':'0.28.1','bsc':'2026.07.1','open_gemm':'sbt1.8.0 / Scala2.13.8 / Chisel6.3.0 / Java17.0.21',
 'tensil':'Mill0.10.0 / Scala2.12.13 / Chisel3.5.3 / Java17.0.21','coral_bazel':'9.1.0',
}
save(OUT/'tool-provenance/versions.json',tool)
for p in (ROOT/'tools').glob('*.json'):copy(p,OUT/'tool-provenance'/p.name)
for d in ['dtc-debs','firtool-1.62.1']:
    p=ROOT/'tools'/d/'provenance.json'
    if p.exists():copy(p,OUT/'tool-provenance'/(d+'.json'))
cpu=json.loads(subprocess.check_output(['lscpu','-J'],text=True))
memtotal=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemTotal:')))*1024
machine={'host':platform.node(),'kernel':platform.release(),'cpu':cpu,'memory_total_bytes':memtotal,'physical_cores':64,'logical_cpus':128,'socket_count':2}
save(OUT/'machine.json',machine)
counts={key:sum(r.get('size_status')==key for r in selected) for key in ['complete','structural_issues','check_incomplete_oom']}
counts['designs_with_size_data']=sum(bool(r.get('and2')) for r in selected)
counts['candidates']=len(selected)
snapshot={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_data_root':str(ROOT),'counts':counts,'source_results_csv_sha256':digest(ROOT/'results.csv'),'shared_experiment_slice':properties('app.slice'),'concurrent_plena512':properties('plena-baseline512-1tb-recovery-20261112.service'),'branch':'plena-scaling-results','source_branch_head_before_export':subprocess.check_output(['git','rev-parse','HEAD'],cwd='/home/leiqi/Veval-results',text=True).strip()}
save(OUT/'SNAPSHOT.json',snapshot)
lines=[f"公开 AI 硬件网表规模统计（中间结果）\n快照：{snapshot['utc']}\n",f"14 个候选中，已有 {counts['designs_with_size_data']} 个规模数据：{counts['complete']} 个完整通过结构检查，{counts['structural_issues']} 个带结构告警，{counts['check_incomplete_oom']} 个最终检查未完成。\n",'数值是统一映射流程后的二输入 AND 节点数；FF、latch 和 memory bits 单列，并非芯片物理面积。\n\n']
for row in selected:
    if row.get('and2'):
        lines.append(f"{row['design']}: AND2={int(row['and2']):,}; FF={row['flipflop_bits']}; latch={row['latch_bits']}; memory_bits={row['memory_bits']}; {row['size_status']}\n  {row['notes']}\n")
lines += ['\n尚无规模数据的设计：'+', '.join(row['design'] for row in selected if not row.get('and2'))+'。每次失败和重试都在 results.csv 与 evidence/ 中保留。\n',f"\n机器：gala2，2 路 AMD EPYC 9355，共 64 个物理核 / 128 个逻辑 CPU，内存 {memtotal/2**30:.1f} GiB。\n",'资源限制：本服务器上全部实验共享 1,000,000,000,000 字节（1 TB）内核硬上限，禁用实验 swap；当前单个测量 worker 也可使用这一共享额度，不另设更低的提前停止门槛。历史首批 64 GiB 和后续准备阶段 256 GiB 限制保留在各次回执中。DnnWeaver 的原 OOM 是旧 64 GiB 限制，不代表 1 TB 不足；相同配置重跑的结果用独立目录记录。各任务可并行，当前状态见 evidence/ 与 SNAPSHOT.json。\n','工具：OSS CAD Suite 2025-06-04；Yosys 版本与插件二进制 hash 见 tool-provenance/versions.json。yosys-slang 使用服务器现有构建，含已有本地补丁，补丁已存档。RTL/硬件生成器源码未改。\n','方法：严格检查模块完整性，综合、位级 techmap 后做 AIG 映射；保留推断存储器并单列容量。$scopeinfo 仅是层级/源码元数据，排除出未映射逻辑统计；原始统计保留。AIG AND 节点数是用户确认的规模主指标。\n','年份口径（2026-11-14）：按被测硬件版本最后一次实质更新的年份标，排除仅文档更新；论文年份和测量 commit 日期仍分别保留。snapshot_year 是 commit 年，不自动等同于硬件实质更新年。已核实的日期和证据见 year-policy.json；其他设计尚未核实。\n','限制：不能把当前扩展版当成早期原版。首批规模测量与 PLENA 512 同时运行，后续重试可与其他测量同时进行，wall time 仅供诊断。\n','磁盘：已出数的粗/门级大网表在核验计数、输入 hash 和文件 hash 后删除；保存字节数和 hash、压缩日志与状态证据。没有上传大网表或 RTL 源码树。旧 PLENA SMT2 档案保留在服务器。\n','文件：sizes.csv 每设计一行，适合取图数据；results.csv 包含所有尝试，不能把重试当成新硬件样本。evidence/ 保留每次尝试的配置、命令、原始统计及状态。详见 METHODS.txt。\n']
if (ROOT/'CLOSURE.json').exists():
    lines.append('\n最终收尾：按用户要求停止未完成的 RedMulE 和 CORE-ET，以及排队、监控和自动推送控制器；NVDLA 保留此前的前端失败，不再重试。11 个设计的规模数据保留（6 个检查通过、5 个带结构告警），PLENA 8×8 另作补充。未完成项明确记 cancelled_by_user。保留全部旧 SMT2 档案，原始大日志压缩存服务器。详见 CLOSURE.json。\n')
(OUT/'REPORT.txt').write_text(''.join(lines))
entries=[]
for p in sorted(OUT.rglob('*')):
    if p.is_file():entries.append(f"{digest(p)}  {p.relative_to(OUT)}")
(OUT/'SHA256SUMS').write_text('\n'.join(entries)+'\n')
print(json.dumps({'out':str(OUT),'counts':counts,'files':len(entries)+1,'bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},indent=2))
