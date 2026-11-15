#!/usr/bin/env bash
# Generate the design of $SUITE and check it against the frozen design used on craftm: byte-identical, or the
# same netlist by scripts/design_fingerprint.py. A mismatch stops here: do not run checks on a different design.
#
#   SUITE=plena  PLENA N=8 (MLEN = VLEN = 8) with the plena-scaling recipe ../plena-scaling/rtl-template
#                (upstream 0cb63778 plus compatibility edits), Yosys and the yosys-slang plugin $SLANG_PLUGIN.
#                Output: $WORKSPACE/design/{design.v,tl_pkg.sv}
#   SUITE=coral  Coral NPU RVV backend, integer subset, with the recipe ../coral-npu/rtl/netlist.sh on upstream
#                coralnpu $CORAL_COMMIT plus ../coral-npu/rtl/*.patch. The upstream repository is cloned into
#                $WORKSPACE/coral-design/coralnpu unless CORALNPU_CLONE names an existing clone.
#                Output: $WORKSPACE/coral-design/design.v
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
if [[ -s $DESIGN ]]; then check_design; exit; fi

if [[ $SUITE == plena ]]; then
  d=$WORKSPACE/design
  tpl=$REPO/benchmark/plena-scaling/rtl-template
  [[ -f $SLANG_PLUGIN ]] || { echo "yosys-slang plugin not found: $SLANG_PLUGIN (set SLANG_PLUGIN)" >&2; exit 1; }
  rm -rf "$d"; mkdir -p "$d/netlist"
  cp -r "$tpl/rtl" "$d/rtl"
  sed -i -E "s/(localparam\s+MLEN\s*=\s*)[0-9]+;/\18;/; s/(localparam\s+VLEN\s*=\s*)[0-9]+;/\18;/" \
    "$d/rtl/src/definitions/configuration.svh"
  sed "s|@ROOT@|$d|g" "$tpl/read.ys.in" >"$d/netlist/read.ys"
  cd "$d"
  /usr/bin/time -f "%e %M" -o netlist/time.txt yosys -Q -T -m "$SLANG_PLUGIN" -s netlist/read.ys >netlist/run.log 2>&1 \
    || { grep -i -m5 error netlist/run.log; echo "design generation FAILED" >&2; exit 1; }
  cat netlist/stubs.v netlist/bodies.v >"$DESIGN"
  rm netlist/stubs.v netlist/bodies.v
  cp "$tpl/tl_pkg.sv" "$TLPKG"
  echo "yosys: $(cat netlist/time.txt) (seconds, peak KB)"
else
  d=$WORKSPACE/coral-design
  rtl=$REPO/benchmark/coral-npu/rtl
  mkdir -p "$d"
  clone=${CORALNPU_CLONE:-$d/coralnpu}
  if [[ ! -d $clone/.git ]]; then
    git clone --quiet --filter=blob:none --no-checkout "$CORAL_UPSTREAM" "$clone"
  fi
  git -C "$clone" cat-file -e "$CORAL_COMMIT^{commit}" 2>/dev/null || git -C "$clone" fetch --quiet origin
  rm -rf "$d/src"; mkdir -p "$d/src"
  git -C "$clone" archive "$CORAL_COMMIT" hdl/verilog/rvv | tar -x -C "$d/src"
  for p in "$rtl"/*.patch; do patch -p1 --forward --batch -d "$d/src" <"$p"; done
  /usr/bin/time -f "%e %M" -o "$d/time.txt" "$rtl/netlist.sh" "$d/src" "$DESIGN" >"$d/run.log" 2>&1 \
    || { tail -5 "$d/run.log"; echo "design generation FAILED" >&2; exit 1; }
  echo "yosys: $(cat "$d/time.txt") (seconds, peak KB)"
fi
check_design || { echo "stop and report: do not run checks on a different design" >&2; exit 1; }
