// Known answers for PRINTING a SELECT -- the three shapes that made eight
// PLENA_full products unreadable, and the constant that came with them.
//
// The Verilog grammar hangs a select off a hierarchical identifier and off
// nothing else (1800-2017 A.8.4; parser.y line 5337,
// `hierarchical_identifier_bit_select_brace '[' part_select_range ']''). A
// select the printer put on anything else -- a shift, a function call -- is
// not readable by the prover the product is handed to, whatever brackets are
// wrapped round it. All three shapes below arrive at the printer that way
// because LOWERING put them there, not because anyone wrote them.
//
// SHAPE PROVENANCE -- copied, not invented.
//
//   (1) THE TOP-ANCHORED OPCODE SELECT is benchmark/PLENA_full/spec/
//       plena_spec.sv:390-392, verbatim but for the signal names:
//
//           fetch_is_read: assert property (@(posedge clk) disable iff (rst)
//               instr_mem_tl_a_valid_o |->
//                 instr_mem_tl_a_o[$bits(instr_mem_tl_a_o)-1 -: 3]
//                   == tl_pkg::Get);
//
//       and the same select is written over the four streaming links as
//       well (lines 399, 405, 411 and 417), there in the
//       `Get || PutFullData || PutPartialData' variant. `tl_pkg::Get' is 4;
//       it is written as 3'd4 here because the package is the design's and
//       this corpus is ours.
//
//       verilog_expr.cpp lowers `x[i -: 3]' to extractbits(lshr(x, i-2), 0,
//       3), and elaboration folds `$bits(x)' but not the arithmetic written
//       round it, so an index that IS constant takes the non-constant
//       branch. What came out was
//
//           (host_a_o >> 181 - 1 - 2)[2:0]
//
//           Result/PLENA_fullSpec/tl_master_..._spec.sv line 117:
//           syntax error, unexpected '[' before '['
//
//   (2) THE RUNTIME-OFFSET SELECT is PLENA's own RTL idiom, the one patch
//       0023 was written for:
//
//           buffered_data[i][latched_acc_waddr * N +: N]
//
//       An index that is only known at run time is what the lowering cannot
//       settle, and it is the branch the general printed form is for.
//
//   (3) THE BIT SELECT ON A FUNCTION CALL comes from `$rose'. The property
//       is benchmark/PLENA_full/spec/plena_spec.sv:2016-2019
//       (`isa_break_only_on_break'), and the frontend normalises `$rose(x)'
//       into `!$past(x, 1)[0] && x[0]', so a select lands on `$past(...)':
//
//           Result/PLENA_fullSpec/plena_spec.sv line 400:
//           $past(system_break, 1)[0]
//
//       It is the same defect one production over -- a bit select rather
//       than a part select -- and it stayed invisible until (1) and (4) were
//       fixed, because the parse stopped at line 220 first.
//
//   (4) THE MISPLACED SIGNEDNESS MARKER. `$bits(host_element_a_o)' is 289,
//       above the 256 where the constant printer switches to hex, and it
//       wrote the `s' of a signed literal after the base letter instead of
//       before it -- `32'hs121' for what 5.7.1 spells `32'sh121'. The lexer
//       reads `32'h' and then an identifier:
//
//           Result/PLENA_fullSpec/plena_spec.sv line 220:
//           syntax error, unexpected TOK_NON_TYPE_IDENTIFIER,
//           expecting '(' before 'hs121'
//
//       `p_field_below_top' below is (1) and (2) at once -- a three-bit
//       field at a runtime offset measured down from the top of the bus. It
//       is a composition of two cited shapes rather than one read off a
//       single line of PLENA, and it is here for a reason that is stated
//       rather than hidden: it is the only shape in which the bus WIDTH
//       survives into the printed text. With (1) alone the width folds away
//       into the select bounds and nothing prints it.
//
//   (5) THE NON-ZERO-BASED BUS, and it is the only property here an engine
//       decides rather than a parser. `logic [30:8] rsv' is coral-npu's own
//       declaration of the reserved field of the vtype CSR
//       (rtl/src/hdl/verilog/rvv/sve/rvv_backend_tb/include/
//       inst_description.svh:70, a packed struct member alongside
//       `logic [31] vill'); the bus below is declared with that numbering.
//       The PROPERTY over it is composed rather than copied -- no benchmark
//       states one about a non-zero-based signal, which is exactly why the
//       question went unanswered -- and the composition is disclosed here
//       with its reason: this is the only shape in which the printer's
//       choice of numbering is observable at all.
//
//       lower() subtracts the operand's `C_offset' before the printer sees
//       the index (verilog_expr.cpp:200 and :271), and veval declares every
//       port of a product `[W-1:0]' (ModuleSpec.cpp:114), so the printed
//       bounds must be ZERO-BASED. A draft of patch 0027 added the offset
//       back, which reads plausibly and is wrong: this property would have
//       been printed `tag_o[12:10]' and named three bits eight places above
//       the ones it was written about. The bus is driven by a constant so
//       that the two answers are a PROOF and a REFUTATION rather than two
//       spellings -- the other four properties here are refuted at cycle 0
//       by a free initial state and so discriminate nothing.
//
// THE WIDTHS ARE THE REAL ONES. 289 bits is PLENA's high-precision element
// A channel (`host_element_a_o' in Result/PLENA_fullSpec/*hbm_controller*);
// its instruction-fetch A channel is 181; `[30:8]' is coral's vtype
// reserved field. The 289 is what matters for (4): it is above 256, which
// is where the constant printer changes form.
//
// WHY THE SHAPES MATTER. A Tier-1 product is a compilable obligation, and
// none of (1) to (4) could be read back by the prover a reader is told to
// hand it to; (5) could be read back and said something else. Checked by
// test/tools/product_check.py section B, which parses every generated .sv
// with the vendored ebmc and proves (5) with an engine.

