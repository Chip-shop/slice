# Source this file. Every path below can be overridden from the environment.
# SUITE selects the benchmark: plena (198 properties, stage 1) or coral (297 properties, stage 2).
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$KIT/../.." && pwd)"
: "${SUITE:=plena}"
: "${WORKSPACE:=$KIT/work}"                                   # tool and designs; each suite runs in $WORKSPACE/$SUITE
: "${OSS_CAD_SUITE:=$HOME/.local/oss-cad-suite}"              # OSS CAD Suite release 2025-06-04
: "${SLANG_PLUGIN:=$REPO/benchmark/plena-scaling/slang.so}"   # the pinned yosys-slang plugin of the plena-scaling kit (PLENA design only)
: "${TOOL_DIR:=$WORKSPACE/tool}"                              # source and build of the checking tool
: "${VEVAL_BUILD:=$TOOL_DIR/build}"
: "${KIT_RUN:=$WORKSPACE/$SUITE}"                             # lowering/, checks/, cases.csv, results.csv, ...
TOOL_COMMIT=355d529a43913cdf94ab694050fb1cf438b43a2d
LIMIT_S=3600                       # per engine run (k-induction ladder 5/10/20 shares it; PDR has its own)
MEMORY_BYTES=${MEMORY_BYTES:-120000000000}   # per engine run, whole process tree, swap disabled

# The frozen designs. design.v passes if it is byte-identical or has the same order-insensitive fingerprint
# (scripts/design_fingerprint.py): Yosys can write the items of a module in another order when it runs from
# another directory, which changes the bytes but not the netlist.
# PLENA N=8: MLEN = VLEN = 8, upstream PLENA 0cb63778 with the plena-scaling compatibility edits.
PLENA_DESIGN_SHA256=00a98566356898d6f95a9ebcaf8c38537ee303b6265d438a2e5f214da1689b39
PLENA_DESIGN_CANON_SHA256=c6bd39b3d1cec9ebf5ad9d61fd560691520f700eb5313b7364d3229afdcce524
PLENA_TLPKG_SHA256=a5256f86d6c979beaf9da4e919b1f1f0e63e7afd0a88c75666e64442b6685364
# Coral NPU RVV backend, integer subset, VLEN_128: upstream coralnpu 7b4acab5 plus benchmark/coral-npu/rtl patches.
CORAL_UPSTREAM=https://github.com/google-coral/coralnpu.git
CORAL_COMMIT=7b4acab5c574859e715af07923e2cab7565d4270
CORAL_DESIGN_SHA256=00fb5a8133f0e217f053191826bdecf0160750ba6ac94294ae3ce637e27b03b0
CORAL_DESIGN_CANON_SHA256=5e47c0d43120bc9623c56b2a268bbf93cd0aefd8172dfb64e4a760c1752e6f7e

case $SUITE in
  plena)
    DESIGN="$WORKSPACE/design/design.v"; TLPKG="$WORKSPACE/design/tl_pkg.sv"
    DESIGN_LIST="$TLPKG $DESIGN"                               # order as given to the tool
    DESIGN_SHA256=$PLENA_DESIGN_SHA256; DESIGN_CANON_SHA256=$PLENA_DESIGN_CANON_SHA256
    : "${PROPS:=$KIT/properties.csv}"; : "${EXPECTED:=$KIT/expected-results.csv}" ;;
  coral)
    DESIGN="$WORKSPACE/coral-design/design.v"; TLPKG=
    DESIGN_LIST="$DESIGN"
    DESIGN_SHA256=$CORAL_DESIGN_SHA256; DESIGN_CANON_SHA256=$CORAL_DESIGN_CANON_SHA256
    : "${PROPS:=$KIT/coral/properties.csv}"; : "${EXPECTED:=$KIT/coral/expected-results.csv}" ;;
  *) echo "SUITE must be plena or coral" >&2; exit 2 ;;
esac
export KIT REPO SUITE WORKSPACE OSS_CAD_SUITE SLANG_PLUGIN TOOL_DIR VEVAL_BUILD KIT_RUN TOOL_COMMIT LIMIT_S MEMORY_BYTES
export DESIGN TLPKG DESIGN_LIST DESIGN_SHA256 DESIGN_CANON_SHA256 PROPS EXPECTED CORAL_UPSTREAM CORAL_COMMIT
export PATH="$OSS_CAD_SUITE/bin:$HOME/.local/bin:$PATH"       # Spot's ltl2tgba is needed by lowering
export OSS_CAD_BIN="$OSS_CAD_SUITE/bin" CONSFLOW_BUILD_DIR="$VEVAL_BUILD"

# The PLENA specification and the tool patches are added at the freeze (inputs/FROZEN, written by
# freeze/import.sh). The tool build needs the patches, so every suite needs the freeze for the build; the
# PLENA run scripts also need it for the specification. SMOKE=1 allows a test run on unfrozen inputs; its
# results are not reference results.
require_frozen() {
  if [[ ! -f $KIT/inputs/FROZEN && ${SMOKE:-0} != 1 ]]; then
    echo "inputs are not frozen yet (no inputs/FROZEN); wait for the freeze commit" >&2
    exit 2
  fi
}
require_suite_inputs() {
  if [[ $SUITE == plena ]]; then require_frozen; fi
}

check_design() {
  [[ -s $DESIGN ]] || { echo "$SUITE design not generated: run SUITE=$SUITE scripts/gen_design.sh" >&2; return 1; }
  if [[ $SUITE == plena ]]; then
    [[ $(sha256sum <"$TLPKG") == "$PLENA_TLPKG_SHA256  -" ]] || { echo "tl_pkg.sv differs from the frozen file" >&2; return 1; }
  fi
  if [[ $(sha256sum <"$DESIGN") == "$DESIGN_SHA256  -" ]]; then echo "$SUITE design.v: byte-identical to the frozen design"; return 0; fi
  if [[ $(python3 "$KIT/scripts/design_fingerprint.py" "$DESIGN") == "$DESIGN_CANON_SHA256" ]]; then
    echo "$SUITE design.v: same netlist as the frozen design (item order differs; fingerprint matches)"; return 0
  fi
  echo "$SUITE design.v differs from the frozen design" >&2; return 1
}
