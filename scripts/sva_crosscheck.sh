#!/bin/sh
# Native crosscheck: verdicts and first-refuting bounds have separate fields.
# The historical support-table report conflates first-refuting bounds with
# assertion completion ticks. It is not the regression oracle for this entry.
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
build=${CONSFLOW_BUILD_DIR:-$root/build}
out=${OUT:-$root/experiment/sva-crosscheck}
bound=${BOUND:-6}
while [ "$#" -gt 0 ]; do
    case "$1" in
        --out|--bound)
            [ "$#" -ge 2 ] || { echo "missing value for $1" >&2; exit 2; }
            case "$1" in --out) out=$2 ;; --bound) bound=$2 ;; esac
            shift 2 ;;
        --help|-h)
            echo "usage: sva_crosscheck.sh [--out DIR] [--bound 3..20]"
            exit 0 ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done
ebmc=${EBMC_BINARY:-${EBMC:-$(command -v ebmc || true)}}
[ -n "$ebmc" ] || { echo "Install an external EBMC and set EBMC_BINARY for this differential test" >&2; exit 2; }
exec "$build/consflow_sva_crosscheck" "${VEVAL:-$build/veval}" \
    "$ebmc" \
    "$root/test/tools/sva_crosscheck" "$out" "$bound"
