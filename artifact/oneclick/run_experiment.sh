#!/usr/bin/env bash
# One command for one explicit-budget ConsFlow experiment.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$ROOT"

usage() {
    cat <<'EOF'
Usage:
  artifact/oneclick/run_experiment.sh --bench NAME \
      --memory GiB --cores N --timeout S [options]
  artifact/oneclick/run_experiment.sh --verilog design.v --spec boundary.sv \
      --top TOP --name NAME --memory GiB --cores N --timeout S [options]

Options:
  -I DIR                    Verilog include directory (repeatable; new design mode)
  -D NAME=VALUE             Verilog define (repeatable; new design mode)
  --escalate sby            Enable the documented sby ladder
  --escalate-timeout S      Override one ladder-stage timeout
  --validate-premises       Run premise validation with the same budget
  --run-id ID               Output identifier (default: oneclick-<timestamp>)
  --figures                 Render optional matplotlib figures

The memory, cores, and timeout are required for every run: they are the
experiment's benchmark-specific budget, not package-wide defaults.
EOF
}

die() {
    echo "oneclick: $*" >&2
    exit 2
}

BENCH=""
VERILOG=""
SPEC=""
TOP=""
NAME=""
MEMORY=""
CORES=""
TIMEOUT=""
ESCALATE=""
ESCALATE_TIMEOUT=""
RUN_ID=""
VALIDATE_PREMISES=0
FIGURES=0
INCLUDES=()
DEFINES=()

need_value() {
    [[ $# -ge 2 ]] || die "$1 needs a value"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --bench) need_value "$@"; BENCH=$2; shift 2 ;;
        --verilog) need_value "$@"; VERILOG=$2; shift 2 ;;
        --spec) need_value "$@"; SPEC=$2; shift 2 ;;
        --top) need_value "$@"; TOP=$2; shift 2 ;;
        --name) need_value "$@"; NAME=$2; shift 2 ;;
        --memory) need_value "$@"; MEMORY=$2; shift 2 ;;
        --cores) need_value "$@"; CORES=$2; shift 2 ;;
        --timeout) need_value "$@"; TIMEOUT=$2; shift 2 ;;
        --escalate) need_value "$@"; ESCALATE=$2; shift 2 ;;
        --escalate-timeout) need_value "$@"; ESCALATE_TIMEOUT=$2; shift 2 ;;
        --run-id) need_value "$@"; RUN_ID=$2; shift 2 ;;
        -I) need_value "$@"; INCLUDES+=("$2"); shift 2 ;;
        -D) need_value "$@"; DEFINES+=("$2"); shift 2 ;;
        --validate-premises) VALIDATE_PREMISES=1; shift ;;
        --figures) FIGURES=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "unknown option: $1" ;;
    esac
done

