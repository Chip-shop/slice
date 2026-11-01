#!/usr/bin/env bash
# The NVDLA HWMCC matrix is now prepared by run.sh from the current build:
#   run.sh image STUDY && run.sh matrix STUDY && run.sh measure STUDY
# (or sample-matrix / measure --sample for the 10+9 sample).
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec bash "$here/run.sh" matrix "${1:?STUDY directory below experiment/}"
