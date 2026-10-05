#!/usr/bin/env bash
# Integration checks reuse published real Results; no property solver runs.
set -Eeuo pipefail
repo=$(pwd)
runtime=/home/magna/Projects/research/veval
experiment=/home/magna/Projects/research/veval-runs/isca-20261004-01
output=$(mktemp -d /tmp/consflow-replay-saved-XXXXXX)
printf 'Evidence: %s\n' "$output"
for case_name in handshake root; do
    if [ "$case_name" = handshake ]; then
        original="$runtime/docs/report/evidence/lift/reproduce/replay-handshake.json"
        log="$runtime/docs/report/evidence/lift/reproduce/handshake/log"
        expected=excluded-at
    else
        original="$runtime/docs/report/evidence/evaluation-release-gate/clean-tag-v1-regressions-remaining-v1/readiness-replay/replay.json"
        log="$runtime/docs/report/evidence/evaluation-release-gate/clean-tag-v1-regressions-remaining-v1/readiness-replay/prepare/log"
        expected=root-reached
    fi
    folder="$output/$case_name"
    mkdir -p "$folder"
    jq '[.chains[0].candidate.result_ref,.chains[0].ladder[0].result_ref]' "$original" > "$folder/inputs.json"
    job=$(jq -r '.chains[0].ladder[0].job_file' "$original")
    jobs=$(dirname "$job")
    jq --slurpfile job "$job" '.config.engine=($job[0].engine|{name,method,solver,ladder}) | .config.budgets.replay.timeout_s=($job[0].engine.timeout_s // 0) | .config.budgets.replay.memory_gb=$job[0].engine.memory_gb | .config.budgets.replay.stage_timeout_s=0.000001' "$experiment/manifest.json" > "$folder/manifest.json"
    "$repo/build/consflow_qualify" import --log "$log" --database "$folder/design.sqlite" --inputs "$folder/inputs.json" --arm acceptance
    "$repo/build/consflow_qualify" --database "$folder/design.sqlite" --arm acceptance --out "$folder/initial.json" --qualification-read-cap-s 60
    for repetition in 1 2; do
        qualifier="$repo/build/consflow_qualify"
        if [ "$repetition" = 2 ]; then
            qualifier="$folder/must-not-run-qualification-again"
        fi
        "$repo/build/consflow_replay" --database "$folder/design.sqlite" --jobs "$jobs" --work "$folder/work" --arm acceptance \
            --initial-ledger "$folder/initial.json" --runtime "$runtime" --manifest "$folder/manifest.json" \
            --qualifier "$qualifier" --process-helper "$repo/scripts/experiments/replay_process.py" --reuse-only true
        jq -e --arg expected "$expected" '.complete and (.executed_jobs|length)==0 and (.chains[0].stop_reason==$expected) and .cap.stage_timeout_s==null' "$folder/work/replay.json" >/dev/null
        jq '.chains' "$folder/work/replay.json" > "$folder/chains-$repetition.json"
    done
    cmp "$folder/chains-1.json" "$folder/chains-2.json"
    jq -e '.resumed_chains==.completed_chains' "$folder/work/replay.json" >/dev/null
    if [ "$case_name" = handshake ]; then
        jq -e '.chains[0].source_effect.source_status=="verified" and .chains[0].source_effect.attributed_premise==null and .chains[0].lifted_trace==null' "$folder/work/replay.json" >/dev/null
    else
        jq -e '.chains[0].root_context.confirmed and .chains[0].source_effect.source_status=="refuted"' "$folder/work/replay.json" >/dev/null
    fi
done
printf 'Saved excluded-at and root-reached replays passed; repeat runs reused all answers.\n'
