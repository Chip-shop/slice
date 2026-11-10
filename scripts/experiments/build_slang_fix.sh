#!/usr/bin/env bash
# Rebuild the pinned frontend with upstream unpacked-struct offset fixes.
# Keeps the shared OSS CAD Suite installation unchanged.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
out=$(realpath -m -- "${1:?output directory under experiment/}")
[[ $out == "$root/experiment/"* ]] || { echo 'Use experiment/.' >&2; exit 2; }
yosys_config=${YOSYS_CONFIG:-$HOME/.local/oss-cad-suite/bin/yosys-config}
revision=9c274f560248fe855ddc234b41890801c31b3a1a
patch_file=$root/scripts/experiments/patches/yosys-slang-unpacked-offset.patch
mkdir -p "$out"
if [[ ! -d $out/source/.git ]]; then
  git clone --filter=blob:none --no-checkout https://github.com/povik/yosys-slang.git "$out/source"
  git -C "$out/source" checkout --detach "$revision"
  git -C "$out/source" submodule update --init --depth 1
  git -C "$out/source" apply "$patch_file"
fi
[[ $(git -C "$out/source" rev-parse HEAD) == "$revision" ]]
git -C "$out/source" apply --reverse --check "$patch_file"
cmake -S "$out/source" -B "$out/build" -DCMAKE_BUILD_TYPE=Release \
  -DYOSYS_CONFIG="$yosys_config" -DSLANG_INCLUDE_TESTS=OFF -DSLANG_INCLUDE_TOOLS=OFF
cmake --build "$out/build" -j "${BUILD_JOBS:-8}"
printf '%s\n' "Pinned frontend: $revision" \
  'Upstream fixes: ccc13eabc333a59d3a78bdb1d4a002928050e92d, 4d89de76cbcdcbcc96a473e9562c09fcb0da9d5b' \
  'Scope: member bit offsets for unpacked structs, including lvalues and signal names.' \
  > "$out/README.txt"
find "$out/build" -name slang.so -type f
