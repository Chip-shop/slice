#!/usr/bin/env bash
# run_ladder.sh -- motivation-example ladder for the vadd type-consistency
# property: one property, five hierarchy levels, time and peak memory per
# level, with vs without the authored boundary assumptions at depth 0.
#
# See README.md in this directory for what the experiment is and what the
# numbers mean.  make_table.py turns the outputs of this script into the
# final table.
#
# Usage:
#   ./run_ladder.sh [--cap GB] [--timeout-big S] [--timeout-small S] [--dry]
#                   [ARM ...]
#
#   --cap GB          RLIMIT_AS for every arm, in GB.  Default:
#                     min(200, MemAvailable_GB - 30).  Depths 0-1 need a
#                     large-memory host; at a small cap (e.g. 32) they abort
#                     by design -- that abort is itself a result, and the
#                     script continues to the next arm.
#   --timeout-big S   per-attempt prove timeout for depths 0-1 (default 1200)
#   --timeout-small S per-attempt prove timeout for depths 2-4 (default 600)
#   --dry             print the exact command line of every selected arm and
#                     exit without running anything
#   ARM ...           subset of: products d0_with d0_noassume d1_backend
#                     d2_decode d3_unit d4_ari   (default: all, in that order)
#
# Arms:
#   products     regenerate the per-module spec products from the COMMITTED
#                spec via `veval transport' (transport only, no prove).  The
#                d1-d4 arms consume these products; they are never shipped,
#                so the artifact always matches the committed spec.
#                KNOWN TOOL GAP, worked around here and disclosed in the
#                README: the product printer emits references to nets inside
#                DESCENDANT instances relative to the DUT module and without
#                escaped-identifier spelling, so the d1/d2/d3 products do not
#                elaborate standalone as printed.  This script applies a
#                content-preserving spelling fix (prefix `u_dut.', spell the
#                two-level instance name the way the netlist declares it) to
#                out/patched/d{1,2,3}.sv.  The d4 product needs no fix.
#                Additionally, a product's own top instance is a whole-design
#                instance, which the prove pass declines by policy, so the
#                d1/d2/d3 arms elaborate through a generated one-line wrapper
#                (same route as bigmem_top.sv at depth 0); d4 needs none
#                because its landing is the property's only one, which the
#                tool attempts.
#   d0_with      whole chip via the bigmem_top wrapper, all authored assume
#                labels passed (the labels are grepped from the committed
#                spec at runtime -- self-updating, not a frozen list).
#   d0_noassume  same invocation, property only: no authored assumption is
#                passed.  The depth-0 with/without comparison is the live one.
#   d1_backend   the tool-generated backend product, standalone.
#   d2_decode    the decode product, standalone.
#   d3_unit      the decode-unit product, standalone.
#   d4_ari       the arithmetic-decode product, standalone.
#
# Each running arm is executed under `ulimit -v` (RLIMIT_AS), /usr/bin/time
# -v, an outer `timeout` (prove timeout + 100 s slack), and a 1 Hz sampler
# that records session RSS, MemAvailable and SwapFree to out/<arm>/rss.log
# (the SwapFree column proves swap was never touched).  Arms run strictly
# serially: concurrent arms would contaminate each other's wall clocks.
#
# NOTE on argument order: the token order of the d0 arms deliberately
# mirrors the recorded 2026-08-12 measurement scripts byte-for-byte (modulo
# output paths and the cap value), so a reproducer can diff `--dry` output
# against the recorded recipes.  That is why d0_with and d0_noassume order
# their flags differently.
set -u

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
V="$(cd "$DIR/../.." && pwd)"
OUT="$DIR/out"
VEVAL="$V/build/veval"
SPEC="$V/benchmark/coral-npu/spec/rvvcore_spec.sv"
NETLIST="$V/benchmark/coral-npu/netlist/design.v"
WRAPPER="$DIR/bigmem_top.sv"

CAP=""
T_BIG=1200
T_SMALL=600
DRY=0
ARMS=()

