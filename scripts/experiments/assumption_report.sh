#!/usr/bin/env bash
# Export assumption arrival and generated Job environments from existing data.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
run=$(realpath -- "${1:?run directory below experiment/}")
[[ $run == "$root/experiment/"* && -s $run/full/log/consflow.sqlite && -s $run/full/jobs/index.json ]] || {
  echo 'Expected a prepared run under veval/experiment/.' >&2; exit 2;
}
mkdir -p -- "$run/tables"
cd -- "$run"
sqlite3 -readonly -cmd '.timeout 30000' full/log/consflow.sqlite ".read $root/scripts/experiments/assumptions.sql"
printf 'Assumption source, arrival and Job-environment CSVs: %s/tables/\n' "$run"
