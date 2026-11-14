#!/usr/bin/env python3
"""Append the authorized small-size supplement without changing prior measurements."""
import csv
import fcntl
import hashlib
import importlib.util
import json
import re
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LARGE = Path('/home/leiqi/plena-experiment/true-local-checks-20261114')
REPO = Path('/home/leiqi/Veval-results')
REL = Path('benchmark/plena-scaling/true-local-gala/checks-20261114')
DEST = REPO / REL
spec = importlib.util.spec_from_file_location('previous_publisher', LARGE / 'publish.py')
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert json.loads((ROOT / 'status.json').read_text())['status'] == 'finished'
    small = list(csv.DictReader((ROOT / 'results.csv').open()))
    assert len(small) == 16 and all(r['verdict'] == 'proved-by-induction' for r in small)
    diagnostics = {}
    for path in sorted(ROOT.glob('runs-r2/trial-*/size*/trial-result.json')):
        row = json.loads(path.read_text())
        check = path.parent / 'check'
        original = json.loads((check / 'reference-request.json').read_text())
        request = json.loads((check / 'request.json').read_text())
        assert set(original) == set(request)
        assert {k for k in original if original[k] != request[k]} == {'design_files', 'work_dir'}
        assert digest(Path(request['product'])) == row['local_spec_sha256']
        assert row['module_count'] == 3 and row['module_lines'] == 5359
        assert row['proof_k'] == 3 and row['proved_depth'] == 5
        cell = json.loads((check / 'cell.json').read_text())
        assert cell['wrapper']['asserts'] == ['m_mm__read_orientation'] and cell['wrapper']['assume_count'] == 0
        assert cell['stages'][-1]['internal_design_relations']['scc_zero'] is True
        log = (check / 'prove_d5.work/model/design.log').read_text()
        cpu = re.search(r'CPU: user ([0-9.]+)s system ([0-9.]+)s', log)
        timing = re.search(r'(\d+)% (\d+)x check \((\d+) sec\)', log)
        diagnostics[(row['size'], row['trial'])] = {
            'model_yosys_user_cpu_s': float(cpu[1]) if cpu else None,
            'model_yosys_system_cpu_s': float(cpu[2]) if cpu else None,
            'model_check_cpu_pct_rounded': int(timing[1]) if timing else None,
            'model_check_passes': int(timing[2]) if timing else None,
            'model_check_cpu_s_rounded': int(timing[3]) if timing else None,
            'logic_loop_warning_count_in_model_log': log.count('Warning: found logic loop')}
    assert len(diagnostics) == 12
    with Path('/home/leiqi/plena-experiment/results-publish.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old = list(csv.DictReader((DEST / 'results.csv').open()))
        assert len(old) == 12
        frozen = {tuple(line.split('  ', 1)[1:]): line.split('  ', 1)[0]
                  for line in (DEST / 'SHA256SUMS').read_text().splitlines()}
        supplement = DEST / 'supplement-small'
        assert not supplement.exists()
        supplement.mkdir()
        for name in ['manifest.json', 'status.json', 'first-attempt-manifest.json', 'first-attempt-status.json',
                     'first-attempt-failure.json', 'results.csv', 'run.py', 'measurement.py', 'record_cgroup.py', 'publish.py']:
            previous.copy(ROOT / name, supplement / name)
        for path in (ROOT / 'inputs').rglob('*'):
            if path.is_file():
                previous.copy(path, supplement / path.relative_to(ROOT))
        for n in [8, 16, 32, 64]:
            for name in [f'baseline-size{n}.json', f'size{n}-complete.json']:
                previous.copy(ROOT / name, supplement / name)
        top_names = {'reference-request.json', 'request.json', 'request-diff.json', 'metrics.json', 'resources.json',
                     'command.json', 'cell.json', 'engine.log', 'identifier.json', 'identifier.log',
                     'prove_d5.sby', 'prove_d5.stdout', 'smtbmc-output.sh'}
        for path in (ROOT / 'runs-r2').rglob('*'):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT / 'runs-r2')
            parts = rel.parts
            if path.name == 'design.v' or path.suffix == '.smt2':
                continue
            include = ('check' not in parts and path.suffix in ('.json', '.txt'))
            if 'check' in parts:
                index = parts.index('check')
                include = (len(parts) == index + 2 and path.name in top_names) or (
                    'prove_d5.work' in parts and (path.suffix in ('.log', '.txt', '.ys') or path.name in ('status', 'config.sby')))
            if include:
                previous.copy(path, supplement / rel)
        for path in (ROOT / 'runs').rglob('*'):
            if path.is_file() and path.suffix in ('.json', '.txt'):
                previous.copy(path, supplement / 'failed-source-path-check' / path.relative_to(ROOT / 'runs'))
        rows = old + small
        fields = list(old[0]) + ['input_origin', 'baseline_source', 'baseline_tool_status', 'baseline_engine_verdict']
        for row in rows:
            n = int(row['size'])
            if n <= 64:
                matches = [d for (size, trial), d in diagnostics.items()
                           if size == n and (row['trial'] == 'median' or trial == int(row['trial']))]
                for key in diagnostics[(8, 1)]:
                    values = [d[key] for d in matches]
                    row[key] = statistics.median(values) if all(v is not None for v in values) else None
                baseline = json.loads((ROOT / f'baseline-size{n}.json').read_text())['original_row']
                row.update(input_origin='reconstructed-request; size-specific stored spec' if n < 64 else 'reconstructed-request; original128spec with size64 mask port widths',
                           baseline_source='benchmark/plena-scaling/results.csv: top/kind engine_s and engine_peak_gb',
                           baseline_tool_status=baseline['status'], baseline_engine_verdict=baseline['engine_verdict'])
            else:
                row.update(input_origin='original archived request/spec', baseline_source='baseline-direct-results.csv',
                           baseline_tool_status='finished', baseline_engine_verdict='proved-by-induction')
        rows.sort(key=lambda r: (int(r['size']), 4 if r['trial'] == 'median' else int(r['trial'])))
        with (DEST / 'results.csv').open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        medians = [r for r in rows if r['trial'] == 'median']
        assert len(rows) == 28 and len(medians) == 7
        text = 'size | subtree check median (s) | subtree cgroup peak median (MiB) | baseline (s) | baseline peak (GiB)\n--- | --- | --- | --- | ---\n'
        for row in medians:
            text += f"{row['size']} | {float(row['check_wall_s']):.2f} | {float(row['peak_cgroup_gib'])*1024:.2f} | {row['baseline_wall_s']} | {row['baseline_peak_cgroup_gib']}\n"
        text += '\n全部七个规模各三次，共 21 次有效检查，均 proved-by-induction，depth=5、k=3。每个子树均为 3 个模块、5359 行。每个规模的三次原值与各项独立中位数见 results.csv。\n'
        text += '8、16、32、64 为用户在原始 request 缺失后明确要求补跑的新测量。8/16/32 的规范直接复用此前保存的各规模 local_spec.sv，64 从原128规范仅适配两个 vector mask 端口位宽，assertion 和 reset premise 不变；新 solve request 沿用原引擎、时钟/复位和阶段设置。重建详情、原型和 SHA 在 supplement-small/manifest.json、inputs/ 中，未覆盖历史 request 或规范。128/256/512 仍是前批使用原始归档 request/spec 的测量，数值保持不变。\n'
        text += '网表与工具：小规模复用按原冻结 RTL/生成脚本恢复的网表，64 用保留网表；各次 source_sha256 及提取元数据已记录。consflow_sby 为同一冻结 6c6fbfa 构建，四项运行时哈希与前批一致。上游 run_checks.py 不变，只有外层测量目录与 systemd unit 名不同。未改工具或 RTL，未跑 lowering、baseline 或门数统计。\n'
        text += '时间：check_wall_s 由原脚本 /usr/bin/time 记录完整 consflow_sby cell，包含读子树、建模与求解，排除子树提取和 systemd 启动。extraction_wall_s、extraction_maxrss_kib 单列，每次重新提取；不并入检查时间。\n'
        text += '内存：peak_cgroup_gib 取每次独立 cgroup 的 memory.peak，包含原检查脚本、全部子进程与该 cgroup 文件缓存，不含提取或其他实验。表中局部内存换算成 MiB；baseline 列为 GiB。ExecStopPost 保存内核回执。\n'
        text += 'solver_log_elapsed_s 是并行 basecase/induction 日志各自耗时的较大值，日志只有整秒精度，0 表示不足一整秒。sby_stage_wall_s 是整个 SBY 阶段，单独保留。\n'
        text += 'baseline：8～64 引用同机原 results.csv 的 top/kind engine_s、engine_peak_gb（原 collect.py 除以 2**30），128～512 引用同机 baseline-direct-results.csv。16/32/64 的旧求解器均 proved，但旧 Veval 常量绑定匹配 bug 使工具记 unknown；保留 baseline_tool_status/engine_verdict 和原始行，不修此 bug，不把 unknown 隐去。\n'
        text += '意外现象：512 的完整局部检查仍需约 48.33 s；旧 Yosys 模型生成阶段约 99% CPU 时间用在三轮 CHECK，求解日志不足一秒。局部内存约 68～89 MiB，但不能把检查时间写成完全不随规模变化。原始组合环告警、最终关系 SCC-zero 回执及 PASS 日志都保存，不为降低数字修改流程。\n'
        text += '小规模准备过程中有一次符号链接路径一致性检查失败，未进入工具求解；改为不复制数据的硬链接后，在新目录完成三次有效检查。该前置失败的回执单独保留，未覆盖或算作证明结果。\n'
        text += '机器 gala2：2×AMD EPYC9355，64 物理核、128 逻辑 CPU，1511.4 GiB RAM。OSS CAD Suite2025-06-04，Yosys0.53+81 c21cd300a，Boolector3.2.4。子树检查之间串行、nice10；RedMulE 继续运行，全部实验共享 1 TB 内核硬上限、swap0。未清系统缓存。所有旧/新 SMT2 留在服务器，Git 只存小型回执、输入规范和压缩日志，不存大网表。\n'
        (DEST / 'REPORT.txt').write_text(text)
        for (rel,), expected in frozen.items():
            if rel not in ('results.csv', 'REPORT.txt'):
                assert digest(DEST / rel) == expected, rel
        all_files = sorted(p for p in DEST.rglob('*') if p.is_file() and p != DEST / 'SHA256SUMS')
        (DEST / 'SHA256SUMS').write_text(''.join(digest(p) + '  ' + str(p.relative_to(DEST)) + '\n' for p in all_files))
        for line in (DEST / 'SHA256SUMS').read_text().splitlines():
            expected, rel = line.split('  ', 1)
            assert digest(DEST / rel) == expected
        paths = [str(p.relative_to(REPO)) for p in DEST.rglob('*') if p.is_file()]
        subprocess.run(['git', 'add', '-f', '--', *paths], cwd=REPO, check=True)
        staged = subprocess.check_output(['git', 'diff', '--cached', '--name-only'], cwd=REPO, text=True).splitlines()
        assert all(p.startswith(str(REL) + '/') for p in staged)
        subprocess.run(['git', 'diff', '--cached', '--check', '--', str(REL / 'REPORT.txt'), str(REL / 'supplement-small/run.py'), str(REL / 'supplement-small/publish.py')], cwd=REPO, check=True)
        subprocess.run(['git', '-c', 'user.name=Codex', '-c', 'user.email=codex@openai.com', 'commit', '--quiet',
                        '-m', 'Complete subtree local proof measurements at sizes 8 through 64'], cwd=REPO, check=True)
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
        subprocess.run(['git', 'push', 'origin', 'HEAD:plena-scaling-results'], cwd=REPO, check=True)
        remote = subprocess.check_output(['git', 'ls-remote', 'origin', 'refs/heads/plena-scaling-results'], cwd=REPO, text=True).split()[0]
        assert remote == commit
        receipt = {'status': 'pushed', 'commit': commit, 'remote_verified': True, 'sizes': [8,16,32,64,128,256,512], 'successful_checks': 21}
        (ROOT / 'publish-status.json').write_text(json.dumps(receipt, indent=2) + '\n')
        print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
