#!/bin/bash
set -euo pipefail
source /home/leiqi/plena-experiment/env.sh
export CONSFLOW_ROOT=/home/leiqi/Veval-opt-gala2
export CONSFLOW_BUILD_DIR=/home/leiqi/plena-experiment/optimization-20261112/build-r17
cd /home/leiqi/Veval-opt-gala2
exec /usr/bin/time -v -o /tmp/veval-opt-gala2-20261112/release-new32/time.txt /home/leiqi/plena-experiment/optimization-20261112/build-r17/veval transport /tmp/plena-lowering-6c6fbfa-leiqi/work/size32/lowered/inputs/wrapper-0.sv /tmp/plena-lowering-6c6fbfa-leiqi/work/size32/lowered/inputs/design-1.sv --top plena_scaling_spec --out /tmp/veval-opt-gala2-20261112/release-new32/products --log /tmp/veval-opt-gala2-20261112/release-new32/log --placement single-path --generation-profile /tmp/veval-opt-gala2-20261112/release-new32/profile.jsonl >/tmp/veval-opt-gala2-20261112/release-new32/stdout.log 2>/tmp/veval-opt-gala2-20261112/release-new32/stderr.log
