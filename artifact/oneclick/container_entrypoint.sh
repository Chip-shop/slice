#!/usr/bin/env bash
set -euo pipefail

ROOT=/work/veval
cd "$ROOT"

if [[ "${1:-}" == "round0" ]]; then
    shift
    run_id="round0-$(date +%Y%m%d-%H%M%S)"
    out="$ROOT/artifact/runs/$run_id"
    mkdir -p "$out"
    exec python3 artifact/oneclick/round0.py \
        --root "$ROOT" --frozen /artifact/frozen --out "$out" \
        --golden-dir /artifact/frozen/round0-derived "$@"
fi

exec "$@"
