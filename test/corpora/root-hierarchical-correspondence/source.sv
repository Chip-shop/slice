// Boundary specification for tiny-tpu's `tpu' top.
//
// Written 2026-08-01 (B5 coverage audit), from zero: tiny-tpu had no
// boundary specification before this file. The boundary inventory and the
// twelve-kind coverage table live in docs/benchmark-coverage.md; every
// property below carries its own provenance.
//
// WHAT THIS BOUNDARY IS. The `tpu' module has NO output ports at all: it is
// a self-contained training datapath whose results stay in the unified
// buffer, and the upstream project reads them hierarchically in simulation.
// So every property constraining an input is an ASSUMPTION about the host,
// and every assertion about the design must name an internal net by
// hierarchical reference -- the same precedent plena_spec.sv sets for the
// decoded bundle ("not a pin of the chip, but unarguably an interface").
// The nets referenced below are the two internal interfaces of the design:
// the UB-to-systolic operand streams and the VPU-to-UB write-back lanes,
// and each keeps its RTL name in the netlist.
//
// THE PROPERTIES ARE GROUPED BY KIND, one section per kind, and each
// section's banner carries the kind's provenance as `// field: value'
// lines, exactly as in the PLENA specs. A line of the same shape above one
// property overrides the section's value for that property.
//
// The read-command group (`ub_rd_start_in' + ptr/addr/sizes/transpose) is
// sampled only on the start pulse (unified_buffer.sv:488), which is why the
// two command assumptions below are qualified by `ub_rd_start_in' and why NO
// COMMAND FIELD carries a payload-stability property: a field that is
// sampled once has no window in which to be held. The payload-stability
// section added by PLAN-1c C3 is about the other reading of that kind -- a
// value the machine is STILL USING must not change under it -- and neither
// of its two values is a command field.

