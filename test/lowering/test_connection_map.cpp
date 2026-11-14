// Spec tests for sigma. The properties under test are the ones transport
// depends on: that every port of every instance is found, that direction is
// recovered the right way round, and that a binding is classified by how much
// of the parent's side the child actually sees.
//
// The designs are written inline rather than kept as fixtures, so that what a
// case is testing is readable next to its assertions.

#include <cassert>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include <util/arith_tools.h>
#include <util/bitvector_expr.h>
#include <util/bitvector_types.h>
#include <util/namespace.h>
#include <verilog/verilog_lowering.h>
#include <util/simplify_expr.h>
#include <util/symbol_table.h>
#include <util/std_expr.h>

#include "../../src/frontend/rtl/ElaboratedDesign.h"
#include "../../src/lowering/connectivity/ConnectionMap.h"

using veval::frontend::ElaborateOptions;
using veval::frontend::ElaboratedDesign;
using veval::lowering::BindingKind;
using veval::lowering::InstanceEdge;
using veval::lowering::PortBinding;

namespace {

int failures = 0;

void check(bool condition, const std::string& what) {
    if (condition) {
        std::cout << "ok  " << what << "\n";
    } else {
        std::cout << "FAIL " << what << "\n";
        ++failures;
    }
}

std::string writeTemp(const std::string& name, const std::string& text) {
    auto path = std::string("/tmp/veval_test_") + name + ".sv";
    std::ofstream out(path);
    out << text;
    return path;
}

std::vector<InstanceEdge> sigmaOf(const std::string& name,
                                  const std::string& source,
                                  const std::string& top) {
    ElaborateOptions options;
    options.files.push_back(writeTemp(name, source));
    options.top = top;
    options.verbosity = 0;
    auto design = ElaboratedDesign::elaborate(options);
    return veval::lowering::connectionMap(design.transitionSystem());
}

const PortBinding* findBinding(const InstanceEdge& edge,
                               const std::string& portSuffix) {
    for (const auto& binding : edge.bindings) {
        auto id = veval::frontend::displayName(
            id2string(binding.port.get_identifier()));
        if (id.size() >= portSuffix.size() &&
            id.compare(id.size() - portSuffix.size(), portSuffix.size(),
                       portSuffix) == 0)
            return &binding;
    }
    return nullptr;
}

// Two instances of one module, chained. Everything is a bare wire, so every
// binding transports whole.
void testWholeBindings() {
    auto edges = sigmaOf("whole", R"(
        module child(input clk, input logic v_i, output logic v_o);
          always_ff @(posedge clk) v_o <= v_i;
        endmodule

        module parent(input clk, input logic go, output logic done);
          logic mid;
          child u_c0(.clk(clk), .v_i(go),  .v_o(mid));
          child u_c1(.clk(clk), .v_i(mid), .v_o(done));
        endmodule
      )",
                         "parent");

    check(edges.size() == 2, "two instances found, root excluded");
    if (edges.size() != 2) return;

    check(edges[0].module == "child" && edges[1].module == "child",
          "instances report the module the designer wrote, not the copy");

    for (const auto& edge : edges) {
        check(edge.bindings.size() == 3, edge.instance + " has three ports");
        for (const auto& binding : edge.bindings)
            check(binding.kind == BindingKind::Whole,
                  edge.instance + " bindings are whole");
    }

    // Direction is what the child sees, not what the equality happens to
    // print: v_o drives the parent, v_i is driven by it.
    const auto* out = findBinding(edges[0], ".v_o");
    const auto* in = findBinding(edges[0], ".v_i");
    check(out != nullptr && out->isOutput, "v_o is recovered as an output");
    check(in != nullptr && !in->isOutput, "v_i is recovered as an input");
}