if [[ -n "$BENCH" ]]; then
    [[ -z "$VERILOG$SPEC$TOP$NAME" ]] || die "--bench cannot be combined with --verilog/--spec/--top/--name"
    [[ ${#INCLUDES[@]} -eq 0 && ${#DEFINES[@]} -eq 0 ]] || die "-I/-D require new-design mode"
else
    [[ -n "$VERILOG" && -n "$SPEC" && -n "$TOP" && -n "$NAME" ]] || {
        usage >&2
        die "give --bench, or all of --verilog/--spec/--top/--name"
    }
    BENCH=$NAME
fi
[[ "$MEMORY" =~ ^[1-9][0-9]*$ ]] || die "--memory must be a positive integer GiB"
[[ "$CORES" =~ ^[1-9][0-9]*$ ]] || die "--cores must be a positive integer"
[[ "$TIMEOUT" =~ ^[1-9][0-9]*$ ]] || die "--timeout must be a positive integer seconds"
[[ -z "$ESCALATE_TIMEOUT" || "$ESCALATE_TIMEOUT" =~ ^[1-9][0-9]*$ ]] || die "--escalate-timeout must be a positive integer seconds"
[[ -z "$ESCALATE" || "$ESCALATE" == "sby" ]] || die "--escalate accepts only sby"
(( MEMORY <= 128 )) || die "--memory exceeds the 128 GiB experiment safety ceiling"
[[ "$BENCH" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ && "$BENCH" != *..* ]] || die "invalid benchmark name: $BENCH"

if [[ -z "$RUN_ID" ]]; then
    RUN_ID="oneclick-$(date +%Y%m%d-%H%M%S)"
fi
[[ "$RUN_ID" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ && "$RUN_ID" != *..* ]] || die "invalid --run-id: $RUN_ID"

RUN_ROOT="$ROOT/artifact/runs/$RUN_ID"
RUN_LOG="$ROOT/log/runs/$RUN_ID/$BENCH"
BASELINE_LOG="$ROOT/log/runs/$RUN_ID/${BENCH}-baseline"
RUN_PRODUCTS="$ROOT/Result/runs/$RUN_ID/$BENCH"
FROZEN_ROOT="${CONSFLOW_FROZEN_ROOT:-$ROOT}"
[[ -d "$FROZEN_ROOT/log" && -d "$FROZEN_ROOT/Result" ]] || die "frozen ledger root has no log/ and Result/: $FROZEN_ROOT"
[[ ! -e "$RUN_ROOT" && ! -e "$ROOT/log/runs/$RUN_ID" && ! -e "$ROOT/Result/runs/$RUN_ID" ]] || die "run id already exists: $RUN_ID"
mkdir -p "$RUN_ROOT/tables" "$RUN_ROOT/figures"
STEPS="$RUN_ROOT/steps.log"

{
    echo "# ConsFlow one-click steps"
    echo "run_id: $RUN_ID"
    echo "bench: $BENCH"
    echo "budget: $TIMEOUT s / $MEMORY GiB / $CORES cores"
    echo "started: $(date -Is)"
} > "$STEPS"

run_step() {
    local name=$1
    shift
    local started finished rc
    started=$(date +%s)
    echo "step: $name start=$(date -Is)" >> "$STEPS"
    set +e
    "$@" >> "$STEPS" 2>&1
    rc=$?
    set -e
    finished=$(date +%s)
    echo "step: $name exit_code=$rc wall_s=$((finished - started)) finish=$(date -Is)" >> "$STEPS"
    return "$rc"
}

run_step frozen-mtime-before python3 "$ROOT/artifact/oneclick/frozen_mtime.py" \
    snapshot --root "$FROZEN_ROOT" --output "$RUN_ROOT/frozen-mtimes-before.json"

if [[ ! -x "$ROOT/build/veval" ]] || [[ -n $(find "$ROOT/src" -type f -newer "$ROOT/build/veval" -print -quit) ]]; then
    run_step build make -C "$ROOT" build
else
    echo "step: build skipped (build/veval is current)" >> "$STEPS"
fi

if [[ -n "$VERILOG" ]]; then
    prepare=(python3 "$ROOT/artifact/oneclick/prepare_benchmark.py" --verilog "$VERILOG" \
             --spec "$SPEC" --top "$TOP" --name "$NAME")
    for include in "${INCLUDES[@]}"; do prepare+=(-I "$include"); done
    for define in "${DEFINES[@]}"; do prepare+=(-D "$define"); done
    run_step netlist "${prepare[@]}"
else
    NETLIST_SCRIPT="$ROOT/benchmark/$BENCH/rtl/netlist.sh"
    [[ -x "$NETLIST_SCRIPT" ]] || die "no executable netlist script: $NETLIST_SCRIPT"
    run_step netlist "$NETLIST_SCRIPT"
fi

MEMORY_BYTES=$((MEMORY * 1024 * 1024 * 1024))
ENFORCEMENT="tool-cap-only"
if command -v systemd-run >/dev/null 2>&1; then
    probe_started=$(date +%s)
    echo "step: budget-cgroup-probe start=$(date -Is)" >> "$STEPS"
    set +e
    systemd-run --user --scope -p "MemoryMax=$MEMORY_BYTES" -- /usr/bin/true >> "$STEPS" 2>&1
    probe_rc=$?
    set -e
    echo "step: budget-cgroup-probe exit_code=$probe_rc wall_s=$(($(date +%s) - probe_started)) finish=$(date -Is)" >> "$STEPS"
    if [[ $probe_rc -eq 0 ]]; then
        ENFORCEMENT="cgroup"
    fi
fi
if [[ "$ENFORCEMENT" != "cgroup" ]] && command -v prlimit >/dev/null 2>&1; then
    ENFORCEMENT="prlimit"
fi
echo "budget enforcement: $ENFORCEMENT" >> "$STEPS"
BUDGET_CAPTION="$TIMEOUT s / $MEMORY GiB / $CORES cores; enforced by $ENFORCEMENT"
if (( CORES > 1 )); then
    BUDGET_CAPTION+="; driver attempts remain serial"
fi

DRIVER=(python3 "$ROOT/scripts/consflow.py" all --bench "$BENCH" --run-id "$RUN_ID" \
        --prove-timeout "$TIMEOUT" --prove-memory "$MEMORY" --cores "$CORES")
[[ -z "$ESCALATE" ]] || DRIVER+=(--escalate "$ESCALATE")
[[ -z "$ESCALATE_TIMEOUT" ]] || DRIVER+=(--escalate-timeout "$ESCALATE_TIMEOUT")
(( VALIDATE_PREMISES == 0 )) || DRIVER+=(--validate-premises)
LAUNCH=(taskset -c "0-$((CORES - 1))" env "CONSFLOW_BUDGET_ENFORCEMENT=$ENFORCEMENT" "${DRIVER[@]}")
if [[ "$ENFORCEMENT" == "cgroup" ]]; then
    LAUNCH=(systemd-run --user --scope -p "MemoryMax=$MEMORY_BYTES" -- "${LAUNCH[@]}")
elif [[ "$ENFORCEMENT" == "prlimit" ]]; then
    LAUNCH=(prlimit "--as=$MEMORY_BYTES" -- "${LAUNCH[@]}")
fi
run_step consflow-all python3 "$ROOT/artifact/oneclick/resource_watch.py" \
    --limit-gib 128 --samples "$RUN_ROOT/resource-samples.tsv" \
    --summary "$RUN_ROOT/resource-summary.json" -- "${LAUNCH[@]}"

generate_tables() {
    local generator
    for generator in \
        artifact/baseline/baseline_table.py \
        artifact/baseline/mem_by_depth.py \
        artifact/rq/rq1_tables.py artifact/rq/rq2_tables.py \
        artifact/rq/rq3_tables.py artifact/rq/rq4_tables.py; do
        python3 "$ROOT/$generator" --log "$RUN_LOG" --baseline-log "$BASELINE_LOG" \
            --products "$RUN_PRODUCTS" --out-dir "$RUN_ROOT/tables" --bench "$BENCH" \
            --budget "$BUDGET_CAPTION"
    done
    cp "$RUN_LOG/report.md" "$RUN_ROOT/tables/report.md"
    cp "$RUN_LOG/report.json" "$RUN_ROOT/tables/report.json"
}
run_step tables generate_tables

if (( FIGURES == 1 )); then
    run_step figures python3 "$ROOT/artifact/oneclick/make_figures.py" \
        --tables "$RUN_ROOT/tables" --out-dir "$RUN_ROOT/figures" --bench "$BENCH" \
        --budget "$BUDGET_CAPTION"
else
    echo "figures skipped: not requested" > "$RUN_ROOT/figures/SKIPPED.md"
    echo "step: figures skipped (not requested)" >> "$STEPS"
fi

run_step summary python3 "$ROOT/artifact/oneclick/write_summary.py" \
    --run-dir "$RUN_ROOT" --report "$RUN_LOG/report.json" --bench "$BENCH" \
    --budget "$BUDGET_CAPTION"
run_step frozen-mtime-after python3 "$ROOT/artifact/oneclick/frozen_mtime.py" \
    check --root "$FROZEN_ROOT" --before "$RUN_ROOT/frozen-mtimes-before.json" \
    --output "$RUN_ROOT/frozen-mtimes-after.json"

echo "finished: $(date -Is)" >> "$STEPS"
echo "oneclick: wrote $RUN_ROOT/SUMMARY.md"
