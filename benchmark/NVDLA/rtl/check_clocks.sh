#!/usr/bin/env bash
# Check edge semantics using NVIDIA's real negative-edge clock gate.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../../.." && pwd)
study=$(realpath -- "${1:-$root/experiment/nvdla-20261029}")
[[ $study == "$root/experiment/"* ]] || exit 2
build=${CONSFLOW_BUILD_DIR:-$study/build}
bin=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
export PATH="$bin:$PATH"
export CONSFLOW_RELATIONS=${CONSFLOW_RELATIONS:-$root/build/consflow_relations.so}
out=$study/probes/clocks
clock=${SAMPLE_CLOCK:-clk}
[[ $clock =~ ^[A-Za-z_][A-Za-z_0-9]*$ ]] || exit 2
[[ $clock == clk ]] || out=$study/probes/clocks-$clock
mkdir -p "$out"
gate=$out/gate.v
# Expose the existing qd register without changing any behavioral statement.
# Checking Q at posedge CP instead would sample CP low in the preponed region
# and make Q trivially zero, which would not test the falling-edge state.
sed -E -e 's/^[[:space:]]*,Q$/ ,Q, QD/' -e 's/^output[[:space:]]+Q ;$/output Q ; output QD; assign QD = qd;/' \
    "$study/upstream/vmod/vlibs/CKLNQD12PO4.v" > "$gate"
for case_name in tied_low sampled_enable wrong_output; do
    dir=$out/$case_name; mkdir -p "$dir"
    enable="1'b0"; assertion='!q'; premise=
    if [[ $case_name == sampled_enable ]]; then
        enable=e
        premise='a: assume property (@(posedge clk) !e);'
    fi
    [[ $case_name != wrong_output ]] || assertion=q
    cat > "$dir/product.sv" <<EOF
// SHAPE PROVENANCE: nvdla/hw nvdlav1 8e06b1b9d85aab65b40d43d08eec5ea4681ff715
// vmod/vlibs/CKLNQD12PO4.v; qd exposed through QD, behavior unchanged.
// qd captures E at negedge CP; Q = CP & qd.
// instance: clock_spec.u_dut
// sampling: {"schema":"veval-sampling/1","source":"clock_spec.clk","port":"clk","basis":"whole-binding","tied":{}}
module clock_spec(
  input wire clk,
  input wire e,
  output wire q
);
  CKLNQD12PO4 u_dut(.CP(clk), .E($enable), .TE(1'b0), .Q(), .QD(q));
  $premise
  p: assert property (@(posedge clk) always [1:1] ($assertion));
endmodule
EOF
    [[ $clock == clk ]] || sed -i "s/\bclk\b/$clock/g" "$dir/product.sv"
    # The answers are fixed before solving. An E sampled low on rising edges
    # may be high on a falling edge; that is a real counterexample to !Q.
    expected=refuted; mode=prove
    # With unconstrained clock stuttering, this true safety property needs
    # an invariant beyond k-induction. Its finite check must be bounded-clean,
    # never relabelled as a proof. The other two cases have genuine CEs.
    if [[ $case_name == tied_low ]]; then expected=bounded-clean-to-K=12; mode=bmc; fi
    printf '%s\n' "$expected" > "$dir/expected.txt"
    jq -n --arg product "$dir/product.sv" --arg dir "$dir" --arg gate "$gate" --arg bin "$bin" --arg mode "$mode" \
        '{product:$product,label:"p",module:"CKLNQD12PO4",instance:"clock_spec.u_dut",work_dir:$dir,
          design_files:[$gate],include_paths:[],defines:[],systemverilog:true,
          oss_cad_bin:$bin,engines:"smtbmc boolector",multiclock:true,
          wall_limit_s:60,address_space_bytes:2147483648,stages:[["prove",$mode,12,60]]}' > "$dir/request.json"
    "$build/consflow_sby" cell --request "$dir/request.json" > "$dir/result.txt"
    actual=$(jq -r .sby_verdict "$dir/cell.json")
    [[ $actual == "$expected" ]] || { cat "$dir/result.txt" >&2; exit 1; }
    grep -qx 'multiclock on' "$dir/prove.sby"
    printf '%s: %s\n' "$case_name" "$actual"
done

for case_name in async_reset bad_pipeline; do
    dir=$out/$case_name; mkdir -p "$dir"
    expected=bounded-clean-to-K=16; target=q
    if [[ $case_name == bad_pipeline ]]; then expected=refuted; target='!q'; fi
    cat > "$dir/product.sv" <<EOF
// SHAPE PROVENANCE: same pinned NVIDIA tree, vmod/vlibs/p_SSYNC2DO_C_PP.v.
// The exact vendor two-stage asynchronous-clear synchronizer is the DUT.
// instance: sync_spec.u_dut
// sampling: {"schema":"veval-sampling/1","source":"sync_spec.clk","port":"clk","basis":"whole-binding","tied":{}}
module sync_spec(
  input wire clk,
  input wire rstn,
  input wire d,
  output wire q
);
  p_SSYNC2DO_C_PP u_dut(.clk(clk), .clr_(rstn), .d(d), .q(q));
  p: assert property (@(posedge clk) disable iff (!rstn)
      always ((not d) or (always [2:2] ($target))));
endmodule
EOF
    [[ $clock == clk ]] || sed -i "s/\bclk\b/$clock/g" "$dir/product.sv"
    # The real synchronizer's port remains named clk.
    [[ $clock == clk ]] || sed -i "s/\.$clock(/.clk(/g" "$dir/product.sv"
    printf '%s\n' "$expected" > "$dir/expected.txt"
    jq -n --arg product "$dir/product.sv" --arg dir "$dir" --arg bin "$bin" \
        --arg design "$study/upstream/vmod/vlibs/p_SSYNC2DO_C_PP.v" \
        '{product:$product,label:"p",module:"p_SSYNC2DO_C_PP",instance:"sync_spec.u_dut",work_dir:$dir,
          design_files:[$design],include_paths:[],defines:[],systemverilog:true,
          oss_cad_bin:$bin,engines:"smtbmc boolector",multiclock:true,
          wall_limit_s:60,address_space_bytes:2147483648,stages:[["bmc","bmc",16,60]]}' > "$dir/request.json"
    "$build/consflow_sby" cell --request "$dir/request.json" > "$dir/result.txt"
    [[ $(jq -r .sby_verdict "$dir/cell.json") == "$expected" ]] || { cat "$dir/result.txt" >&2; exit 1; }
    printf '%s: %s\n' "$case_name" "$expected"
done