usage () { sed -n '2,64p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --cap)           CAP="$2"; shift 2 ;;
    --timeout-big)   T_BIG="$2"; shift 2 ;;
    --timeout-small) T_SMALL="$2"; shift 2 ;;
    --dry)           DRY=1; shift ;;
    -h|--help)       usage; exit 0 ;;
    products|d0_with|d0_noassume|d1_backend|d2_decode|d3_unit|d4_ari)
                     ARMS+=("$1"); shift ;;
    *) echo "run_ladder.sh: unknown argument '$1'" >&2; usage >&2; exit 2 ;;
  esac
done
[ "${#ARMS[@]}" -eq 0 ] && ARMS=(products d0_with d0_noassume d1_backend d2_decode d3_unit d4_ari)

# ---- preflight ------------------------------------------------------------
fail=0
[ -x "$VEVAL" ]        || { echo "missing: $VEVAL (build the tool first: mkdir -p build && cd build && cmake .. && make veval)" >&2; fail=1; }
[ -f "$SPEC" ]         || { echo "missing: $SPEC" >&2; fail=1; }
[ -f "$NETLIST" ]      || { echo "missing: $NETLIST" >&2; fail=1; }
[ -f "$WRAPPER" ]      || { echo "missing: $WRAPPER" >&2; fail=1; }
[ -x /usr/bin/time ]   || { echo "missing: /usr/bin/time (GNU time; 'time -v' is required)" >&2; fail=1; }
[ "$fail" -eq 0 ] || exit 1

if [ -z "$CAP" ]; then
  AVAIL_GB=$(awk '/MemAvailable/{printf "%d", $2/1048576}' /proc/meminfo)
  CAP=$((AVAIL_GB - 30)); [ "$CAP" -gt 200 ] && CAP=200
  [ "$CAP" -lt 4 ] && CAP=4
fi
echo "cap: ${CAP} GB (RLIMIT_AS per arm; default is min(200, MemAvailable-30))"
echo "timeouts: ${T_BIG} s (depths 0-1), ${T_SMALL} s (depths 2-4)"

# The authored assumption labels, grepped from the committed spec at runtime
# so the list can never go stale against the spec.  This reproduces the
# frozen 50-label list of the recorded runs (49 boundary assumptions + the
# power-on reset contract).
mapfile -t ASSUME_LABELS < <(sed -nE \
  's/^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*:[[:space:]]*assume property.*/\1/p' \
  "$SPEC")
ASSUME_ARGS=()
for l in "${ASSUME_LABELS[@]}"; do ASSUME_ARGS+=(--property "$l"); done
echo "authored assume labels found in spec: ${#ASSUME_LABELS[@]}"

# Product files the d1-d4 arms consume (regenerated by the `products' arm).
P_BACKEND="$OUT/Result/coral-npu/products/rvv_backend_RvvCore_backend_spec.sv"
P_DECODE="$OUT/Result/coral-npu/products/rvv_backend_decode_RvvCore_backend_u_decode_de1_spec.sv"
P_UNIT="$OUT/Result/coral-npu/products/rvv_backend_decode_unit_RvvCore_backend_u_decode_de1_DECODE_UNIT_0__u_decode_unit_spec.sv"
P_ARI="$OUT/Result/coral-npu/products/rvv_backend_decode_unit_ari_RvvCore_backend_u_decode_de1_DECODE_UNIT_0__u_decode_unit_u_ari_decode_spec.sv"

# Content-preserving spelling fix for descendant-instance references (see
# the KNOWN TOOL GAP note in the header) plus a generated one-line wrapper
# so the product's own instance is attempted.  prepare_arm <depth> <product>
# <top-module> <sed-rule> writes out/patched/d<depth>.sv and
# out/wrappers/d<depth>_wrap.sv.
prepare_arm () {
  local d="$1" product="$2" top="$3" rule="$4"
  mkdir -p "$OUT/patched" "$OUT/wrappers"
  sed "$rule" "$product" > "$OUT/patched/d${d}.sv"
  {
    echo "// Generated by run_ladder.sh: one extra hierarchy level so the"
    echo "// product's own instance is attempted rather than declined as a"
    echo "// whole-design instance (same route as bigmem_top.sv at depth 0)."
    echo "module d${d}_wrap;"
    echo "  ${top} u_spec();"
    echo "endmodule"
  } > "$OUT/wrappers/d${d}_wrap.sv"
}

