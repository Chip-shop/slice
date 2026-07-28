#!/bin/sh
# Does the automaton path decide properties the same way the word-level
# engine does?
#
# `scripts/sva_coverage.sh' answers a weaker question -- whether a property
# becomes an automaton at all. This one answers whether it becomes the RIGHT
# automaton, by putting two independent implementations of the same LRM
# clauses side by side on properties whose verdict is checkable by hand:
#
#   word-level  EBMC's trans-word-level/sequence.cpp, unrolled directly
#   automaton   ours: SVA -> SERE -> Spot -> Buechi -> spliced into the child
#
# The two share no code below the typechecker. Both must agree with the
# verdict encoded in each property's name (`ok_' holds, `bad_' does not),
# and with each other.
#
# Needs Spot's ltl2tgba on PATH.

set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
corpus=$root/benchmark/sva_crosscheck
ebmc=$root/third_party/hw-cbmc/src/ebmc/ebmc
bound=${BOUND:-12}

veval=${VEVAL:-}
if [ -z "$veval" ]; then
    for candidate in "$root/build/veval" "$root/src/veval"; do
        [ -x "$candidate" ] && veval=$candidate && break
    done
fi
if [ -z "$veval" ] || [ ! -x "$veval" ]; then
    echo "veval not built: cmake -S . -B build && cmake --build build -j" >&2
    exit 1
fi
if [ ! -x "$ebmc" ]; then
    echo "ebmc not built: make -C third_party/hw-cbmc/src -j\"\$(nproc)\"" >&2
    exit 1
fi
if ! command -v ltl2tgba >/dev/null 2>&1; then
    echo "ltl2tgba not on PATH; install Spot or the table is meaningless" >&2
    exit 1
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

total=0
agreed=0
correct=0

printf '%-14s %-12s %-12s %s\n' PROPERTY EXPECTED WORD-LEVEL AUTOMATON
printf '%s\n' '------------------------------------------------------------'

for file in "$corpus"/*.sv; do
    "$ebmc" "$file" --top top --bound "$bound" >"$work/word" 2>&1 || true
    "$veval" prove "$file" --top top --bound "$bound" >"$work/auto" 2>&1 || true

    # Property names, in source order.
    for property in $(sed -n 's/^  *\([a-z][a-z0-9_]*\) *: *assert.*/\1/p' "$file"); do
        total=$((total + 1))

        case $property in
            ok_*)  expected=holds ;;
            bad_*) expected=fails ;;
            *)     expected=? ;;
        esac

        word=$(grep "\.$property\]" "$work/word" | sed -n \
            -e 's/.*PROVED.*/holds/p' -e 's/.*REFUTED.*/fails/p' | head -1)
        [ -z "$word" ] && word=none

        auto=$(grep "\.$property  ->" "$work/auto" | sed -n \
            -e 's/.*proved.*/holds/p' -e 's/.*refuted.*/fails/p' | head -1)
        [ -z "$auto" ] && auto=none

        [ "$word" = "$auto" ] && agreed=$((agreed + 1))
        [ "$auto" = "$expected" ] && correct=$((correct + 1))

        printf '%-14s %-12s %-12s %s' "$property" "$expected" "$word" "$auto"
        [ "$word" = "$auto" ] && [ "$auto" = "$expected" ] || printf '   <-- MISMATCH'
        printf '\n'
    done
done

printf '%s\n' '------------------------------------------------------------'
echo "$agreed of $total agree between the two implementations"
echo "$correct of $total match the hand-checked verdict"

[ "$agreed" = "$total" ] && [ "$correct" = "$total" ]
