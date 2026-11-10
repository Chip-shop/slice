#!/usr/bin/env bash
# Run the downloaded PLENA revision separately from the frozen paper campaign.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
action=${1:?prepare|netlist|lower}; shift
study=$(realpath -m -- "${1:?directory under experiment/}"); shift
[[ $study == "$root/experiment/"* ]] || exit 2
plugin=${CONSFLOW_SLANG_PLUGIN:-slang}
plugin_mount=(); container_plugin=slang
if [[ $action == prepare || $action == netlist ]]; then
  bash "$root/scripts/experiments/check_slang_struct.sh" "$plugin"
fi
if [[ $plugin != slang ]]; then
  plugin=$(realpath -- "$plugin")
  plugin_mount=(--mount "type=bind,src=$plugin,dst=/opt/consflow-slang.so,ro")
  container_plugin=/opt/consflow-slang.so
  export CONSFLOW_SLANG_PLUGIN=$plugin
fi
image=sha256:94d4e3288b177c28fca6af93814132d7d2c878e711e65f79f0d6dcb30a3e786f
engine=(podman --root "$root/experiment/container-store" --runroot "$root/experiment/container-runroot")
q() { local value=${1//\'/\'\'}; printf "'%s'" "$value"; }
sql() { sqlite3 -cmd '.timeout 30000' "$study/results.sqlite" "$1"; }

if [[ $action == prepare ]]; then
  upstream=$(realpath -- "${1:?downloaded PLENA checkout}")
  [[ ! -e $study ]] || { echo 'Use a fresh study directory.' >&2; exit 2; }
  git -C "$upstream" diff --quiet HEAD -- src
  mkdir -p "$study"/{rtl/compat,netlist,spec,tools,tmp}
  git -C "$upstream" archive HEAD src | tar -x -C "$study/rtl"
  cp -- "$root/benchmark/PLENA_full/rtl/0010-wdata_transform-spurious-latch.patch" "$study/rtl/"
  patch --batch --fuzz=0 -p1 -d "$study/rtl" < "$study/rtl/0010-wdata_transform-spurious-latch.patch"
  cp -- "$root/experiment/isca-20261014-01/inputs/PLENA_full/spec/plena_spec.sv" "$study/spec/original.sv"
  cp -- "$root/experiment/isca-20261011-01/commands/PLENA_full/full/transport/try-000/generation.toml" "$study/generation.toml"
  cp -- "${BASH_SOURCE[0]}" "$study/runner.sh"
  # Select the real core, excluding the alternative duplicate core and board/
  # simulation tops. Undefined instantiated modules remain elaboration errors.
  find "$study/rtl/src" -type f -name '*.sv' | LC_ALL=C sort | \
    grep -Ev '/(ref|test|core_dbg|fpga|system)/|/(prim_count|skid_buffer|input_buffer|optimized_right_shift)\.sv$' \
    > "$study/rtl-files.txt"
  # The upstream H_OP enum declares three bits but spells its seven values
  # as four-bit literals. Keep every value; fix only those literal widths.
  sed "/STALL_H/,/} H_OP;/s/4'h/3'h/g" "$study/rtl/src/definitions/operation.svh" > "$study/rtl/compat/operation.svh"
  diff -u "$study/rtl/src/definitions/operation.svh" "$study/rtl/compat/operation.svh" \
    > "$study/rtl/enum-width.patch" || [[ $? == 1 ]]
  {
    printf 'read_slang --single-unit --keep-hierarchy --ignore-assertions --allow-use-before-declare --allow-dup-initial-drivers --error-limit 0 -DSYNTHESIS'
    for include in rtl/compat rtl/src/definitions rtl/src/memory/HBM/TileLink_Lib rtl/src/memory/scalar_sram/rtl rtl/src/memory/vector_sram/rtl; do
      printf ' -I%s' "$study/$include"
    done
    while IFS= read -r source; do printf ' %s' "$source"; done < "$study/rtl-files.txt"
    printf ' --top plena\nbwmuxmap\nbmuxmap\ndemuxmap\nblackbox prim_generic_ram_1p*\nblackbox prim_generic_ram_2p*\n'
    printf 'write_verilog -noattr netlist/bodies.v\nwrite_verilog -noattr -blackboxes netlist/stubs.v\n'
  } > "$study/netlist/read.ys"
  bash "$root/scripts/experiments/bind_plena_upstream.sh" "$study"
  sql "CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE stages(name TEXT PRIMARY KEY,status TEXT,started TEXT,finished TEXT,exit_code INTEGER);
    INSERT INTO metadata VALUES ('upstream_commit',$(q "$(git -C "$upstream" rev-parse HEAD)")),
      ('image',$(q "$image")),('top','plena'),
      ('policy','new RTL snapshot; original properties retained; same-field rebinding from compiler layouts');
    INSERT INTO stages(name,status) VALUES ('netlist','pending'),('lowering','pending');"
  printf 'Prepared %s\n' "$study"
  exit 0
fi
[[ $action == netlist || $action == lower ]] || exit 2
exec 9>"$study/run.lock"; flock -n 9
stage=$action; [[ $action != lower ]] || stage=lowering
[[ $(sql "SELECT status FROM stages WHERE name=$(q "$stage");") != completed ]] || exit 0
if [[ $action == lower ]]; then
  [[ $(sql "SELECT status FROM stages WHERE name='netlist';") == completed ]]
  [[ -s $study/spec/plena_spec.sv && -s $study/spec/bindings.tsv && -s $study/netlist/tl_pkg.sv ]]
fi
exec > >(tee -a "$study/workflow.txt") 2>&1
printf '[%s] START %s\n' "$(date --iso-8601=seconds)" "$stage"
sql "UPDATE stages SET status='running',started=$(q "$(date --iso-8601=seconds)"),finished=NULL,exit_code=NULL WHERE name=$(q "$stage");"
rc=0
"${engine[@]}" run --rm --name "$(basename -- "$study")-$stage" --read-only --network=none \
  --security-opt=label=disable --userns=keep-id --user "$(id -u):$(id -g)" \
  --pids-limit=-1 --memory=192g --memory-swap=192g \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  --mount "type=bind,src=$study,dst=$study,rw" \
  --mount "type=bind,src=$HOME/.local/oss-cad-suite,dst=/opt/oss-cad-suite,ro" \
  "${plugin_mount[@]}" -e "SLANG_PLUGIN=$container_plugin" \
  -e "STUDY=$study" -e "STEP=$action" -e "TMPDIR=$study/tmp" "$image" \
  /usr/bin/bash -c '
    set -Eeuo pipefail
    cd "$STUDY"
    if [[ $STEP == netlist ]]; then
      /usr/bin/time -v -o netlist/resources.txt /opt/oss-cad-suite/bin/yosys \
        -m "$SLANG_PLUGIN" -s netlist/read.ys > netlist/run.log 2>&1
    else
      veval=/home/magna/Projects/research/veval/experiment/lean-20261014/build/veval
      sha256sum "$veval" > generator.sha256
      /usr/bin/time -v -o lowering-resources.txt "$veval" transport \
        netlist/tl_pkg.sv spec/plena_spec.sv netlist/design.v --top plena_spec \
        --out products --log log --config generation.toml \
        -I "$STUDY/rtl/compat" -I "$STUDY/rtl/src/definitions" \
        -I "$STUDY/rtl/src/memory/HBM/TileLink_Lib" \
        > lowering.log 2>&1
    fi
  ' || rc=$?
if (( rc == 0 )) && [[ $action == netlist ]]; then
  if [[ -s $study/netlist/bodies.v && -f $study/netlist/stubs.v ]]; then
    cat "$study/netlist/stubs.v" "$study/netlist/bodies.v" > "$study/netlist/design.v"
    rm -- "$study/netlist/stubs.v" "$study/netlist/bodies.v"
  else rc=2; fi
fi
status=completed; (( rc == 0 )) || status=failed
sql "UPDATE stages SET status=$(q "$status"),finished=$(q "$(date --iso-8601=seconds)"),exit_code=$rc WHERE name=$(q "$stage");"
printf '[%s] %s %s (exit %s)\n' "$(date --iso-8601=seconds)" "$stage" "$status" "$rc"
exit "$rc"
