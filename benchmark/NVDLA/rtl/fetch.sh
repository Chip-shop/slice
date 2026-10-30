#!/usr/bin/env bash
# Fetch the pinned source and run NVIDIA's RTL preprocessing recipes.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../../.." && pwd)
source "$here/upstream.env"
study=$(realpath -m -- "${1:-$root/experiment/nvdla-20261029}")
[[ $study == "$root/experiment/"* ]] || { echo 'Use a directory below veval/experiment/.' >&2; exit 2; }
mkdir -p "$study/netlist"
src=$study/upstream
if [[ ! -d $src/.git ]]; then
    git clone --depth 1 --single-branch --branch "$NVDLA_BRANCH" "$NVDLA_URL" "$src"
fi
if [[ $(git -C "$src" rev-parse HEAD) != "$NVDLA_COMMIT" ]]; then
    git -C "$src" fetch --depth 1 origin "$NVDLA_COMMIT"
    git -C "$src" checkout --detach "$NVDLA_COMMIT"
fi
git -C "$src" diff --exit-code HEAD -- vmod spec tools
cp -- "$src/tools/make/tree.make.vm" "$src/tree.make"
printf '%s\n' "$NVDLA_COMMIT" > "$study/upstream-commit.txt"
cp -- "$src/LICENSE" "$study/LICENSE-NVDLA.txt"
# These are the same per-directory make recipes called by tmake. Invoking
# them directly avoids installing the YAML/IO::Tee orchestration modules or
# building the unrelated SystemC and software simulation infrastructure.
make -C "$src/spec/defs" PROJECT="$NVDLA_CONFIG" > "$study/netlist/upstream-build.log" 2>&1
while IFS= read -r recipe; do
    make -C "$src/${recipe%/Makefile}" -j"${BUILD_JOBS:-8}" PROJECT="$NVDLA_CONFIG" \
        >> "$study/netlist/upstream-build.log" 2>&1
done < <(cd -- "$src" && rg --files vmod -g Makefile | LC_ALL=C sort)
printf 'Prepared %s (%s) in %s\n' "$NVDLA_CONFIG" "$NVDLA_COMMIT" "$src/outdir/$NVDLA_CONFIG/vmod"
