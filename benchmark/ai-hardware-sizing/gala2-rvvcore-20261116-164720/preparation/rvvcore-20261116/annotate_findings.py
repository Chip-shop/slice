#!/usr/bin/env python3
"""Describe existing CHECK results without changing sources or measurements."""
from pathlib import Path
import json
import re
import subprocess


def annotate(out):
    out = Path(out)
    result_path = out / 'result.json'
    if not result_path.exists():
        return None
    result = json.loads(result_path.read_text())
    log = out / 'yosys.log'
    if log.exists():
        text = log.read_text()
    else:
        text = subprocess.check_output(['zstd', '-qdc', str(log) + '.zst'], text=True)
    check_sections = re.split(r'^\d+\. Executing CHECK pass[^\n]*\n', text, flags=re.M)
    final = check_sections[-1]
    warnings = [line for line in final.splitlines() if line.startswith('Warning:')]
    summary = re.search(r'Found and reported (\d+) problems\.', final)
    assert summary, 'Missing final CHECK summary'
    problems = int(summary.group(1))
    assert problems == result['structural_check_problems']
    assert len(warnings) == problems, (len(warnings), problems)
    groups = {}
    for line in warnings:
        m = re.search(r'Wire (.+?)(?: \[\d+\])? is used but has no driver\.', line)
        key = m.group(1) if m else line
        groups[key] = groups.get(key, 0) + 1
    if not problems:
        explanation = 'The final Yosys CHECK reports zero problems.'
    elif (result['top'] == 'RvvCore' and problems == 38 and
          set(groups.values()) == {1, 5, 32} and
          all('async_frd_' in name for name in groups)):
        explanation = (
            'All 38 findings are undriven floating-point writeback output bits: '
            'async_frd_valid (1), async_frd_addr (5), async_frd_data (32). '
            'Source inspection explains this: RvvCore.sv keeps these top-level outputs '
            'and their assignments, while the backend FP port connections are guarded '
            'by ZVE32F_ON, which is intentionally undefined for this integer benchmark. '
            'No RTL fix or tie-off was applied. Structural CHECK is recorded as failed; '
            'complete AIG mapping is a separate result.')
    else:
        explanation = 'The final Yosys CHECK reports findings; see the unmodified warning lines.'
    item = dict(
        top=result['top'], structural_check_problems=problems,
        structural_check_passed=(problems == 0),
        warning_groups=groups, final_check_warnings=warnings,
        logic_loop_reported=any('logic loop' in x.lower() for x in warnings),
        multiple_driver_reported=any('multiple conflicting drivers' in x.lower() for x in warnings),
        explanation=explanation,
        source_inspection='hdl/verilog/rvv/design/RvvCore.sv:54-58,198-208,260-265' if result['top'] == 'RvvCore' else None,
        source_rtl_modified=False,
    )
    (out / 'structural-check-details.json').write_text(json.dumps(item, indent=2) + '\n')
    return item


if __name__ == '__main__':
    for out in sorted((Path(__file__).resolve().parent / 'runs').iterdir()):
        findings = annotate(out)
        if findings is not None:
            print(json.dumps({k: findings[k] for k in ('top', 'structural_check_problems', 'warning_groups')}))
