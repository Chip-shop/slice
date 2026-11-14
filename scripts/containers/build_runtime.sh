#!/usr/bin/env bash
# Package installed native binaries and third-party engines; no solver is run.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source "$root/scripts/containers/common.sh"
build=${CONSFLOW_BUILD_DIR:-$root/build}; oss=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
tag= out= engine_name=podman stage_only=false
while (($#)); do
  case $1 in
    --tag) tag=$2; shift 2;;
    --out) out=$2; shift 2;;
    --build) build=$2; shift 2;;
    --oss-cad-bin) oss=$2; shift 2;;
    --engine) engine_name=$2; shift 2;;
    --stage-only) stage_only=true; shift;;
    --help) echo 'build_runtime.sh --tag NAME --out experiment/IMAGE [--build DIR --oss-cad-bin DIR --stage-only]'; exit 0;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done
[[ -n $tag && -n $out ]] || { echo '--tag and --out are required' >&2; exit 2; }
out=$(realpath -m -- "$out"); build=$(realpath -- "$build"); oss=$(realpath -- "$oss")
[[ $out == "$root"/experiment/* && ! -e $out ]] || { echo '--out must be a new directory below experiment/' >&2; exit 2; }
mkdir -p "$out/context/rootfs"
context="$out/context"; fs="$context/rootfs"; export TMPDIR=$out
mkdir -p "$fs"/{usr/bin,usr/lib,usr/lib64,tmp,run,proc,sys,dev,etc}
ln -s usr/bin "$fs/bin"; ln -s usr/lib "$fs/lib"; ln -s usr/lib64 "$fs/lib64"; chmod 1777 "$fs/tmp"
elfs=()
copy_file() {
  local source=$1 destination=${2:-$1}
  mkdir -p -- "$(dirname -- "$fs$destination")"
  cp -L --reflink=auto -- "$source" "$fs$destination"
  if [[ $(od -An -tx1 -N4 "$source" | tr -d ' \n') == 7f454c46 ]]; then elfs+=("$source"); fi
}
mkdir -p "$fs$root/scripts/experiments" "$fs$root/scripts/containers" "$fs$build"
for p in "$root"/scripts/experiments/evaluate.sh "$root"/scripts/containers/{common,run_runtime,build_runtime}.sh; do copy_file "$p"; done
for name in veval consflow_jobs consflow_engine consflow_sby consflow_constants consflow_process consflow_batch consflow_table \
  consflow_sva_monitor \
  consflow_yosys_identifier consflow_array_observation consflow_live_trace consflow_experiment_store \
  consflow_observation.so consflow_relations.so consflow_live2safety.so; do copy_file "$build/$name"; done
# EBMC is an optional external engine; SBY-only images do not need it.
ebmc=${EBMC_BINARY:-$(command -v ebmc || true)}
if [[ -n $ebmc ]]; then copy_file "$ebmc" /usr/local/bin/ebmc; fi
for p in LICENSE src/frontend/hw_cbmc/LICENSE src/util/cbmc/LICENSE; do copy_file "$root/$p"; done
for name in bash env dirname realpath readlink date mkdir cat cp mv rm head tail sha256sum sleep chmod touch \
  true false getconf which find sort sed grep awk ls id git time ldd jq flock tee od tr; do copy_file "$(type -P "$name")" "/usr/bin/$name"; done
ln -s bash "$fs/usr/bin/sh"
# SBY and yosys-smtbmc are upstream Python programs. The suite carries their
# interpreter/modules/libraries; there is no dependency on our Python modules.
suite=$(dirname -- "$oss"); mkdir -p "$(dirname -- "$fs$suite")"; cp -a --reflink=auto -- "$suite" "$fs$suite"
# The suite's wrapper establishes its bundled library/Python paths. A plain
# symlink to that wrapper would change BASH_SOURCE and break its path lookup.
printf '#!/usr/bin/bash\nexec %q "$@"\n' "$oss/tabbypy3" > "$fs/usr/bin/python3"
chmod +x "$fs/usr/bin/python3"
for name in cvc5 ltl2tgba; do copy_file "$(command -v "$name")" "/usr/local/bin/$name"; done
# Preserve one source revision for tools that record git identity; installed
# executable hashes below also describe builds made from uncommitted sources.
git -C "$root" archive HEAD | tar -x -C "$fs$root" --wildcards 'test/*' 'Agent.md'
git clone --bare --no-local --depth=1 "file://$root" "$fs$root/.git" > "$out/git.log" 2>&1
git --git-dir="$fs$root/.git" config core.bare false
git --git-dir="$fs$root/.git" config --unset remote.origin.url
libraries="$out/libraries.tsv"; : > "$libraries"
for p in "${elfs[@]}"; do
  output=$(ldd "$p" 2>&1 || true)
  [[ $output != *'not found'* ]] || { echo "Missing library for $p: $output" >&2; exit 2; }
  while IFS=$'\t' read -r source soname; do
    [[ -n $source ]] || continue
    destination=$source
    [[ $source != /home/* || -z $soname ]] || destination="/usr/lib64/$soname"
    mkdir -p -- "$(dirname -- "$fs$destination")"; cp -L --reflink=auto -- "$source" "$fs$destination"
    printf '%s\t%s\n' "$source" "$destination" >> "$libraries"
  done < <(awk '$2 == "=>" && $3 ~ /^\// {print $3 "\t" $1} $1 ~ /^\// {print $1 "\t" ""}' <<< "$output")
done
uid=$(id -u); gid=$(id -g)
printf 'root:x:0:0:root:/root:/bin/bash\nruntime:x:%s:%s:runtime:%s:/bin/bash\n' "$uid" "$gid" "$HOME" > "$fs/etc/passwd"
printf 'root:x:0:\nruntime:x:%s:\n' "$gid" > "$fs/etc/group"
printf 'passwd: files\ngroup: files\nhosts: files dns\n' > "$fs/etc/nsswitch.conf"
printf '[safe]\n\tdirectory = %s\n' "$root" > "$fs/etc/gitconfig"
for p in /etc/os-release /etc/localtime /usr/lib64/libnss_files.so.2 /usr/lib64/libnss_dns.so.2; do [[ ! -f $p ]] || copy_file "$p"; done
find "$fs$build" -maxdepth 1 -type f -exec sha256sum {} + | sed "s|$fs||g" > "$out/runtime-files.sha256"
git -C "$root" rev-parse HEAD > "$out/source-commit.txt"
git -C "$root" status --porcelain > "$out/source-status.txt"
cat > "$context/Dockerfile" <<EOF
FROM scratch
COPY --chown=$uid:$gid rootfs/ /
ENV HOME="$HOME" USER="runtime" LC_ALL="C" LANG="C" TMPDIR="/tmp"
ENV PATH="$oss:/usr/local/bin:/usr/bin:/bin" OSS_CAD_BIN="$oss" CONSFLOW_BUILD_DIR="$build"
ENV PYTHONDONTWRITEBYTECODE="1"
LABEL io.consflow.root="$root" io.consflow.build="$build" io.consflow.runtime="native-1"
WORKDIR $root
USER $uid:$gid
CMD ["/usr/bin/bash", "--noprofile", "--norc"]
EOF
cp "$context/Dockerfile" "$out/Dockerfile"
if [[ $stage_only == true ]]; then echo "Staged: $context"; exit 0; fi
container_engine "$engine_name"
build_options=(--network=none --tag "$tag" --iidfile "$out/image.id")
if [[ $is_podman == true ]]; then
  build_options+=(--format=docker --layers=false --pull=never)
else
  build_options+=(--pull=false)
fi
"${engine[@]}" build "${build_options[@]}" "$context" > "$out/build.log" 2>&1
rm -rf -- "$context"
printf 'Built %s: %s\n' "$tag" "$(cat "$out/image.id")"
