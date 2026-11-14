#!/usr/bin/env bash
# One small public lower/check workflow, with no host tools or benchmark data.
set -euo pipefail
out=${1:-/work/smoke}
task=/opt/veval/test/workflow/sby.sby
mkdir -p "$out"
yosys -V
ltl2tgba --version | head -n 1
for plugin in /opt/veval/bin/*.so; do
    yosys -Q -T -m "$plugin" -p 'help' > "$out/$(basename "$plugin").log"
done
veval lower "$task" --out "$out/lowered"
veval check "$task" --lowering "$out/lowered" --out "$out/check" \
    --strategy top --property p_clear_zeroes
python3 - "$out/check" <<'PY'
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
results = [json.loads(p.read_text()) for p in root.rglob('result.json')]
checks = [r for r in results if r.get('schema') == 'consflow-result/2']
assert len(checks) == 1, f'expected one check, found {len(checks)}'
result = checks[0]
assert result['target']['label'] == 'p_clear_zeroes', result['target']
assert (result['outcome'], result['verdict']) == ('completed', 'proved'), result['reason']
print('PASS: public lower + check, one property proved')
PY
