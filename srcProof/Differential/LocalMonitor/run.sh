#!/usr/bin/env bash
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
build=${1:-$root/build}
out=${2:-$root/experiment/sva-local-differential}
mkdir -p -- "$out"
"$build/test_local_monitors" "$root/test/corpora/sva-language" > "$out/typed.log" 2>&1
python3 "$root/test/tools/sva_language_check.py" --build "$build" --out "$out/native" > "$out/native.log" 2>&1
cat "$out/typed.log" "$out/native.log"
