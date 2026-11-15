#!/usr/bin/env bash
set -euo pipefail
source /home/leiqi/plena-experiment/lowering-series-355d529-20261115/size128-355d529-20261115/env.sh
exec /usr/bin/time -v -o /home/leiqi/plena-experiment/lowering-series-355d529-20261115/size128-355d529-20261115/netlist.time.txt bash /home/leiqi/Veval-lower512-20261115/benchmark/plena-scaling/scripts/gen_netlist.sh 128
