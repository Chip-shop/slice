// T16 width-changing member variant; extension/truncation is deliberately outside fixed bit-layout support.
// T16 explicit typed variant of the sourced Coral reduced sliced-member layout.
// The first member has a same-width sign-changing cast; outside admitted
// transparent-cast scope even though concat bit values happen to agree.
// Original corpus is unchanged; this is a conversion refusal discriminator.
// The concatenation shapes milestone 1 of PLAN-2c does NOT cover, and which
// must therefore keep being refused -- with MULTI-SIGNAL-AGGREGATE, and now
// with a witness that says which member blocked it.
//
// Milestone 1 admits `port = {s_k, ..., s_0}' where every member is the WHOLE
// of some signal. The three shapes below each break that in one way, and each
// is copied off a netlist rather than invented. They are milestone 2's domain;
// this round refuses them and says so.
//
// The refusal is of the WHOLE BINDING, not of the offending member alone.
// `u_signext' is the case that pins this: `evl' is a perfectly good whole
// member of that bundle, but it shares the port with a repeated bit, so a
// property over `evl' still does not carry there. Admitting the good members
// of a bad bundle would be milestone 2 done badly -- the bits of the port a
// member occupies are only determined once every member's width is known, and
// a repeated bit means one source bit has two homes.
//
// SHAPE 1 -- MEMBERS ARE SLICES.  `u_slicemem'.
// benchmark/coral-npu/netlist/design.v:339733, the top part of the same RVVCmd
// bundle whose bottom part is the positive corpus (concat_cmd_unit.sv):
//
//     assign lcmd[136:48] = { inst[88:21], evstart[6:0], inst[13:0] };
//
// Three members, none of them whole: two slices of `inst' (89 bits) and one
// of `evstart' (8 bits, design.v:339726). Copied at reduced width with the
// structure kept -- a high slice of one signal, a low-but-not-whole run of a
// second, a low slice of the first:
//
//     { inst[8:5], evstart[2:0], inst[1:0] }      4 + 3 + 2 = 9 bits
//
// Hand-computed tiling, for the witness to be checked against: inst[1:0] at
// d[1:0], evstart[2:0] at d[4:2], inst[8:5] at d[8:5]. Milestone 2 would
// carry a read of `inst[7:6]' to `d[7:6]'; milestone 1 must not.
//
// SHAPE 2 -- A REPEATED BIT.  `u_signext'.
// benchmark/PLENA_full/netlist/design.v:660085, instance `fp_adder_inst' of
// module `fp_cp_adder$plena...fp_cp_adder' (design.v:660014):
//
//     .exp_a({ signed_exp_a[6], signed_exp_a }),
//
// which is Yosys's rendering of the RTL's `.exp_a(signed_exp_a)' into a port
// one bit wider and signed (fp_cp_adder.sv:112 -> fp_adder.sv:25). Bit 6 of
// `signed_exp_a' arrives TWICE: as port bit 6 and as port bit 7.
//
// HONEST NOTE ON THIS ONE. That binding as written mentions ONE signal, and
// the tool already has a route for it -- test/tools/partial_unit.sv pins it:
// the monitor carries over the runs and the PRINTED form is withheld, which
// is that shape's refusal and must not change (PLAN-2c 定义 4). What does not
// exist verbatim in any of the four subjects is a repeated bit sharing a port
// with a second signal: a census of every concatenated port binding in
// coral-npu and PLENA_full turns up exactly two repeated-bit bindings,
// `.exp_a' and `.exp_b' above, both single-signal. So the member shape here
// is copied and the bundle it sits in is the coral one, and the composition
// is stated rather than claimed to have been found:
//
//     { signed_exp_a[6], signed_exp_a, evl }     1 + 7 + 8 = 16 bits
//
// Tiling: evl at d[7:0], signed_exp_a at d[14:8], signed_exp_a[6] again at
// d[15]. The first member is not a whole signal AND its bit already has a
// home at d[14], so this is refused twice over.
//
// SHAPE 3 -- CONSTANT PADDING.  `u_pad'.
// benchmark/coral-npu/netlist/design.v:339726, in the same decode unit:
//
//     assign evstart = { 1'h0, csr_vstart };
//
// `csr_vstart' is [6:0] and `evstart' is [7:0] (design.v:3905, 3915 of that
// module), so the top bit is a literal zero. The same shape appears directly
// as a port binding at design.v:314632,
//
//     .shift_amount({ 1'h0, shift_amount16[3:0] }),
//
// and it is written as a port binding here because sigma is read from port
// bindings. Tiling: csr_vstart at d[6:0], a constant at d[7]. A whole member
// and a constant -- the member could be carried, the port bit the constant
// occupies has no parent signal behind it, and deciding what a property over
// the padded port means is milestone 2's problem.
//
// EXPECTED, for every observation that reaches one of these three ports:
// not carried, primary code MULTI-SIGNAL-AGGREGATE, and a witness naming the
// member that blocked it. The witness is the part that is new in milestone 1
// -- at HEAD these fates carry no witness at all.

module sink9(input clk, input [8:0] d, output logic o);
    always_ff @(posedge clk) o <= |d;
endmodule

module sink16(input clk, input [15:0] d, output logic o);
    always_ff @(posedge clk) o <= |d;
endmodule

module sink8(input clk, input [7:0] d, output logic o);
    always_ff @(posedge clk) o <= |d;
endmodule

module width_layout_unit(input clk,
                           input [8:0] inst,
                           input [7:0] evstart,
                           input signed [6:0] signed_exp_a,
                           input [7:0] evl,
                           input [6:0] csr_vstart,
                           output logic o_slice,
                           output logic o_signext,
                           output logic o_pad);

    // SHAPE 1: every member is a slice.
    sink9 u_slicemem(.clk(clk),
                     .d({5'(inst[8:5]), evstart[2:0], inst[1:0]}),
                     .o(o_slice));

    // SHAPE 2: a repeated bit, sharing the port with a whole member.
    sink16 u_signext(.clk(clk),
                     .d({signed_exp_a[6], signed_exp_a, evl}),
                     .o(o_signext));

    // SHAPE 3: constant padding above a whole member.
    sink8 u_pad(.clk(clk), .d({1'h0, csr_vstart}), .o(o_pad));

    // Reads a member exactly -- and it is still a slice member, so it stays
    // refused. If this one ever carries, milestone 2 has been done by
    // accident and without its per-bit certificates.
    p_inst_top: assert property (@(posedge clk) inst[8:5] != 4'hF);

    // The middle member of the slice bundle, from a second signal: the
    // witness has a choice of members to name and must name one that is
    // actually blocking.
    p_evstart_mid: assert property (@(posedge clk) evstart[2:0] != 3'h7);

    // The same read partial_unit.sv's p_exp makes, in a bundle rather than
    // alone. There it carries as a monitor with the printed form withheld;
    // here the port has a second signal on it and it does not carry at all.
    p_exp_low: assert property (@(posedge clk) signed_exp_a[3:0] != 4'h5);

    // A WHOLE member of a bundle that also contains a repeated bit. The
    // member itself is fine; the binding is not. Refused.
    p_evl_in_bundle: assert property (@(posedge clk) evl[3:0] != 4'h0);

    // A whole member sharing a port with constant padding. Refused.
    p_csr: assert property (@(posedge clk) csr_vstart[3:0] != 4'h5);

endmodule
