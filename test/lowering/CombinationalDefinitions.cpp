// Regression for Elizabeth Polgreen's y=x+1 example and scope/type boundaries.
#include "frontend/rtl/ElaboratedDesign.h"
#include "frontend/sva/PropertyMonitor.h"
#include "lowering/Symbolic/CombinationalDefinitions.h"
#include "lowering/Symbolic/PropertySubstitution.h"
#include "lowering/propagation/PropertyLowering.h"
#include "lowering/environment/CopyPortAssumptions.h"

#include <ebmc/transition_system.h>
#include <trans-word-level/next_symbol.h>
#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

namespace fs = std::filesystem;
using namespace veval;
using lowering::LoweringCoverage;

void require(bool ok, const std::string& message) {
    if (!ok) throw std::runtime_error(message);
    std::cout << "PASS " << message << '\n';
}

std::vector<lowering::PropertyLanding> run(const fs::path& directory,
                                          const std::string& name,
                                          const std::string& source,
                                          std::size_t threads = 1) {
    const auto file = directory / (name + ".sv");
    std::ofstream(file) << source;
    frontend::ElaborateOptions options;
    options.top = "spec";
    options.files = {file.string()};
    options.verbosity = 0;
    auto design = frontend::ElaboratedDesign::elaborate(options);
    auto set = sva::monitors(design.transitionSystem(), design.messageHandler());
    require(set.unsupported.empty(), name + ": source supported");
    auto aliases = lowering::signalAliases(design.transitionSystem());
    lowering::symbolic::CombinationalDefinitions definitions(design.transitionSystem(), aliases);
    return lowering::lowerProperties(set, lowering::connectionMap(design.transitionSystem()),
                                    aliases, {}, {}, nullptr, threads, &definitions);
}

const lowering::PropertyLanding& row(const std::vector<lowering::PropertyLanding>& rows,
                                    const std::string& property,
                                    const std::string& instance = "spec.u_dut.u_c") {
    for (const auto& r : rows)
        if (r.property == "spec." + property && r.instance == instance) return r;
    throw std::runtime_error("missing landing " + property + " at " + instance);
}

void full(const lowering::PropertyLanding& r, const std::string& name) {
    require(r.result == LoweringCoverage::Full && r.certified && r.roundTrips &&
            r.roundTripsOneHop && r.rebasePrintable, name + ": full, checked landing");
}

