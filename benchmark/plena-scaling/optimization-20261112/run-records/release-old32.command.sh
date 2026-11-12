#!/bin/bash
set -euo pipefail
source /home/leiqi/plena-experiment/env.sh
export CONSFLOW_ROOT=/home/leiqi/Veval-lowering-6c6fbfa
export CONSFLOW_BUILD_DIR=/home/leiqi/Veval-lowering-6c6fbfa/build-optimized
cd /home/leiqi/Veval-lowering-6c6fbfa
exec /usr/bin/time -v -o /tmp/veval-opt-gala2-20261112/release-old32/time.txt /home/leiqi/Veval-lowering-6c6fbfa/build-optimized/veval transport /tmp/plena-lowering-6c6fbfa-leiqi/work/size32/lowered/inputs/wrapper-0.sv /tmp/plena-lowering-6c6fbfa-leiqi/work/size32/lowered/inputs/design-1.sv --top plena_scaling_spec --out /tmp/veval-opt-gala2-20261112/release-old32/products --log /tmp/veval-opt-gala2-20261112/release-old32/log --placement single-path --generation-profile /tmp/veval-opt-gala2-20261112/release-old32/profile.jsonl >/tmp/veval-opt-gala2-20261112/release-old32/stdout.log 2>/tmp/veval-opt-gala2-20261112/release-old32/stderr.log
