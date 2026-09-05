#!/usr/bin/env bash
# Build the image from a small, self-contained context.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
TAG=consflow-artifact

usage() {
    echo "usage: artifact/oneclick/build_image.sh [--tag IMAGE]"
}

if [[ "${1:-}" == "--tag" ]]; then
    [[ $# -eq 2 ]] || { usage >&2; exit 2; }
    TAG=$2
elif [[ $# -ne 0 ]]; then
    usage >&2
    exit 2
fi

CONTEXT=$(mktemp -d /tmp/consflow-image-context.XXXXXX)
trap 'rm -rf "$CONTEXT"' EXIT

rsync -a \
    --exclude=.git --exclude=.dockerignore --exclude=build --exclude=log --exclude=Result \
    --exclude=artifact/runs --exclude=benchmark/tiny-tpu-copy \
    --exclude='**/__pycache__' --exclude='*.pyc' \
    "$ROOT/" "$CONTEXT/"
mkdir -p "$CONTEXT/frozen/log"

copy_file() {
    local relative=$1
    local target="$CONTEXT/frozen/$relative"
    mkdir -p "$(dirname "$target")"
    cp -p "$ROOT/$relative" "$target"
}

copy_cells() {
    local bench=$1 file relative
    while IFS= read -r -d '' file; do
        relative=${file#"$ROOT/"}
        copy_file "$relative"
    done < <(find "$ROOT/log/$bench/sby" -type f -name cell.json -print0)
}

for bench in coral-npu PLENA_full tiny-tpu; do
    copy_file "log/$bench/verdicts.json"
    copy_file "log/$bench/transport.json"
    copy_file "log/$bench/discharge.json"
    copy_cells "$bench"
done
copy_file log/tiny-tpu/premise_validation.json

for arm in PLENA_full coral-npu coral-npu-wholedesign tiny-tpu; do
    copy_file "log/redemption-20260813/$arm/verdicts.json"
    copy_file "log/redemption-20260813/$arm/redemption.jsonl"
done
for target in "$ROOT"/log/redemption-20260813/*.tsv; do
    copy_file "${target#"$ROOT/"}"
done
copy_file log/redemption-20260815-plena-wholechip/verdicts.json
copy_file log/redemption-20260815-plena-wholechip/redemption.jsonl

for bench in coral-npu PLENA_full tiny-tpu; do
    copy_file "log/n5b-20260823/$bench/symeval.json"
done
for bench in coral-npu PLENA_full tiny-tpu; do
    copy_file "log/premise-validation-$bench/premise_validation.json"
done
copy_file log/premise-validation-tiny-tpu-batched/premise_validation.json
copy_file log/console/coral-npu-e4-20260811.out
copy_file log/console/PLENA_full-e4-20260810.out
copy_file log/console/assume-ab-20260812.out

rsync -a --exclude=runs "$ROOT/Result/" "$CONTEXT/frozen/Result/"
"${CONTAINER_CLI:-docker}" build --tag "$TAG" \
    --file "$ROOT/artifact/oneclick/Dockerfile" "$CONTEXT"
