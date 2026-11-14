// Does the don't-care rewrite change what it must, and nothing else?
//
// The rewrite exists because a synthesis don't-care is not a zero, and our
// frontend was reading it as one. It is text over a machine-written netlist,
// which makes it cheap and makes it easy to get subtly wrong -- the first
// version inserted its declarations after the `module' line, which lands
// inside a multi-line port list and produced a netlist that would not parse.
// Every case below is one of those ways to be wrong.

#include <exception>
#include <iostream>
#include <sstream>
#include <string>

#include "../../src/frontend/input/ReplaceDontCareConstants.h"

namespace {

int failures = 0;

void check(bool condition, const std::string& what) {
    std::cout << (condition ? "ok  " : "FAIL ") << what << "\n";
    if (!condition) failures++;
}

std::string rewrite(const std::string& source,
                    veval::frontend::FreeDontCareResult* result = nullptr) {
    std::istringstream in(source);
    std::ostringstream out;
    auto counted = veval::frontend::freeDontCares(in, out);
    if (result) *result = counted;
    return out.str();
}

bool contains(const std::string& haystack, const std::string& needle) {
    return haystack.find(needle) != std::string::npos;
}

// The declarations must land after the header, and a Yosys header is as many
// lines as its port list needs.
void testMultiLineHeader() {
    auto out = rewrite(
        "module m(a,\n"
        "  b,\n"
        "  c);\n"
        "  input a;\n"
        "  assign c = a ? 1'hx : b;\n"
        "endmodule\n");

    auto declaration = out.find("wire veval_dc_0;");
    auto headerEnd = out.find("c);");
    auto firstUse = out.find("assign c =");

    check(declaration != std::string::npos, "a wire is declared");
    check(declaration > headerEnd,
          "the declaration is after the header, not inside the port list");
    check(declaration < firstUse,
          "and before the use, which strict Verilog requires");
}

// One wire per bit, so the bits of a wide don't-care may differ; and one per
// occurrence, so two don't-cares may differ from each other.
void testFreshPerBitAndPerOccurrence() {
    veval::frontend::FreeDontCareResult counted;
    auto out = rewrite(
        "module m(o, p);\n"
        "  output [3:0] o;\n"
        "  assign o = 4'hx;\n"
        "  assign p = 1'hx;\n"
        "endmodule\n",
        &counted);

    check(counted.literals == 2, "both literals rewritten");
    check(counted.wires == 5, "four wires for the nibble, one for the bit");
    check(contains(out, "{veval_dc_0, veval_dc_1, veval_dc_2, veval_dc_3}"),
          "the wide one becomes a concatenation, most significant first");
    check(contains(out, "assign p = veval_dc_4;"),
          "and the second occurrence gets its own wire, not a shared one");
}

// A literal mixing defined digits with don't-cares keeps every defined bit
// and frees every don't-care bit. Yosys writes {4'h0, 4'bxxxx} as `8'h0x';
// leaving it alone read the x nibble as zero. Fully defined constants are
// untouched.
void testMixedLiteralsKeepDefinedBits() {
    veval::frontend::FreeDontCareResult counted;
    auto out = rewrite(
        "module m(o);\n"
        "  assign o = 4'b1x0x;\n"
        "  assign p = 4'h0;\n"
        "  assign q = 32'd12345;\n"
        "  assign r = 8'h0x;\n"
        "  assign s = 3'sbx;\n"
        "  assign t = 4'bx1;\n"
        "endmodule\n",
        &counted);

    check(counted.literals == 4, "the four literals holding a don't-care rewritten");
    check(counted.wires == 2 + 4 + 3 + 3, "one wire per don't-care bit only");
    check(contains(out, "{1'b1, veval_dc_0, 1'b0, veval_dc_1}"),
          "defined bits of a binary literal keep their values");
    check(contains(out, "{1'b0, 1'b0, 1'b0, 1'b0, veval_dc_2, veval_dc_3, veval_dc_4, veval_dc_5}"),
          "the defined nibble of 8'h0x stays zero, the x nibble is free");
    check(contains(out, "$signed({veval_dc_6, veval_dc_7, veval_dc_8})"),
          "a signed don't-care stays signed");
    check(contains(out, "{veval_dc_9, veval_dc_10, veval_dc_11, 1'b1}"),
          "an x leftmost digit pads with x, not 0");
    check(contains(out, "4'h0") && contains(out, "32'd12345"),
          "ordinary constants survive verbatim");
}

// An unsized don't-care takes its width from the context a line rewrite
// cannot see: it is refused, never left to be read as zero.
void testUnsizedDontCareRefused() {
    bool threw = false;
    try {
        rewrite("module m(o);\n  assign o = 'x;\nendmodule\n");
    } catch (const std::exception&) {
        threw = true;
    }
    check(threw, "an unsized don't-care is refused");
}

// An identifier may end in digits, and `x' is a perfectly good signal name.
// Neither is a literal.
void testIdentifiersAreNotLiterals() {
    veval::frontend::FreeDontCareResult counted;
    auto out = rewrite(
        "module m(o);\n"
        "  assign o = x;\n"
        "  assign p = sig12;\n"
        "  assign q = \\esc$name12 ;\n"
        "endmodule\n",
        &counted);

    check(counted.literals == 0, "no identifier mistaken for a literal");
    check(contains(out, "assign o = x;"), "a signal called x is untouched");
}

// Text outside any module -- Yosys's banner comment -- passes through.
void testPreamblePreserved() {
    auto out = rewrite(
        "/* Generated by Yosys */\n"
        "module m(o);\n"
        "  assign o = 1'hx;\n"
        "endmodule\n");
    check(contains(out, "/* Generated by Yosys */"), "the preamble survives");
}

// Several modules in one file each get their own declaration block, and a
// module with no don't-care gets none.
void testPerModuleBlocks() {
    veval::frontend::FreeDontCareResult counted;
    auto out = rewrite(
        "module a(o);\n"
        "  assign o = 1'hx;\n"
        "endmodule\n"
        "module b(o);\n"
        "  assign o = 1'b0;\n"
        "endmodule\n"
        "module c(o);\n"
        "  assign o = 2'hx;\n"
        "endmodule\n",
        &counted);

    check(counted.modules == 2, "only the two modules that needed wires got any");
    check(counted.literals == 2 && counted.wires == 3,
          "one bit in the first, two in the third");
}

}  // namespace

int main() {
    testMultiLineHeader();
    testFreshPerBitAndPerOccurrence();
    testMixedLiteralsKeepDefinedBits();
    testUnsizedDontCareRefused();
    testIdentifiersAreNotLiterals();
    testPreamblePreserved();
    testPerModuleBlocks();

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
