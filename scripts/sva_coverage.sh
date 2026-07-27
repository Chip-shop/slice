#!/bin/sh
# Which SVA constructs become automata?
#
# Runs `veval automaton` over benchmark/sva and tabulates, per property,
# whether it converted. The answer is the expressiveness ceiling of everything
# built on the monitor: a property that does not convert cannot be
# transported, so this table decides what the tool can express at all.
#
# Needs Spot's ltl2tgba on PATH. Without it every property reports as
# unconverted for the same reason and the table says nothing.

set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
corpus=$root/benchmark/sva

veval=${VEVAL:-}
if [ -z "$veval" ]; then
    for candidate in "$root/build/veval" "$root/src/veval"; do
        [ -x "$candidate" ] && veval=$candidate && break
    done
fi
if [ -z "$veval" ] || [ ! -x "$veval" ]; then
    echo "veval not built. Run one of:" >&2
    echo "  cmake -S . -B build && cmake --build build -j" >&2
    echo "  make -C src" >&2
    exit 1
fi

if ! command -v ltl2tgba >/dev/null 2>&1; then
    echo "ltl2tgba not on PATH; install Spot or the table is meaningless" >&2
    exit 1
fi

total=0
converted=0
printf '%-14s %-16s %-10s %s\n' FAMILY PROPERTY RESULT DETAIL
printf '%s\n' '---------------------------------------------------------------'

for file in "$corpus"/*.sv; do
    family=$(basename "$file" .sv)

    # A file that does not even elaborate is reported once, not per property:
    # the frontend refused the syntax, which is a different finding from a
    # property that parsed and then failed to convert.
    if ! output=$("$veval" automaton --top "$family" "$file" 2>&1); then
        case $output in
            *"did not elaborate"*|*"error"*)
                printf '%-14s %-16s %-10s %s\n' "$family" '(whole file)' \
                    'NO-ELAB' "$(printf '%s' "$output" | head -1)"
                continue
                ;;
        esac
    fi

    printf '%s\n' "$output" | while IFS= read -r line; do
        case $line in
            *': not converted -- '*)
                property=${line%%:*}
                reason=${line#*not converted -- }
                printf '%-14s %-16s %-10s %s\n' "$family" \
                    "${property#*.}" 'no' "$reason"
                ;;
            *' converted, '*) : ;;  # the per-file summary line
            *': sva_'*|*': always'*|*': '*'('*)
                # A monitor header line: "<module>.<label>: <expression>"
                property=${line%%:*}
                case $property in
                    *.*) printf '%-14s %-16s %-10s\n' "$family" \
                             "${property#*.}" 'yes' ;;
                esac
                ;;
        esac
    done

    # Counting has to happen outside the pipeline: the `while` above runs in a
    # subshell, so anything it increments is lost.
    file_total=$(grep -c 'assert property' "$file")
    # The per-file summary line ("N converted, M not converted") says
    # "not converted" too, so match the per-property form instead.
    file_no=$(printf '%s\n' "$output" | grep -c ': not converted -- ' || true)
    total=$((total + file_total))
    converted=$((converted + file_total - file_no))
done

printf '%s\n' '---------------------------------------------------------------'
printf '%d of %d properties converted\n' "$converted" "$total"
