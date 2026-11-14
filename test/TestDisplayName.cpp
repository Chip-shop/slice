#include "frontend/rtl/ElaboratedDesign.h"
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

// Independent legacy oracle: its exact deletion/pass order is the contract.
static std::string oldDisplay(std::string value) {
    for (const std::string prefix : {"Verilog::$root.", "Verilog::", "VHDL::", "SMV::"})
        for (auto pos = value.find(prefix); pos != std::string::npos; pos = value.find(prefix, pos))
            value.erase(pos, prefix.size());
    return value;
}

int main() {
    std::size_t checks = 0;
    auto compare = [&](const std::string& text) {
        if (oldDisplay(text) != veval::frontend::displayName(text))
            throw std::runtime_error("displayName differs from the legacy byte sequence");
        ++checks;
    };
    const std::vector<std::string> pieces{
        "", "Verilog::$root.", "Verilog::", "VHDL::", "SMV::", "Veri", "log::",
        "VHD", "L::", "SM", "V::", "::", "$root.", "x + ", std::string("\0", 1), "λ"};
    for (const auto& a : pieces)
        for (const auto& b : pieces)
            for (const auto& c : pieces) compare(a + b + c);
    // Removing a prefix can create a match to its left. The old pass did not
    // revisit that position; a stack/replace-until-stable algorithm would.
    compare("VeriVerilog::log::x");
    compare("VHDVerilog::$root.L::x SMVHDL::V::y");
    std::mt19937 random(1111);
    for (unsigned i = 0; i < 5000; ++i) {
        std::string value;
        for (unsigned j = 0, n = random() % 80; j < n; ++j)
            value += pieces[random() % pieces.size()];
        compare(value);
    }
    std::string longTerm;
    for (unsigned i = 0; i < 10000; ++i)
        longTerm += "Verilog::$root.x + VHDL::y + SMV::z + ";
    compare(longTerm);
    std::cout << checks << " display-name byte comparisons passed\n";
}
