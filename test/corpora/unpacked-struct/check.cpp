#include "Vassignment_probe.h"
#include <cstdint>
#include <cstdio>

int main() {
  Vassignment_probe dut;
  uint32_t state = 0x10203040;
  for (unsigned i = 0; i < 10000; ++i) {
    auto next = [&]() {
      state ^= state << 13; state ^= state >> 17; state ^= state << 5;
      return state;
    };
    dut.opcode = next() & 63;
    dut.rs1 = next() & 31; dut.rs2 = next() & 31;
    dut.rstride = next() & 31; dut.rd = next() & 31;
    dut.imm = next() & 0x3fffff;
    dut.funct1 = next() & 15; dut.instruction_type = next() & 7;
    dut.eval();
    if (!dut.correct || dut.observed != dut.expected) {
      std::fprintf(stderr, "Field mismatch at vector %u\n", i);
      return 1;
    }
  }
  std::puts("PASS: 10000 named unpacked-struct assignment vectors");
}
