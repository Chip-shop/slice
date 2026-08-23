// =============================================================================
// Demo validity: constraints on the 32-bit ISA instruction
//
// Returns 1 iff the instruction is well-formed:
//   - opcode is one of {ADD=1, SUB=2, AND=3, OR=4}
//   - dst register is non-zero (register 0 is hardwired to 0, no writes)
// =============================================================================

function automatic logic demo_validity(input logic [31:0] isa);
    logic valid;

    valid = ((isa[3:0] == 4'h1) ||
             (isa[3:0] == 4'h2) ||
             (isa[3:0] == 4'h3) ||
             (isa[3:0] == 4'h4)) &&
            (isa[7:4] != 4'h0);

    return valid;
endfunction
