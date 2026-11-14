// Product prelude cleanup: stripTrailingComments must give exactly the result
// of the regex it replaced, and must not recurse on long comment blocks.
// Pure text test, no hardware corpus or solver.
#include "../src/util/yosys/verification/SbyHarness.h"
#include <iostream>
#include <regex>
#include <stdexcept>
#include <string>
#include <vector>

static void require(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
}
static std::string viaRegex(const std::string& text) {
    static const std::regex trailing(R"((\n\s*//[^\n]*)+\s*$)");
    return std::regex_replace(text, trailing, "\n");
}
int main() {
    using veval::verification::stripTrailingComments;
    const std::vector<std::string> lines = {
        "", " ", "\t", "\r", "// note", "  // indented", "//", " /", "wire a;",
        "assign b = c; // trailing", "x//y", "/ /"};
    // Every text of up to five such lines, with and without a final newline.
    size_t checked = 0;
    std::vector<size_t> pick;
    for (size_t count = 0; count <= 5; ++count) {
        pick.assign(count, 0);
        while (true) {
            std::string text;
            for (size_t i = 0; i < count; ++i) text += (i ? "\n" : "") + lines[pick[i]];
            for (const auto& candidate : {text, text + "\n"}) {
                require(stripTrailingComments(candidate) == viaRegex(candidate),
                        "differs from the regex on: [" + candidate + "]");
                ++checked;
            }
            size_t i = 0;
            while (i < count && ++pick[i] == lines.size()) pick[i++] = 0;
            if (i == count) break;
        }
    }
    require(stripTrailingComments("module m;\n// a\n\n  // b\n") == "module m;\n",
            "comment tail not removed");
    require(stripTrailingComments("// only\n// lines") == "// only\n",
            "first line must stay");
    require(stripTrailingComments("module m;\n\n \n") == "module m;\n\n \n",
            "blank tail without a comment must stay");
    // A long comment block, as in the PLENA products that crashed the regex.
    std::string longTail = "module m(\n);\nwire a;";
    for (int i = 0; i < 200000; ++i) longTail += "\n    // observation: {}";
    longTail += "\n";
    require(stripTrailingComments(longTail) == "module m(\n);\nwire a;\n",
            "long comment block not removed");
    std::cout << "sby prelude: " << checked << " texts match the regex\n";
    return 0;
}
