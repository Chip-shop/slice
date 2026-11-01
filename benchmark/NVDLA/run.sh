#!/usr/bin/env bash
# NVDLA on the unified veval entry. Bash arranges phases; the native tools
# own generation, Jobs, verdicts and SQL. Every action takes a fresh or
# existing STUDY directory below experiment/ and the current build.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../.." && pwd)
action=${1:-help}
if [[ $action == help ]]; then
  cat <<'HELP'
run.sh netlist STUDY         rebuild the pinned nv_full netlist into STUDY/netlist (rtl/netlist.sh)
run.sh inputs STUDY          freeze STUDY/inputs: the 200+9 source suite and the netlist, with provenance;
                             the netlist is STUDY/netlist/design.v or NVDLA_NETLIST=PATH (stated, never guessed)
run.sh check-spec STUDY      elaborate the chip and convert all 209 source entries; no solver
run.sh sample STUDY          clock-event generation of the fixed 10 assert + 9 assume sample, Jobs and inventory
run.sh prepare STUDY         full 200+9 generation and Deepest/All depth/Top/ablation arms (evaluate.sh)

HWMCC measurement: each Job in its own container, 3600 s / 120,000,000,000 bytes for its
whole process tree / 16 physical cores, all Jobs in one machine pool:
run.sh image STUDY           package the current build as STUDY/image
run.sh matrix STUDY          queue the prepared 200+9 arms (STUDY/eval/matrix)
run.sh sample-matrix STUDY   queue the sample's Deepest, All depth and Top Jobs (STUDY/sample/matrix)
run.sh measure STUDY [--sample] [--workers N --pool-memory-gb N --admission-gb N --reserve-gb N]
run.sh qualify|replay|report|pause|resume|tables STUDY [evaluate.sh options]   (the 200+9 run)

