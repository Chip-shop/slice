#!/usr/bin/env python3
"""Read completed Yosys/SBY logs without altering any experiment input."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
rows = []
for result in sorted(ROOT.glob('runs/trial-*/size*/trial-result.json')):
    trial = json.loads(result.read_text())
    check = result.parent / 'check'
    log = (check / 'prove_d5.work/model/design.log').read_text()
    cpu = re.search(r'CPU: user ([0-9.]+)s system ([0-9.]+)s', log)
    check_time = re.search(r'(\d+)% (\d+)x check \((\d+) sec\)', log)
    sby = (check / 'prove_d5.work/logfile.txt').read_text().splitlines()
    cell = json.loads((check / 'cell.json').read_text())
    rows.append({'size': trial['size'], 'trial': trial['trial'], 'check_wall_s': trial['check_wall_s'],
                 'model_yosys_user_cpu_s': float(cpu[1]) if cpu else None,
                 'model_yosys_system_cpu_s': float(cpu[2]) if cpu else None,
                 'model_check_cpu_pct_rounded': int(check_time[1]) if check_time else None,
                 'model_check_passes': int(check_time[2]) if check_time else None,
                 'model_check_cpu_s_rounded': int(check_time[3]) if check_time else None,
                 'logic_loop_warning_count_in_model_log': log.count('Warning: found logic loop'),
                 'sby_process_events': [line for line in sby if 'starting process' in line or ': finished (returncode=' in line],
                 'final_design_relations': cell['stages'][-1].get('internal_design_relations'),
                 'solver_log_elapsed_s': trial['solver_log_elapsed_s'],
                 'verdict': trial['verdict']})
report = {'purpose': 'Postprocess existing logs only; no solver runs, input changes, or time corrections.',
          'records': rows,
          'interpretation': '512 check time is dominated by the existing Yosys CHECK pass during model generation. Logic-loop diagnostics are preserved; the final backend receipt records its own checked relations/SCC-zero result and a successful induction proof. Report actual wall time unchanged. Solver logs have only integer-second resolution.'}
(ROOT / 'model-stage-diagnostics.json').write_text(json.dumps(report, indent=2) + '\n')
for row in rows:
    print({k: v for k, v in row.items() if k not in ('sby_process_events', 'final_design_relations')})
