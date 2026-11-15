#!/usr/bin/env bash
# Check every kit input against inputs/SHA256SUMS (specification files and tool patches), and the
# generated design against the frozen design hashes. Prints one line per file; exit 1 on any mismatch.
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
require_frozen
cd "$KIT"
[[ -s inputs/SHA256SUMS ]] || { echo "inputs/SHA256SUMS missing" >&2; exit 1; }
sha256sum -c inputs/SHA256SUMS
if [[ ${1:-} != --no-design ]]; then
  check_design
fi
