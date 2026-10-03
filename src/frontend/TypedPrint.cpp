#include "TypedPrint.h"

#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/mathematical_types.h>
#include <util/std_expr.h>
#include <verilog/verilog_expr.h>

namespace veval {
namespace frontend {
exprt prepareTypedPrint(exprt expression) {
    for (auto& operand : expression.operands())
        operand = prepareTypedPrint(std::move(operand));
    if (expression.id() != ID_typecast) return expression;
    auto operand = to_typecast_expr(expression).op();
    const auto& target = expression.type();
    if (!can_cast_type<bitvector_typet>(target) ||
        !can_cast_type<bitvector_typet>(operand.type())) return expression;
    const auto width = to_bitvector_type(target).get_width();
    const auto sourceWidth = to_bitvector_type(operand.type()).get_width();
    const bool sourceSigned = operand.type().id() == ID_signedbv;
    if (width != sourceWidth) {
        typet intermediate = sourceSigned
            ? static_cast<typet>(signedbv_typet{width})
            : static_cast<typet>(unsignedbv_typet{width});
        operand = verilog_explicit_size_cast_exprt{
            from_integer(width, integer_typet{}), operand, intermediate};
    }
    if ((target.id() == ID_signedbv) != sourceSigned)
        operand = verilog_explicit_signing_cast_exprt{operand, target};
    return operand;
}
}
}
