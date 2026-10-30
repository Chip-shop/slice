#!/usr/bin/env bash
# Only experiment data is mounted; executable code stays inside the image.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source "$root/scripts/containers/common.sh"
image= run= out= memory= engine_name=podman action=command command=()
while (($#)); do
  case $1 in
    --image) image=$2; shift 2;;
    --run) run=$2; shift 2;;
    --out) out=$2; shift 2;;
    --engine) engine_name=$2; shift 2;;
    --memory-gb) memory=$2; shift 2;;
    --check) action=check; shift;;
    --resume) action=resume; shift;;
    --) shift; command=("$@"); break;;
    --help) echo 'run_runtime.sh --image IMAGE [--run DIR] [--out DIR] [--memory-gb N] [--check|--resume|-- COMMAND ...]'; exit 0;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done
[[ -n $image ]] || { echo '--image is required' >&2; exit 2; }
container_engine "$engine_name"
info=$("${engine[@]}" image inspect "$image")
image=$(jq -er '.[0].Id' <<< "$info")
image_root=$(jq -er '.[0].Config.Labels["io.consflow.root"]' <<< "$info")
image_build=$(jq -er '.[0].Config.Labels["io.consflow.build"]' <<< "$info")
runtime=$(jq -r '.[0].Config.Labels["io.consflow.runtime"] // "legacy"' <<< "$info")
argv=("${engine[@]}" run --rm --read-only --network=none --cgroupns=host --security-opt=label=disable --pids-limit=-1)
if [[ -n $memory ]]; then
  bytes=$(awk -v n="$memory" 'BEGIN {if(n !~ /^[0-9]+([.][0-9]+)?$/ || n<=0 || n>1048576)exit 2; printf "%.0f",n*1073741824}')
  argv+=(--memory "$bytes" --memory-swap "$bytes")
fi
[[ $is_podman == false ]] || argv+=(--userns=keep-id)
argv+=(--user "$(id -u):$(id -g)" --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777)
declare -A mounted=()
mount_data() {
  local source=$1 dest=$2 mode=$3
  source=$(realpath -- "$source"); dest=$(realpath -m -- "$dest")
  [[ -d $source && $source == "$root"/experiment/* && $dest == "$image_root"/experiment/* ]] || { echo 'Only experiment subdirectories may be mounted' >&2; exit 2; }
  [[ $dest != "$image_build" && $dest != "$image_build"/* && $image_build != "$dest"/* ]] || { echo 'Mount would hide the image build' >&2; exit 2; }
  [[ $source != *,* && $dest != *,* ]] || { echo 'Comma in mount path is unsupported' >&2; exit 2; }
  [[ ! ${mounted[$dest]+yes} ]] || return 0
  mounted[$dest]=1
  argv+=(--mount "type=bind,src=$source,dst=$dest,$mode")
}
if [[ -n $run ]]; then
  run=$(realpath -- "$run"); dest="$image_root/${run#"$root"/}"; mode=rw
  [[ $action != check ]] || mode=ro
  mount_data "$run" "$dest" "$mode"
  if [[ $runtime == legacy && -f $run/manifest.json ]]; then
    reused=$(jq -r '.generation_reuse.run // empty' "$run/manifest.json")
    [[ -z $reused ]] || mount_data "$root/${reused#"$image_root"/}" "$reused" ro
  fi
  if [[ $action != command ]]; then
    ((${#command[@]}==0)) || { echo '--check/--resume supplies its command' >&2; exit 2; }
    if [[ $runtime == native-1 ]]; then
      phase=report; [[ $action != resume ]] || phase=resume
      command=(/usr/bin/bash scripts/experiments/evaluate.sh "$phase" --run "$dest")
      # The batch report opens SQLite, so it cannot be used on a read-only mount.
      [[ $action != check ]] || command=(/usr/bin/cat "$dest/verification/summary.txt")
    else
      # Archived campaigns execute their own frozen launcher inside the image.
      # No host Python or host source is mounted into that historical runtime.
      command=(/usr/bin/bash scripts/experiments/continue_evaluation.sh "$dest")
      [[ $action != check ]] || command+=(--check)
    fi
  fi
elif [[ $action != command ]]; then
  echo '--check/--resume requires --run' >&2; exit 2
fi
if [[ -n $out ]]; then
  out=$(realpath -m -- "$out"); [[ $out == "$root"/experiment/* ]] || { echo '--out must be below experiment/' >&2; exit 2; }
  mkdir -p -- "$out"; mount_data "$out" "$image_root/${out#"$root"/}" rw
fi
((${#command[@]})) || { echo 'An explicit command is required' >&2; exit 2; }
printf 'Container image: %s\n' "$image"
exec "${argv[@]}" "$image" "${command[@]}"