// A port bound to a slice, a concatenation, a constant and an expression --
// one of each class, so a misclassification cannot hide behind another.
void testBindingKinds() {
    auto edges = sigmaOf("kinds", R"(
        module child(input logic [3:0] a, input logic [7:0] b,
                     input logic c, input logic d);
          logic unused;
          always_comb unused = a[0] & b[0] & c & d;
        endmodule

        module parent(input logic [7:0] w, input logic x, input logic y);
          child u(.a(w[3:0]), .b({w[3:0], w[7:4]}), .c(1'b0), .d(x & y));
        endmodule
      )",
                         "parent");

    check(edges.size() == 1, "one instance found");
    if (edges.empty()) return;

    const auto& edge = edges.front();

    struct Case {
        const char* port;
        BindingKind kind;
        const char* what;
    };
    const Case cases[] = {
        {".a", BindingKind::Partial, "a slice is partial"},
        {".b", BindingKind::Partial, "a concatenation of slices is partial"},
        {".c", BindingKind::Constant, "a literal is constant"},
        {".d", BindingKind::Computed, "an expression is computed"},
    };

    for (const auto& c : cases) {
        const auto* binding = findBinding(edge, c.port);
        check(binding != nullptr && binding->kind == c.kind, c.what);
    }
    std::ostringstream json;
    veval::lowering::writeJson(edges, json);
    check(json.str().find("\"kind\": \"computed\", \"parent_expr\": \"\"") != std::string::npos,
          "sigma retains computed row with empty expression text");
    check(json.str().find("\"kind\": \"constant\", \"parent_expr\": \"\"") == std::string::npos,
          "sigma still prints constant expressions");
    check(json.str().find("\"kind\": \"partial\", \"parent_expr\": \"\"") == std::string::npos,
          "sigma still prints partial expressions");
    check(json.str().find("\"parent_symbols\": [\"parent.x\", \"parent.y\"]") != std::string::npos,
          "computed binding retains its source symbols");
}

// The parent-side symbols of a binding are what a transport substitutes, so
// a concatenation has to report all of them and none of the child's own.
void testParentSymbols() {
    auto edges = sigmaOf("symbols", R"(
        module child(input logic [7:0] a);
          logic unused;
          always_comb unused = a[0];
        endmodule

        module parent(input logic [3:0] p, input logic [3:0] q);
          child u(.a({p, q}));
        endmodule
      )",
                         "parent");

    if (edges.empty()) {
        check(false, "one instance found");
        return;
    }

    const auto* binding = findBinding(edges.front(), ".a");
    if (binding == nullptr) {
        check(false, "the concatenated port is found");
        return;
    }

    auto symbols = binding->parentSymbols();
    check(symbols.size() == 2,
          "both parent signals of a concatenation are reported");
    for (const auto& symbol : symbols) {
        auto id = veval::frontend::displayName(id2string(symbol.get_identifier()));
        check(id.find(".u.") == std::string::npos,
              "no signal from inside the instance leaks into " + id);
    }
}

// A module with no instances has no edges -- and must not report itself.
void testLeafModule() {
    auto edges = sigmaOf("leaf", R"(
        module leaf(input clk, input logic a, output logic b);
          always_ff @(posedge clk) b <= a;
        endmodule
      )",
                         "leaf");

    check(edges.empty(), "a leaf module has no edges");
}

