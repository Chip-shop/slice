// Known answers for the RESET CONTRACT (PLAN-3a W1, ruling D1 (1)).
//
// A submodule cut out of a chip is elaborated with every input free AND every
// register free, so a property about a published value can always be broken
// at cycle 0 by a power-on state no chip ever has. Four of coral's sixteen
// refutations were exactly that (report.md, section 11 addendum). The fix
// ruled is a reset contract: the CHIP's boundary states, once, that reset is
// asserted at the initial instant; the tool carries it down and feeds it to
// every isolated attempt as an initial-state premise.
//
// FOUR TOPS, TWO DESIGNS, and each pair is one known answer:
//
//   reset_contract_unit        states the contract; `p_published_cfg_defined'
//                              is decided
//   reset_contract_free_unit   byte-for-byte the same boundary WITHOUT the
//                              contract; the same property is refuted, and
//                              the counterexample is the artefact
//
// and the same pair again over an ACTIVE-HIGH reset at the foot of this file
// (`reset_contract_high_unit' / `reset_contract_high_free_unit'), because a
// reset contract states each chip's own protocol -- coral's `rstn' is active
// low, tiny-tpu's `rst' is active high -- and nothing in the tool knows a
// polarity.
//
// and in both, `p_reset_no_accept' -- the held-in-reset question -- is still
// refuted. That one is the touchstone. The contract must NOT be the one-shot
// reset EBMC's `--reset' implements ("true at cycle 0, false ever after"),
// because under one-shot semantics a property about what the design does
// while held in reset can never be violated and the real defect it names
// disappears. Reset here is asserted at the initial instant and free
// afterwards, so the question is still askable and the answer is still no.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the reset arm            benchmark/coral-npu/rtl/src/hdl/verilog/rvv/
//                            design/RvvFrontEnd.sv:326-347: an
//                            `always_ff @(posedge clk or negedge rstn)' whose
//                            `if (!rstn)' arm writes the RVV-recommended
//                            LEGAL configuration state, and whose else arm
//                            takes the next configuration. Asynchronous,
//                            active low -- coral's whole family.
//   the routing block        benchmark/tiny-tpu/rtl/src/src/vpu.sv:200-243:
//                            a combinational block that assigns defaults to
//                            every routed signal and then, `if (rst)', holds
//                            the mux outputs at zero rather than routing.
//                            tiny-tpu writes it active high; the polarity
//                            here follows coral's family, which is the only
//                            change made to it.
//   the acceptance line      RvvFrontEnd.sv:107-110: `inst_ready_o[i] =
//                            (psum[i] < capacity) && inst_valid_i[i]', a
//                            purely combinational acceptance with no reset
//                            term at all. This is the defect
//                            `rvvcore_reset_no_inst_accept' names, and it is
//                            why the touchstone below must stay refutable.
//
// The widths are cut to what the question needs -- two bits of configuration
// where coral has thirty -- and the CONTROL shapes are verbatim.

// The leaf: the module the obligations are proved of, on its own.
module cfg_route(input  logic       clk,
                 input  logic       rstn,
                 input  logic       cfg_we,
                 input  logic [1:0] cfg_i,
                 input  logic       req_i,
                 output logic       cfg_valid_o,
                 output logic [1:0] cfg_o,
                 output logic       ready_o);

    logic [1:0] cfg_q;
    logic       cfg_seen_q;

    // RvvFrontEnd.sv:326-347. The reset arm writes a legal state; out of
    // reset the state is only ever taken from what the host wrote.
    always_ff @(posedge clk or negedge rstn) begin
        if (!rstn) begin
            cfg_q      <= 2'b00;
            cfg_seen_q <= 1'b0;
        end else begin
            cfg_seen_q <= 1'b1;
            if (cfg_we) cfg_q <= cfg_i;
        end
    end

    // vpu.sv:200-243. Defaults first, then the reset arm holds the routed
    // outputs at zero and the else arm routes the registers out.
    always_comb begin
        cfg_valid_o = 1'b0;
        cfg_o       = 2'b00;
        if (!rstn) begin
            cfg_valid_o = 1'b0;
            cfg_o       = 2'b00;
        end else begin
            cfg_valid_o = cfg_seen_q;
            cfg_o       = cfg_q;
        end
    end

    // RvvFrontEnd.sv:107-110. Acceptance with no reset term, on purpose.
    assign ready_o = req_i;
