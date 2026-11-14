#!/usr/bin/bash
set -euo pipefail
induction=false
for arg in "$@"; do [[ $arg != -i ]] || induction=true; done
args=()
while (($#)); do
  if $induction; then
    case $1 in
      --dump-vcd|--dump-yw|--dump-vlogtb|--dump-smtc) shift 2; continue;;
    esac
  fi
  args+=("$1"); shift
done
exec '/home/leiqi/.local/oss-cad-suite/bin/yosys-smtbmc' "${args[@]}"
