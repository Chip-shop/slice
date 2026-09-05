// A LOCAL PROPERTY THAT READS INSIDE A SUB-INSTANCE -- SPEC-broadcast D5.
//
// The boundary states a property about `u_mid.u_inner.q', a signal two
// levels down. It arrives WHOLE at `u_mid' -- `u_mid' contains that signal,
// so the sentence is true of `u_mid' and provable of it alone -- and it
// arrives whole at `u_inner' too, where the signal is the module's own
// output and the sentence names it plainly.
//
// The entry at `u_mid' is the interesting one and the one a reader
// challenges: `mid_spec.sv' contains
//
//     p_inside: assert property (@(posedge clk) always !u_inner.q);
//
// which names a signal `mid' does not declare. That is deliberate. The
// property is a step on the OWNERSHIP PATH -- `u_mid' is a place where the
// boundary's sentence still holds whole, on the way down to the module that
// owns the signal -- and rewriting it into `mid''s ports would be a
// different sentence, while dropping it would lose the step. D5 requires the
// header to say so, in that many words, rather than leaving a reader to
// decide whether the tool leaked a name it should have rewritten.
//
// EVERY ANSWER HAND-COMPUTED BEFORE THE TOOL WAS RUN:
//
//   p_inside @ u_mid            FULL, Tier-1, and mid_spec.sv carries the
//                               ownership-path sentence in its header.
//   p_inside @ u_mid.u_inner    FULL, Tier-1, and inner_spec.sv does NOT --
//                               there the signal is the module's own `q'.

module inner(input logic clk, input logic d, output logic q);
  always_ff @(posedge clk) q <= (!d);
endmodule

module mid(input logic clk, input logic d, output logic q);
  inner u_inner(.clk(clk), .d(d), .q(q));
endmodule

module ownership_path_unit(input logic clk, input logic d, output logic q);
  mid u_mid(.clk(clk), .d(d), .q(q));

  p_inside: assert property (@(posedge clk) !u_mid.u_inner.q);
endmodule
