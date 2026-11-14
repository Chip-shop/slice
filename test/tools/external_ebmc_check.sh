#!/usr/bin/env bash
# Optional adapter regression against a separately supplied EBMC binary.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
build=$1
export EBMC_BINARY=$2
test -x "$EBMC_BINARY"
out=$root/experiment/external-ebmc-test-$$
export CONSFLOW_BUILD_DIR=$build
cd "$root"
mkdir -p "$out"
python3 test/tools/native_jobs_check.py --build "$build" --work "$out/jobs"
python3 test/tools/native_adapter_check.py --engine ebmc --build "$build" \
    --jobs-work "$out/jobs" --out "$out/adapter"
