#!/usr/bin/env bash
# Exercise the saved PLENA stage cancellation on an isolated database copy.
# Reuse-only mode forbids new solver attempts; a nonexistent qualifier proves
# that the 41 completed chains are not requalified. No RTL is invented.
set -Eeuo pipefail
repo=$(pwd)
runtime=/home/magna/Projects/research/veval
experiment=${1:-/home/magna/Projects/research/veval-runs/isca-20261004-01}
old="$experiment/operator/native-replay-v1/PLENA_full/work"
original_db="$experiment/operator/qualification-native-v1/plena-db/consflow.sqlite"
mkdir -p "$repo/test-output/qualification"
output=$(mktemp -d "$repo/test-output/qualification/replay-resume-XXXXXX")
mkdir "$output/work"
printf 'Evidence: %s\n' "$output"
sqlite3 "$original_db" ".backup '$output/design.sqlite'"
cp "$old/replay.json" "$output/work/replay.json"
jq -e '.completed_chains==41 and .complete==false' "$old/replay.json" >/dev/null
sqlite3 "$output/design.sqlite" <<SQL
BEGIN;
UPDATE replay_sessions SET name='$output/work' WHERE name='$old';
UPDATE replay_inputs SET session='$output/work' WHERE session='$old';
UPDATE replay_jobs SET session='$output/work' WHERE session='$old';
UPDATE replay_chains SET session='$output/work' WHERE session='$old';
COMMIT;
SQL
jq '.chains' "$old/replay.json" > "$output/chains-before.json"
for repetition in 1 2; do
    if "$repo/build/consflow_replay" --database "$output/design.sqlite" \
        --jobs "$experiment/operator/native-replay-v1/PLENA_full/jobs" --work "$output/work" \
        --arm local --initial-ledger "$experiment/operator/native-continuation-v1/PLENA_full/lift.json" \
        --runtime "$runtime" --manifest "$experiment/manifest.json" \
        --qualifier "$output/must-not-run-qualification" \
        --process-helper "$repo/scripts/experiments/replay_process.py" --reuse-only true \
        > "$output/repeat-$repetition.log" 2>&1; then
        printf 'Expected a refusal before the first new solver attempt\n' >&2
        exit 1
    fi
    grep -qF 'reuse-only check would require a new solver attempt' "$output/repeat-$repetition.log"
    jq '.chains' "$output/work/replay.json" > "$output/chains-after.json"
    cmp "$output/chains-before.json" "$output/chains-after.json"
    jq -e '.resumed_chains==41 and .completed_chains==41 and .cap.stage_timeout_s==null and
           (.interrupted_commands|length)==1 and
           ((.interrupted_ancestor_wall_s-98.68270444404334)|fabs)<0.000001 and
           ((.cumulative_ancestor_wall_s-.completed_ancestor_wall_s-.interrupted_ancestor_wall_s)|fabs)<0.000001 and
           (.executed_jobs|length)==0' "$output/work/replay.json" >/dev/null
    test "$(sqlite3 "$output/design.sqlite" "SELECT count(*) FROM replay_jobs WHERE status='complete';")" = 82
    test "$(sqlite3 "$output/design.sqlite" "SELECT count(*) FROM replay_jobs WHERE status='pending';")" = 1
    test "$(sqlite3 "$output/design.sqlite" "SELECT count(*) FROM replay_interruptions;")" = 1
done
printf 'Interrupted attempt retained once; 82 completed Jobs and 41 chains preserved across two resumes.\n'