int main(int argc, char** argv) {
    try {
        if (argc != 2) return 2;
        const fs::path directory = fs::path(argv[1]) / "combinational-definitions";
        fs::create_directories(directory);
        const std::string arithmetic = R"(
module c(input [3:0] a, output [3:0] o);
  assign o = a + 4'd1;
endmodule
module m(input [3:0] x, output [3:0] y, output [3:0] o);
  assign y = x + 4'd1;
  c u_c(.a(x), .o(o));
endmodule
module spec(input [3:0] x, output [3:0] y, output [3:0] o);
  m u_dut(.x(x), .y(y), .o(o));
  p: assert property (y == o);
  expected: assert property ((x + 4'd1) == o);
endmodule
)";
        auto serial = run(directory, "arithmetic", arithmetic);
        const auto& actual = row(serial, "p");
        full(actual, "arithmetic");
        require(bool(actual.expandedDefinitions), "arithmetic: definition recorded");
        require(lowering::symbolic::sameMonitor(actual.monitor, row(serial, "expected").monitor),
                "arithmetic: same monitor as independently written expression");
        auto damaged = actual;
        damaged.monitor.errorSignal = false_exprt{};
        require(!lowering::roundTripsToTop(actual.source, {&damaged}),
                "tampered lowered monitor rejected");
        auto parallel = run(directory, "parallel", arithmetic, 4);
        require(lowering::symbolic::sameMonitor(row(parallel,"p").monitor, actual.monitor),
                "serial and parallel produce the same obligation");
        auto badSource = arithmetic;
        badSource.replace(badSource.find("a + 4'd1"), std::string("a + 4'd1").size(), "a + 4'd2");
        const auto bad = run(directory, "bad_child", badSource);
        full(row(bad, "p"), "bad child");
        require(lowering::symbolic::sameMonitor(row(bad,"p").monitor, actual.monitor),
                "changing child implementation does not change the requirement");

        const auto chain = run(directory, "multi_hop", R"(
module c(input [3:0] a, output [3:0] o); assign o=a+4'd1; endmodule
module n(input [3:0] x, output [3:0] o); c u_c(x,o); endmodule
module m(input [3:0] x, output [3:0] y, output [3:0] o);
  wire [3:0] twice = x << 1;
  assign y = twice + 4'd1;
  n u_n(twice,o);
endmodule
module spec(input [3:0] x, output [3:0] y,o);
  m u_dut(x,y,o); p: assert property (y==o);
endmodule
)");
        full(row(chain,"p","spec.u_dut.u_n.u_c"), "multi-hop definitions");

        const auto truncated = run(directory, "truncation", R"(
module c(input [7:0] a, output [3:0] o); assign o=a+8'd1; endmodule
module m(input [7:0] x, output [3:0] y,o);
  assign y=x+8'd1; c u_c(x,o);
endmodule
module spec(input [7:0] x, output [3:0] y,o);
  m u_dut(x,y,o); p: assert property(y==o);
  expected: assert property(4'(x+8'd1)==o);
endmodule
)");
        full(row(truncated,"p"), "width truncation");
        require(lowering::symbolic::sameMonitor(row(truncated,"p").monitor, row(truncated,"expected").monitor),
                "truncation matches explicit four-bit reference");

        const auto conditional = run(directory, "conditional", R"(
module c(input [7:0] a,b, input sel, output reg [3:0] o);
  wire [7:0] sum=a+b;
  always_comb begin o=4'd0; if(sel) o[1:0]=sum[1:0]; end
endmodule
module m(input [7:0] x,z, input sel, output reg [3:0] y, output [3:0] o);
  wire [7:0] sum=x+z;
  always_comb begin y=4'd0; if(sel) y[1:0]=sum[1:0]; end
  c u_c(x,z,sel,o);
endmodule
module spec(input [7:0] x,z, input sel, output [3:0] y,o);
  m u_dut(x,z,sel,y,o); p: assert property(y==o);
endmodule
)");
        full(row(conditional,"p"), "Figure 3 conditional partial assignment");

        const auto shared = run(directory, "shared_inputs", R"(
module c(input [3:0] a,b, output [3:0] o); assign o=a+b; endmodule
module m(input [3:0] x, output [3:0] y); c u_c(x,x,y); endmodule
module spec(input [3:0] x, output [3:0] y);
  m u_dut(x,y); env: assume property(x<4'd8); p: assert property(y[0]==0);
endmodule
)");
        const auto& environment = row(shared, "env");
        const auto copies = lowering::copyPortAssumptions(environment);
        require(copies.size() == 1, "Figure 4: one additional range assumption");
        require(copies[0].landing.property == environment.property &&
                frontend::displayName(id2string(copies[0].to.get_identifier())) == "spec.u_dut.u_c.b",
                "both range assumptions retain the same source entry");
        require(lowering::roundTripsToTop(environment.source, {&copies[0].landing}),
                "second assumption independently returns to the source");
        require(lowering::copyPortAssumptions(row(shared, "p")).empty(),
                "assertions do not gain assumption copies");
        auto refusedCopy = environment;
        refusedCopy.isResetContract = true;
        require(lowering::copyPortAssumptions(refusedCopy).empty(), "reset contracts are not duplicated");
        refusedCopy = environment; refusedCopy.roundTrips = false;
        require(lowering::copyPortAssumptions(refusedCopy).empty(), "unverified bindings are not duplicated");
        for (const auto kind : {"different-net", "output", "width"}) {
            auto edge = std::make_shared<lowering::InstanceEdge>(*environment.edge);
            for (auto& binding : edge->bindings) if (binding.port == copies[0].to) {
                if (std::string(kind) == "different-net")
                    binding.parentExpr = symbol_exprt{"Verilog::spec.other", binding.parentExpr.type()};
                else if (std::string(kind) == "output") binding.isOutput = true;
                else binding.port.type() = unsignedbv_typet{3};
            }
            refusedCopy = environment; refusedCopy.edge = edge;
            require(lowering::copyPortAssumptions(refusedCopy).empty(),
                    std::string("assumption copy rejects ") + kind);
        }

        for (const auto& [name, assignment] : std::vector<std::pair<std::string,std::string>>{
                 {"register", "always @(posedge clk) y <= x+4'd1;"},
                 {"latch", "always @* if (sel) y = x+4'd1;"}}) {
            const auto rows = run(directory, name, R"(
module c(input [3:0] a, input clk,sel, output [3:0] o); assign o=a+4'd1; endmodule
module m(input [3:0] x, input clk,sel, output reg [3:0] y, output [3:0] o);
)" + assignment + R"(
  c u_c(x,clk,sel,o);
endmodule
module spec(input [3:0] x, input clk,sel, output [3:0] y,o);
  m u_dut(x,clk,sel,y,o); p: assert property (@(posedge clk) y==o);
endmodule
)");
            require(row(rows,"p").result != LoweringCoverage::Full,
                    name + ": no expansion across storage");
        }

        const auto inverse = run(directory, "no_inverse", R"(
module c(input [3:0] a, output [3:0] o); assign o=a-4'd1; endmodule
module m(input [3:0] x, output [3:0] o); c u_c(x+4'd1,o); endmodule
module spec(input [3:0] x, output [3:0] o);
  m u_dut(x,o); p: assert property(x==o);
endmodule
)");
        require(row(inverse,"p").result != LoweringCoverage::Full,
                "computed input is not inverted");

        const auto sibling = run(directory, "sibling", R"(
module other(input [3:0] x, output [3:0] y); assign y=x+4'd1; endmodule
module c(input [3:0] a, output [3:0] o); assign o=a+4'd1; endmodule
module m(input [3:0] x, output [3:0] y,o);
  other sibling(x,y); c u_c(x,o);
endmodule
module spec(input [3:0] x, output [3:0] y,o);
  m u_dut(x,y,o); p: assert property(y==o);
endmodule
)");
        require(row(sibling,"p").result != LoweringCoverage::Full,
                "sibling implementation is not imported into the child");

        const unsignedbv_typet bits{4};
        const symbol_exprt y{"y",bits}, x{"x",bits};
        const auto one = from_integer(1,bits);
        const plus_exprt sum{x,one};
        auto monitor = sva::emptyMonitor();
        monitor.init = true_exprt{};
        monitor.trans = equal_exprt{next_symbol_exprt{y},y};
        monitor.errorSignal = equal_exprt{y,one};
        monitor.livenessSignal = false_exprt{};
        const auto replaced = lowering::symbolic::substituteAtoms(monitor, {{y.get_identifier(),sum}});
        require(replaced.trans == equal_exprt{plus_exprt{next_symbol_exprt{x},one},sum},
                "next-frame arithmetic uses next-frame inputs");

        // Controlled IR negatives: no frontend simplification can erase the
        // cycle or the distinct drivers before the definition index sees them.
        transition_systemt synthetic;
        symbolt top{"Verilog::spec",typet{ID_module},"verilog"};
        synthetic.symbol_table.add(top);
        synthetic.main_symbol = synthetic.symbol_table.lookup(top.name);
        const symbol_exprt a{"Verilog::spec.x",bits},
            b{"Verilog::spec.y",bits}, c{"Verilog::spec.z",bits};
        for (const auto& signal : {a,b,c}) {
            symbolt symbol{signal.get_identifier(),bits,"verilog"};
            synthetic.symbol_table.add(symbol);
        }
        const std::map<irep_idt,irep_idt> noAliases;
        auto available = [&](const symbol_exprt& symbol) { return symbol == a; };
        synthetic.trans_expr.invar() = and_exprt{
            equal_exprt{b,plus_exprt{c,one}}, equal_exprt{c,plus_exprt{b,one}}};
        lowering::symbolic::CombinationalDefinitions cyclic{synthetic,noAliases};
        require(cyclic.expand({b},"spec.child",available).empty(), "cyclic definitions refused");
        synthetic.trans_expr.invar() = and_exprt{
            equal_exprt{b,plus_exprt{a,one}}, equal_exprt{b,plus_exprt{a,from_integer(2,bits)}}};
        lowering::symbolic::CombinationalDefinitions ambiguous{synthetic,noAliases};
        require(ambiguous.expand({b},"spec.child",available).empty(), "conflicting drivers refused");

        and_exprt repeated{exprt::operandst{}};
        symbol_exprt previous = a;
        for (unsigned i = 0; i < 20; ++i) {
            symbol_exprt current{"Verilog::spec.t" + std::to_string(i),bits};
            synthetic.symbol_table.add(symbolt{current.get_identifier(),bits,"verilog"});
            repeated.add_to_operands(equal_exprt{current,plus_exprt{previous,previous}});
            previous = current;
        }
        synthetic.trans_expr.invar() = repeated;
        lowering::symbolic::CombinationalDefinitions growing{synthetic,noAliases};
        require(growing.expand({previous},"spec.child",available).empty(),
                "shared expression expansion is bounded before printing");

        struct_typet fields;
        fields.set(ID_packed, true);
        fields.components().push_back(struct_typet::componentt{"hi", bits});
        fields.components().push_back(struct_typet::componentt{"lo", bits});
        const symbol_exprt aggregate{"Verilog::spec.fields", fields};
        synthetic.symbol_table.add(symbolt{aggregate.get_identifier(), fields, "verilog"});
        const member_exprt hi{aggregate, "hi", bits}, lo{aggregate, "lo", bits};
        synthetic.trans_expr.invar() = and_exprt{
            equal_exprt{hi, plus_exprt{a, one}}, equal_exprt{b, hi}};
        lowering::symbolic::CombinationalDefinitions fieldMap{synthetic, noAliases};
        const auto fieldExpansion = fieldMap.expand({b}, "spec.child", available);
        require(fieldExpansion.size() == 1 && fieldExpansion.at(b.get_identifier()) == plus_exprt{a, one},
                "packed member expression keeps its declared bit width");
        synthetic.symbol_table.get_writeable_ref(aggregate.get_identifier()).is_state_var = true;
        lowering::symbolic::CombinationalDefinitions stateField{synthetic, noAliases};
        require(stateField.expand({b}, "spec.child", available).empty(), "registered packed field is not expanded");
        synthetic.symbol_table.get_writeable_ref(aggregate.get_identifier()).is_state_var = false;
        synthetic.trans_expr.invar() = and_exprt{
            equal_exprt{hi, plus_exprt{lo, one}}, equal_exprt{lo, plus_exprt{hi, one}}, equal_exprt{b, hi}};
        lowering::symbolic::CombinationalDefinitions fieldCycle{synthetic, noAliases};
        require(fieldCycle.expand({b}, "spec.child", available).empty(), "cyclic packed fields are refused");
        synthetic.trans_expr.invar() = and_exprt{
            equal_exprt{hi, plus_exprt{a, one}}, equal_exprt{hi, plus_exprt{a, from_integer(2, bits)}}, equal_exprt{b, hi}};
        lowering::symbolic::CombinationalDefinitions fieldConflict{synthetic, noAliases};
        require(fieldConflict.expand({b}, "spec.child", available).empty(), "conflicting packed field drivers are refused");
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n'; return 1;
    } catch (const std::string& error) {
        std::cerr << error << '\n'; return 1;
    }
}
