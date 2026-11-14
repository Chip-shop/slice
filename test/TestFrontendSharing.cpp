#include "frontend/rtl/ElaboratedDesign.h"
#include "frontend/sva/ClockSampling.h"
#include <ebmc/transition_system.h>
#include <util/std_expr.h>
#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <verilog/verilog_lowering.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <unordered_set>
#include <algorithm>
#include <sys/resource.h>

namespace fs = std::filesystem;
static void need(bool ok, const char *what) {
    if (!ok) throw std::runtime_error(what);
}
static auto read(const fs::path &dir, const std::string &name, const std::string &body) {
    const auto path = dir / (name + ".sv");
    { std::ofstream out(path); out << body; need(bool(out), "write fixture"); }
    veval::frontend::ElaborateOptions options;
    options.files = {path.string()}; options.top = name; options.verbosity = 0;
    return veval::frontend::ElaboratedDesign::elaborate(options);
}
struct Counts { std::size_t conditionals=0, nondet=0; };
static Counts count(const exprt &root) {
    Counts result;
    std::unordered_set<const void *> seen;
    std::vector<const exprt *> todo{&root};
    while (!todo.empty()) {
        const auto *e=todo.back(); todo.pop_back();
        if (!seen.insert(&e->read()).second) continue;
        result.conditionals += e->id()==ID_if;
        result.nondet += e->id()==ID_nondet_symbol;
        for (const auto &child:e->operands()) todo.push_back(&child);
    }
    return result;
}
static exprt deepExpression() {
    exprt root = symbol_exprt{"retained", bool_typet{}};
    for (unsigned i = 0; i < 65536; ++i) {
        exprt node{ID_not, bool_typet{}};
        node.operands().push_back(std::move(root));
        root = std::move(node);
    }
    root.set("test_annotation", "retained");
    return root;
}
static void testDeepRelease(const fs::path& dir) {
    rlimit original;
    need(getrlimit(RLIMIT_STACK, &original) == 0, "read test stack limit");
    auto limited = original;
    limited.rlim_cur = std::min<rlim_t>(original.rlim_cur, 1024 * 1024);
    need(setrlimit(RLIMIT_STACK, &limited) == 0, "set bounded test stack");
    auto retained = deepExpression();
    const auto* identity = &retained.read();
    {
        auto design = read(dir, "cleanup_shared", "module cleanup_shared; endmodule\n");
        auto& system = design.transitionSystem();
        system.trans_expr.invar() = retained;
        symbolt symbol{"cleanup_shared.probe", bool_typet{}, ID_Verilog};
        symbol.value = retained;
        // Deep named children, not just operands, must use the same release
        // path. No pass inspects this synthetic teardown-only annotation.
        symbol.type.add("test_deep_annotation") = deepExpression();
        need(!system.symbol_table.add(symbol), "insert cleanup test symbol");
    }
    need(&retained.read() == identity && retained.read().ref_count == 1 &&
             retained.get("test_annotation") == "retained",
         "design destruction changed an externally shared expression");
    {
        auto design = read(dir, "cleanup_last", "module cleanup_last; endmodule\n");
        design.transitionSystem().trans_expr.invar() = std::move(retained);
    }
    need(setrlimit(RLIMIT_STACK, &original) == 0, "restore test stack limit");
    std::cout << "deep design release passed with a 1 MiB stack\n";
}
int main(int argc,char **argv) {
    need(argc==2,"test output directory required");
    fs::path dir=argv[1]; fs::create_directories(dir);
    testDeepRelease(dir);
    // Lowering an ordinary two-state leaf must preserve all annotations and
    // its shared representation; mutating the result must still detach it.
    for (exprt original : {exprt{from_integer(7, unsignedbv_typet{8})},
                          exprt{symbol_exprt{"probe", unsignedbv_typet{8}}}}) {
        original.add_source_location().set_file("sharing-source.sv");
        const auto saved = original;
        auto lowered = verilog_lowering(original);
        need(irep_full_eq{}(lowered, saved), "unchanged leaf lost typed metadata");
        need(&lowered.read() == &original.read(), "unchanged leaf was copied");
        lowered.set("#test-only", true);
        need(irep_full_eq{}(original, saved) && !original.get_bool("#test-only"),
             "editing lowered leaf changed its shared input");
    }
    auto self=read(dir,"self", "module self(output reg y); always @* y=y; endmodule\n");
    for (const auto& entry : self.transitionSystem().symbol_table.symbols)
        need(entry.second.type.id() != ID_module_source,
             "completed elaboration retained its parser-only module sources");
    need(count(self.transitionSystem().trans_expr).nondet==1,
         "a genuine self-reference must still become nondeterministic");
    std::ostringstream text; self.transitionSystem().output(text);
    need(text.str().find("self.y == nondet(self.y)")!=std::string::npos,
         "self-reference lost its identifier");
    auto collision=read(dir,"collision",
        "module collision(input [7:0] y_aux0,a, output reg [7:0] y);"
        "always @* y=a+y_aux0; endmodule\n");
    need(count(collision.transitionSystem().trans_expr).nondet==0,
         "a preexisting auxiliary-looking name became nondeterministic");
    bool foundInput=false,foundFresh=false;
    for (const auto &entry:collision.transitionSystem().symbol_table.symbols) {
        const auto &s=entry.second;
        if (s.base_name=="y_aux0") foundInput |= s.is_input && !s.is_auxiliary;
        if (s.is_auxiliary) foundFresh |= s.base_name!="y_aux0";
    }
    need(foundInput && foundFresh,"fresh name collided with an existing symbol");
    // Clock declarations must keep their word boundaries across adjacent
    // modules, comments and strings when locating candidates by keyword.
    for (const std::string event : {"always @(posedge clk)",
                                   "always_ff @ (\n posedge clk)"}) {
        auto clocks = read(dir, "clocks",
            "module worker(input clk,d,output reg q);\n" + event +
            " q<=d;\nendmodule\nmodule clocks(input clk,spare,d,output q);\n"
            "parameter TEXT=\"always @(posedge spare)\";\n"
            "// always @(posedge spare) ignored <= d;\n"
            "worker u(.clk(clk),.d(d),.q(q));\n"
            "good: assert property (@(posedge clk) q==d);\n"
            "bad: assert property (@(posedge spare) q==d);\nendmodule\n");
        veval::sva::SamplingCheck sampling(clocks.transitionSystem());
        unsigned checked = 0;
        for (const auto& entry : clocks.transitionSystem().symbol_table.symbols) {
            if (!entry.second.is_property) continue;
            const auto reason = sampling.refusal(entry.first, entry.second.value);
            if (entry.second.base_name == "good") {
                ++checked;
                need(reason.empty(), "the declared and aliased flop clock was rejected");
            } else if (entry.second.base_name == "bad") {
                ++checked;
                need(reason.find("which clocks no flop") != std::string::npos,
                     "a comment or string created a spurious flop clock");
            }
        }
        need(checked == 2, "both sampling fixtures must have been elaborated");
    }
    for (unsigned width:{16u,64u}) {
        std::ostringstream source;
        source << "module updates(input clk,rst,en,input [" << width-1
               << ":0] d,output [" << width-1 << ":0] q); reg [" << width-1
               << ":0] mem[0:1]; always @(posedge clk) begin\n";
        for (unsigned i=0;i<width;++i)
            source << "if(rst) mem[0][" << i << ":" << i
                   << "]<=1'b0; else if(en) mem[0][" << i << ":" << i
                   << "]<=d[" << i << "];\n";
        source << "end assign q=mem[0]; endmodule\n";
        auto design=read(dir,"updates",source.str());
        const auto counts=count(design.transitionSystem().trans_expr);
        need(counts.conditionals>0,"fixture did not construct conditional updates");
        need(counts.conditionals <= width*8,
             "shared array-update prefixes expanded into quadratic conditional nodes");
        need(counts.nondet==0,"clocked partial writes gained nondeterminism");
        std::cout << width << " bit updates: " << counts.conditionals
                  << " unique conditional nodes\n";
    }
    std::cout << "frontend sharing and self-reference checks passed\n";
}
