module leaf_c(input clk, input p, output logic o);
    always_ff @(posedge clk) o <= p;
endmodule

module computed_unit(input clk, input a, input b, output logic o1, output logic o2);
    // The parent COMPUTES what it drives: from inside the child there is no
    // way to recover `a'. This is the textbook COMPUTED-COMB case.
    leaf_c u_comp(.clk(clk), .p(a & b), .o(o1));
    // control: a whole binding, must carry
    leaf_c u_whole(.clk(clk), .p(a), .o(o2));
    p_a: assert property (@(posedge clk) a != 1'b1);
endmodule
