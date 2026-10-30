#!/bin/bash
# Print Assumptions on every Theorem/Lemma in srcProof; fail unless all are closed.
set -e
cd "$(dirname "$0")"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
for f in $(find . -name '*.v' -not -path '*/repro/*' -not -path './Differential/*' | sort); do
  mod=$(echo "${f#./}" | sed 's/\.v$//; s#/#.#g')
  { echo "From VevalProof Require $mod."
    grep -oE '^ *(Theorem|Lemma) +[A-Za-z0-9_'"'"']+' "$f" | awk '{print $2}' |
      while read -r t; do echo "Print Assumptions $mod.$t."; done; } > "$tmp/a.v"
  out=$(coqc -R . VevalProof "$tmp/a.v" 2>&1)
  n=$(grep -c '^Closed under the global context' <<<"$out" || true)
  total=$(grep -c '^Print Assumptions' "$tmp/a.v" || true)
  if [ "$n" != "$total" ]; then echo "audit: $f: $n/$total closed"; echo "$out" | grep -v '^Closed' | head; exit 1; fi
  echo "audit: $f: $total theorems closed"
done