endmodule

// The design under study, as a benchmark's `u_dut' is: a module whose body is
// the leaf and whose ports are handed to it.
module cfg_design(input  logic       clk,
                  input  logic       rstn,
                  input  logic       cfg_we,
                  input  logic [1:0] cfg_i,
                  input  logic       req_i,
                  output logic       cfg_valid_o,
                  output logic [1:0] cfg_o,
                  output logic       ready_o);

    cfg_route u_leaf(.clk(clk),
                     .rstn(rstn),
                     .cfg_we(cfg_we),
                     .cfg_i(cfg_i),
                     .req_i(req_i),
                     .cfg_valid_o(cfg_valid_o),
                     .cfg_o(cfg_o),
                     .ready_o(ready_o));
endmodule

// THE BOUNDARY, WITH THE CONTRACT.
module reset_contract_unit(input  logic       clk,
                           input  logic       rstn,
                           input  logic       cfg_we,
                           input  logic [1:0] cfg_i,
                           input  logic       req_i,
                           output logic       cfg_valid_o,
                           output logic [1:0] cfg_o,
                           output logic       ready_o);

    cfg_design u_dut(.clk(clk),
                     .rstn(rstn),
                     .cfg_we(cfg_we),
                     .cfg_i(cfg_i),
                     .req_i(req_i),
                     .cfg_valid_o(cfg_valid_o),
                     .cfg_o(cfg_o),
                     .ready_o(ready_o));

    // =====================================================================
    // reset-contract
    //
    // AN ENVIRONMENT FACT, NOT A PROMISE THIS HARDWARE MAKES. What the host
    // owes the design: at the initial instant the reset is asserted. It is
    // never counted as an intent, never appears in a chip table, and carries
    // no `semantic_class:' line -- that is the accounting rule, and
    // scripts/table.py implements it by skipping this label.
    //
    // THE TOOL READS THE BODY AT THE INITIAL INSTANT ONLY. `assume property'
    // is the transport channel and not the meaning: SVA has no spelling for
    // "at time zero", and an always-assumption over `!rstn' would forbid the
    // design from ever leaving reset, making every held-in-reset property
    // vacuously true. The kind carries the semantics; a body under this
    // banner is a cycle-0 premise and nothing else. Re-assertion later is
    // deliberately NOT forbidden.
    //
    // Stated once, at the chip's outermost boundary, and carried down from
    // there -- a module-level assumption is never written by hand.
    //
    // entry_class:           environment-fact
    // environment_fact:      reset-contract
    // reset_port:            rstn
    // reset_polarity:        active-low
    // reset_style:           asynchronous
    // evidence_origin:       design-declaration
    // evidence_locator:      cfg_route.rstn, after RvvFrontEnd.sv:326-347
    // evidence_independence: false
    // =====================================================================

    reset_contract_power_on: assume property (@(posedge clk) !rstn);

    // =====================================================================
    // configuration-state-legality
    //
    // semantic_class:        configuration-state-legality
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-config
    // =====================================================================

    // The host writes only legal configurations.
    a_cfg_legal: assume property (@(posedge clk) cfg_i != 2'b11);

    // ... so a published configuration is a legal one. TRUE of the leaf
    // alone once the design has been reset: the reset arm writes 2'b00 and
    // every later write is one the host promised. Without the contract the
    // power-on state is free and cycle 0 breaks it -- the artefact.
    p_published_cfg_defined: assert property (@(posedge clk)
        cfg_valid_o |-> cfg_o != 2'b11);

    // =====================================================================
    // reset-behaviour
    //
    // semantic_class:        reset-behaviour
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-reset
    // =====================================================================

    // THE TOUCHSTONE. A design held in reset must not accept a request.
    // `ready_o' has no reset term, so it does accept one, and the contract
    // must leave that askable: reset is asserted at the initial instant and
    // free afterwards, so the antecedent is reachable and the answer is a
    // counterexample. A one-shot reset would make this vacuously true.
    p_reset_no_accept: assert property (@(posedge clk) !rstn |=> !ready_o);

endmodule

// THE SAME BOUNDARY WITHOUT THE CONTRACT. Every other line is identical, so
// the difference between the two runs is the contract and nothing else.
module reset_contract_free_unit(input  logic       clk,
                                input  logic       rstn,
                                input  logic       cfg_we,
                                input  logic [1:0] cfg_i,
                                input  logic       req_i,
                                output logic       cfg_valid_o,
                                output logic [1:0] cfg_o,
                                output logic       ready_o);

    cfg_design u_dut(.clk(clk),
                     .rstn(rstn),
                     .cfg_we(cfg_we),
                     .cfg_i(cfg_i),
                     .req_i(req_i),
                     .cfg_valid_o(cfg_valid_o),
                     .cfg_o(cfg_o),
                     .ready_o(ready_o));

    // =====================================================================
    // configuration-state-legality
    //
    // semantic_class:        configuration-state-legality
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-config
    // =====================================================================

    a_cfg_legal: assume property (@(posedge clk) cfg_i != 2'b11);

    p_published_cfg_defined: assert property (@(posedge clk)
        cfg_valid_o |-> cfg_o != 2'b11);

    // =====================================================================
    // reset-behaviour
    //
    // semantic_class:        reset-behaviour
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-reset
    // =====================================================================

    p_reset_no_accept: assert property (@(posedge clk) !rstn |=> !ready_o);

endmodule

// THE RESERVED PREFIX, CLAIMED BY AN ENTRY THAT IS NOT A RESET CONTRACT.
//
// `reset_contract...' is a label convention, and a convention has no compiler
// behind it: any label that BEGINS with it is read as a reset-contract
// environment fact. An entry that begins with it and is an `assert' is
// therefore an obligation nobody will ever discharge -- reset contracts are
// excluded from the product and from --prove -- and, before the warning this
// corpus pins, it left no trace anywhere at all.
//
// SHAPE PROVENANCE, per Agent.md rule 5. The shape copied here is not RTL but
// a SPEC-SIDE shape, and it was measured rather than invented: the review of
// PLAN-3a wrote `reset_contractual_silence: assert property' against this
// very corpus and found the entry gone -- no verdict, no line in any product,
// no count anywhere (docs/report.md, section 12, leftover 4). The label is
// that one verbatim: `reset_contractual' collides with the reserved prefix by
// accident, which is exactly how a real specification would meet it.
//
// The BODY is the routing block's own reset arm (vpu.sv:200-243, as
// `cfg_route' copies it above): held in reset, the routed outputs are
// silent. It is TRUE of the leaf and would be proved in a line if it were an
// obligation -- which is what makes the swallow worth a warning rather than a
// note.
//
// TWO DIRECTIONS, both measured on this file, and only the first is pinned
// here because the second cannot be pinned without changing the counts it is
// supposed to leave alone: an entry over signals the instance DRIVES (this
// one) disappears entirely, while one over signals it only RECEIVES is fed to
// the engine as an initial-state premise -- an assertion granted instead of
// discharged. The label warning fires for both.
//
// Everything else in this boundary is `reset_contract_unit' verbatim, so a
// check has a known answer to compare against: the same entries, the same
// verdicts, the same ledger, the same premise counts.
module reset_contract_mislabel_unit(input  logic       clk,
                                    input  logic       rstn,
                                    input  logic       cfg_we,
                                    input  logic [1:0] cfg_i,
                                    input  logic       req_i,
                                    output logic       cfg_valid_o,
                                    output logic [1:0] cfg_o,
                                    output logic       ready_o);

    cfg_design u_dut(.clk(clk),
                     .rstn(rstn),
                     .cfg_we(cfg_we),
                     .cfg_i(cfg_i),
                     .req_i(req_i),
                     .cfg_valid_o(cfg_valid_o),
                     .cfg_o(cfg_o),
                     .ready_o(ready_o));

    // =====================================================================
    // reset-contract
    //
    // entry_class:           environment-fact
    // environment_fact:      reset-contract
    // reset_port:            rstn
    // reset_polarity:        active-low
    // reset_style:           asynchronous
    // evidence_origin:       design-declaration
    // evidence_locator:      cfg_route.rstn, after RvvFrontEnd.sv:326-347
    // evidence_independence: false
    // =====================================================================

    reset_contract_power_on: assume property (@(posedge clk) !rstn);

    // THE MISLABEL. An `assert' whose label claims the reserved prefix. It is
    // not a reset contract, and it is not an obligation either: the tool must
    // say so on stderr, and must otherwise behave exactly as it does for the
    // boundary above.
    reset_contractual_silence: assert property (@(posedge clk)
        !rstn |-> !cfg_valid_o);

    // =====================================================================
    // configuration-state-legality
    //
    // semantic_class:        configuration-state-legality
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-config
    // =====================================================================

    a_cfg_legal: assume property (@(posedge clk) cfg_i != 2'b11);

    p_published_cfg_defined: assert property (@(posedge clk)
        cfg_valid_o |-> cfg_o != 2'b11);

    // =====================================================================
    // reset-behaviour
    //
    // semantic_class:        reset-behaviour
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-reset
    // =====================================================================

    p_reset_no_accept: assert property (@(posedge clk) !rstn |=> !ready_o);

endmodule

// ---------------------------------------------------------------------------
// THE OTHER POLARITY (amendment A7). A reset contract is one sentence about a
// port, so it states each chip's OWN protocol: coral promises `rstn' low at
// the initial instant, tiny-tpu promises `rst' HIGH. Nothing in the tool
// knows a polarity -- the body is whatever predicate the boundary wrote --
// and this pair is what says so.
//
// SHAPE PROVENANCE, and here the routing block needs no transposition at all:
//
//   the reset arm       benchmark/tiny-tpu/rtl/src/src/pe.sv:50-56, an
//                       `always_ff @(posedge clk or posedge rst)' whose
//                       `if (rst)' arm zeroes the pipeline registers.
//                       Asynchronous, active high.
//   the routing block   vpu.sv:200-243 as tiny-tpu writes it, `if (rst)'
//                       and all.
// ---------------------------------------------------------------------------

module cfg_route_high(input  logic       clk,
                      input  logic       rst,
                      input  logic       cfg_we,
                      input  logic [1:0] cfg_i,
                      input  logic       req_i,
                      output logic       cfg_valid_o,
                      output logic [1:0] cfg_o,
                      output logic       ready_o);

    logic [1:0] cfg_q;
    logic       cfg_seen_q;

    // pe.sv:50-56.
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            cfg_q      <= 2'b00;
            cfg_seen_q <= 1'b0;
        end else begin
            cfg_seen_q <= 1'b1;
            if (cfg_we) cfg_q <= cfg_i;
        end
    end

    // vpu.sv:200-243.
    always_comb begin
        cfg_valid_o = 1'b0;
        cfg_o       = 2'b00;
        if (rst) begin
            cfg_valid_o = 1'b0;
            cfg_o       = 2'b00;
        end else begin
            cfg_valid_o = cfg_seen_q;
            cfg_o       = cfg_q;
        end
    end

    assign ready_o = req_i;
endmodule

module cfg_design_high(input  logic       clk,
                       input  logic       rst,
                       input  logic       cfg_we,
                       input  logic [1:0] cfg_i,
                       input  logic       req_i,
                       output logic       cfg_valid_o,
                       output logic [1:0] cfg_o,
                       output logic       ready_o);

    cfg_route_high u_leaf(.clk(clk),
                          .rst(rst),
                          .cfg_we(cfg_we),
                          .cfg_i(cfg_i),
                          .req_i(req_i),
                          .cfg_valid_o(cfg_valid_o),
                          .cfg_o(cfg_o),
                          .ready_o(ready_o));
endmodule

module reset_contract_high_unit(input  logic       clk,
                                input  logic       rst,
                                input  logic       cfg_we,
                                input  logic [1:0] cfg_i,
                                input  logic       req_i,
                                output logic       cfg_valid_o,
                                output logic [1:0] cfg_o,
                                output logic       ready_o);

    cfg_design_high u_dut(.clk(clk),
                          .rst(rst),
                          .cfg_we(cfg_we),
                          .cfg_i(cfg_i),
                          .req_i(req_i),
                          .cfg_valid_o(cfg_valid_o),
                          .cfg_o(cfg_o),
                          .ready_o(ready_o));

    // =====================================================================
    // reset-contract
    //
    // The same environment fact as above, stated for an ACTIVE-HIGH reset:
    // at the initial instant `rst' is asserted, which for this port means
    // one. Everything else about the entry is unchanged -- read at the
    // initial instant only, never counted as an intent, no
    // `semantic_class:'.
    //
    // entry_class:           environment-fact
    // environment_fact:      reset-contract
    // reset_port:            rst
    // reset_polarity:        active-high
    // reset_style:           asynchronous
    // evidence_origin:       design-declaration
    // evidence_locator:      cfg_route_high.rst, after pe.sv:50-56
    // evidence_independence: false
    // =====================================================================

    reset_contract_power_on: assume property (@(posedge clk) rst);

    // =====================================================================
    // configuration-state-legality
    //
    // semantic_class:        configuration-state-legality
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-config
    // =====================================================================

    a_cfg_legal: assume property (@(posedge clk) cfg_i != 2'b11);

    p_published_cfg_defined: assert property (@(posedge clk)
        cfg_valid_o |-> cfg_o != 2'b11);

    // =====================================================================
    // reset-behaviour
    //
    // semantic_class:        reset-behaviour
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-reset
    // =====================================================================

    p_reset_no_accept: assert property (@(posedge clk) rst |=> !ready_o);

endmodule

module reset_contract_high_free_unit(input  logic       clk,
                                     input  logic       rst,
                                     input  logic       cfg_we,
                                     input  logic [1:0] cfg_i,
                                     input  logic       req_i,
                                     output logic       cfg_valid_o,
                                     output logic [1:0] cfg_o,
                                     output logic       ready_o);

    cfg_design_high u_dut(.clk(clk),
                          .rst(rst),
                          .cfg_we(cfg_we),
                          .cfg_i(cfg_i),
                          .req_i(req_i),
                          .cfg_valid_o(cfg_valid_o),
                          .cfg_o(cfg_o),
                          .ready_o(ready_o));

    // =====================================================================
    // configuration-state-legality
    //
    // semantic_class:        configuration-state-legality
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-config
    // =====================================================================

    a_cfg_legal: assume property (@(posedge clk) cfg_i != 2'b11);

    p_published_cfg_defined: assert property (@(posedge clk)
        cfg_valid_o |-> cfg_o != 2'b11);

    // =====================================================================
    // reset-behaviour
    //
    // semantic_class:        reset-behaviour
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-reset
    // =====================================================================

    p_reset_no_accept: assert property (@(posedge clk) rst |=> !ready_o);

endmodule