// The A-channel port of a TileLink master, as much of one as the shapes
// need: a registered request whose opcode sits in the top three bits of the
// channel, which is where TL_A_STRUCT puts it (a packed struct lays its
// first member most significant), plus the halt flag the fetch path raises.
module tl_a_port(input clk,
                 input rst,
                 input [1:0] lane_sel_i,
                 input req_en_i,
                 input d_valid_i,
                 output logic host_a_valid_o,
                 output logic [288:0] host_a_o,
                 output logic system_break_o,
                 output logic [30:8] tag_o);

    // The reserved field, tied off, and declared the way coral declares it:
    // lsb 8, not lsb 0. Combinational rather than registered so that it is
    // an invariant a free initial state cannot break -- the point of this
    // one is the ANSWER an engine gives, not the spelling.
    assign tag_o = 23'h14;

    always_ff @(posedge clk) begin
        if (rst) begin
            host_a_valid_o <= 1'b0;
            host_a_o       <= '0;
            system_break_o <= 1'b0;
        end else begin
            host_a_valid_o <= req_en_i;
            // Get, then a payload this corpus says nothing about.
            host_a_o       <= {3'd4, 286'd0};
            // The halt flag is raised by something that was fetched.
            system_break_o <= system_break_o || d_valid_i;
        end
    end
endmodule

module select_print_unit(input clk,
                         input rst,
                         input [1:0] lane_sel,
                         input req_en,
                         input d_valid,
                         output logic a_valid,
                         output logic [288:0] a_bus,
                         output logic sys_break,
                         output logic [30:8] tag);

    tl_a_port u_a(.clk(clk),
                  .rst(rst),
                  .lane_sel_i(lane_sel),
                  .req_en_i(req_en),
                  .d_valid_i(d_valid),
                  .host_a_valid_o(a_valid),
                  .host_a_o(a_bus),
                  .system_break_o(sys_break),
                  .tag_o(tag));

    // (1) The index folds and the base is a port of the child: this must be
    // printed as the part select the specification wrote,
    // `host_a_o[288:286]'.
    p_opcode_is_get: assert property (@(posedge clk)
        a_valid |-> a_bus[$bits(a_bus)-1 -: 3] == 3'd4);

    // (2) The index does not fold: this must be printed in a form the
    // grammar has a production for.
    p_lane_not_reserved: assert property (@(posedge clk)
        a_valid |-> a_bus[lane_sel * 3 +: 3] != 3'd7);

    // (3) The bit select `$rose' leaves on a function call.
    p_break_only_on_fetch: assert property (@(posedge clk)
        $rose(sys_break) |-> $past(d_valid, 1) || $past(d_valid, 2)
                          || $past(d_valid, 3));

    // (1) and (2) at once -- and the only shape that prints the width.
    p_field_below_top: assert property (@(posedge clk)
        a_valid |-> a_bus[$bits(a_bus) - 1 - lane_sel * 3 -: 3] != 3'd7);

    // (5) The select is written in the bus's OWN numbering, whose lsb is 8.
    // `tag[12 -: 3]' is tag[12], tag[11], tag[10] -- bits 4, 3 and 2 of the
    // bit-vector under it, which hold 1, 0, 1. The product must name those
    // same three bits over a port it declares [22:0], so `tag_o[4:2]', and
    // the property must still be PROVED there. Printed `tag_o[12:10]' it
    // would read 0, 0, 0 and be refuted: same file, same signal, different
    // property.
    p_tag_field: assert property (@(posedge clk)
        tag[12 -: 3] == 3'b101);

endmodule
