#!/usr/bin/env bash
# NVDLA source-suite validation. Native binaries own specification conversion.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../.." && pwd)
action=${1:-help}
study=$(realpath -m -- "${2:-$root/experiment/nvdla-200-20261030}")
[[ $study == "$root/experiment/"* ]] || exit 2
build=$(realpath -- "${CONSFLOW_BUILD_DIR:-$root/experiment/nvdla-20261029/build}")
export CONSFLOW_BUILD_DIR=$build
export OSS_CAD_BIN=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
export PATH="$OSS_CAD_BIN:$HOME/.local/bin:$PATH"
case $action in
  check-spec)
    # Preserve the previous study's inputs. The source suite is copied once.
    mkdir -p "$study/inputs" "$study/checks/source"
    exec 9>"$study/prepare.lock"; flock -n 9
    source_netlist=${NVDLA_NETLIST:-$root/experiment/nvdla-20261029/netlist/design.v}
    [[ -s $source_netlist && -x $build/veval ]]
    [[ $(grep -c ': assert property' "$here/spec/nvdla_spec.sv") == 200 ]]
    [[ $(grep -c ': assume property' "$here/spec/nvdla_spec.sv") == 9 ]]
    if [[ -e $study/inputs/nvdla_spec.sv ]]; then
      cmp -s "$here/spec/nvdla_spec.sv" "$study/inputs/nvdla_spec.sv" || {
        echo 'Specification changed; use a new study directory.' >&2; exit 2;
      }
      [[ -s $study/inputs/design.v ]]
    else
      cp --reflink=auto "$here/spec/nvdla_spec.sv" "$study/inputs/nvdla_spec.sv"
      cp --reflink=auto "$source_netlist" "$study/inputs/design.v"
    fi
    dir=$study/checks/source
    /usr/bin/time -v -o "$dir/time.txt" "$build/veval" automaton \
      "$study/inputs/nvdla_spec.sv" "$study/inputs/design.v" --top nvdla_spec \
      > "$dir/monitors.txt" 2> "$dir/stderr.txt"
    grep -q '^209 converted, 0 not converted$' "$dir/monitors.txt"
    printf 'Accepted 200 assertions and 9 assumptions against the full chip; no solver launched. Data: %s\n' "$study"
    ;;
  prepare|prepare-top)
    echo 'The 200-property propagation check hit excessive generator memory; local reset correspondence also remains unresolved. See docs/report/REPORT-nvdla-200-20261030.md. Use check-spec for source validation.' >&2
    exit 2
    ;;
  *) echo 'run.sh check-spec [STUDY]: elaborate the complete chip and convert the 200-property source suite; no solvers.';;
esac
