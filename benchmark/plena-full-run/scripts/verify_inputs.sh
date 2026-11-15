#!/usr/bin/env bash
# Check the inputs of $SUITE: the specification files (and, for plena, the tool patches) against their
# SHA256SUMS, and the generated design against the frozen design. Exit 1 on any mismatch.
# usage: [SUITE=plena|coral] scripts/verify_inputs.sh [--no-design]
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
if [[ $SUITE == plena ]]; then
  require_frozen
  cd "$KIT"
  [[ -s inputs/SHA256SUMS ]] || { echo "inputs/SHA256SUMS missing" >&2; exit 1; }
  sha256sum -c inputs/SHA256SUMS
else
  cd "$KIT/coral"
  sha256sum -c SHA256SUMS
fi
if [[ ${1:-} != --no-design ]]; then check_design; fi
