#!/usr/bin/env python3
"""Run only the unchanged task script, serially, with separate extraction receipts."""
import csv
import datetime
import fcntl
import hashlib
import json
import os
import re
import statistics
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = Path('/home/leiqi/Veval-results')
MANIFEST = json.loads((ROOT / 'manifest.json').read_text())
NETLISTS = Path(MANIFEST['netlist_root'])
BUILD = Path(MANIFEST['consflow_build'])
OUT = ROOT / 'runs'
SIZES = MANIFEST['sizes']
FIELDS = ['size', 'trial', 'verdict', 'check_wall_s', 'peak_cgroup_gib', 'peak_cgroup_bytes',
          'check_maxrss_kib', 'solver_log_elapsed_s', 'solver_basecase_log_s', 'solver_induction_log_s',
          'solver_log_resolution_s', 'sby_stage_wall_s', 'module_count', 'module_lines', 'line_count_changed',
          'extraction_wall_s', 'extraction_maxrss_kib', 'extraction_internal_wall_s',
          'baseline_wall_s', 'baseline_peak_cgroup_gib', 'proof_k', 'proved_depth',
          'source_netlist_sha256', 'subtree_sha256', 'local_spec_sha256',
          'reference_request_sha256', 'engine_sha256', 'source_dir']


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    temporary.replace(path)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def props(unit):
    text = subprocess.check_output(['systemctl', '--user', 'show', unit, '-p', 'ActiveState', '-p', 'SubState',
                                    '-p', 'Result', '-p', 'ExecMainStatus', '-p', 'MemoryMax'], text=True)
    return dict(line.split('=', 1) for line in text.splitlines() if '=' in line)


def log_seconds(path):
    if not path.exists():
        return None
    matches = re.findall(r'##\s+(\d+):(\d\d):(\d\d)', path.read_text())
    return max((int(h) * 3600 + int(m) * 60 + int(s) for h, m, s in matches), default=None)


