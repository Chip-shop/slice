#!/usr/bin/env bash
# Continue the adapted matrix serially. Only an explicit invocation starts work.
set -Eeuo pipefail
if [[ $# -lt 1 || $# -gt 2 || ( $# -eq 2 && $2 != --check ) ]]; then
    echo "Usage: bash scripts/experiments/continue_evaluation.sh RUN [--check]" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
run=$(realpath -- "$1")
cd "$root"
runner=(/usr/bin/python3 -B "$root/scripts/run_evaluation.py")
"${runner[@]}" check --run "$run"
if [[ ${2:-} == --check ]]; then exit 0; fi
mkdir -p "$run/operator/continuation"
exec > >(tee -a "$run/operator/continuation/workflow.txt") 2>&1
trap 'rc=$?; printf "\n[%s] Continuation EXIT=%s\n" "$(date --iso-8601=seconds)" "$rc"' EXIT

# The original pause reserved two future attempt directories with text files.
# Release only those named gates, after the read-only resume check succeeds.
/usr/bin/python3 -B - "$run" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, 'scripts')
import run_evaluation as runner
root = Path(sys.argv[1])
with runner.locked(root):
    run = runner.Run(root)
    if not (run.manifest.get('continuation') or run.manifest.get('generation_reuse')):
        raise ValueError('run adapt or remeasure before invoking this workflow')
    pause = root / 'operator/pause-20261014.json'
    if pause.exists():
        gates = []
        for gate in runner.load(pause)['gates']:
            path = Path(gate['path'])
            if not path.resolve().is_relative_to(root):
                raise ValueError('pause gate outside current run')
            if path.is_file():
                if not path.read_text().startswith('OPERATOR PAUSE '):
                    raise ValueError('unexpected file at pause gate: ' + str(path))
                gates.append(path)
        for path in gates:
            path.unlink()
        if gates:
            print('Released %d operator pause gates.' % len(gates))
PY
stage() {
    printf '\n[%s] COMMAND:' "$(date --iso-8601=seconds)"
    printf ' %q' "${runner[@]}" "$@" --run "$run"
    printf '\n'
    "${runner[@]}" "$@" --run "$run"
}
stage run --arm local
stage run --arm ablation
stage qualify --arm local
stage replay --arm local
stage report
stage run --arm all-depth
stage qualify --arm all-depth
stage report
stage run --arm direct
stage qualify --arm direct
stage report
