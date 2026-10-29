#!/usr/bin/env bash
# Translate representative new-RTL Jobs using the exact campaign backend.
# No solver or verdict is produced by these checks.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
study=$(realpath -- "${1:?prepared verification directory}")
generation=$(cat "$study/extra-mounts.txt")
[[ $study == "$root/experiment/"* && $generation == "$root/experiment/"* ]]
engine=(podman --root "$root/experiment/container-store" --runroot "$root/experiment/container-runroot")
image=$(sqlite3 -readonly "$study/results.sqlite" "SELECT value FROM metadata WHERE key='image';")
source "$study/resources.sh"
job_memory=$(sqlite3 -readonly "$study/results.sqlite" "SELECT value FROM metadata WHERE key='job_memory_bytes';")
job_cores=$(sqlite3 -readonly "$study/results.sqlite" "SELECT value FROM metadata WHERE key='job_physical_cores';")
[[ $job_memory =~ ^[1-9][0-9]*$ && $job_cores =~ ^[1-9][0-9]*$ ]]
cpus=$(job_cpu_list "$job_cores")
mkdir -p "$study/preflight"
for item in \
 'array:plena_spec.cfg_hbm_addr0_upper_zero:plena_spec.u_plena.hbm_interface_init.address_mapper_inst' \
 'decoder:plena_spec.isa_decode_addr1_in_range:plena_spec.u_plena.decoder_init'; do
  IFS=: read -r name source instance <<< "$item"
  file=$(jq -r --arg s "$source" --arg i "$instance" '.jobs[]|select(.source_entry==$s and .instance==$i)|.file' "$study/full-jobs/index.json")
  [[ -n $file ]]
  directory=$study/preflight/$name
  mkdir -p "$directory"
  jq --arg out "$directory" '{product:(.inputs[]|select(.role=="product")|.path),
    instance:.target.instance,property:.target.source_entry,label:.target.label,module:.target.module,
    work_dir:$out,design_files:[.inputs[]|select(.role=="design" or .role=="harness")|.path],
    include_paths:.frontend.include_order,defines:[],systemverilog:.frontend.systemverilog,
    wall_limit_s:null,address_space_bytes:null,oss_cad_bin:"/home/magna/.local/oss-cad-suite/bin",
    engines:"smtbmc boolector",stages:.engine.ladder,job_id:.job_id,job:.,prepare_only:true}' \
    "$study/full-jobs/$file" > "$directory/request.json"
done
"${engine[@]}" run --rm --name "$(basename -- "$study")-preflight" --read-only --network=none \
  --security-opt=label=disable --userns=keep-id --user "$(id -u):$(id -g)" --pids-limit=-1 \
  --memory="$job_memory" --memory-swap="$job_memory" --tmpfs /tmp:rw,size=64m,mode=1777 \
  --mount "type=bind,src=$study,dst=$study,rw" --mount "type=bind,src=$generation,dst=$generation,ro" \
  --mount "type=bind,src=$study/sby_engine.py,dst=$root/scripts/sby_engine.py,ro" \
  -e "STUDY=$study" "$image" "$study/tools/affinity-exec" "$cpus" /usr/bin/bash -c '
    set -Eeuo pipefail
    source "$STUDY/engine.env"
    for name in array decoder; do
      /usr/bin/python3 -B scripts/sby_engine.py cell --request "$STUDY/preflight/$name/request.json" \
        > "$STUDY/preflight/$name/output.txt" 2> "$STUDY/preflight/$name/stderr.txt"
      grep -q "^sby_verdict[[:space:]]prepared$" "$STUDY/preflight/$name/output.txt"
    done
  '
# These are translation checks, not adopted solver attempts. Keep the
# requests, generated wrappers and receipts; discard the large temporary RTLIL.
for name in array decoder; do
  temporary=$study/preflight/$name/observation-design.il
  if [[ -f $temporary ]]; then rm -- "$temporary"; fi
done
printf 'PASS: new array and decoder Jobs translated by the frozen backend; no solver run. Temporary RTLIL removed.\n' | tee "$study/preflight/summary.txt"
