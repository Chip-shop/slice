// Whole-member concatenation: the milestone-1 domain of PLAN-2c.
//
// The shape is the RVVCmd command bundle that coral's frontend hands to
// decode. In benchmark/coral-npu/netlist/design.v, module
// `rvv_backend_decode_unit_ari$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].
// u_decode_unit.u_ari_decode' (design.v:325999) builds `lcmd[136:0]' out of
// its fields. Yosys writes the tiling as one concatenation for the top part
// and as one assign per field for the bottom part -- the same sigma either
// way, because a field assign onto a fixed range and a concatenation operand
// at a fixed offset say the same thing:
//
//     design.v:339733  assign lcmd[136:48] = { inst[88:21], evstart[6:0],
//                                              inst[13:0] };   <- MEMBERS ARE
//                                                                 SLICES; that
//                                                                 is the
//                                                                 milestone-2
//                                                                 half and it
//                                                                 lives in
//                                                                 concat_refused_unit.sv
//     design.v:339735  assign lcmd[47:45] = eew_vs1;           (3)
//     design.v:339736  assign lcmd[44:42] = eew_vs2;           (3)
//     design.v:339737  assign lcmd[41:39] = eew_vd;            (3)
//     design.v:339738  assign lcmd[38:36] = eew_max;           (3)
//     design.v:339739  assign lcmd[35:32] = emul_vs1;          (4)
//     design.v:339740  assign lcmd[31:28] = emul_vs2;          (4)
//     design.v:339741  assign lcmd[27:24] = emul_vd;           (4)
//     design.v:339742  assign lcmd[23:20] = emul_max;          (4)
//     design.v:339743  assign lcmd[19:15] = uop_vstart;        (5)
//     design.v:339744  assign lcmd[14:10] = uop_index_max;     (5)
//     design.v:339745  assign lcmd[9:2]   = evl;               (8)
//     design.v:339746  assign lcmd[1]     = force_vma_agnostic;(1)
//     design.v:339747  assign lcmd[0]     = force_vta_agnostic;(1)
//
// Every one of those thirteen is a WHOLE wire landing at a fixed offset --
// exactly `port = {s_k, ..., s_0}' with |s_i| taken from the wire
// declarations (design.v:3905-3938 of that module: uop_vstart [4:0],
// uop_index_max [4:0], evl [7:0], force_vma_agnostic and force_vta_agnostic
// single bits). This corpus is that bundle AT REDUCED WIDTH: its bottom five
// fields, `lcmd[19:0]', copied bit for bit. Nothing is invented -- the widths,
// the order and the offsets below are the netlist's own.
//
// It is written as a PORT BINDING because sigma is read from port bindings,
// and coral hands the assembled bundle down exactly that way (design.v:325110,
// the de1 wrapper passing `lcmd[136:0]' to `u_decode_unit'). Depth 2 exists
// here for the same reason: PLAN-2c requires composition -- a concatenation on
// the first edge and a whole wire on the second -- to be checked, and coral's
// wrapper-then-worker is the shape it is copied from.
//
// THE TILING, hand-computed from the definition. A concatenation lists its
// operands most significant first, so the LAST operand sits at bit 0 and
// lo_i is the sum of the widths to its right:
//
//   member              width   lo_i   occupies
//   force_vta_agnostic    1       0    lcmd[0]        <- LOW end
//   force_vma_agnostic    1       1    lcmd[1]
//   evl                   8       2    lcmd[9:2]
//   uop_index_max         5      10    lcmd[14:10]
//   uop_vstart            5      15    lcmd[19:15]    <- HIGH end
//                        --          ---------------
//                        20          lcmd[19:0]
//
// EXPECTED, one line of arithmetic each, [lo_i + a : lo_i + b] for a read of
// s_i[a:b]. Written down from the table above before anything was measured:
//
//   p_vstart_top     uop_vstart[4:3]     -> lcmd[19:18]   15+4 : 15+3
//   p_vstart_whole   uop_vstart          -> lcmd[19:15]   15+4 : 15+0
//   p_index_mid      uop_index_max[2:0]  -> lcmd[12:10]   10+2 : 10+0
//   p_evl_mid        evl[7:4]            -> lcmd[9:6]      2+7 :  2+4
//   p_vma            force_vma_agnostic  -> lcmd[1]        1+0 :  1+0
//   p_vta_low        force_vta_agnostic  -> lcmd[0]        0+0 :  0+0
//   p_two_members    uop_vstart[4:3] and evl[3:0]
//                                        -> lcmd[19:18] and lcmd[5:2]
//
// and at the grandchild the same numbers over `cmd_i', because the second
// edge is a whole wire and a whole wire adds nothing to lo_i.
//
// THE TWO ENDS ARE THE POINT. `force_vta_agnostic' is the rightmost operand
// and `uop_vstart' the leftmost; an implementation that accumulates lo_i from
// the left instead of the right maps the first to bit 19 and the second to
// bits [4:3], and both mistakes produce a property that compiles, is
// provable, and is about the wrong field. One end alone does not catch it:
// a rebaser that is off by exactly the port width still gets the middle
// members plausibly wrong only at the edges.

