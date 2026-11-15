#!/usr/bin/env bash
# Step 1, lowering: one `veval transport` run per specification file, restricted to the properties of this
# kit (--assertion; every assumption and the reset contract are kept), followed by the Job files for
# k-induction and PDR. The Jobs include the whole-chip Job of every property (the baseline). Each file is
# lowered once, inside its own systemd unit with the same 120 GB process-tree limit as the checks.
# usage: [SUITE=plena|coral] scripts/lower.sh [SPEC_ID ...]    default: every spec_id in $PROPS
# A spec_id names one specification file (column spec_id of the property list; the top module when absent).
# env:   PROPS (default properties.csv), LOWER_JOBS parallel files (default 4), LOWER_THREADS -j per file (16)
# Output: $KIT_RUN/lowering/<spec_id>/{source.sv,products,log,jobs-ki,jobs-pdr,profile.jsonl,DONE,...}, with $KIT_RUN = $WORKSPACE/$SUITE
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
require_suite_inputs
: "${LOWER_JOBS:=4}" "${LOWER_THREADS:=16}"
check_design >/dev/null
[[ -f $TOOL_DIR/BUILT || -n ${VEVAL_BUILD_EXTERNAL:-} ]] || { echo "tool not built: run scripts/build_tool.sh" >&2; exit 1; }
for b in veval consflow_jobs consflow_engine; do [[ -x $VEVAL_BUILD/$b ]] || { echo "missing $VEVAL_BUILD/$b" >&2; exit 1; }; done
command -v ltl2tgba >/dev/null || { echo "Spot's ltl2tgba is not on PATH" >&2; exit 1; }

lower_one() {
  local id=$1 out=$KIT_RUN/lowering/$1 mod spec labels args=() designs=()
  if [[ -f $out/DONE ]]; then echo "$id: lowered"; return 0; fi
  if [[ -e $out ]]; then echo "$id: incomplete lowering in $out; move it aside to retry" >&2; return 1; fi
  read -r mod spec < <(python3 -c 'import csv,sys
for r in csv.DictReader(open(sys.argv[1])):
    if (r.get("spec_id") or r["spec_module"]) == sys.argv[2]: print(r["spec_module"], r["spec_file"]); break' "$PROPS" "$id")
  [[ -n ${mod:-} ]] || { echo "$id: not in $PROPS" >&2; return 1; }
  mapfile -t labels < <(python3 -c 'import csv,sys; [print(r["property"]) for r in csv.DictReader(open(sys.argv[1])) if (r.get("spec_id") or r["spec_module"])==sys.argv[2]]' "$PROPS" "$id")
  for l in "${labels[@]}"; do args+=(--assertion "$l"); done
  for f in $DESIGN_LIST; do designs+=(--design "$f"); done
  mkdir -p "$out"
  cp "$REPO/$spec" "$out/source.sv"
  printf '%s\n' "${labels[@]}" >"$out/assertions.txt"
  cat >"$out/lower.sh" <<INNER
set -euo pipefail
cd "$out"
"$VEVAL_BUILD/veval" transport source.sv $DESIGN_LIST --top "$mod" --out products --log log \\
  --placement single-path --no-symeval --environment-profile full --log-format sqlite \\
  --generation-profile profile.jsonl -j "$LOWER_THREADS" ${args[*]}
"$VEVAL_BUILD/consflow_jobs" --out products --log log --jobs jobs-ki --engine sby --method smtbmc --solver boolector \\
  --no-memory-limit --timeout $LIMIT_S --ladder '[["prove_d5","prove",5,null],["prove_d10","prove",10,null],["prove_d20","prove",20,null]]' \\
  --generation-threads "$LOWER_THREADS" --whole-design "$mod.u_dut" --whole-design-policy keep --binary "$VEVAL_BUILD/veval" \\
  ${designs[*]}
"$VEVAL_BUILD/consflow_jobs" --out products --log log --jobs jobs-pdr --engine sby --method 'abc pdr' --solver none \\
  --no-memory-limit --timeout $LIMIT_S --ladder '[["pdr","prove",1,null]]' \\
  --generation-threads "$LOWER_THREADS" --whole-design "$mod.u_dut" --whole-design-policy keep --binary "$VEVAL_BUILD/veval" \\
  ${designs[*]}
INNER
  echo "$id: lowering ${#labels[@]} properties (top $mod)"
  systemd-run --user --wait --collect --quiet --unit="pfr-$SUITE-lower-${id//_/-}-$$" \
    -p MemoryAccounting=yes -p MemoryMax="$MEMORY_BYTES" -p MemorySwapMax=0 -p CPUAccounting=yes \
    -p LimitCORE=0 -p RuntimeMaxSec=14400 \
    --setenv=PATH="$PATH" --setenv=HOME="$HOME" --setenv=OSS_CAD_BIN="$OSS_CAD_BIN" --setenv=CONSFLOW_BUILD_DIR="$CONSFLOW_BUILD_DIR" \
    -p "StandardOutput=append:$out/unit.log" -p "StandardError=append:$out/unit.log" \
    "$KIT/scripts/in_unit.sh" "$out/run" /bin/bash "$out/lower.sh" || true
  if [[ $(cat "$out/run/run.exit" 2>/dev/null) == 0 && -s $out/jobs-ki/index.json && -s $out/jobs-pdr/index.json ]]; then
    date -u +%FT%TZ >"$out/DONE"; echo "$id: done"
  else
    echo "$id: lowering FAILED, see $out/unit.log" >&2; return 1
  fi
}
export -f lower_one
export LOWER_THREADS
if (($#)); then mods=("$@"); else
  mapfile -t mods < <(python3 -c 'import csv,sys; print(*dict.fromkeys(r.get("spec_id") or r["spec_module"] for r in csv.DictReader(open(sys.argv[1]))), sep="\n")' "$PROPS")
fi
mkdir -p "$KIT_RUN/lowering"
printf '%s\n' "${mods[@]}" | xargs -P "$LOWER_JOBS" -I{} bash -c 'lower_one "$@"' _ {}
