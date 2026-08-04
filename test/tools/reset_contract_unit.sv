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
// corpus pinned, it left no trace anywhere at all.
//
// RULING 8 (Leiqi, 2026-08-04) MADE IT A HARD ERROR, and this boundary is now
// a known answer for a REFUSAL: the tool names the label and exits non-zero
// before it transports anything. What the corpus pins therefore changed shape
// -- there is no product to compare counts against any more, because there is
// no product -- and the two directions below are both pinned, which the
// warning era could not do (see the second boundary at the foot of this
// group).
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
// TWO DIRECTIONS, both measured on this file, and BOTH are now pinned -- one
// boundary each. An entry over signals the instance DRIVES (this one) used to
// disappear entirely; one over signals it only RECEIVES
// (`reset_contract_granted_unit' below) used to be fed to the engine as an
// initial-state premise, an assertion GRANTED instead of discharged. The
// second is the direction that can make a proof succeed, and it is the reason
// ruling 8 chose the hardest gate available. Under that ruling neither
// direction produces anything at all: the run stops with a named error, so
// the second direction no longer disturbs any count by being pinned -- there
// is nothing left to count.
//
// Everything else in this boundary is `reset_contract_unit' verbatim, so what
// the tool refuses differs from what it accepts by exactly one entry.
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

// THE SECOND DIRECTION: THE RESERVED PREFIX OVER SIGNALS THE MODULE ONLY
// RECEIVES -- the one that can make a proof succeed.
//
// Same accident as the boundary above, one word different in the body: this
// entry names `rstn' and `req_i', both INPUTS of `cfg_route'. Arrival
// direction, not the keyword, decides what an entry becomes at a landing
// (ModuleSpec.h), so an `assert' over inputs alone is an environment
// constraint here -- and under the reserved prefix it is read as a
// reset-contract fact and GRANTED to the engine as an initial-state premise.
// A sentence the boundary wrote as an obligation is then something the engine
// may stand on while proving everything else. That is the error class ruling
// 8 names: not a lost property, a fabricated premise.
//
// SHAPE PROVENANCE, per Agent.md rule 5, and the same measured origin as the
// boundary above: `reset_contractual' is the label the PLAN-3a review wrote by
// accident (docs/report.md, section 12, leftover 4), and the collision is
// spelt exactly as it was met. The BODY is the acceptance line's own reset
// question read as an environment fact -- "while the host holds reset, it
// makes no request" -- which is a sentence a boundary would plausibly write
// about `req_i' (RvvFrontEnd.sv:107-110 is the line that makes the question
// interesting, and it is where `ready_o' comes from above).
//
// Both boundaries have the same known answer under ruling 8: named on stderr,
// non-zero exit, nothing written.
module reset_contract_granted_unit(input  logic       clk,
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

    // THE MISLABEL, OVER INPUTS ALONE. Both signals are received, so this
    // would become a premise rather than a lost entry.
    reset_contractual_quiet_request: assert property (@(posedge clk)
        !rstn |-> !req_i);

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

// THE DIRECTION THAT IS STILL A WARNING (ruling 8, second half).
//
// Ruling 8 hardens ONE thing: the reserved prefix on an `assert'. The other
// direction it names -- a correctly written reset-contract ASSUME that feeds
// no initial premise at some landing -- stays a warning, and this boundary is
// what says so, because a check that only pins the refusal cannot tell a
// hardened tool from a tool that refuses everything with the prefix on it.
//
// The entry below is spelt exactly as a reset contract must be spelt: it is
// an `assume', it carries the reserved prefix legitimately, and its body is a
// state predicate. What it cannot be is a fact about the LEAF's environment,
// because `cfg_valid_o' is a signal the leaf DRIVES -- a promise about an
// output is not something a module may be handed. So the entry is real, the
// run goes on, and the tool says which landings it fed nothing at.
//
// SHAPE PROVENANCE, per Agent.md rule 5. Not invented: this is the case
// prove/Environment.cpp already carries a dedicated sentence for ("it names a
// signal this instance DRIVES, so it is not a fact about this instance's
// environment"), written when the reset contract was built and never pinned
// by a corpus. The body is `cfg_route''s own routing block held in reset
// (vpu.sv:200-243, as `cfg_route' copies it above), read as though it were a
// promise the host makes -- which is the mistake a boundary author makes when
// the signal is published rather than received.
module reset_contract_driven_unit(input  logic       clk,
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

    // Correctly an `assume', and still not a fact about the leaf: the signal
    // is published by it, not handed to it. A warning, and the run goes on.
    reset_contract_published_quiet: assume property (@(posedge clk)
        !cfg_valid_o);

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
