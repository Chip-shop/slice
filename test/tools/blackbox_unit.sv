// Known answers for BLACKBOX-INTERFACE (TODO.md 7).
//
// SHAPE PROVENANCE. `ram_2p' below is the interface of
// `prim_generic_ram_2p' AS THE NETLIST EMITS IT after
// benchmark/*/rtl/netlist.sh blackboxes the memories on purpose. Read at
// benchmark/PLENA_full/netlist/design.v, module
// `\prim_generic_ram_2p$plena.vector_sram.vect_storage': the module header
// declares every port and a same-named wire for each, and then `endmodule'.
// No assignment, no instance, no internal wire. Port names and directions are
// copied; the widths are cut down (192 -> 8, 10 -> 4) and the config ports
// dropped, because neither changes the shape the criterion reads.
//
// WHY THE OBVIOUS TEST DOES NOT WORK, measured before this corpus was
// written. `looksBlackboxed' first tried "an instance with bindings and no
// output among them". Port DIRECTION comes from the module header and a
// blackbox still has one: the PLENA instance is 12 in and 2 out, and across
// that boundary's 508 instances not one has inputs only. The criterion here
// is about the BODY instead -- no symbol under the instance path that is not
// one of its own ports, and no instance under it either.
//
// FOUR CASES, and three of them are controls. A detector with one positive
// case and no negatives is how `looksBlackboxed' shipped returning false.
//
//   p_other @ u_bb     BLACKBOX-INTERFACE. `other' has no binding into the
//                      blackbox, and there is no body to certify against.
//   p_wdata @ u_bb     CARRIED, no code. A landing on a blackbox's PORTS is
//                      an ordinary landing -- the interface contract
//                      survives the body being abstracted -- so the code
//                      must not mask it.
//   p_other @ u_body   no code. Same refusal shape at a module that HAS a
//                      body: the honest answer is `does not reach this
//                      instance', and a detector that fired here would be
//                      counting every refusal as a blackbox.
//   p_wdata @ u_wrap   no code. A wrapper that declares no wire of its own
//                      and only instantiates something. Without the "an
//                      instance under it is a body" clause this reads as a
//                      blackbox, and the refusal here would carry the code.
//   p_wdata @ u_pass   no code. A module whose ENTIRE body is a port-to-port
//                      assignment. It leaves no symbol behind either -- both
//                      names are ports -- so a symbol census alone calls it a
//                      blackbox, and this corpus measured it doing exactly
//                      that before the third clause was added. Its body is
//                      in invar() as `u_pass.a_rdata_o = u_pass.a_wdata_i',
//                      two names under the same instance, which is what the
//                      third clause reads.
//
// AND A FIFTH CASE THIS CORPUS DID NOT CATCH, which is worth writing down
// because the older corpora did. With the third clause reading invar() only,
// `hs_stage' in test/tools/class_handshake.sv -- whose entire body is
// `always_ff @(posedge clk) v_out <= v_in' over its own ports -- was reported
// as a blackbox: a register writes nothing to the invariant, it writes
// `next(u_stage.v_out) = u_stage.v_in' to trans(). The clause reads both now.
// A corpus written for one code does not replace running all of them.

// The blackbox: an interface and nothing else.
module ram_2p(input clk_i,
              input a_req_i,
              input a_write_i,
              input [3:0] a_addr_i,
              input [7:0] a_wdata_i,
              output logic [7:0] a_rdata_o,
              input b_req_i,
              input [3:0] b_addr_i,
              output logic [7:0] b_rdata_o);
endmodule

// The same interface, modelled. One register, which is a symbol under the
// instance and not a port -- so this has a body by the criterion, as it must.
module ram_2p_modelled(input clk_i,
                       input a_req_i,
                       input a_write_i,
                       input [3:0] a_addr_i,
                       input [7:0] a_wdata_i,
                       output logic [7:0] a_rdata_o,
                       input b_req_i,
                       input [3:0] b_addr_i,
                       output logic [7:0] b_rdata_o);
    logic [7:0] held;
    always_ff @(posedge clk_i)
        if (a_req_i && a_write_i) held <= a_wdata_i;
    assign a_rdata_o = held;
    assign b_rdata_o = held;
endmodule

// A wrapper with no wire of its own: only an instantiation. The clause that
// says an instance under an instance is a body is what keeps this off the
// blackbox list.
module ram_wrapper(input clk_i,
                   input a_req_i,
                   input a_write_i,
                   input [3:0] a_addr_i,
                   input [7:0] a_wdata_i,
                   output logic [7:0] a_rdata_o,
                   input b_req_i,
                   input [3:0] b_addr_i,
                   output logic [7:0] b_rdata_o);
    ram_2p_modelled u_inner(.clk_i(clk_i),
                            .a_req_i(a_req_i),
                            .a_write_i(a_write_i),
                            .a_addr_i(a_addr_i),
                            .a_wdata_i(a_wdata_i),
                            .a_rdata_o(a_rdata_o),
                            .b_req_i(b_req_i),
                            .b_addr_i(b_addr_i),
                            .b_rdata_o(b_rdata_o));
endmodule

// The hardest control: a body that leaves no symbol behind.
module passthru(input clk_i,
                input [7:0] a_wdata_i,
                output logic [7:0] a_rdata_o);
    assign a_rdata_o = a_wdata_i;
endmodule

module blackbox_unit(input clk,
                     input req,
                     input write,
                     input [3:0] addr,
                     input [7:0] wdata,
                     input [7:0] other,
                     output logic [7:0] rdata,
                     output logic [7:0] rdata_b,
                     output logic [7:0] modelled,
                     output logic [7:0] modelled_b,
                     output logic [7:0] wrapped,
                     output logic [7:0] wrapped_b,
                     output logic [7:0] passed);

    ram_2p u_bb(.clk_i(clk), .a_req_i(req), .a_write_i(write),
                .a_addr_i(addr), .a_wdata_i(wdata), .a_rdata_o(rdata),
                .b_req_i(req), .b_addr_i(addr), .b_rdata_o(rdata_b));

    ram_2p_modelled u_body(.clk_i(clk), .a_req_i(req), .a_write_i(write),
                           .a_addr_i(addr), .a_wdata_i(other),
                           .a_rdata_o(modelled),
                           .b_req_i(req), .b_addr_i(addr),
                           .b_rdata_o(modelled_b));

    ram_wrapper u_wrap(.clk_i(clk), .a_req_i(req), .a_write_i(write),
                       .a_addr_i(addr), .a_wdata_i(other),
                       .a_rdata_o(wrapped),
                       .b_req_i(req), .b_addr_i(addr),
                       .b_rdata_o(wrapped_b));

    passthru u_pass(.clk_i(clk), .a_wdata_i(other), .a_rdata_o(passed));

    // `other' binds into u_body, u_wrap and u_pass, and into u_bb not at all.
    p_other: assert property (@(posedge clk) other != 8'hFF);

    // `wdata' binds straight onto the blackbox's own port.
    p_wdata: assert property (@(posedge clk) wdata != 8'hFF);

endmodule
