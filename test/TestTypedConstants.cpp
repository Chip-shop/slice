// Printer regression: PLENA's 32-bit address adds {10'h000, imm[21:0]}.
// The control also covers the 48/56-bit zero extensions in Coral MAC specs.
// These are expression tests, not additional benchmark requirements.
#include "frontend/rtl/ElaboratedDesign.h"
#include "util/verilog/ExpressionPrinter.h"
#include <ebmc/transition_system.h>
#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/namespace.h>
#include <util/std_expr.h>
#include <util/symbol_table.h>
#include <verilog/expr2verilog.h>
#include <verilog/verilog_expr.h>
#include <util/mathematical_types.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

using namespace veval;
static void need(bool ok, const std::string& message) {
    if (!ok) throw std::runtime_error(message);
}
static mp_integer number(const exprt& expression) {
    return numeric_cast_v<mp_integer>(to_constant_expr(expression));
}

int main(int argc, char** argv) {
    try {
        need(argc == 2, "usage: test_typed_constants OUTPUT");
        const std::filesystem::path directory(argv[1]);
        std::filesystem::create_directories(directory);
        const auto path = directory / "constants.sv";
        symbol_tablet symbols;
        namespacet ns(symbols);
        std::vector<exprt> expected;
        std::ofstream output(path);
        output << "module typed_constants;\n";
        for (unsigned width : {1u, 7u, 8u, 10u, 16u, 31u, 32u, 33u, 48u, 56u, 64u}) {
            for (bool isSigned : {false, true}) {
                const typet type = isSigned ? static_cast<typet>(signedbv_typet(width))
                                            : static_cast<typet>(unsignedbv_typet(width));
                for (int value : {0, 1, 127, 128, 255, 256, -1, -128, -257}) {
                    auto original = from_integer(value, type);
                    output << "localparam c" << expected.size() << " = "
                           << expr2verilog(frontend::prepareTypedPrint(original), ns) << ";\n";
                    expected.push_back(original);
                }
            }
        }
        // Size casts and sized constants must stay inside unary negation.
        // Check the parsed value, width and signing, including double minus.
        for (bool isSigned : {false, true}) {
            const typet type = isSigned ? static_cast<typet>(signedbv_typet(32))
                                        : static_cast<typet>(unsignedbv_typet(32));
            for (int value : {0, 1, 63, -64, -1}) {
                for (bool cast : {false, true}) {
                    exprt operand = from_integer(value, type);
                    if (cast)
                        operand = verilog_explicit_size_cast_exprt{
                            from_integer(32, integer_typet{}), operand, type};
                    for (bool twice : {false, true}) {
                        exprt expression = unary_minus_exprt{operand};
                        if (twice) expression = unary_minus_exprt{expression};
                        const auto text = expr2verilog(frontend::prepareTypedPrint(expression), ns);
                        need(text.rfind(twice ? "-(-(32'" : "-(32'", 0) == 0,
                             "unary sized operand is not bracketed: " + text);
                        output << "localparam c" << expected.size() << " = " << text << ";\n";
                        expected.push_back(from_integer(twice ? value : -value, type));
                    }
                }
            }
        }
        // Overflow is intentional: the correct 32-bit result wraps to zero.
        const auto zero = expr2verilog(frontend::prepareTypedPrint(
            from_integer(0, unsignedbv_typet(10))), ns);
        output << "localparam original_address = 32'hffffffff + {10'h000, 22'd1};\n"
               << "localparam printed_address = 32'hffffffff + {" << zero << ", 22'd1};\n"
               << "localparam wrong_address = 32'hffffffff + {32'd0, 22'd1};\n"
               << "endmodule\n";
        output.close();
        need(bool(output), "could not write constant test source");
        frontend::ElaborateOptions options;
        options.files = {path.string()}; options.top = "typed_constants";
        auto design = frontend::ElaboratedDesign::elaborate(options);
        const auto& table = design.transitionSystem().symbol_table;
        auto parameter = [&](const std::string& name) -> const symbolt& {
            return table.lookup_ref("Verilog::$root.typed_constants." + name);
        };
        for (std::size_t i = 0; i < expected.size(); ++i) {
            const auto& actual = parameter("c" + std::to_string(i));
            const auto& type = expected[i].type();
            need(actual.type.id() == type.id(), "constant signing changed: c" + std::to_string(i));
            need(to_bitvector_type(actual.type).get_width() == to_bitvector_type(type).get_width(),
                 "constant width changed: c" + std::to_string(i));
            need(number(actual.value) == number(expected[i]),
                 "constant value changed: c" + std::to_string(i));
        }
        need(number(parameter("original_address").value) == 0,
             "original address must wrap at 32 bits");
        need(number(parameter("printed_address").value) == 0,
             "printed address does not wrap at 32 bits");
        need(number(parameter("wrong_address").value) == mp_integer("4294967296"),
             "wrong-width control must retain the overflow bit");
        std::cout << expected.size() << " constant width/sign/value round trips; "
                  << "PLENA overflow and wrong-width control: PASS\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