# The netlist spells the decode unit instance as ONE escaped identifier
# (\DECODE_UNIT[0].u_decode_unit ); these rules restore that spelling and
# the u_dut. prefix.  They rewrite reference SPELLING only, never content.
RULE_D1='s/u_decode_de1\.DECODE_UNIT\[0\]\.u_decode_unit\./u_dut.u_decode_de1.\\DECODE_UNIT[0].u_decode_unit ./g'
RULE_D2='s/DECODE_UNIT\[0\]\.u_decode_unit\./u_dut.\\DECODE_UNIT[0].u_decode_unit ./g'
RULE_D3='s/\bu_ari_decode\./u_dut.u_ari_decode./g'

# ---- one arm --------------------------------------------------------------
# run_arm <name> <timeout-s> <veval-arg>...
run_arm () {
  local name="$1" to="$2"; shift 2
  local out="$OUT/$name"
  if [ "$DRY" -eq 1 ]; then
    echo "DRY $name:"
    printf '  %s' "$VEVAL"; printf ' %s' "$@"; printf '\n'
    return 0
  fi
  mkdir -p "$out"
  echo "=== ARM $name  cap=${CAP}G  timeout=${to}s  $(date -Is) ==="
  ( ulimit -v $((CAP * 1024 * 1024))
    exec setsid /usr/bin/time -v timeout $((to + 100)) "$VEVAL" "$@" \
        > "$out/stdout.txt" 2> "$out/stderr.txt" ) &
  local shell_pid=$!
  sleep 2
  local pid sid
  pid=$(pgrep -f "motivation/out/$name/" | head -1)
  sid=$(ps -o sid= -p "${pid:-$shell_pid}" 2>/dev/null | tr -d ' ')
  : > "$out/rss.log"
  while kill -0 "$shell_pid" 2>/dev/null; do
    RSS=$(ps -o rss= --sid "${sid:-0}" 2>/dev/null | awk '{s+=$1} END {print s+0}')
    read -r AVAIL SWAPFREE < <(awk '/MemAvailable/{a=$2} /SwapFree/{s=$2} END{print a, s}' /proc/meminfo)
    echo "$(date +%s) $RSS $AVAIL $SWAPFREE $(cut -d' ' -f1 /proc/loadavg)" >> "$out/rss.log"
    sleep 1
  done
  wait "$shell_pid"
  echo "ARM $name exit=$?"
  grep -E "Elapsed \(wall|Maximum resident" "$out/stderr.txt" || true
  grep -aE "^prove .*decode_map_vadd " "$out/stderr.txt" | cut -c1-200 || true
  echo
}

