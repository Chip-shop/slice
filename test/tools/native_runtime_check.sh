#!/usr/bin/env bash
# Test-only orchestration; Python reference implementations are intentional.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
build=${1:-$root/build}
out=${2:-$root/experiment/native-runtime-test-$$}
export CONSFLOW_BUILD_DIR=$build
export OSS_CAD_BIN=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
export PATH="$OSS_CAD_BIN:$PATH"
cd "$root"
mkdir -p "$out"
python3 test/tools/native_jobs_check.py --build "$build" --work "$out/jobs"
python3 test/tools/native_sby_runtime_check.py --build "$build" --jobs-work "$out/jobs" --out "$out/sby"
python3 test/tools/native_adapter_check.py --build "$build" --jobs-work "$out/jobs" --out "$out/adapter"
python3 test/tools/native_runtime_semantics.py --build "$build" --out "$out/semantics"
python3 test/tools/relational_split_check.py --build "$build" --out "$out/relations-split"
python3 test/tools/native_process_check.py --build "$build" --out "$out/process"
python3 test/tools/native_table_check.py --build "$build" --jobs-work "$out/jobs" --out "$out/tables"
python3 test/tools/native_batch_check.py --build "$build" --out "$out/batch"
python3 test/tools/native_batch_cancel_check.py --build "$build" --campaign "$out/batch/campaign" --out "$out/batch-cancel"
python3 test/tools/observation_runtime_check.py --native --build "$build" --out "$out/observation"
printf 'Native runtime checks passed; evidence: %s\n' "$out"
