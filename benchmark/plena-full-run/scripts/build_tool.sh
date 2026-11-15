#!/usr/bin/env bash
# Build the checking tool used for every run of this kit: commit $TOOL_COMMIT of this repository plus the
# patches in inputs/tool-patches/ (applied in file-name order). Source goes to $TOOL_DIR/src, the build to
# $VEVAL_BUILD. The commit is on origin/main; `git fetch origin main` first if it is missing.
# usage: scripts/build_tool.sh [parallel build jobs, default 16]
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
require_frozen
jobs=${1:-16}
src=$TOOL_DIR/src
if [[ -f $TOOL_DIR/BUILT ]]; then
  echo "tool already built: $VEVAL_BUILD (remove $TOOL_DIR to rebuild)"
  sha256sum -c --quiet "$TOOL_DIR/binaries.sha256"
  exit 0
fi
"$KIT/scripts/verify_inputs.sh" --no-design >/dev/null
git -C "$REPO" cat-file -e "$TOOL_COMMIT^{commit}" 2>/dev/null \
  || { echo "commit $TOOL_COMMIT not in this clone: run git fetch origin main" >&2; exit 1; }
[[ ! -e $src ]] || { echo "$src exists from an unfinished build; remove $TOOL_DIR and rerun" >&2; exit 1; }
mkdir -p "$src"
git -C "$REPO" archive "$TOOL_COMMIT" | tar -x -C "$src"
shopt -s nullglob
patches=("$KIT"/inputs/tool-patches/*.patch)
for p in "${patches[@]}"; do
  echo "applying $(basename "$p")"
  patch -p1 --forward --batch --dry-run -d "$src" <"$p" >/dev/null
  patch -p1 --forward --batch -d "$src" <"$p"
done
{ echo "commit $TOOL_COMMIT"; for p in "${patches[@]}"; do sha256sum "$p" | sed "s|$KIT/||"; done; } >"$TOOL_DIR/source.txt"
cmake -S "$src" -B "$VEVAL_BUILD" -DCMAKE_BUILD_TYPE=Release \
  -DVEVAL_YOSYS_INCLUDE="$OSS_CAD_SUITE/share/yosys/include" >"$TOOL_DIR/configure.log" 2>&1 \
  || { tail -20 "$TOOL_DIR/configure.log"; exit 1; }
/usr/bin/time -v -o "$TOOL_DIR/build.time" cmake --build "$VEVAL_BUILD" -j "$jobs" >"$TOOL_DIR/build.log" 2>&1 \
  || { grep -m10 -E 'error|Error' "$TOOL_DIR/build.log"; exit 1; }
for b in veval consflow_jobs consflow_engine; do
  [[ -x $VEVAL_BUILD/$b ]] || { echo "missing $VEVAL_BUILD/$b" >&2; exit 1; }
done
find "$VEVAL_BUILD" -maxdepth 1 -type f \( -name veval -o -name 'consflow_*' \) -print0 | sort -z \
  | xargs -0 sha256sum >"$TOOL_DIR/binaries.sha256"
date -u +%FT%TZ >"$TOOL_DIR/BUILT"
echo "tool built in $VEVAL_BUILD"
