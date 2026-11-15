#!/usr/bin/env bash
set -euo pipefail
source /home/leiqi/plena-experiment/lowering-series-355d529-20261115/size128-355d529-20261115/env.sh
/usr/bin/python3 /home/leiqi/plena-experiment/lowering-series-355d529-20261115/size128-355d529-20261115/prepare_lowering_input.py
exec /usr/bin/time -v -o /home/leiqi/plena-experiment/lowering-series-355d529-20261115/size128-355d529-20261115/lowering.time.txt /home/leiqi/Veval-lower512-20261115/build-gcc12/veval lower /var/tmp/plena-lower-series-355d529-20261115-leiqi/work/size128/lowering-input/task.sby --out /var/tmp/plena-lower-series-355d529-20261115-leiqi/work/size128/lowered -j 32
