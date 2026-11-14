#!/usr/bin/env python3
"""Validate completed receipts, add log-derived diagnostics, and compress generation logs."""
import csv
import hashlib
import json
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
assert json.loads((ROOT / 'status.json').read_text())['status'] == 'finished'
subprocess.run(['/usr/bin/python3', str(ROOT / 'diagnose.py')], stdout=subprocess.DEVNULL, check=True)
diagnostics = json.loads((ROOT / 'model-stage-diagnostics.json').read_text())['records']
assert len(diagnostics) == 9
for result in ROOT.glob('runs/trial-*/size*/trial-result.json'):
    row = json.loads(result.read_text())
    check = result.parent / 'check'
    reference = json.loads((check / 'reference-request.json').read_text())
    request = json.loads((check / 'request.json').read_text())
    assert set(reference) == set(request)
    assert {k for k in reference if reference[k] != request[k]} == {'design_files', 'work_dir'}
    assert hashlib.sha256(Path(request['product']).read_bytes()).hexdigest() == row['local_spec_sha256']
    assert row['module_count'] == 3 and row['module_lines'] == 5359
    assert row['proof_k'] == 3 and row['proved_depth'] == 5
    assert row['verdict'] == 'proved-by-induction'
    cgroup = json.loads((result.parent / 'cgroup.json').read_text())
    assert cgroup['service_result'] == 'success'
    assert row['peak_cgroup_bytes'] == int(cgroup['memory.peak'])
    assert row['peak_cgroup_gib'] == row['peak_cgroup_bytes'] / 2**30
    cell = json.loads((check / 'cell.json').read_text())
    assert cell['wrapper']['asserts'] == ['m_mm__read_orientation']
    assert cell['wrapper']['assume_count'] == 0
    assert cell['stages'][-1]['internal_design_relations']['scc_zero'] is True
    assert cell['stages'][-1]['internal_design_relations']['no_added_temporal_state_or_init'] is True

path = ROOT / 'results.csv'
rows = list(csv.DictReader(path.open()))
assert len(rows) == 12
extra = ['model_yosys_user_cpu_s', 'model_yosys_system_cpu_s', 'model_check_cpu_pct_rounded',
         'model_check_passes', 'model_check_cpu_s_rounded', 'logic_loop_warning_count_in_model_log']
fields = list(rows[0]) + [key for key in extra if key not in rows[0]]
for row in rows:
    matches = [d for d in diagnostics if d['size'] == int(row['size']) and (row['trial'] == 'median' or d['trial'] == int(row['trial']))]
    for key in extra:
        values = [d[key] for d in matches]
        assert values and all(v is not None for v in values), (row['size'], key)
        row[key] = statistics.median(values)
with path.open('w', newline='') as stream:
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

report = ROOT / 'REPORT.txt'
text = report.read_text()
if '意外现象与处理：' not in text:
    text += '\n意外现象与处理：内存维持在约 77–89 MiB，但检查时间随规模上涨：128 为 1.75 s，256 为 6.85 s，512 为 48.33 s（均为三次中位数）。512 的 design.log 显示 99% 的 Yosys CPU 时间花在三轮 CHECK，约 47 CPU s，求解器日志不足一整秒。不能把这组结果写成时间完全不随规模变化。原始建模日志含组合逻辑环诊断；最终后端关系回执的 SCC-zero 为 true，九次均 proved-by-induction。没有为压低数字改脚本流程、工具、RTL 或规范。完整诊断见 model-stage-diagnostics.json 和压缩 SBY/Yosys 日志。\n'
    text += '\n执行顺序为 128、512、256，在等待 256 网表生成时先利用已有 512 网表；每次只进行一个子树检查。检查脚本来自 eea278e，字节与上游一致。\n'
report.write_text(text)

retention = []
for n in [128, 256]:
    path = Path('/var/tmp/plena-recovery-20261112-leiqi/kit') / f'work/size{n}/netlist/run.log'
    if not path.exists():
        continue
    with path.open('rb') as stream:
        original_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    compressed = path.with_name(path.name + '.zst')
    subprocess.run(['zstd', '-q', '-3', '-T1', '--keep', str(path)], check=True)
    process = subprocess.Popen(['zstd', '-qdc', str(compressed)], stdout=subprocess.PIPE)
    restored = hashlib.file_digest(process.stdout, 'sha256').hexdigest()
    assert process.wait() == 0 and restored == original_sha
    retention.append({'path': str(path), 'original_bytes': path.stat().st_size, 'sha256': original_sha,
                      'retained_zstd': str(compressed), 'compressed_bytes': compressed.stat().st_size,
                      'roundtrip_hash_verified': True})
    path.unlink()
(ROOT / 'generation-log-retention.json').write_text(json.dumps({'action': 'Compress only newly regenerated verbose logs after input and proof verification.', 'SMT2_models_deleted': False, 'netlists_deleted': False, 'files': retention}, indent=2) + '\n')
print('Validated 9 proof receipts, 3 medians, request differences, original spec hashes, cgroup peaks and final backend receipts.')
print('Raw generation log bytes compressed:', sum(row['original_bytes'] for row in retention))