// Original packed indices must lower to physical bit positions. Independent
// known value 8'hA6 has bit2=1 and bits[4:2]=001 for every declaration below.
void testPackedDirections() {
    for (bool ascending : {false, true}) for (int low : {0, 8, -5}) {
        const int high = low + 7;
        const auto range = ascending ? std::to_string(low) + ":" + std::to_string(high)
                                     : std::to_string(high) + ":" + std::to_string(low);
        const int bit = ascending ? high - 2 : low + 2;
        const int msb = ascending ? high - 4 : low + 4;
        const int lsb = ascending ? high - 2 : low + 2;
        const int plus = ascending ? high - 4 : low + 2;
        const int minus = ascending ? high - 2 : low + 4;
        const auto text = "module sink(input b,input[2:0] p,x,y); endmodule\n"
            "module top(input[" + range + "] v); sink u(.b(v[" + std::to_string(bit) +
            "]),.p(v[" + std::to_string(msb) + ":" + std::to_string(lsb) +
            "]),.x(v[" + std::to_string(plus) + " +:3]),.y(v[" +
            std::to_string(minus) + " -:3])); endmodule";
        const auto edges = sigmaOf("packed_direction", text, "top");
        for (const auto& name : {".b", ".p", ".x", ".y"}) {
            const auto* binding = edges.empty() ? nullptr : findBinding(edges[0], name);
            symbol_tablet symbols;
            namespacet ns(symbols);
            exprt expression = binding ? binding->parentExpr : nil_exprt{};
            std::cout << "raw packed " << range << " " << name << "\n"
                      << expression.pretty() << "\n";
            expression = verilog_lowering(expression);
            const auto substitute = [&](auto&& self, exprt& value) -> void {
                if (value.id() == ID_symbol) {
                    value = from_integer(0xA6, value.type());
                    return;
                }
                for (auto& operand : value.operands()) self(self, operand);
            };
            substitute(substitute, expression);
            expression = simplify_expr(expression, ns);
            const auto value = expression.type().id() == ID_bool
                ? std::optional<mp_integer>{expression.is_true() ? 1 : 0}
                : numeric_cast<mp_integer>(expression);
            check(value == mp_integer{1},
                  "packed " + range + " " + name +
                  " Verilog-lowered A6 gives " + (std::string(name) == ".b" ? "1'b1" : "3'b001"));
        }
        const auto illegal = ascending ? std::to_string(high - 2) + ":" + std::to_string(high - 4)
                                       : std::to_string(low + 2) + ":" + std::to_string(low + 4);
        bool rejected = false;
        try {
            sigmaOf("packed_illegal", "module top(input[" + range +
                    "] v,output[2:0] o); assign o=v[" + illegal + "]; endmodule", "top");
        } catch (const std::runtime_error&) { rejected = true; }
        check(rejected, "packed " + range + " reversed part-select rejected");
    }
}

void testFilteredSharedExpressions() {
    const symbol_exprt inside{"Verilog::top.child.internal", bool_typet{}};
    const symbol_exprt outside{"Verilog::top.outside", bool_typet{}};
    const symbol_exprt neighbor{"Verilog::top.child1.input", bool_typet{}};
    exprt shared = inside;
    for (unsigned i = 0; i < 30; ++i) shared = and_exprt{shared, shared};
    PortBinding binding{
        symbol_exprt{"Verilog::top.child.port", bool_typet{}},
        and_exprt{exprt::operandst{outside, shared, neighbor, outside}},
        false, BindingKind::Computed};
    check(binding.parentSymbols() == std::vector<symbol_exprt>{outside, neighbor, outside},
          "shared internal DAG is filtered without changing occurrence order or multiplicity");
    const and_exprt repeated{outside, neighbor};
    binding.parentExpr = and_exprt{repeated, repeated};
    check(binding.parentSymbols() == std::vector<symbol_exprt>{outside, neighbor, outside, neighbor},
          "a shared subtree with external names contributes on every occurrence");
    check(binding.parentSymbolNames() == std::vector<irep_idt>{outside.get_identifier(), neighbor.get_identifier()},
          "set-valued parent names preserve first occurrence and instance-prefix boundaries");
    exprt broad = binding.parentExpr;
    for (unsigned i = 0; i < 30; ++i) broad = and_exprt{broad, broad};
    binding.parentExpr = broad;
    check(binding.parentSymbolNames() == std::vector<irep_idt>{outside.get_identifier(), neighbor.get_identifier()},
          "computed dependency names traverse shared nonempty DAG nodes once");
}

}  // namespace

int main() {
    testWholeBindings();
    testBindingKinds();
    testParentSymbols();
    testFilteredSharedExpressions();
    testLeafModule();
    testPackedDirections();

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
