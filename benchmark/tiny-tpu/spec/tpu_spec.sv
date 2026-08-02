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

endmodule
