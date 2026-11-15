#!/usr/bin/env bash
# craftm only, run once when the benchmark is frozen. One command:
#   1. copies the files listed in freeze/sources.tsv from the main worktree ($MAIN) into this kit and checks
#      each copy byte for byte against its source;
#   2. writes inputs/SHA256SUMS over every specification file and tool patch the kit uses;
#   3. compares each property's text with the input of the craftm run that produced its reference result
#      (freeze/check_reference_inputs.py; any difference stops the freeze);
#   4. rebuilds properties.csv and expected-results.csv from craftm's results, and the Coral tables;
#   5. writes inputs/FROZEN, which the run scripts require.
# It does not commit. Review `git status`/`git diff`, then commit on this branch.
# usage: freeze/import.sh [--preview]   --preview runs steps 1-4 and leaves inputs/FROZEN absent.
set -Eeuo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
: "${MAIN:=/home/magna/Projects/research/veval}"
export MAIN
preview=0; [[ ${1:-} == --preview ]] && preview=1
rm -f "$KIT/inputs/FROZEN"
while IFS=$'\t' read -r dst src; do
  [[ -z $dst || $dst == \#* ]] && continue
  [[ -f $MAIN/$src ]] || { echo "missing source: $MAIN/$src" >&2; exit 1; }
  mkdir -p "$(dirname "$KIT/$dst")"
  rm -f "$KIT/$dst"                   # sources can be read-only; replace the copy
  cp "$MAIN/$src" "$KIT/$dst"
  chmod 644 "$KIT/$dst"
  a=$(sha256sum <"$MAIN/$src"); b=$(sha256sum <"$KIT/$dst")
  [[ $a == "$b" ]] || { echo "copy differs from source: $dst" >&2; exit 1; }
  printf '%s\t%s\t%s\n' "$dst" "$src" "${a%% *}"
done <"$KIT/freeze/sources.tsv" >"$KIT/freeze/imported.tsv"
echo "copied $(wc -l <"$KIT/freeze/imported.tsv") files; source hashes in freeze/imported.tsv"
(cd "$KIT" && sha256sum inputs/specs/*/*.sv inputs/tool-patches/*.patch ../plena-scaling/specs/*.sv) >"$KIT/inputs/SHA256SUMS"
(cd "$KIT" && sha256sum -c --quiet inputs/SHA256SUMS) && echo "inputs/SHA256SUMS written and verified"
python3 "$KIT/freeze/build_properties.py"
python3 "$KIT/freeze/check_reference_inputs.py"
python3 "$KIT/freeze/build_expected.py"
python3 "$KIT/coral/build_tables.py"       # refreshes the Coral reference (the 12 rerun on craftm)
if ((preview == 0)); then
  printf 'frozen %s; main worktree %s at %s\n' "$(date -u +%FT%TZ)" "$MAIN" "$(git -C "$MAIN" rev-parse --short HEAD)" \
    >"$KIT/inputs/FROZEN"
  echo "wrote inputs/FROZEN"
else
  echo "preview: inputs/FROZEN not written"
fi
git -C "$KIT" status --short -- .
