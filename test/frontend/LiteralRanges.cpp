#include <verilog/verilog_typecheck_expr.h>
#include <util/arith_tools.h>
#include <util/symbol_table.h>
#include <iostream>
#include <stdexcept>

class Checker : public verilog_typecheck_exprt {
public:
    Checker(const namespacet &ns, message_handlert &handler)
        : verilog_typecheck_exprt(verilog_standardt::SV2023, false, ns, handler) {}
    void typecheck() override {}
};

int main() {
    try {
        symbol_tablet table;
        namespacet ns(table);
        null_message_handlert handler;
        Checker checker(ns, handler);
        const std::pair<const char *, const char *> cases[] = {
            {"0", "0"}, {"31", "31"}, {"1_023", "1023"},
            {"8'hff", "255"}, {"8'shff", "-1"}, {"4'b1001", "9"},
            {"4'sb1001", "-7"}, {"32'd2147483648", "2147483648"},
            {"32'shffffffff", "-1"}, {"64'hffffffffffffffff", "18446744073709551615"},
            {"128'h10000000000000000", "18446744073709551616"}
        };
        for (unsigned round = 0; round != 3; ++round) {
            for (const auto &[literal, expected] : cases) {
                constant_exprt expr{literal, typet{ID_nil}};
                expr.add_source_location().set_line(round + 10);
                const auto actual = checker.convert_integer_constant_expression(expr);
                if (integer2string(actual) != expected)
                    throw std::runtime_error(std::string("wrong literal: ") + literal);
            }
            // Evict entries; cache history must never affect signedness/value.
            for (unsigned i = 10000; i < 10700; ++i)
                if (checker.convert_integer_constant_expression(
                      constant_exprt{std::to_string(i), typet{ID_nil}}) != i)
                    throw std::runtime_error("cache collision changed value");
        }
        for (unsigned line : {81u, 93u}) {
            bool rejected = false;
            constant_exprt unknown{"4'bx001", typet{ID_nil}};
            unknown.add_source_location().set_line(line);
            try { checker.convert_integer_constant_expression(unknown); }
            catch (const typecheckt::errort &error) {
                rejected = true;
                if (error.source_location().get_line() != std::to_string(line))
                    throw std::runtime_error("cached error lost source location");
            }
            if (!rejected) throw std::runtime_error("unknown bit became an integer");
        }
        // Already typed constants with the same encoded value keep their type.
        if (checker.convert_integer_constant_expression(constant_exprt{"FF", unsignedbv_typet{8}}) != 255 ||
            checker.convert_integer_constant_expression(constant_exprt{"FF", signedbv_typet{8}}) != -1)
            throw std::runtime_error("typed constant reused an untyped result");
        std::cout << "literal signedness, widths, collisions, types and error locations passed\n";
        return 0;
    } catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
      catch (const typecheckt::errort &e) { std::cerr << e.what() << '\n'; return 1; }
}
