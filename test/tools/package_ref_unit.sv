// Known answers for RULING 6 (Leiqi, 2026-08-04) -- A PRODUCT THAT NAMES
// ANOTHER COMPILATION UNIT MUST SAY SO.
//
// THE MEASURED PROBLEM. Eight of PLENA_full's products print `tl_pkg::Get' or
// `$unit::C_BREAK', because that is what the boundary states and printing the
// number instead would be a different sentence. None of the eight can be
// handed to a prover on its own (docs/PLAN.md, the 2026-08-03 entry):
// `tl_pkg::' is not even a TOKEN until the package has been read, so the
// parse stops there; `$unit::C_BREAK' parses and then fails to typecheck with
// `identifier C_BREAK not found in package $unit'. Measured on the vendored
// ebmc the same day, and measured the other way too: fed
// `netlist/tl_pkg.sv' FIRST and the product second, a chip-scale product
// parsed, typechecked and synthesised in seven seconds -- and the same two
// files in the other order were still a syntax error.
//
// THE RULING. Single-file self-containment is NOT required, and restating
// somebody's package inside a generated file was rejected with it: a second
// declaration of the same package collides with the real one the moment a
// reader feeds both. What is required is that the product ANNOTATE its
// prerequisites -- which file, and that it comes FIRST -- and the annotation
// must be DERIVED from the run's own inputs rather than written into the
// tool.
//
// WHAT THIS CORPUS PINS, and it is three things:
//
//   1. a product that prints a scope-qualified name carries the block, and
//      the block names the file among this run's inputs that declares the
//      name -- the package in `package_ref_pkg.sv', the compilation-unit
//      names in `package_ref_opcodes.sv'; and the DESIGN file, this one, is
//      not a prerequisite of anything, because it declares neither;
//   2. the file parses WITH those prerequisites, fed in the declared order,
//      through the vendored ebmc -- which is what "hand this to a prover"
//      means and is the acceptance criterion the ruling actually states;
//   3. a product that prints no such name carries no block at all and keeps
//      the strict standalone bar. Every other corpus in this directory is
//      that half of the known answer.
//
// SHAPE PROVENANCE, per Agent.md rule 5 -- copied off PLENA_full, not
// invented, entry by entry:
//
//   the A-channel opcode field   `plena_spec.sv:390-392' (`fetch_is_read'):
//                                the chip's instruction fetch port must issue
//                                a READ, stated as
//                                `instr_mem_tl_a_o[...-1 -: 3] ==
//                                tl_pkg::Get'. Here the payload is cut to the
//                                three bits the question is about, so the
//                                part select is a whole port; the qualified
//                                name is the same name.
//   the fetched opcode           `plena_spec.sv:575-582'
//                                (`isa_opcode_defined',
//                                `isa_opcode_not_invalid'): the fetched word's
//                                opcode field is at most `C_BREAK' and is
//                                never `INVALID_OPCODE', stated as
//                                ASSUMPTIONS over an input of the chip. Both
//                                names are members of `operation.svh''s
//                                opcode enumeration, which that specification
//                                pulls in with a compilation-unit-scope
//                                `\`include' -- which is exactly why the
//                                elaborated name is `$unit::C_BREAK' and why
//                                the enumeration lives in
//                                `package_ref_opcodes.sv', outside any
//                                package and any module.
//   the driver                   `tl_master.sv:149-150,176': the A opcode is
//                                a combinational default the request state
//                                adopts. Kept because it is what makes the
//                                first property a statement about a driven
//                                output rather than about a constant nobody
//                                reads.
//
// The widths are cut to what the question needs -- six bits of opcode where
// the chip carries a 181-bit A payload -- and the VALUES are the real ones
// (`Get = 3'h4', `C_BREAK = 6'h34', `INVALID_OPCODE = 6'h00').

// The leaf: the module the obligations are proved of, on its own.
module tl_ref_master(input  logic       clk,
                     input  logic       rst,
                     input  logic       req_i,
                     input  logic [5:0] d_opcode_i,
                     output logic       a_valid_o,
                     output logic [2:0] a_opcode_o,
                     output logic [5:0] fetched_o);

    logic [5:0] fetched_q;

    // tl_master.sv:149-150,176. The A opcode is a default the request state
    // adopts; here the default is the read the fetch port owes.
    assign a_valid_o  = req_i;
    assign a_opcode_o = 3'h4;

    always_ff @(posedge clk) begin
        if (rst) fetched_q <= 6'h00;
        else if (req_i) fetched_q <= d_opcode_i;
    end

    assign fetched_o = fetched_q;
endmodule

// The design under study, as a benchmark's `u_dut' is: a module whose body is
// the leaf and whose ports are handed to it. `instr_mem' plays this part in
// the chip, between the boundary and `tl_master'.
module tl_ref_port(input  logic       clk,
                   input  logic       rst,
                   input  logic       req_i,
                   input  logic [5:0] d_opcode_i,
                   output logic       a_valid_o,
                   output logic [2:0] a_opcode_o,
                   output logic [5:0] fetched_o);

    tl_ref_master u_master(.clk(clk),
                           .rst(rst),
                           .req_i(req_i),
                           .d_opcode_i(d_opcode_i),
                           .a_valid_o(a_valid_o),
                           .a_opcode_o(a_opcode_o),
                           .fetched_o(fetched_o));
endmodule

// THE BOUNDARY.
module package_ref_unit(input  logic       clk,
                        input  logic       rst,
                        input  logic       req_i,
                        input  logic [5:0] d_opcode_i,
                        output logic       a_valid_o,
                        output logic [2:0] a_opcode_o,
                        output logic [5:0] fetched_o);

    tl_ref_port u_dut(.clk(clk),
                      .rst(rst),
                      .req_i(req_i),
                      .d_opcode_i(d_opcode_i),
                      .a_valid_o(a_valid_o),
                      .a_opcode_o(a_opcode_o),
                      .fetched_o(fetched_o));

    // =====================================================================
    // transaction-legality
    //
    // semantic_class:        transaction-legality
    // semantic_domain:       interface
    // evidence_origin:       design-declaration
    // evidence_locator:      restated from `plena_spec.fetch_is_read'
    //                        (plena_spec.sv:390-392), which cites the
    //                        TileLink A-channel opcode enumeration
    // evidence_independence: false
    // reference_type:        T-package
    // =====================================================================

    // The fetch port issues reads. The value is named, not numbered, which is
    // the whole reason this corpus exists.
    p_fetch_is_read: assert property (@(posedge clk) disable iff (rst)
        a_valid_o |-> a_opcode_o == tl_ref_pkg::Get);

    // =====================================================================
    // instruction-legality
    //
    // semantic_class:        instruction-legality
    // semantic_domain:       ISA
    // evidence_origin:       design-declaration
    // evidence_locator:      restated from `plena_spec.isa_opcode_defined'
    //                        and `plena_spec.isa_opcode_not_invalid'
    //                        (plena_spec.sv:575-582), which cite
    //                        operation.svh's opcode enumeration
    // evidence_independence: false
    // reference_type:        T-unit
    // =====================================================================

    // Written unqualified, exactly as the chip boundary writes them. The
    // `$unit::' the product prints is the ELABORATOR's spelling of where the
    // name lives, which is the point: nobody wrote it, and nobody can drop it
    // without changing the sentence.
    a_opcode_defined: assume property (@(posedge clk) disable iff (rst)
        d_opcode_i <= C_BREAK);

    a_opcode_not_invalid: assume property (@(posedge clk) disable iff (rst)
        d_opcode_i != INVALID_OPCODE);

endmodule
