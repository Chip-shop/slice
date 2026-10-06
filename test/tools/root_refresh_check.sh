#!/usr/bin/env bash
# Controlled copies of the saved Tiny replay/qualification exercise the
# consumer only. No fabricated hardware result is counted as evidence.
set -euo pipefail
helper=$1
replay=$2
ledger=$3
work=$4
test ! -e "$work"
mkdir -p "$work"
jq -e '.chains[0].starting_at_root' "$replay" >/dev/null
"$helper" --replay "$replay" --qualification "$ledger" --out "$work/positive.json"
selection='{cumulative_ancestor_wall_s,completed_ancestor_wall_s,interrupted_ancestor_wall_s,executed_jobs,reused_jobs,wall_s,costs:[.chains[].cost_s],ladders:[.chains[].ladder],candidates:[.chains[].candidate]}'
jq -S "$selection" "$replay" > "$work/before.json"
jq -S "$selection" "$work/positive.json" > "$work/after.json"
cmp "$work/before.json" "$work/after.json"
jq -e '.root_refresh.upgraded==3 and .root_refresh.new_solver_jobs==0' "$work/positive.json" >/dev/null
refuse() {
    if "$helper" --replay "$1" --qualification "$2" --out "$work/$3.json" >"$work/$3.txt" 2>&1; then
        printf 'FAIL: accepted controlled %s\n' "$3" >&2
        exit 1
    fi
    test ! -e "$work/$3.json"
}
jq '.chains[0].candidate.attempt_id="CONTROLLED-wrong-attempt"' "$replay" > "$work/bad-attempt.json"
refuse "$work/bad-attempt.json" "$ledger" bad-attempt-out
jq '.chains[0].candidate.job_id="CONTROLLED-wrong-job"' "$replay" > "$work/bad-job.json"
refuse "$work/bad-job.json" "$ledger" bad-job-out
cp "$ledger" "$work/failed-lift.json"
jq '.reason="CONTROLLED qualification failure"' "$ledger.qualification.json" > "$work/failed-lift.json.qualification.json"
refuse "$replay" "$work/failed-lift.json" failed-lift-out
jq '(.properties[].arms[].source.landings[] | select(.root_context != null) | .result_ref)="CONTROLLED-wrong-result"' "$ledger" > "$work/wrong-lift.json"
cp "$ledger.qualification.json" "$work/wrong-lift.json.qualification.json"
refuse "$replay" "$work/wrong-lift.json" wrong-lift-out
jq '(.properties[].arms[].source.landings[] | select(.root_context != null) | .root_context.confirmed)=false' "$ledger" > "$work/unconfirmed-lift.json"
cp "$ledger.qualification.json" "$work/unconfirmed-lift.json.qualification.json"
"$helper" --replay "$replay" --qualification "$work/unconfirmed-lift.json" --out "$work/unconfirmed.json"
jq -e '.root_refresh.upgraded==0 and .root_refresh.remaining==3' "$work/unconfirmed.json" >/dev/null
jq -S '.source_states' "$replay" > "$work/states-before.json"
jq -S '.source_states' "$work/unconfirmed.json" > "$work/states-after.json"
cmp "$work/states-before.json" "$work/states-after.json"
jq '.source_states[.chains[0].entry].status="verified"' "$replay" > "$work/conflicting-replay.json"
"$helper" --replay "$work/conflicting-replay.json" --qualification "$ledger" --out "$work/conflict.json"
jq -e '.source_states[.chains[0].entry].status=="conflict"' "$work/conflict.json" >/dev/null
printf 'Refresh: saved identities enforced, old costs preserved, unconfirmed retained, conflict preserved\n'
