// SHAPE PROVENANCE
// PLENA RTL commit 0cb63778: src/definitions/operation.svh INSTR_INFO and
// src/frontend/rtl/decoder.sv instruction capture. The field widths, order,
// unpacked struct, oversized register-index inputs, and named assignment
// pattern are retained. Other decoder behavior is omitted.
// Expected: a named assignment preserves every field independently; index
// fields truncate the leading bit. This is a frontend test, not a chip spec.
module assignment_probe(
    input wire [5:0] opcode,
    input wire [4:0] rs1, rs2, rstride, rd,
    input wire [21:0] imm,
    input wire [3:0] funct1,
    input wire [2:0] instruction_type,
    output wire correct,
    output wire [50:0] observed,
    output wire [50:0] expected
);
  typedef struct {
    logic [5:0] opcode;
    logic [3:0] rs1;
    logic [3:0] rs2;
    logic [3:0] rstride;
    logic [3:0] rd;
    logic [21:0] imm;
    logic [3:0] funct1;
    logic [2:0] instruction_type;
  } INSTR_INFO;
  INSTR_INFO value;
  INSTR_INFO field_written;
  INSTR_INFO constant_value;
  assign value = '{opcode: opcode, rs1: rs1, rs2: rs2, rstride: rstride,
                   rd: rd, imm: imm, funct1: funct1,
                   instruction_type: instruction_type};
  assign observed = {value.instruction_type, value.funct1, value.imm,
                     value.rd, value.rstride, value.rs2, value.rs1, value.opcode};
  assign expected = {instruction_type, funct1, imm, rd[3:0], rstride[3:0],
                     rs2[3:0], rs1[3:0], opcode};
  // Whole-structure constants and member lvalues must use the same layout.
  assign constant_value = '{opcode: 6'h21, rs1: 4'h3, rs2: 4'h5,
                           rstride: 4'h7, rd: 4'h9, imm: 22'h123456,
                           funct1: 4'hb, instruction_type: 3'h6};
  always_comb begin
    field_written = constant_value;
    field_written.opcode = opcode;
    field_written.rs1 = rs1;
    field_written.rs2 = rs2;
    field_written.rstride = rstride;
    field_written.rd = rd;
    field_written.imm = imm;
    field_written.funct1 = funct1;
    field_written.instruction_type = instruction_type;
  end
  assign correct = observed == expected &&
      {field_written.instruction_type, field_written.funct1,
       field_written.imm, field_written.rd, field_written.rstride,
       field_written.rs2, field_written.rs1, field_written.opcode} == expected &&
      constant_value.opcode == 6'h21 && constant_value.rs1 == 4'h3 &&
      constant_value.rs2 == 4'h5 && constant_value.rstride == 4'h7 &&
      constant_value.rd == 4'h9 && constant_value.imm == 22'h123456 &&
      constant_value.funct1 == 4'hb && constant_value.instruction_type == 3'h6;
endmodule