// The worker: what the command bundle is finally read by.
module cmd_sink(input clk, input [19:0] cmd_i, output logic o);
    always_ff @(posedge clk) o <= |cmd_i;
endmodule

// The wrapper, coral's de1 shape: it hands the bundle straight down. The
// second edge is a WHOLE binding, so a read that rebased to lcmd[9:6] on the
// first edge must arrive at cmd_i[9:6] and not move again.
module cmd_queue(input clk, input [19:0] lcmd, output logic o);
    cmd_sink u_sink(.clk(clk), .cmd_i(lcmd), .o(o));
endmodule

module concat_cmd_unit(input clk,
                       input [4:0] uop_vstart,
                       input [4:0] uop_index_max,
                       input [7:0] evl,
                       input force_vma_agnostic,
                       input force_vta_agnostic,
                       output logic o_q);

    // The bundle, in the netlist's own field order and widths.
    cmd_queue u_lcq(.clk(clk),
                    .lcmd({uop_vstart, uop_index_max, evl,
                           force_vma_agnostic, force_vta_agnostic}),
                    .o(o_q));

    // HIGH end, partial read: the top two bits of the leftmost member.
    // -> lcmd[19:18], cmd_i[19:18].
    p_vstart_top: assert property (@(posedge clk)
        uop_vstart[4:3] != 2'b11);

    // HIGH end, whole read: the member entire. -> lcmd[19:15].
    p_vstart_whole: assert property (@(posedge clk)
        uop_vstart != 5'h1F);

    // A member in the middle, read below its own top bit: catches a rebase
    // that uses the member's width where it wants its offset.
    // -> lcmd[12:10].
    p_index_mid: assert property (@(posedge clk)
        uop_index_max[2:0] != 3'h7);

    // The widest member, read at an interior offset. 2 + 4 = 6, so a rebaser
    // that forgets lo_i prints [7:4] here and one that adds it twice prints
    // [13:10]. -> lcmd[9:6].
    p_evl_mid: assert property (@(posedge clk)
        evl[7:4] != 4'hF);

    // A one-bit member at offset 1. The read is the bare symbol, not a
    // select, so the rebase has to turn a whole-signal read into a bit
    // select: [1+0 : 1+0]. -> lcmd[1].
    p_vma: assert property (@(posedge clk)
        !force_vma_agnostic);

    // LOW end: the rightmost operand, bit 0. -> lcmd[0].
    p_vta_low: assert property (@(posedge clk)
        !force_vta_agnostic);

    // Two members in one property, at the two ends of the bundle: the
    // rebases have to compose within a single automaton, not just one at a
    // time. -> lcmd[19:18] and lcmd[5:2].
    p_two_members: assert property (@(posedge clk)
        uop_vstart[4:3] != 2'b11 || evl[3:0] != 4'h0);

endmodule
