#!/usr/bin/env bash
# Run the whole scaling experiment.
# usage: scripts/run_all.sh                       (defaults below)
#        SIZES="8 16 32 64" JOBS=2 LIMIT=3600 ENGINE=kind scripts/run_all.sh
#   ENGINE kind (k-induction, the paper's setting) or pdr (abc pdr); see run_one.sh
#   PROPS  property list (default properties.csv; properties-decode-all.csv for experiment 2)
#   SIZES  values of MLEN = VLEN
#   JOBS   runs in parallel. One run needs roughly the lowering memory in results.csv
#          (about 11 GB at size 8); choose JOBS so that JOBS x that memory fits in RAM.
#   LIMIT  solver time limit per check, in seconds (the paper uses 3600).
# Finished runs are skipped, so the script can be restarted.
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
SIZES=${SIZES:-"8 16 32 64"}; JOBS=${JOBS:-2}; LIMIT=${LIMIT:-3600}; export ENGINE=${ENGINE:-kind}
PROPS=${PROPS:-properties.csv}   # which property list to run
cd "$BUNDLE"
props() { tail -n +2 "$PROPS" | cut -d, -f2,3 | tr ',' ' '; }
for n in $SIZES; do
  scripts/gen_netlist.sh "$n" || { echo "size $n skipped (netlist failed)"; continue; }
  # Deepest first. Its whole-command timeout includes lowering, so give lowering room.
  props | xargs -P "$JOBS" -L 1 bash -c 'scripts/run_one.sh '"$n"' "$0" "$1" deepest '"$((LIMIT * 3))"
  python3 scripts/collect.py > /dev/null
  # Top: the command timeout is LIMIT plus the preparation time measured in the Deepest run of the same property.
  props | while read -r top label; do
    prep=$(python3 - "$n" "$top" "$label" <<'PY'
import csv, os, sys
n, top, label = sys.argv[1:]
p = 600.0
for r in csv.DictReader(open('results.csv')):
    if r['size'] == n and r['spec_top'] == top and r['label'] == label and r['strategy'] == 'deepest' and r['engine'] == os.environ.get('ENGINE', 'kind'):
        try: p = float(r['total_wall_s']) - float(r['engine_s'] or 0)
        except ValueError: pass
print(int(p * 1.5 + 300))
PY
)
    echo "$top $label $((LIMIT + prep))"
  done | xargs -P "$JOBS" -L 1 bash -c 'scripts/run_one.sh '"$n"' "$0" "$1" top "$2"'
  python3 scripts/collect.py | tail -n +1 | head -3
done
python3 scripts/collect.py
