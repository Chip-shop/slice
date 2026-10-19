#!/usr/bin/env bash
# Run the editable SBY sources with the existing OSS CAD Suite dependencies.
set -euo pipefail

sby_dev_repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
sby_dev_tools="${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}"
sby_dev_python="${SBY_DEV_PYTHON:-$sby_dev_tools/tabbypy3}"

if ! command -v "$sby_dev_python" >/dev/null 2>&1; then
    printf 'SBY development Python not found: %s\n' "$sby_dev_python" >&2
    printf 'Set OSS_CAD_BIN, or SBY_DEV_PYTHON to a Python with click installed.\n' >&2
    exit 1
fi

export PATH="$sby_dev_tools:$PATH"
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$sby_dev_repo/experiment/sby-dev/tmp"
mkdir -p "$TMPDIR"

exec "$sby_dev_python" -B "$sby_dev_repo/third_party/sby/sbysrc/sby.py" "$@"
