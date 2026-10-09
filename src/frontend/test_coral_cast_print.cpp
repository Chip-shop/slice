// Shape provenance: frozen Coral local-first Job premise
// symeval__rvvcore_lsu_writeback_ports_disjoint__field__fe3ff80e:
// !1'(uop_lsu_valid_lsu2rvv[0:0]) || !1'(uop_lsu_valid_lsu2rvv[1:1]).
// See SPEC-coral-cast-printing.md and its original.v evidence. Field lowering
// supplies an unsigned one-bit extractbits; Boolean coercion is extractbit.
#include <iostream>
#include <string>
#include <vector>

#include <util/bitvector_expr.h>
#include <util/bitvector_types.h>
#include <util/namespace.h>
#include <util/std_expr.h>
#include <util/symbol_table.h>
#include <verilog/expr2verilog.h>

int main(int argc, char **argv)
{
  const bool emit = argc == 2 && std::string(argv[1]) == "--emit-verilog";
  if(argc != 1 && !emit)
    return 2;
  std::vector<std::string> expressions;
  symbol_tablet symbols;
  namespacet ns(symbols);
  symbol_exprt valid("uop_lsu_valid_lsu2rvv", unsignedbv_typet(2));
  for(std::size_t lane = 0; lane != 2; ++lane)
  {
    extractbits_exprt field(valid, lane, unsignedbv_typet(1));
    not_exprt expression(extractbit_exprt(field, std::size_t{0}));
    const auto printed = expr2verilog(expression, ns);
    const auto expected = "!(1'(uop_lsu_valid_lsu2rvv[" +
                          std::to_string(lane) + ':' +
                          std::to_string(lane) + "]))";
    expressions.push_back(printed);
    if(!emit)
      std::cout << expression.pretty() << '\n' << printed << '\n';
    if(printed != expected)
    {
      std::cerr << "Expected " << expected << '\n';
      return 1;
    }
  }
  // The direct identifier-select path is a different grammar production.
  const auto direct = expr2verilog(
    not_exprt(extractbit_exprt(valid, std::size_t{0})), ns);
  if(direct != "!uop_lsu_valid_lsu2rvv[0]")
    return 1;
  if(emit)
    std::cout << "module coral_cast_unit(input [1:0] uop_lsu_valid_lsu2rvv);\n"
              << "always @* assert ((" << expressions[0] << " || " << expressions[1]
              << ") == !(uop_lsu_valid_lsu2rvv[0] && uop_lsu_valid_lsu2rvv[1]));\n"
              << "endmodule\n";
  return 0;
}