module tpu_spec(
    input logic clk,
    input logic rst,
    input logic [31:0] ub_wr_host_data_in,
    input logic [1:0] ub_wr_host_valid_in,
    input logic ub_rd_start_in,
    input logic ub_rd_transpose,
    input logic [8:0] ub_ptr_select,
    input logic [15:0] ub_rd_addr_in,
    input logic [15:0] ub_rd_row_size,
    input logic [15:0] ub_rd_col_size,
    input logic [15:0] learning_rate_in,
    input logic [3:0] vpu_data_pathway,
    input logic sys_switch_in,
    input logic [15:0] vpu_leak_factor_in,
    input logic [15:0] inv_batch_size_times_two_in
);

  tpu u_dut(
      .clk(clk),
      .rst(rst),
      .ub_wr_host_data_in(ub_wr_host_data_in),
      .ub_wr_host_valid_in(ub_wr_host_valid_in),
      .ub_rd_start_in(ub_rd_start_in),
      .ub_rd_transpose(ub_rd_transpose),
      .ub_ptr_select(ub_ptr_select),
      .ub_rd_addr_in(ub_rd_addr_in),
      .ub_rd_row_size(ub_rd_row_size),
      .ub_rd_col_size(ub_rd_col_size),
      .learning_rate_in(learning_rate_in),
      .vpu_data_pathway(vpu_data_pathway),
      .sys_switch_in(sys_switch_in),
      .vpu_leak_factor_in(vpu_leak_factor_in),
      .inv_batch_size_times_two_in(inv_batch_size_times_two_in)
  );

  // =====================================================================
  // reset-contract
  //
  // AN ENVIRONMENT FACT, NOT A PROMISE THIS HARDWARE MAKES, and the only
  // entry of that kind in this file. Everything else here is intent: what
  // `tpu' owes, or what its host owes about the stream it feeds. This is
  // the one sentence about the reset protocol itself, stated once at the
  // chip's outermost boundary and carried down from there, so that no
  // submodule ever needs a hand-written assumption of its own.
  //
  // THE ACCOUNTING RULE (ruling D1, 2026-08-02). A reset-contract entry is
  // never counted as an intent, never appears in a chip table, and carries
  // no `semantic_class:' line -- hence none in this banner, and hence
  // scripts/table.py skipping the label rather than complaining about it.
  //
  // POLARITY. tiny-tpu's reset is ACTIVE HIGH, so "asserted at the initial
  // instant" is `rst', where coral's active-low boundary writes `!rstn'.
  // The entry states this chip's own protocol; nothing in the tool assumes
  // a polarity.
  //
  // WHAT IT SAYS, and what it does not. `rst' is asserted at the initial
  // instant -- nothing about later instants, so reset may be asserted again
  // and the reset-behaviour properties below stay answerable. No register
  // is zeroed by this entry: the design's own asynchronous reset arms
  // (`always_ff @(posedge clk or posedge rst)', unified_buffer.sv:180,206
  // and the same family throughout) are what make the state definite, and
  // they do it through the transition relation.
  //
  // entry_class:           environment-fact
  // environment_fact:      reset-contract
  // reset_port:            rst
  // reset_polarity:        active-high
  // reset_style:           asynchronous
  // evidence_origin:       design-declaration
  // evidence_locator:      tpu.sv:8 (the port); unified_buffer.sv:180,206
  //                        (`always_ff @(posedge clk or posedge rst)' with an
  //                        `if (rst)' arm)
  // evidence_independence: false
  // =====================================================================

  reset_contract_power_on: assume property (@(posedge clk) rst);

  // =====================================================================
  // reset-behaviour
  //
  // In reset the host feeds nothing and the machine's two internal
  // interfaces announce nothing. The two assumptions are the classic
  // delivery convention (the same shape as PLENA's `sys_no_input_in_reset'
  // family); the two assertions are what the design's own reset arms
  // promise -- the unified buffer clears every stream valid and the VPU
  // clears its registered write-back valids. None carries
  // `disable iff (rst)': a property about reset cannot abort on reset.
  // The design's resets are asynchronous (`posedge rst' in the sensitivity
  // lists), so the registers are already clear at the first clocked sample.
  //
  // semantic_class:        reset-behaviour
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      no document supplied
  // evidence_independence: false
  // reference_type:        T-reset
  // =====================================================================

  tpu_no_host_write_in_reset: assume property (@(posedge clk)
      rst |-> ub_wr_host_valid_in == 2'b00);

  tpu_no_read_cmd_in_reset: assume property (@(posedge clk)
      rst |-> !ub_rd_start_in);

  // Switching shadow weights is an architectural event just like issuing a
  // read command, and has no defined meaning while the array is in reset.
  tpu_no_weight_switch_in_reset: assume property (@(posedge clk)
      rst |-> !sys_switch_in);

  // The UB-to-systolic operand streams: all four valids are registers the
  // unified buffer clears under reset.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:206-240
  tpu_reset_no_streams: assert property (@(posedge clk)
      rst |=> !u_dut.ub_rd_input_valid_out_0 && !u_dut.ub_rd_input_valid_out_1
           && !u_dut.ub_rd_weight_valid_out_0 && !u_dut.ub_rd_weight_valid_out_1);

  // The VPU-to-UB write-back lanes: registered outputs, cleared under reset.
  // evidence_locator:      rtl/src/src/vpu.sv:369-381
  tpu_reset_no_writeback: assert property (@(posedge clk)
      rst |=> !u_dut.vpu_valid_out_1 && !u_dut.vpu_valid_out_2);

  // The array result interface is distinct from VPU write-back and must be
  // quiet as well. Both valids come from resettable PE pipeline registers.
  // evidence_locator:      rtl/src/src/pe.sv:61-77; rtl/src/src/systolic.sv:101-139
  tpu_reset_no_array_result: assert property (@(posedge clk)
      rst |=> !u_dut.sys_valid_out_21 && !u_dut.sys_valid_out_22);

  // Added 2026-08-02 (PLAN-1e F4/T20). The fifth thing this design announces
  // internally, and the one the three assertions above had left out: the
  // buffer's launch pulse to the array, which carries the command's spatial
  // dimension and is what the array turns into its column enables (the wire
  // `tpu_empty_weight_cmd_quiet' below reasons about). An announcement is an
  // announcement -- a machine in reset must not be issuing one -- so the
  // reset-quiescence family is stated over it too, and is now complete over
  // every announcing interface the top declares.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:181-185 (registered, cleared under reset); rtl/src/src/tpu.sv:38,126-127
  tpu_reset_no_launch_pulse: assert property (@(posedge clk)
      rst |=> !u_dut.ub_rd_col_size_valid_out);

  // =====================================================================
  // encoding-legality
  //
  // A read command names one of the seven defined read channels: the
  // unified buffer's command case has arms 0 through 6 (input, weight,
  // bias, Y, H, grad-bias, grad-weight) and NO default, while the field is
  // nine bits wide -- 505 representable values fall through the case and
  // are silently ignored, which is precisely why saying they cannot arrive
  // is worth a property. An assumption: the field is this design's input.
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `instruction-legality'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        instruction-legality
  // semantic_subclass:     encoding-legality
  // semantic_domain:       ISA
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/unified_buffer.sv:489-549 (case arms 0..6, no default)
  // evidence_independence: false
  // reference_type:        R1
  // =====================================================================

  tpu_ptr_select_defined: assume property (@(posedge clk) disable iff (rst)
      ub_rd_start_in |-> ub_ptr_select <= 9'd6);

  // THE CONFIGURATION FIELDS ARE PART OF THIS BOUNDARY'S ENCODING. Three of
  // the ports carry no command at all: they are scalar hyper-parameters,
  // read as fixed-point numbers by the units that consume them. A field
  // whose declared meaning fixes a range still has encodings outside it,
  // and this is the kind where they belong -- R1 read as "instruction OR
  // configuration interface encoding" (PLAN-1c C3). The format is the
  // design's own and it is uniform: every fxp_* instance in the design is
  // instantiated WITHOUT parameter overrides, so the library defaults hold
  // everywhere -- 8 integer bits, 8 fraction bits, signed Q8.8. One is
  // 16'd256. Only two of the three fields have a range their meaning fixes;
  // the learning rate has none (any positive fraction is a legitimate
  // choice), so it gets no property here.
  //
  // A leaky ReLU is the activation whose leak factor is a fraction below
  // one: at one the unit is the identity, above one it amplifies exactly
  // what it exists to damp, and read as Q8.8 the values at or above 16'd256
  // are also every negative one, which would flip the sign of each damped
  // element. None of those encodings names this unit's function.
  // semantic_domain:       configuration
  // evidence_origin:       design-header-constant
  // evidence_locator:      rtl/src/src/fixedpoint.sv:278-284 (fxp_mul defaults WII=8/WIF=8, never overridden); rtl/src/src/leaky_relu_child.sv:17-22,31-36
  tpu_leak_factor_is_a_fraction: assume property (@(posedge clk) disable iff (rst)
      vpu_leak_factor_in < 16'd256);

  // This port's meaning is declared in the RTL's own words -- "2/N as
  // fixed-point input" -- for a batch of N examples. A batch is at least one
  // example, so the field ranges over (0, 2.0]: zero annihilates every
  // gradient the backward pass computes, and above 2.0 names a batch
  // smaller than a single example.
  // semantic_domain:       configuration
  // evidence_origin:       design-header-constant
  // evidence_locator:      rtl/src/src/loss_child.sv:13 ("2/N as fixed-point input"), :36-41; rtl/src/src/fixedpoint.sv:278-284 (Q8.8)
  tpu_inv_batch_size_in_range: assume property (@(posedge clk) disable iff (rst)
      inv_batch_size_times_two_in != 16'd0 &&
      inv_batch_size_times_two_in <= 16'd512);

  // Added 2026-08-06 (spec-gaps 2.3). THE PATHWAY FIELD IS AN ENCODING TOO,
  // and until this entry it was the one port of this boundary carrying no
  // property of any kind. `vpu_data_pathway' is four bits routing the VPU's
  // four stages, and the design's own header block enumerates the legal
  // words in the architect's own writing -- 0000, 1100, 1111, 0001, four of
  // sixteen. The other twelve are representable and are wired: every stage's
  // `else' arm is a bypass rather than a refusal, so an undeclared word such
  // as 0010 quietly assembles a pipeline the architect never described. That
  // is the same reason `tpu_ptr_select_defined' above is worth stating, and
  // it is a stronger locator than most of this file's entries have: not
  // inferred from a case statement, written down as prose by the designer.
  //
  // An assumption -- the field is this design's input, and nothing in the
  // design refuses a word. This entry keeps the section's `ISA' domain
  // rather than taking the `configuration' override the two scalar constants
  // above carry: those two are hyper-parameters read as numbers, this one is
  // a routing opcode presented with the work it routes.
  // evidence_origin:       design-declaration
  // evidence_locator:      rtl/src/src/vpu.sv:10-17 (the four declared pathway encodings, in the design's own header comment); :200-365 (every stage's else arm is a bypass, not a refusal)
  tpu_pathway_is_declared: assume property (@(posedge clk) disable iff (rst)
      vpu_data_pathway inside {4'b0000, 4'b1100, 4'b1111, 4'b0001});

  // =====================================================================
  // operand-addressability
  //
  // The unified buffer is 128 entries deep and the read command's base
  // address is sixteen bits, so an out-of-range address is representable
  // and is a real thing to rule out -- not the field-width tautology the
  // chip-level R3 audit removed. Only the base address is bounded here;
  // that a row_size-by-col_size read stays in range from that base is a
  // stronger claim this file does not make.
  //
  // semantic_class:        operand-addressability
  // semantic_domain:       configuration
  // evidence_origin:       design-header-constant
  // evidence_locator:      rtl/src/src/unified_buffer.sv:4 (UNIFIED_BUFFER_WIDTH=128), :59 (ub_memory)
  // evidence_independence: false
  // reference_type:        R3
  // =====================================================================

  tpu_rd_addr_in_range: assume property (@(posedge clk) disable iff (rst)
      ub_rd_start_in |-> ub_rd_addr_in < 16'd128);

  // Commands feeding the 2-wide array may be arbitrarily long in the time
  // dimension, but their spatial dimension must fit its two lanes. The
  // transpose bit selects which input dimension becomes spatial.
  // evidence_origin:       design-header-constant
  // evidence_locator:      rtl/src/src/tpu.sv:5 (SYSTOLIC_ARRAY_WIDTH=2); rtl/src/src/unified_buffer.sv:301-381
  tpu_systolic_shape_fits: assume property (@(posedge clk) disable iff (rst)
      ub_rd_start_in && (ub_ptr_select == 9'd0 || ub_ptr_select == 9'd1)
          |-> (ub_rd_transpose && ub_rd_row_size <= 16'd2) ||
              (!ub_rd_transpose && ub_rd_col_size <= 16'd2));

  // The host and the two VPU lanes share a monotonically advancing write
  // pointer. At address 127 only one lane can be accepted; two simultaneous
  // writes would make the second access fall beyond the 128-entry memory.
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/unified_buffer.sv:59,69,266-280
  tpu_host_write_in_range: assert property (@(posedge clk) disable iff (rst)
      ub_wr_host_valid_in != 2'b00
          |-> u_dut.ub_inst.wr_ptr < 16'd127 ||
              (u_dut.ub_inst.wr_ptr == 16'd127 &&
               ub_wr_host_valid_in != 2'b11));

  // =====================================================================
  // illegal-encoding-inertness
  //
  // A read command that names no elements must not put the machine to work.
  // Each of the two array-feeding channels says that on the thing it can be
  // observed on: the weight channel on the array's column enables, which its
  // command-specific launch pulse carries a payload for, and the input
  // channel, which has no launch pulse at all, on the stream itself.
  //
  // semantic_class:        illegal-encoding-inertness
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/unified_buffer.sv:177-188,486-515
  // evidence_independence: false
  // reference_type:        R7
  // =====================================================================

  // REWRITTEN 2026-08-01 (ruling E2). The first version of this entry observed
  // the launch pulse `ub_rd_col_size_valid_out' and was refuted, which is kept
  // in the record as a design finding rather than deleted: that pulse is
  // registered from `(ub_rd_start_in && ub_ptr_select == 9'd1)' and mentions no
  // size at all (unified_buffer.sv:185), so an empty weight command raises it
  // exactly like a full one.
  //
  // What the design does promise sits one step along the same wire. The pulse
  // carries a payload, `ub_rd_col_size_out = ub_rd_transpose ? ub_rd_row_size :
  // ub_rd_col_size' (unified_buffer.sv:186-187) -- the SPATIAL dimension of the
  // command, the one that has to fit the array's two columns -- and the array
  // decodes it into its column enables: 1 -> 2'b01, 2 -> 2'b11, anything else
  // -> 2'b00 (systolic.sv:141-153). A weight command whose spatial dimension is
  // zero names no column, so the array must be left disabled. The enable
  // register is named hierarchically, like every other assertion in this file.
  //
  // The antecedent names the SPATIAL dimension rather than "either dimension is
  // zero", exactly as `tpu_systolic_shape_fits' does and for the same reason:
  // which of row/col is spatial is what `ub_rd_transpose' selects, and the
  // other one is the time dimension, which the column enables know nothing
  // about. Two cycles: the buffer registers pulse and payload at the first
  // edge, the array registers its enables at the second.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:181-188 (pulse and its payload); rtl/src/src/systolic.sv:141-153 (col_size -> pe_enabled)
  tpu_empty_weight_cmd_quiet: assert property (@(posedge clk) disable iff (rst)
      ub_rd_start_in && ub_ptr_select == 9'd1 &&
      ((ub_rd_transpose && ub_rd_row_size == 16'd0) ||
       (!ub_rd_transpose && ub_rd_col_size == 16'd0))
          |-> ##2 u_dut.systolic_inst.pe_enabled == 2'b00);

  // The same sentence on the input channel -- a different channel is a new
  // entry, not a rewording (the precedent is plena_spec's undecoded-opcode
  // family, one property per unit). There is no dedicated launch pulse
  // here, so what must not happen is the stream itself: with either
  // dimension zero the per-lane window is empty for every lane in every
  // cycle, and the channel must stay off the air. Checked two cycles after
  // the command because the command's registers are latched at the first
  // edge and read by the streaming logic at the second -- the first cycle
  // still shows whatever the previous command was doing.
  //
  // GUARD ADDED 2026-08-01 (ruling E2): `##1 !ub_rd_start_in', the same
  // "not superseded" antecedent the two accepted siblings in the
  // interface-handshake section carry, with the same wording of the reason
  // there -- it is stronger than the promise needs (only a second command for
  // THIS channel could supersede it) and is chosen because it needs no state
  // to say. Without it a non-empty command arriving in the cycle after the
  // empty one refutes this entry for putting the channel on the air, which is
  // the correct behaviour for THAT command and says nothing about this one.
  // The cycle checked is unchanged: command + 2.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:301-339,486-501
  tpu_empty_input_cmd_quiet: assert property (@(posedge clk) disable iff (rst)
      (ub_rd_start_in && ub_ptr_select == 9'd0 &&
       (ub_rd_row_size == 16'd0 || ub_rd_col_size == 16'd0)) ##1 !ub_rd_start_in
          |-> ##1 (!u_dut.ub_rd_input_valid_out_0 &&
                   !u_dut.ub_rd_input_valid_out_1));

  // =====================================================================
  // payload-stability
  //
  // On a boundary with no ready line anywhere, payload stability cannot
  // mean "hold it until it is taken" -- nothing here can refuse to take it.
  // It means the other half of the class: A VALUE THE MACHINE IS STILL
  // USING MUST NOT CHANGE UNDER IT. Two such values exist here, and neither
  // is a command field (see the file header for why no command field can
  // carry this kind).
  //
  // THE WEIGHTS. A systolic array multiplies by a matrix it holds in place
  // while the other one streams through it; if the held matrix changed
  // mid-stream the result would be the product of no matrix at all. Which
  // event may change it is not ours to invent -- the design declares it in
  // structure, by spending a top-level port (`sys_switch_in') on promoting
  // a shadow register: weights are double-buffered here and switching is an
  // architectural event, exactly like issuing a read command. So each half
  // of the double buffer gets one property: the active register may move
  // only on a switch, the shadow register only while the weight stream is
  // loading it. Both are ASSERTIONS -- this is the array's own discipline,
  // not something a host could be asked to keep.
  //
  // THE LEARNING RATE is the opposite case: the host's value, used across a
  // computation the host cannot see. A bias gradient update ACCUMULATES --
  // `value_updated_out' feeds back as the next subtraction's operand -- so
  // one step is spread over many cycles and every gradient in it must be
  // scaled by the same rate, or the result is a step no single learning
  // rate explains. Nothing in the design can stop the rate from moving, so
  // this one is an ASSUMPTION on the host. It is stated over a
  // design-driven signal, which is what plena_spec's `hs_*_d' assumptions
  // also do (they read PLENA's own ready outputs); the difference is only
  // that this top has no output ports, so the signal is named
  // hierarchically -- the same reason the reset assertions above are.
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        interface-protocol
  // semantic_subclass:     payload-stability
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      no document supplied
  // evidence_independence: false
  // reference_type:        T-payload
  // =====================================================================

  // `pe_enabled' is in the antecedent because a disabled column is cleared,
  // not held: the promise is about a column that is in service.
  // evidence_locator:      rtl/src/src/pe.sv:32-33,74-81; rtl/src/src/systolic.sv:57-66 (pe11's switch input is the chip's own sys_switch_in)
  tpu_active_weight_stable_without_switch: assert property (@(posedge clk) disable iff (rst)
      u_dut.systolic_inst.pe11.pe_enabled && !sys_switch_in
          |=> $stable(u_dut.systolic_inst.pe11.weight_reg_active));

  // The shadow half of the same buffer: it may move only while the
  // UB-to-array weight stream is announcing into this column, which is one
  // of the two internal interfaces this file is written on.
  // evidence_locator:      rtl/src/src/pe.sv:33,84-86; rtl/src/src/systolic.sv:65 (pe11's accept-weight is ub_rd_weight_valid_out_0)
  tpu_shadow_weight_stable_without_load: assert property (@(posedge clk) disable iff (rst)
      u_dut.systolic_inst.pe11.pe_enabled && !u_dut.ub_rd_weight_valid_out_0
          |=> $stable(u_dut.systolic_inst.pe11.weight_reg_inactive));

  // Added 2026-08-06 (spec-gaps 2.3, the one optional sibling). This is NOT
  // the first entry restated on a copy of the same PE, which is what the k10
  // convention forbids. pe11 is the only PE whose switch input is the chip's
  // own port; pe12's switch does not arrive from the boundary at all -- it
  // arrives one cycle late, as pe11's REGISTERED `pe_switch_out'
  // (systolic.sv:67,87; pe.sv:76). So the antecedent here is pe11's output
  // rather than `sys_switch_in', and what the entry tests is the array's
  // switch-PROPAGATION discipline, which the two pe11 properties structurally
  // cannot see. Predicted to prove, by the same argument as its pe11 sibling:
  // outside the switch arm the active register is simply not assigned.
  // evidence_locator:      rtl/src/src/pe.sv:76,79-81; rtl/src/src/systolic.sv:67,87 (pe12's switch input is pe11's registered switch output)
  tpu_pe12_weight_stable_without_propagated_switch: assert property (@(posedge clk) disable iff (rst)
      u_dut.systolic_inst.pe12.pe_enabled && !u_dut.systolic_inst.pe11.pe_switch_out
          |=> $stable(u_dut.systolic_inst.pe12.weight_reg_active));

  // `grad_descent_valid_in' is the cycle in which an update is applied and
  // an accumulation is a run of them, so holding the rate across each such
  // cycle holds it across the whole accumulation. It holds it for one cycle
  // beyond the last update as well: that is one cycle more than the promise
  // needs, and it is the price of not inventing a transaction boundary this
  // design does not declare (the same reason the second round rejected the
  // per-pass form of this promise for the VPU's constants).
  // evidence_locator:      rtl/src/src/gradient_descent.sv:35-40,50-64; rtl/src/src/unified_buffer.sv:141-155,191-204
  tpu_learning_rate_stable_while_updating: assume property (@(posedge clk) disable iff (rst)
      u_dut.ub_inst.grad_descent_valid_in != 2'b00 |=> $stable(learning_rate_in));

  // =====================================================================
  // interface-handshake
  //
  // Not one interface on this chip has a ready line -- host writes, read
  // commands and both internal streams are valid-only. That is not the
  // absence of a contract; it is a contract whose obligations have moved,
  // and two of them can be said here.
  //
  // WHAT A RECEIVER OWES. A port with valid and no ready promises that what
  // is announced is taken, because the announcer has no way of being told
  // to wait. The unified buffer breaks that promise in one place: a VPU
  // write-back and a host write on the same lane index compete for one
  // address, the write-back wins, and the host's word is not deferred but
  // DROPPED. With no ready line the design has no way to say "not now", so
  // the obligation lands on the host and is stated as an assumption. The
  // lane order is the flattening of the unpacked ports -- RTL element 0 is
  // bit 1 (netlist/design.v:5089-5090) -- so bit 1 pairs with
  // `vpu_valid_out_1'.
  //
  // WHAT ACCEPTANCE LOOKS LIKE. On a command port with no ready, "the
  // command was accepted" has exactly one observable form: the machine
  // starts working. A well-formed command that is not superseded must put
  // its channel's stream on the air; a machine that swallowed commands
  // silently would satisfy every safety property in this file. That is the
  // role plena_spec's `fetch_progress' plays there, and it sits in this
  // kind for the same reason: what it constrains is the command-and-
  // announcement pair, not what the data means.
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        interface-protocol
  // semantic_subclass:     interface-handshake
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      no document supplied
  // evidence_independence: false
  // reference_type:        T-handshake
  // =====================================================================

  // evidence_locator:      rtl/src/src/unified_buffer.sv:271-279 (write-back wins the lane, the host's word is dropped)
  tpu_host_write_not_dropped: assume property (@(posedge clk) disable iff (rst)
      (ub_wr_host_valid_in &
       {u_dut.vpu_valid_out_1, u_dut.vpu_valid_out_2}) == 2'b00);

  // Two cycles: the start pulse latches the channel's registers at the
  // first edge and the streaming logic evaluates them at the second. The
  // `!ub_rd_start_in' in the antecedent is what "not superseded" means --
  // stronger than the promise needs (only a second command for THIS channel
  // could supersede it) and chosen because it needs no state to say.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:301-339,486-501
  tpu_input_cmd_is_accepted: assert property (@(posedge clk) disable iff (rst)
      (ub_rd_start_in && ub_ptr_select == 9'd0 &&
       ub_rd_row_size != 16'd0 && ub_rd_col_size != 16'd0) ##1 !ub_rd_start_in
          |-> ##1 (u_dut.ub_rd_input_valid_out_0 ||
                   u_dut.ub_rd_input_valid_out_1));

  // The same statement on the weight channel: the array's other feed, with
  // a different set of command registers behind it.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:342-382,502-515
  tpu_weight_cmd_is_accepted: assert property (@(posedge clk) disable iff (rst)
      (ub_rd_start_in && ub_ptr_select == 9'd1 &&
       ub_rd_row_size != 16'd0 && ub_rd_col_size != 16'd0) ##1 !ub_rd_start_in
          |-> ##1 (u_dut.ub_rd_weight_valid_out_0 ||
                   u_dut.ub_rd_weight_valid_out_1));

  // ---------------------------------------------------------------------
  // The seven sections below were added on 2026-08-06 from the gap analysis
  // `2027_ASPLOS/spec-gaps.md' §2.2. Everything above this line is unchanged.
  // Each section is a subclass this boundary had no entry of; the reasons the
  // remaining four (build-configuration-legality, transaction-legality,
  // issue-exclusivity, numeric-format) stay empty are recorded in that note
  // and in docs/benchmark-coverage.md, not here, because "inapplicable" is
  // not a property and this file states only properties.
  // ---------------------------------------------------------------------

  // =====================================================================
  // configuration-state-legality
  //
  // This design has exactly one value that behaves like configuration in the
  // RVV sense the class was introduced for (ruling E4): a state the machine
  // HOLDS between commands and RE-USES every cycle, as opposed to a command
  // field it samples once and forgets. That value is the array's column-enable
  // register `pe_enabled': written only when a weight command's launch pulse
  // arrives, held across every intervening cycle, and read by all four PEs on
  // every edge (systolic.sv:60,81,102,123; pe.sv:64). The two entries are the
  // two halves the class always has -- what the held state may be, and that a
  // command puts it into the state the command names.
  //
  // NOT `build-configuration-legality'. `SYSTOLIC_ARRAY_WIDTH' and
  // `UNIFIED_BUFFER_WIDTH' are the build knobs, and their consequences are
  // already stated in operand-addressability; nothing here is about what this
  // build compiled in.
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `configuration-legality'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        configuration-legality
  // semantic_subclass:     configuration-state-legality
  // semantic_domain:       configuration
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/systolic.sv:55,141-153 (pe_enabled: declaration, reset value, and the only arms that write it)
  // evidence_independence: false
  // reference_type:        R2
  // =====================================================================

  // The register is two bits wide and all four values are representable, but
  // only three are meanings: reset leaves 11, and the decode has arms 1 -> 01
  // and 2 -> 11 with a default of 00. 10 is the hole -- an array that data
  // flows through left to right cannot have its FIRST column dark and its
  // second lit, because the second column's operands are the first column's
  // outputs (systolic.sv:90,132).
  //
  // AUDIT-SENSITIVE, and stated with that on the record: read one way this
  // enumerates the case arms, which is the shape the R3 audit removed
  // elsewhere. It is written because the excluded value is not a
  // width tautology -- it is representable in the register AND meaningless in
  // the structure, which is exactly the argument `tpu_ptr_select_defined'
  // makes for the 505 undecoded pointer selectors.
  tpu_column_enable_is_a_prefix: assert property (@(posedge clk) disable iff (rst)
      u_dut.systolic_inst.pe_enabled != 2'b10);

  // The positive twin of `tpu_empty_weight_cmd_quiet': that entry says a
  // command naming no column leaves the array dark, this one says a command
  // naming both columns lights both. Without it the design could satisfy
  // every other statement in this file by never enabling anything. Two
  // cycles, for the reason the illegal-encoding-inertness section gives: the
  // buffer registers pulse and payload at the first edge, the array registers
  // its enables at the second. No "not superseded" guard is needed here and
  // none is written -- a command arriving in the next cycle changes
  // `pe_enabled' one cycle later than the one this entry checks.
  //
  // ONE THING THIS ENTRY DOES NOT SAY, recorded rather than quietly relied
  // on: the array decodes `ub_rd_col_size_in[1:0]', the LOW TWO BITS only
  // (systolic.sv:146), so a spatial dimension of 6 would also light both
  // columns. Six is outside the range `tpu_systolic_shape_fits' assumes, so
  // no entry here is refuted by it; it is a question for the architect, not a
  // promise this file can make either way.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:181-188 (pulse and its spatial payload); rtl/src/src/systolic.sv:141-153 (payload -> pe_enabled)
  tpu_full_weight_cmd_enables_both_columns: assert property (@(posedge clk) disable iff (rst)
      ub_rd_start_in && ub_ptr_select == 9'd1 &&
      ((ub_rd_transpose && ub_rd_row_size == 16'd2) ||
       (!ub_rd_transpose && ub_rd_col_size == 16'd2))
          |-> ##2 u_dut.systolic_inst.pe_enabled == 2'b11);

  // =====================================================================
  // field-dependency
  //
  // One bit of `vpu_data_pathway' is only meaningful together with another.
  // The loss stage caches the "last H matrix" it will need in the backward
  // pass, and the cache is fed from the LEAKY-RELU stage's output
  // (`last_H_data_*_in = lr_data_*_out', vpu.sv:313-317). Enable the loss
  // stage with the activation stage bypassed and the cache is loaded with
  // whatever the bypass carried, which is not an activation of anything. The
  // design's own enumeration agrees: of the four declared pathways, exactly
  // one sets the loss bit, and it sets the activation bit too.
  //
  // ENTAILED BY `tpu_pathway_is_declared', AND KEPT ANYWAY -- disclosed here
  // rather than left for a reader to notice. The two are not the same
  // statement about the design: the encoding entry says "this word is not in
  // the architect's list", which is an appeal to authority, while this one
  // says WHY one particular pair cannot be split, and names the wire that
  // makes it so. The precedent is coral, where `rvvcore_inst_carry_requires_mask'
  // sits in this class beside six encoding-legality entries over the same
  // instruction word. If a later audit takes only one of the two, the
  // encoding entry is the stronger and this is the one to drop.
  //
  // An assumption: `vpu_data_pathway' is an input, and no arm of the VPU's
  // routing refuses an undeclared combination.
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `instruction-legality'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        instruction-legality
  // semantic_subclass:     field-dependency
  // semantic_domain:       ISA
  // evidence_origin:       design-declaration
  // evidence_locator:      rtl/src/src/vpu.sv:10-17 (only the 1111 pathway sets the loss bit); :313-317 (the loss stage's H cache is fed from the leaky-relu output)
  // evidence_independence: false
  // reference_type:        R1
  // =====================================================================

  tpu_loss_needs_activation: assume property (@(posedge clk) disable iff (rst)
      vpu_data_pathway[1] |-> vpu_data_pathway[2]);

  // =====================================================================
  // execution-state-sequencing
  //
  // The array's columns can be switched off, and a column that is off is not
  // merely idle: the PE's synchronous disable arm actively clears its
  // announcement and its partial sum, alongside the reset arm and with the
  // same constants (pe.sv:64-73). So "disabled" is a state of the pipeline
  // with a promise attached, and the promise is the one this class always
  // makes -- while the machine is in this state it is not driving work at its
  // own edge.
  //
  // STATED ON pe11, and that is a representative rather than a family of one:
  // pe11 is the PE the payload-stability section already uses, for the reason
  // given there, and its `pe_enabled' is `pe_enabled[0]', the bit the column
  // decode drives directly. The other three PEs read the same two bits
  // through the same arm.
  //
  // semantic_class:        execution-state-sequencing
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/pe.sv:64-73 (the synchronous disable arm, split out of the reset condition by rtl/0001-pe-async-reset-condition.patch)
  // evidence_independence: false
  // reference_type:        T-pipeline
  // =====================================================================

  tpu_disabled_column_is_quiet: assert property (@(posedge clk) disable iff (rst)
      !u_dut.systolic_inst.pe11.pe_enabled
          |=> !u_dut.systolic_inst.pe11.pe_valid_out &&
              u_dut.systolic_inst.pe11.pe_psum_out == 16'd0);

  // =====================================================================
  // port-conflict-freedom
  //
  // The unified buffer has TWO write loops into ONE memory, inside one
  // `always_ff' and with nothing between them: the host/VPU lane loop writing
  // at `wr_ptr' (unified_buffer.sv:270-280) and the gradient write-back loop
  // writing at `grad_descent_ptr' (:283-298). No arbiter, no priority signal,
  // no shared occupancy check -- if both name the same word in one cycle the
  // later non-blocking assignment silently wins and the earlier write is lost
  // without any interface saying so. Where nothing arbitrates, the contract
  // is disjointness; that is the argument coral's
  // `rvvcore_writeback_paths_disjoint' makes about its two register-file
  // paths, and it is the same argument here.
  //
  // PRE-REGISTERED AS A PREDICTED REFUTATION. `grad_descent_ptr' is loaded
  // straight from the command's base address on ptr-select 5 and 6
  // (:540,548), while `wr_ptr' free-runs from reset and is advanced by every
  // accepted lane, and NOTHING relates the two. So a host that programs a
  // gradient base at the word the write pointer has reached produces the
  // collision, and no assumption in this file forbids it. THE ASSUMPTION IS
  // NOT ADDED: `grad_descent_ptr != wr_ptr' is not a promise any host could
  // keep -- it cannot see `wr_ptr' -- and inventing it would only hide the
  // finding. The refutation is the result.
  //
  // SCOPE, stated rather than assumed away. Each path may write up to two
  // consecutive words in one cycle (two lanes, pointer incremented between
  // them), so full window disjointness would be a stronger sentence than this
  // one. This entry claims only that the two BASE words differ -- the same
  // narrowing, and for the same reason, that the operand-addressability
  // banner makes about a read's base address.
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `storage-discipline'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        storage-discipline
  // semantic_subclass:     port-conflict-freedom
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/unified_buffer.sv:59 (one ub_memory), :270-280 and :283-298 (two write loops into it, one always_ff, no arbitration)
  // evidence_independence: false
  // reference_type:        T-portconflict
  // =====================================================================

  tpu_buffer_write_paths_disjoint: assert property (@(posedge clk) disable iff (rst)
      (ub_wr_host_valid_in != 2'b00 ||
       u_dut.vpu_valid_out_1 || u_dut.vpu_valid_out_2) &&
      u_dut.ub_inst.grad_descent_done_out != 2'b00
          |-> u_dut.ub_inst.wr_ptr != u_dut.ub_inst.grad_descent_ptr);

  // =====================================================================
  // response-causality
  //
  // No spontaneous results. The array announces a product at its bottom edge
  // only because an operand was announced into that row one cycle earlier:
  // `sys_start_2' IS `ub_rd_input_valid_out_1' (tpu.sv:138), pe21 registers
  // it into `pe_valid_out' (systolic.sv:104-105; pe.sv:75), and
  // `sys_valid_out_21' is that port. In the two arms where the PE is in reset
  // or disabled the output is driven to zero instead (pe.sv:59,69), so the
  // announcement is either last cycle's operand or nothing -- never
  // something the boundary was not told about.
  //
  // WHY THIS ONE AND NOT THE OBVIOUS ONE. The launch-pulse version of the
  // same idea -- `ub_rd_col_size_valid_out |-> $past(start && ptr == 1)' --
  // is NOT written, and deliberately: `unified_buffer.sv:185' is literally
  // that assignment, so the property would restate one line of RTL, which is
  // the ground on which PLENA_systolic's `v_out_fp == m_out_fp[95:0]' was
  // refused. This entry instead crosses two module boundaries -- unified
  // buffer to systolic to PE -- and holds only because of how the PE's three
  // arms are written, which no single assign states.
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        interface-protocol
  // semantic_subclass:     response-causality
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/tpu.sv:138 (sys_start_2 = ub_rd_input_valid_out_1); rtl/src/src/systolic.sv:104-105; rtl/src/src/pe.sv:59,69,75
  // evidence_independence: false
  // reference_type:        T-causality
  // =====================================================================

  tpu_array_result_needs_operand: assert property (@(posedge clk) disable iff (rst)
      u_dut.sys_valid_out_21 |-> $past(u_dut.ub_rd_input_valid_out_1));

  // =====================================================================
  // access-well-formedness
  //
  // THIS SECTION IS THE CLAIM THE operand-addressability BANNER DISCLAIMS.
  // That banner bounds the command's base address and says so: "that a
  // row_size-by-col_size read stays in range from that base is a stronger
  // claim this file does not make." It is made here, on the two derived read
  // pointers themselves -- the addresses the buffer actually presents to a
  // 128-entry memory, as opposed to the address the host asked for.
  //
  // WHAT THE NETLIST SHOWS AND THE RTL DOES NOT. `rd_weight_ptr' is declared
  // `logic signed [15:0]' (unified_buffer.sv:79); synthesis drops signedness,
  // so in the transported netlist it is a plain 16-bit register and `< 128'
  // below is an unsigned comparison. That is the right form for the promise
  // rather than a compromise with the tool: a pointer that has gone negative
  // appears as a large unsigned value and indexes an equally wrong word, and
  // both escapes are excluded by the one sentence.
  //
  // BOTH ENTRIES ARE PRE-REGISTERED AS PREDICTED REFUTATIONS, and neither
  // gets the assumption that would rescue it. The mechanism is named per
  // entry below. The missing host promise would be `ub_rd_addr_in +
  // row_size*col_size <= 128', and NOTHING IN THE DESIGN ENFORCES OR CHECKS
  // IT -- there is no bound register, no clamp, no error output. Writing it
  // as an assumption would manufacture a proof of a sentence the hardware
  // does not keep, which is the one thing this file is not allowed to do
  // (PLENA's `isa_scalar_addr1_in_range' is the precedent: refuted, kept,
  // reported as case R12).
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `storage-discipline'; the pre-merge name is kept as `semantic_subclass'.
  // The `configuration' domain is inherited from operand-addressability on
  // purpose: this is that section's own disclaimed sentence, about addresses
  // a configuration command derives.
  // semantic_class:        storage-discipline
  // semantic_subclass:     access-well-formedness
  // semantic_domain:       configuration
  // evidence_origin:       design-header-constant
  // evidence_locator:      rtl/src/src/unified_buffer.sv:4 (UNIFIED_BUFFER_WIDTH=128), :59 (ub_memory [0:127])
  // evidence_independence: false
  // reference_type:        T-access
  // =====================================================================

  // PREDICTED REFUTED, two independent ways, both reachable under everything
  // this file already assumes. (1) The command loads
  // `rd_weight_ptr <= ub_rd_addr_in + ub_rd_row_size*ub_rd_col_size -
  // ub_rd_col_size' (:511). `tpu_rd_addr_in_range' bounds the base and
  // `tpu_systolic_shape_fits' bounds only the SPATIAL dimension to two -- the
  // time dimension is unbounded by design ("commands feeding the 2-wide array
  // may be arbitrarily long in the time dimension"), so row_size = 1000 puts
  // the pointer two thousand words past a 128-word memory. (2) The transposed
  // arm loads `ub_rd_addr_in + ub_rd_col_size - 1' (:507), which is -1 at
  // base 0 with col_size 0, and the streaming arm then subtracts
  // `rd_weight_skip_size' per lane (:363) -- both underflow the signed
  // register the RTL declares.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:79 (declared signed), :507-513 (the two loads and the skip), :350,363 (per-lane stride)
  tpu_weight_read_pointer_in_range: assert property (@(posedge clk) disable iff (rst)
      u_dut.ub_inst.rd_weight_ptr < 16'd128);

  // The same sentence on the input channel -- a different channel is a new
  // entry, not a rewording, by the same precedent the two
  // illegal-encoding-inertness entries above stand on. This pointer is the
  // simpler of the two: it is loaded with the base address itself (:492), so
  // `tpu_rd_addr_in_range' makes it well-formed at the command, and it only
  // ever increments, one word per announcing lane (:309,321). PREDICTED
  // REFUTED for that reason alone: with the time dimension unbounded the
  // stream runs `row_size + col_size' cycles and walks straight off the end
  // of the memory, with no wrap and no stop.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:72 (declaration), :492 (load), :301-329 (increment per announcing lane)
  tpu_input_read_pointer_in_range: assert property (@(posedge clk) disable iff (rst)
      u_dut.ub_inst.rd_input_ptr < 16'd128);

  // =====================================================================
  // writeback-consistency
  //
  // A write pointer is a promise about writes, and the promise both of this
  // design's pointers make is the same one: THEY MOVE ONLY WHEN SOMETHING IS
  // WRITTEN. The class's whole content is that a machine may not quietly
  // consume storage it did not use -- a pointer that drifted would leave a
  // hole in the buffer that no reader can distinguish from data, and the
  // operand-addressability entry `tpu_host_write_in_range' would still hold
  // while it happened, because that entry bounds the pointer and never says
  // it may not move.
  //
  // Both are stated in the negative direction -- nothing written, so the
  // pointer stands still -- and the converse is deliberately not claimed.
  // For `grad_descent_ptr' the converse is in fact FALSE and would be a
  // mis-statement rather than a strengthening: the pointer advances only in
  // the `grad_bias_or_weight' arm (:284-290), and in the bias arm a completed
  // gradient is written at `grad_descent_ptr + i' with the pointer held
  // (:291-297). Writing "advances whenever a gradient completes" would refute
  // on correct behaviour.
  //
  // THE TERM `T-writeback' IS A LABEL, NOT A CITATION. TAXONOMY.md's B table
  // records this class's locator code as unfixed ("T-side; locator code not
  // fixed in this snapshot"); the name below follows the shape its two
  // storage-discipline siblings use (`T-portconflict', `T-access') so the
  // column is machine-readable, and it should be renamed without argument if
  // the table later fixes something else.
  //
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `storage-discipline'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        storage-discipline
  // semantic_subclass:     writeback-consistency
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/unified_buffer.sv:69,123 (the two pointers), :270-280,:283-298 (the only arms that advance them)
  // evidence_independence: false
  // reference_type:        T-writeback
  // =====================================================================

  // The four lanes that can advance `wr_ptr' are the two VPU write-backs and
  // the two host writes, and the loop takes the VPU one first where both are
  // offered on a lane (:271-278) -- but for THIS statement the priority does
  // not matter, only that no lane is offered at all, so the entry needs
  // neither the flattening order the interface-handshake section had to
  // establish nor a per-lane case. Nothing else in the design writes this
  // register: there is no command arm that reloads it, which is what makes
  // the antecedent complete.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:270-280 (the only arm that writes wr_ptr, outside reset)
  tpu_write_pointer_moves_only_on_write: assert property (@(posedge clk) disable iff (rst)
      ub_wr_host_valid_in == 2'b00 &&
      !u_dut.vpu_valid_out_1 && !u_dut.vpu_valid_out_2
          |=> $stable(u_dut.ub_inst.wr_ptr));

  // `grad_descent_ptr' DOES have a second writer, and the antecedent names it
  // exactly rather than coarsely: ptr-select 5 and 6 reload it from the
  // command's base address (:540,548), which is a legitimate move and not a
  // drift. The two accepted stream entries above use the blunter
  // `!ub_rd_start_in' guard and say why -- it needs no state -- but here the
  // exact condition needs no state either, because the two superseding arms
  // are two literal selector values on ports this boundary already carries.
  // So the precise form is written and the entry is that much stronger.
  //
  // `grad_descent_done_out' is the pair of completion flags the two gradient
  // units raise (gradient_descent.sv:72), flattened to two bits in the
  // netlist exactly as `grad_descent_valid_in' is in the payload-stability
  // section above.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:283-298 (the advance), :534-549 (the two command arms that reload it); rtl/src/src/gradient_descent.sv:66-72 (grad_descent_done_out)
  tpu_grad_pointer_moves_only_on_done: assert property (@(posedge clk) disable iff (rst)
      u_dut.ub_inst.grad_descent_done_out == 2'b00 &&
      !(ub_rd_start_in && (ub_ptr_select == 9'd5 || ub_ptr_select == 9'd6))
          |=> $stable(u_dut.ub_inst.grad_descent_ptr));

endmodule
