// T-payload payload stability -- shape copied from isa_instr_stable.
// While VALID and not yet accepted, the payload must not change. Uses
// $stable, so this corpus also pins the grammar's handling of
// sampled-value functions. Prior art: AMBA AXI-Stream.
module pl_consumer(input clk, input [7:0] d, output logic o);
    always_ff @(posedge clk) o <= |d;
endmodule
module class_payload(input clk, input v, input rdy, input [7:0] payload,
                     output logic o);
    pl_consumer u_cons(.clk(clk), .d(payload), .o(o));
    // expected: u_cons blocked -- payload is bound in whole, but the
    // property also names v and rdy, which do not reach u_cons.
    //
    // Also pins one grammar fact: `$stable' IS ACCEPTED -- the property
    // converts to a monitor normally, with no refusal at conversion time.
    // The payload-stability kind is therefore expressible.
    p_payload: assert property (@(posedge clk)
        v && !rdy |=> $stable(payload));
endmodule