def collect():
    rows = []
    for n in SIZES:
        for trial in [1, 2, 3]:
            path = OUT / f'trial-{trial}/size{n}/trial-result.json'
            if path.exists():
                rows.append(json.loads(path.read_text()))
    medians = []
    numeric = ['check_wall_s', 'peak_cgroup_gib', 'peak_cgroup_bytes', 'check_maxrss_kib',
               'solver_log_elapsed_s', 'solver_basecase_log_s', 'solver_induction_log_s', 'sby_stage_wall_s',
               'extraction_wall_s', 'extraction_maxrss_kib', 'extraction_internal_wall_s']
    for n in SIZES:
        trials = [r for r in rows if r['size'] == n]
        if len(trials) != 3:
            continue
        median = dict(trials[0], trial='median', source_dir='')
        for key in numeric:
            values = [r.get(key) for r in trials]
            median[key] = statistics.median(values) if all(v is not None for v in values) else None
        for key in ['verdict', 'module_count', 'module_lines', 'subtree_sha256', 'local_spec_sha256',
                    'reference_request_sha256', 'engine_sha256', 'proof_k', 'proved_depth']:
            assert all(r[key] == trials[0][key] for r in trials), (n, key)
        medians.append(median)
    with (ROOT / 'results.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows + medians)
    table = ['size | subtree check median (s) | subtree cgroup peak median (GiB) | baseline (s) | baseline peak (GiB)',
             '--- | --- | --- | --- | ---']
    for row in medians:
        table.append(f"{row['size']} | {row['check_wall_s']:.2f} | {row['peak_cgroup_gib']:.6f} | {row['baseline_wall_s']} | {row['baseline_peak_cgroup_gib']}")
    text = '\n'.join(table) + '\n\n'
    text += '任务：2026-11-14 gala task 3，m_mm__read_orientation，只读 data_flow_control$plena.data_flow_init 子树。\n'
    text += '规模 128、256、512 各三次；8、16、32、64 的原始 solve request 未找回，按任务说明允许的 fallback 暂缺。仅模型生成用 prepare_only request 不作为替代。\n'
    text += '保持上游 run_checks.py 及原 request/local_spec.sv 字节不变，脚本仅更换 design_files 与 work_dir。未改 RTL 或工具，未做 lowering、baseline 或门数统计。\n'
    text += '128、256 的网表用原生成脚本及原 RTL 模板补生成；369 个输入文件与原回执逐一核验。原生成 checkout b19465b，相关输入从 865eb76 起不变。512 复用已保存的原网表。\n'
    text += 'check_wall_s 是原脚本 /usr/bin/time 包围 consflow_sby cell 的完整时间，包含读取子树、预处理、SBY 建模及求解，排除提取和 systemd 启动。原脚本未改。\n'
    text += 'peak_cgroup_gib 来自每次独立检查 cgroup 的 memory.peak，含检查脚本及全部子进程、该 cgroup 的文件缓存；不含提取和其他实验。ExecStopPost 在主检查退出后保存内核计数。它不是单进程 maxrss，也不是全局 app.slice 峰值。\n'
    text += 'extraction_wall_s 和 extraction_maxrss_kib 是在检查 cgroup 外单独 /usr/bin/time 测量上游提取脚本；内部 extraction_s 也单列。每个 trial 都重新提取。提取单进程最大 RSS 单位 KiB。\n'
    text += 'solver_log_elapsed_s 取 basecase/induction 日志各自末尾计时的较大值；两者并行，不相加。日志只有整秒精度，0 表示记录不到一整秒，不是实际零耗时。sby_stage_wall_s 是完整 SBY 阶段，不冒充纯求解时间。\n'
    text += 'baseline 时间与内存直接取本机既有 baseline-direct-results.csv，无新 baseline 运行。各项中位数独立计算，不一定来自同一个 trial。未清系统缓存；与 RedMulE、DnnWeaver 并行，但子树检查之间串行、nice 10，全部实验共享 1 TB 内核硬上限，swap 0。\n'
    text += '机器：gala2，2×AMD EPYC 9355，64 物理核 / 128 逻辑 CPU，1511.4 GiB RAM。OSS CAD Suite 2025-06-04；Yosys 0.53+81 c21cd300a；原 6c6fbfa consflow_sby 构建，二进制及插件哈希见 manifest.json。\n'
    text += '原始 SMT2 档案保留；此次新模型也保留在服务器，Git 仅提交统计、原始请求差异、规范哈希、日志及资源回执，不提交大网表。\n'
    (ROOT / 'REPORT.txt').write_text(text)
    return medians


def run_trial(n, trial, baseline):
    out = OUT / f'trial-{trial}'
    work = out / f'size{n}'
    work.mkdir(parents=True, exist_ok=True)
    assert not (work / 'trial-result.json').exists(), 'Use a fresh trial for any retry'
    subtree = work / 'subtree/design.v'
    extraction = ['/usr/bin/time', '-f', '{"wall_s":%e,"maxrss_kb":%M}', '-o',
                  str(work / 'extraction-resources.json'), '/usr/bin/python3',
                  str(ROOT / 'scripts/extract_subtree.py'), str(NETLISTS / f'size{n}/netlist/design.v'),
                  'data_flow_control$plena.data_flow_init', str(subtree)]
    save(work / 'extraction-command.json', extraction)
    with (work / 'extraction.txt').open('w') as stream:
        subprocess.run(extraction, stdout=stream, stderr=subprocess.STDOUT, check=True)
    command = ['/usr/bin/python3', str(ROOT / 'scripts/run_checks.py'), '--netlist-root', str(NETLISTS),
               '--requests', MANIFEST['reference_requests'], '--consflow-sby', str(BUILD / 'consflow_sby'),
               '--out', str(out), '--sizes', str(n)]
    unit = f'plena-true-local-check-{n}-trial{trial}-supplement-r2-20261114.service'
    systemd = ['systemd-run', '--user', '--wait', '--pipe', '--unit=' + unit, '--slice=app.slice',
               '--property=MemoryMax=1000000000000', '--property=MemorySwapMax=0', '--property=Nice=10',
               '--property=LimitCORE=0', '--property=TasksMax=128', '--property=OOMPolicy=stop',
               '--property=ExecStopPost=/usr/bin/python3 ' + str(ROOT / 'record_cgroup.py') + ' ' + str(work / 'cgroup.json')]
    for key, value in [('PATH', '/home/leiqi/.local/bin:/home/leiqi/.local/oss-cad-suite/bin:' + os.environ['PATH']),
                       ('LD_LIBRARY_PATH', '/home/leiqi/.local/lib'), ('OSS_CAD_SUITE', '/home/leiqi/.local/oss-cad-suite'),
                       ('CONSFLOW_ROOT', '/home/leiqi/Veval-lowering-6c6fbfa'),
                       ('CONSFLOW_BUILD_DIR', str(BUILD)), ('VEVAL_BUILD', str(BUILD))]:
        systemd.append('--setenv=' + key + '=' + value)
    systemd += command
    save(work / 'systemd-command.json', systemd)
    with (work / 'check-controller.txt').open('w') as stream:
        result = subprocess.run(systemd, stdout=stream, stderr=subprocess.STDOUT)
    save(work / 'systemd-final.json', props(unit))
    assert result.returncode == 0, ('Check failed; original attempt kept', n, trial, result.returncode)
    check = work / 'check'
    metrics = json.loads((check / 'metrics.json').read_text())
    cgroup = json.loads((work / 'cgroup.json').read_text())
    assert cgroup['service_result'] == 'success', cgroup
    assert cgroup['memory.max'] == '1000000000000'
    assert all(int(line.split()[1]) == 0 for line in cgroup['memory.events'].splitlines() if line.split()[0].startswith('oom'))
    cell = json.loads((check / 'cell.json').read_text())
    original = json.loads((check / 'reference-request.json').read_text())
    request = json.loads((check / 'request.json').read_text())
    assert {k for k in original if original[k] != request[k]} <= {'design_files', 'work_dir'}
    assert metrics['sby_verdict'] == 'proved-by-induction'
    assert cell['wrapper']['asserts'] == ['m_mm__read_orientation']
    extraction_time = json.loads((work / 'extraction-resources.json').read_text())
    meta = json.loads(subtree.with_suffix('.v.json').read_text())
    basecase = [log_seconds(p) for p in check.glob('prove_d*.work/engine_*/logfile_basecase.txt')]
    induction = [log_seconds(p) for p in check.glob('prove_d*.work/engine_*/logfile_induction.txt')]
    basecase = max((v for v in basecase if v is not None), default=None)
    induction = max((v for v in induction if v is not None), default=None)
    solver = max((v for v in [basecase, induction] if v is not None), default=None)
    stage = cell['stages'][-1]
    row = dict(size=n, trial=trial, verdict=metrics['sby_verdict'], check_wall_s=metrics['wall_s'],
               peak_cgroup_gib=int(cgroup['memory.peak']) / 2**30, peak_cgroup_bytes=int(cgroup['memory.peak']),
               check_maxrss_kib=metrics['maxrss_kb'], solver_log_elapsed_s=solver,
               solver_basecase_log_s=basecase, solver_induction_log_s=induction, solver_log_resolution_s=1,
               sby_stage_wall_s=sum(s['wall_s'] for s in cell['stages']), module_count=meta['module_count'],
               module_lines=meta['module_lines'], line_count_changed=meta['line_count_changed'],
               extraction_wall_s=extraction_time['wall_s'], extraction_maxrss_kib=extraction_time['maxrss_kb'],
               extraction_internal_wall_s=meta['extraction_s'], baseline_wall_s=float(baseline['backend_wall_s']),
               baseline_peak_cgroup_gib=float(baseline['backend_peak_gib']),
               proof_k=stage['engine_detail'].get('induction_k'), proved_depth=stage['depth'],
               source_netlist_sha256=meta['source_sha256'], subtree_sha256=meta['sha256'],
               local_spec_sha256=metrics['local_spec_sha256'], reference_request_sha256=metrics['reference_request_sha256'],
               engine_sha256=metrics['engine_sha256'], source_dir=str(check))
    assert sha(Path(request['product'])) == row['local_spec_sha256']
    save(work / 'trial-result.json', row)
    print('Trial complete:', json.dumps(row, ensure_ascii=False), flush=True)


def main():
    os.nice(max(0, 10 - os.getpriority(os.PRIO_PROCESS, 0)))
    with (ROOT / 'run.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert props('app.slice')['MemoryMax'] == '1000000000000'
        for name, expected in MANIFEST['runtime_hashes'].items():
            assert sha(BUILD / name) == expected, name
        baseline = {int(row['size']): row for row in csv.DictReader((REPO / 'benchmark/plena-scaling/baseline-direct-results.csv').open())}
        state = json.loads((ROOT / 'status.json').read_text()) if (ROOT / 'status.json').exists() else {'started_utc': utc(), 'completed_sizes': []}
        state.update(status='running', controller_started_utc=utc(), execution_order=[128, 512, 256])
        save(ROOT / 'status.json', state)
        collect()
        for n in [128, 512, 256]:
            if n in state['completed_sizes']:
                continue
            if n == 512:
                existing = NETLISTS / 'size512/netlist/design.v'
                expected = json.loads((ROOT.parent / 'baseline-512-1tb-20261112/manifest.json').read_text())['inputs']['design']['sha256']
                assert sha(existing) == expected
                save(ROOT / 'existing-size512-input.json', {'path': str(existing), 'sha256': expected, 'matches_original_baseline_input': True})
            while True:
                if n == 512:
                    break
                inputs = json.loads((ROOT / 'input-status.json').read_text())
                entry = inputs.get('sizes', {}).get(str(n), {})
                if entry.get('status') == 'ready':
                    break
                if entry.get('status') == 'failed' or inputs.get('status') == 'failed':
                    raise RuntimeError('Netlist preparation failed: ' + str(n))
                state.update(phase='waiting for original netlist regeneration', current_size=n, updated_utc=utc())
                save(ROOT / 'status.json', state)
                time.sleep(5)
            for trial in [1, 2, 3]:
                if (OUT / f'trial-{trial}/size{n}/trial-result.json').exists():
                    continue
                state.update(phase='extraction and subtree check', current_size=n, current_trial=trial, updated_utc=utc())
                save(ROOT / 'status.json', state)
                run_trial(n, trial, baseline[n])
                medians = collect()
            state['completed_sizes'].append(n)
            save(ROOT / f'size{n}-complete.json', {'utc': utc(), 'median': next(r for r in medians if r['size'] == n)})
            save(ROOT / 'status.json', state)
            print('SIZE COMPLETE:', n, flush=True)
        for name, expected in MANIFEST['runtime_hashes'].items():
            assert sha(BUILD / name) == expected, name
        state.update(status='finished', phase='all requested fallback sizes complete', finished_utc=utc())
        save(ROOT / 'status.json', state)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        save(ROOT / 'failure.json', {'utc': utc(), 'error': repr(exc)})
        raise
