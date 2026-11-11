# Source this file. Paths are relative to the repository; override with the variables below.
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$KIT/../.." && pwd)"
: "${VEVAL_BUILD:=$REPO/build}"                        # where `cmake --build` put veval and consflow_*
: "${OSS_CAD_SUITE:=$HOME/.local/oss-cad-suite}"       # OSS CAD Suite, release 2025-06-04
: "${SLANG_PLUGIN:=$KIT/slang.so}"                     # yosys-slang plugin (see README)
export KIT REPO VEVAL_BUILD OSS_CAD_SUITE SLANG_PLUGIN
export PATH="$OSS_CAD_SUITE/bin:$HOME/.local/bin:$PATH" # Spot ltl2tgba is needed only for lowering
export CONSFLOW_ROOT="$REPO" CONSFLOW_BUILD_DIR="$VEVAL_BUILD"
VEVAL="$VEVAL_BUILD/veval"
BUNDLE=${PLENA_WORKSPACE:-$KIT}
export BUNDLE
