#!/usr/bin/env bash
# Preserve the full nv_full hierarchy and functional arrays.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../../.." && pwd)
source "$here/upstream.env"
study=$(realpath -m -- "${1:-$root/experiment/nvdla-20261029}")
[[ $study == "$root/experiment/"* ]] || exit 2
bin=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
"$here/fetch.sh" "$study"
mkdir -p "$study/compat" "$study/netlist"
patch --silent --output="$study/compat/NV_DW_lsd.v" \
    "$study/upstream/vmod/vlibs/NV_DW_lsd.v" "$here/0001-bounded-leading-sign-loop.patch"
"$here/check_compat.sh" "$study"
generated=$study/upstream/outdir/$NVDLA_CONFIG/vmod
script=$study/netlist/compile.ys
# The vendor repeats one empty placement marker in three synchronization
# files. Permit only that identical duplicate before using -nooverwrite.
duplicates=$(rg --no-filename '^module[[:space:]]+[a-zA-Z0-9_$]+' "$generated" -g '*.v' |
    awk '{print $2}' | sed 's/[(#;].*//' | LC_ALL=C sort | uniq -d)
[[ $duplicates == first_stage_of_sync ]] || { echo "Unexpected duplicate modules: $duplicates" >&2; exit 2; }
while IFS= read -r file; do
    body=$(sed -n '/^module first_stage_of_sync()/,/^endmodule/p' "$file" | tr -d '[:space:]')
    [[ $body == 'modulefirst_stage_of_sync();parametermode=0;endmodule' ]] || exit 2
done < <(rg -l '^module first_stage_of_sync' "$generated" -g '*.v')
# Yosys command quoting, not shell quoting. Paths containing newlines are
# deliberately outside this recipe's interface.
yquote() {
    local s=$1
    [[ $s != *$'\n'* && $s != *$'\r'* ]] || return 2
    s=${s//\\/\\\\}; s=${s//\"/\\\"}
    printf '"%s"' "$s"
}
{
    printf 'read_verilog -sv -defer -nooverwrite'
    printf ' -DSYNTHESIS -DEMULATION -DDESIGNWARE_NOEXIST -DNO_PLI -DNO_PLI_OR_EMU'
    # read_verilog parses -I before unquoting file arguments.
    [[ $generated != *[[:space:]]* ]] || { echo 'Whitespace in the include path is unsupported.' >&2; exit 2; }
    printf ' -I%s -I%s' "$generated/include" "$generated/vlibs"
    while IFS= read -r file; do
        [[ ${file##*/} != NV_DW_lsd.v ]] || file=$study/compat/NV_DW_lsd.v
        printf ' '; yquote "$file"
    done < <(rg --files "$generated" -g '*.v' | LC_ALL=C sort)
    printf '\nhierarchy -check -top NV_nvdla\nproc\nopt_clean\nbwmuxmap\nbmuxmap\ndemuxmap\n'
    printf 'tee -o '; yquote "$study/netlist/stat.txt"; printf ' stat\n'
    printf 'write_verilog -noattr '; yquote "$study/netlist/design.v"; printf '\n'
} > "$script"
/usr/bin/time -v -o "$study/netlist/compile.time" \
    "$bin/yosys" -Q -T -q -s "$script" > "$study/netlist/compile.log" 2>&1
printf 'Netlist: %s\n' "$study/netlist/design.v"
