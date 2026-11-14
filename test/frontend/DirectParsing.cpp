#include "frontend/rtl/ElaboratedDesign.h"
#include <ebmc/transition_system.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    const auto directory = std::filesystem::path(argv[1]) / ("direct-parser-" + std::to_string(getpid()));
    std::filesystem::create_directories(directory);
    const auto file = directory / "source.sv";
    const std::string source = R"(// Comments, quoted punctuation and escaped names are parser input too.
module leaf(input clk, input [7:0] x, output reg [7:0] y);
/* A
   multiline comment. */
function automatic [7:0] twice(input [7:0] a); twice=a+a; endfunction
wire [7:0] \escaped.name = twice(x);
always @(posedge clk) y <= \escaped.name ;
endmodule
module sample(input clk, input [7:0] x, output [7:0] y);
leaf child(clk,x,y);
p: assert property (@(posedge clk) x==0 |=> y==0);
endmodule
)";
    veval::frontend::ElaborateOptions options;
    options.top = "sample"; options.files = {file.string()}; options.verbosity = 0;
    auto inlineComment = source;
    inlineComment.replace(inlineComment.find("twice(x)"), 8, "tw/*inline*/ice(x)");
    const std::vector<std::string> variants{
        source,
        source + "// A final comment without newline",
        inlineComment,
        source + "// A backtick ` stays in a comment\n"
    };
    for (const auto &variant : variants) for (const bool crlf : {false, true}) {
        std::string body;
        for (char c : variant) { if (crlf && c == '\n') body += '\r'; body += c; }
        { std::ofstream out(file, std::ios::binary); out << body; }
        const auto direct = veval::frontend::ElaboratedDesign::elaborate(options);
        // A backtick inside a trailing comment selects the preprocessor path,
        // without changing any declaration, expression or source position.
        { std::ofstream out(file, std::ios::binary); out << body << "\n// ` force preprocessing\n"; }
        const auto normal = veval::frontend::ElaboratedDesign::elaborate(options);
        if (direct.transitionSystem().trans_expr != normal.transitionSystem().trans_expr ||
            !(direct.transitionSystem().symbol_table == normal.transitionSystem().symbol_table))
            throw std::runtime_error("direct parser differs from preprocessing, including source locations");
    }
    for (const auto &invalid : {"/* unterminated", "// slash \\\ninvalid source\n"}) {
        { std::ofstream out(file); out << source << invalid; }
        bool rejected = false;
        try { veval::frontend::ElaboratedDesign::elaborate(options); }
        catch (const std::runtime_error &) { rejected = true; }
        if (!rejected) throw std::runtime_error("invalid comment boundary accepted");
    }
    std::filesystem::remove_all(directory);
    std::cout << "direct/preprocessed complete symbols and transition systems agree (LF/CRLF)\n";
}