# ---- arm command lines ----------------------------------------------------
# Ordered cheap-safe: products first (d1-d4 need it), then the ladder top-down.
for arm in "${ARMS[@]}"; do
  case "$arm" in

    products)
      # Transport only, no prove: regenerate the per-module products from
      # the committed spec.  Same invocation shape as d0_with minus the
      # wrapper and the prove flags.  (Arm bookkeeping goes to
      # out/products_run; the native result tree to out/Result/coral-npu.)
      run_arm products_run "$T_BIG" transport \
          "$SPEC" "$NETLIST" \
          --top rvvcore_spec --verilog \
          --out "$OUT/Result/coral-npu" --result-layout \
          --log "$OUT/log/coral-npu" \
          "${ASSUME_ARGS[@]}" --property rvvcore_decode_map_vadd
      if [ "$DRY" -eq 0 ]; then
        for p in "$P_BACKEND" "$P_DECODE" "$P_UNIT" "$P_ARI"; do
          [ -f "$p" ] || echo "WARNING: expected product not regenerated: $p" >&2
        done
      fi
      ;;

    d0_with)
      # Token order mirrors the recorded arm5_chip recipe.
      run_arm d0_with "$T_BIG" transport \
          "$SPEC" "$NETLIST" "$WRAPPER" \
          --top bigmem_top --verilog \
          --out "$OUT/d0_with/products" --log "$OUT/d0_with/log" \
          --prove --prove-timeout "$T_BIG" --prove-memory "$CAP" \
          "${ASSUME_ARGS[@]}" --property rvvcore_decode_map_vadd
      ;;

    d0_noassume)
      # Token order mirrors the recorded table_fill d0_noassume recipe.
      # Dropping the assumptions IS the experiment here (deliberate
      # inversion of the usual full-premise-set discipline).
      run_arm d0_noassume "$T_BIG" transport \
          "$SPEC" "$NETLIST" "$WRAPPER" \
          --top bigmem_top --verilog \
          --property rvvcore_decode_map_vadd \
          --out "$OUT/d0_noassume/products" --log "$OUT/d0_noassume/log" \
          --prove --prove-timeout "$T_BIG" --prove-memory "$CAP"
      ;;

    d1_backend)
      [ "$DRY" -eq 1 ] || [ -f "$P_BACKEND" ] || { echo "d1_backend: run the 'products' arm first" >&2; continue; }
      [ "$DRY" -eq 1 ] || prepare_arm 1 "$P_BACKEND" rvv_backend_RvvCore_backend_spec "$RULE_D1"
      run_arm d1_backend "$T_BIG" transport \
          "$OUT/patched/d1.sv" "$NETLIST" "$OUT/wrappers/d1_wrap.sv" \
          --top d1_wrap --verilog \
          --property rvvcore_decode_map_vadd \
          --out "$OUT/d1_backend/products" --log "$OUT/d1_backend/log" \
          --prove --prove-timeout "$T_BIG" --prove-memory "$CAP"
      ;;

    d2_decode)
      [ "$DRY" -eq 1 ] || [ -f "$P_DECODE" ] || { echo "d2_decode: run the 'products' arm first" >&2; continue; }
      [ "$DRY" -eq 1 ] || prepare_arm 2 "$P_DECODE" rvv_backend_decode_RvvCore_backend_u_decode_de1_spec "$RULE_D2"
      run_arm d2_decode "$T_SMALL" transport \
          "$OUT/patched/d2.sv" "$NETLIST" "$OUT/wrappers/d2_wrap.sv" \
          --top d2_wrap --verilog \
          --property rvvcore_decode_map_vadd \
          --out "$OUT/d2_decode/products" --log "$OUT/d2_decode/log" \
          --prove --prove-timeout "$T_SMALL" --prove-memory "$CAP"
      ;;

    d3_unit)
      [ "$DRY" -eq 1 ] || [ -f "$P_UNIT" ] || { echo "d3_unit: run the 'products' arm first" >&2; continue; }
      [ "$DRY" -eq 1 ] || prepare_arm 3 "$P_UNIT" rvv_backend_decode_unit_RvvCore_backend_u_decode_de1_DECODE_UNIT_0__u_decode_unit_spec "$RULE_D3"
      run_arm d3_unit "$T_SMALL" transport \
          "$OUT/patched/d3.sv" "$NETLIST" "$OUT/wrappers/d3_wrap.sv" \
          --top d3_wrap --verilog \
          --property rvvcore_decode_map_vadd \
          --out "$OUT/d3_unit/products" --log "$OUT/d3_unit/log" \
          --prove --prove-timeout "$T_SMALL" --prove-memory "$CAP"
      ;;

    d4_ari)
      [ "$DRY" -eq 1 ] || [ -f "$P_ARI" ] || { echo "d4_ari: run the 'products' arm first" >&2; continue; }
      run_arm d4_ari "$T_SMALL" transport \
          "$P_ARI" "$NETLIST" \
          --top rvv_backend_decode_unit_ari_RvvCore_backend_u_decode_de1_DECODE_UNIT_0__u_decode_unit_u_ari_decode_spec --verilog \
          --property rvvcore_decode_map_vadd \
          --out "$OUT/d4_ari/products" --log "$OUT/d4_ari/log" \
          --prove --prove-timeout "$T_SMALL" --prove-memory "$CAP"
      ;;
  esac
done

if [ "$DRY" -eq 0 ]; then
  echo "LADDER-DONE $(date -Is)"
  echo "Now generate the table:  python3 $DIR/make_table.py"
fi
