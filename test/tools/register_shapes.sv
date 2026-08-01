// The three ways a register's input is written, and why all three must be here.
//
// Shapes COPIED FROM A REAL NETLIST, not invented. That distinction is the
// whole point of this file. `reason_unit.sv' already had a registered case and
// it passed for weeks while the detector found nothing at all on PLENA,
// because the case there was written
//
//     always_ff @(posedge clk) staged <= wide;
//
// which is the ONE shape whose elaboration needs no auxiliary wire. The
// transition relation gets `next(staged) = wide' directly, the delayed-drive
// map holds an edge out of `wide', and a search that walks only delayed edges
// finds it. Every other shape elaborates as
//
//     next(q) = q_aux        in trans()
//     q_aux   = f(d)         in invar()
//
// so the delayed edge leaves an auxiliary wire that no property ever mentions,
// and a search from the property's own signals stops on its first step. The
// drift experiment measured 0 of 25 with a green unit corpus.
//
// PLENA's drift is `exe_stage_op_v[65:34] <= exe_stage_op[65:34]' -- a packed
// struct written field by field, which the netlist expands into one slice
// assignment per field. That is `u_lo' below.
//
// Expected for all three: NO-SAME-CYCLE-WITNESS upgraded to REGISTERED, with
// a delayed-path witness naming a route of at most four hops. Not a landing:
// the observation and the port are one clock edge apart under every reading.

module leaf_nr(input clk, input [3:0] a, output logic o);
    always_ff @(posedge clk) o <= |a;
endmodule

module register_shapes(input clk, input [7:0] wide,
                       output logic o1, output logic o2, output logic o3);

    // ---- written FIELD BY FIELD ----------------------------------------
    //
    // What a packed struct becomes after synthesis, and the shape the drift
    // experiment actually exercises. Two auxiliaries between `wide' and the
    // port.
    logic [7:0] staged;
    always_ff @(posedge clk) begin
        staged[3:0] <= wide[3:0];
        staged[7:4] <= wide[7:4];
    end
    leaf_nr u_lo(.clk(clk), .a(staged[3:0]), .o(o1));

    // ---- written from a SLICE ------------------------------------------
    //
    // One auxiliary. The narrower failure of the same kind: the register is
    // written whole, but from an expression rather than a bare name.
    logic [3:0] plain;
    always_ff @(posedge clk) plain <= wide[3:0];
    leaf_nr u_plain(.clk(clk), .a(plain), .o(o2));

    // ---- written WHOLE, read as a slice --------------------------------
    //
    // The control, and the only shape the previous corpus covered. It must
    // keep working: a fix that traded this case for the others would be no
    // better than what it replaced.
    logic [7:0] whole_q;
    always_ff @(posedge clk) whole_q <= wide;
    leaf_nr u_slice(.clk(clk), .a(whole_q[3:0]), .o(o3));

    // No `disable iff (rst)': these children have no reset port, so the abort
    // condition would fail to carry and mask the observation under test with
    // a DISABLE-IFF-INCOMPATIBLE on `rst'.
    p_shapes: assert property (@(posedge clk) wide != 8'hFF);

endmodule
