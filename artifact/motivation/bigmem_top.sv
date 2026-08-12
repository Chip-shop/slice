// bigmem_top.sv -- one-line wrapper used only by the depth-0 arms of the
// motivation-example ladder (artifact/motivation/run_ladder.sh).
//
// Why it exists: veval's prove pass declines the whole-design instance by
// POLICY, and that policy keys on structure -- the elaboration top having
// exactly one child (prove::wholeDesignInstance).  This wrapper adds one
// hierarchy level above the UNTOUCHED rvvcore_spec, so the chip instance
// (`u_dut') sits at depth 2 of the elaboration and its landing is attempted
// with the full premise set the tool's own transport delivers.  No spec,
// product, or design file is modified; all rvvcore_spec ports are left
// unconnected, and an undriven input is a free input -- exactly what those
// ports are when rvvcore_spec is the elaboration top itself.
//
// Verbatim copy of the wrapper used in the recorded 2026-08-12 runs.
module bigmem_top;
  rvvcore_spec u_spec();
endmodule