Diagnostic only (Job deadline, no Job cgroup or core set; not an HWMCC measurement):
run.sh solve STUDY PROPERTY [INSTANCE]   one sample Job (default: its Top) through the native runtime
run.sh run STUDY --arm ARM               the prepared arms through consflow_batch
Uses CONSFLOW_BUILD_DIR (default: this checkout's build/). Verification: smtbmc-multiclock, Boolector,
ladder 5/10/20.
HELP
  exit 0
fi
study=$(realpath -m -- "${2:?STUDY directory below experiment/}")
[[ $study == "$root/experiment/"* ]] || { echo 'STUDY must be below veval/experiment/' >&2; exit 2; }
build=$(realpath -- "${CONSFLOW_BUILD_DIR:-$root/build}")
export CONSFLOW_BUILD_DIR=$build
export OSS_CAD_BIN=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
export PATH="$OSS_CAD_BIN:$HOME/.local/bin:$PATH"
source "$root/scripts/experiments/resources.sh"
inputs=$study/inputs spec=$study/inputs/nvdla_spec.sv design=$study/inputs/design.v
need_inputs() {
  [[ -s $spec && -s $design && -s $inputs/provenance.txt ]] || {
    echo "No frozen inputs in $inputs; run: run.sh inputs $study" >&2; exit 2; }
  cmp -s "$here/spec/nvdla_spec.sv" "$spec" || { echo 'Source suite changed; use a new STUDY.' >&2; exit 2; }
}
case $action in
  netlist) exec bash "$here/rtl/netlist.sh" "$study" ;;
  inputs)
    netlist=${NVDLA_NETLIST:-$study/netlist/design.v}
    [[ -s $netlist ]] || { echo "No netlist at $netlist; run: run.sh netlist $study, or set NVDLA_NETLIST" >&2; exit 2; }
    [[ $(grep -c ': assert property' "$here/spec/nvdla_spec.sv") == 200 &&
       $(grep -c ': assume property' "$here/spec/nvdla_spec.sv") == 9 ]]
    if [[ -e $inputs ]]; then
      cmp -s "$here/spec/nvdla_spec.sv" "$spec" && cmp -s "$netlist" "$design" || {
        echo 'Inputs already frozen with different content; use a new STUDY.' >&2; exit 2; }
      exit 0
    fi
    mkdir -p "$inputs"
    cp --reflink=auto "$here/spec/nvdla_spec.sv" "$spec"
    cp --reflink=auto "$(realpath -- "$netlist")" "$design"
    source "$here/rtl/upstream.env"
    {
      printf 'source_suite\tbenchmark/NVDLA/spec/nvdla_spec.sv\t%s\n' "$(sha256sum < "$spec" | cut -c1-64)"
      printf 'netlist\t%s\t%s\n' "$(realpath -- "$netlist")" "$(sha256sum < "$design" | cut -c1-64)"
      printf 'netlist_recipe\tbenchmark/NVDLA/rtl/netlist.sh (EMULATION RAM, DESIGNWARE_NOEXIST, bounded leading-sign patch)\n'
      printf 'upstream\t%s\t%s\t%s\n' "$NVDLA_URL" "$NVDLA_COMMIT" "$NVDLA_CONFIG"
    } > "$inputs/provenance.txt"
    chmod -R a-w "$inputs"
    cat "$inputs/provenance.txt"
    ;;
  check-spec)
    need_inputs
    dir=$study/checks/source; mkdir -p "$dir"
    /usr/bin/time -v -o "$dir/time.txt" "$build/veval" automaton "$spec" "$design" --top nvdla_spec \
      > "$dir/monitors.txt" 2> "$dir/stderr.txt"
    grep -q '^209 converted, 0 not converted$' "$dir/monitors.txt"
    printf 'Accepted 200 assertions and 9 assumptions against the full chip; no solver launched. Data: %s\n' "$dir"
    ;;
  sample)
    need_inputs
    dir=$study/sample
    [[ ! -e $dir ]] || { echo "Sample already exists: $dir" >&2; exit 2; }
    mkdir -p "$dir"
    printf 'symeval = false\nenvironment_profile = "full"\n' > "$dir/generation.toml"
    # Exact assertion labels; every source assumption, including the reset
    # contract, is kept by the selection itself.
    filters=()
    while read -r p; do filters+=(--assertion "$p"); done < "$here/sample-asserts.txt"
    command=("$build/veval" transport "$spec" "$design" --top nvdla_spec "${filters[@]}" --multiclock
      --out "$dir/products" --log "$dir/log" --config "$dir/generation.toml" --generation-profile "$dir/phases.jsonl")
    printf '%q ' "${command[@]}" > "$dir/argv.txt"; printf '\n' >> "$dir/argv.txt"
    set +e
    /usr/bin/time -v -o "$dir/time.txt" "${command[@]}" > /dev/null 2> "$dir/generation.log"
    code=$?
    set -e
    printf '%s\n' "$code" > "$dir/exit-code.txt"
    [[ $code == 0 ]] || { echo "Generation failed ($code); see $dir/generation.log" >&2; exit "$code"; }
    "$build/consflow_jobs" --out "$dir/products" --log "$dir/log" --jobs "$dir/jobs" --design "$design" \
      --whole-design nvdla_spec.u_dut --whole-design-policy keep --engine sby --method smtbmc-multiclock \
      --solver boolector --timeout "$HWMCC_WALL_S" --no-memory-limit \
      --ladder '[["prove_d5","prove",5,null],["prove_d10","prove",10,null],["prove_d20","prove",20,null]]' \
      > "$dir/jobs.log" 2>&1
    find "$dir/products" -type f -printf '%P\t%s\n' | LC_ALL=C sort > "$dir/product-files.tsv"
    du -sb "$dir/products" "$dir/log" "$dir/jobs" > "$dir/disk-bytes.txt"
    # Per source: below-top Jobs, the Top Job, and each product's sampling basis.
    jq -r '.jobs[] | [.source_entry, .instance] | @tsv' "$dir/jobs/index.json" | LC_ALL=C sort > "$dir/jobs.tsv"
    grep -H '^// sampling: {' "$dir"/products/*.sv | sed 's#^.*/products/##; s#:// sampling: #\t#' > "$dir/sampling.tsv" || true
    awk -F'\t' '{n[$1]++; top[$1]+=($2=="nvdla_spec.u_dut")} END {for (s in n) printf "%s\t%d below-top\t%d top\n", s, n[s]-top[s], top[s]}' \
      "$dir/jobs.tsv" | LC_ALL=C sort > "$dir/inventory.tsv"
    printf 'Sample generated: %s\n' "$dir"; cat "$dir/inventory.tsv"
    ;;
  solve)
    property=${3:?sample property}
    instance=${4:-nvdla_spec.u_dut}
    [[ $property =~ ^[A-Za-z_][A-Za-z_0-9]*$ && $instance =~ ^[A-Za-z_][A-Za-z_0-9.]*$ ]] || exit 2
    dir=$study/sample
    job=$(jq -r --arg s "nvdla_spec.$property" --arg i "$instance" '.jobs[] | select(.source_entry==$s and .instance==$i) | .file' "$dir/jobs/index.json")
    [[ -n $job ]] || { echo "No Job for $property at $instance in $dir" >&2; exit 2; }
    out=$dir/solve-$property-${instance##*.}
    [[ ! -e $out ]] || { echo "Top attempt already exists: $out" >&2; exit 2; }
    mkdir -p "$out"
    echo 'Diagnostic: Job deadline only, no Job cgroup or core set; use sample-matrix and measure for HWMCC limits.' >&2
    /usr/bin/time -v -o "$out/time.txt" "$build/consflow_engine" run --job "$dir/jobs/$job" --out "$out/attempts" \
      > "$out/stdout.txt" 2> "$out/stderr.txt" || true
    result=$(awk '/^RESULT /{print $2}' "$out/stdout.txt")
    [[ -f $result ]] && jq '{outcome, verdict, reason, timing: {elapsed_s: .timing.elapsed_s}, peak_kb: .resources.peak_memory.value_kb}' "$result"
    ;;
  prepare)
    need_inputs
    # The full suite on the standard arms, clock events throughout. This is
    # the large generation; start it only when the study is authorized.
    exec bash "$root/scripts/experiments/evaluate.sh" prepare --run "$study/eval" --spec "$spec" --top nvdla_spec \
      --design "$design" --timeout "$HWMCC_WALL_S" --memory cgroup --solver boolector \
      --ladder "5 10 20" --multiclock --symeval off
    ;;
  image) exec bash "$root/scripts/experiments/hwmcc_matrix.sh" image "$study/image" --build "$build";;
  matrix)
    [[ -f $study/eval/prepared ]] || { echo "Prepare first: run.sh prepare $study" >&2; exit 2; }
    exec bash "$root/scripts/experiments/hwmcc_matrix.sh" prepare "$study/eval/matrix" --jobs "$study/eval/full/jobs" \
      --lowering "$study/eval/full/log/consflow.sqlite" --isolation-jobs "$study/eval/isolation/jobs" \
      --image "$study/image" --mount "$study"
    ;;
  sample-matrix)
    [[ -f $study/sample/jobs/index.json ]] || { echo "Generate first: run.sh sample $study" >&2; exit 2; }
    exec bash "$root/scripts/experiments/hwmcc_matrix.sh" prepare "$study/sample/matrix" --jobs "$study/sample/jobs" \
      --lowering "$study/sample/log/consflow.sqlite" --image "$study/image" --mount "$study" --arms local,all-depth,direct
    ;;
  measure)
    shift 2; matrix=$study/eval/matrix
    if [[ ${1:-} == --sample ]]; then matrix=$study/sample/matrix; shift; fi
    settings=()
    while (($#)); do
      case $1 in
        --workers) settings+=(--workers "$2");;
        --pool-memory-gb) settings+=(--pool-memory-gib "$2");;
        --admission-gb) settings+=(--admission-gib "$2");;
        --reserve-gb) settings+=(--reserve-gib "$2");;
        *) echo "Unknown machine setting: $1" >&2; exit 2;;
      esac
      shift 2
    done
    exec bash "$root/scripts/experiments/hwmcc_matrix.sh" run "$matrix" "${settings[@]}"
    ;;
  run)
    shift 2
    exec bash "$root/scripts/experiments/evaluate.sh" run --run "$study/eval" "$@"
    ;;
  qualify|replay|report|pause|resume|tables)
    shift 2
    exec bash "$root/scripts/experiments/evaluate.sh" "$action" --run "$study/eval" "$@"
    ;;
  *) echo "Unknown action: $action (try: run.sh help)" >&2; exit 2;;
esac
