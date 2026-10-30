#include "TypedPrint.h"

#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/mathematical_types.h>
#include <util/std_expr.h>
#include <verilog/verilog_expr.h>
#include <verilog/verilog_types.h>
#include <util/simplify_expr.h>
#include <util/symbol_table.h>
#include <util/namespace.h>

namespace veval {
namespace frontend {
std::optional<StaticArrayElement> staticArrayElement(const exprt& expression) {
    if (expression.id() != ID_index || expression.operands().size() != 2 ||
        expression.operands()[0].type().id() != ID_array) return {};
    const auto& array = to_verilog_array_type(expression.operands()[0].type());
    if (!array.is_unpacked()) return {};
    // Only constant expressions are admitted. Symbolic selectors stay refused.
    const auto hasSymbol = [](const exprt& e, const auto& self) -> bool {
        if (e.id() == ID_symbol) return true;
        for (const auto& op : e.operands()) if (self(op, self)) return true;
        return false;
    };
    if (hasSymbol(expression.operands()[1], hasSymbol)) return {};
    symbol_tablet empty;
    namespacet ns(empty);
    const auto folded = simplify_expr(expression.operands()[1], ns);
    auto index = numeric_cast<mp_integer>(folded);
    if (!index || *index < 0 || *index >= array.size_int()) return {};
    StaticArrayElement result{*index, 0, array.offset(), array.size_int(), array.increasing()};
    // Compute in unbounded integers: size 8 cannot fit a three-bit index type.
    result.declaredIndex = result.increasing ? result.offset + *index
        : result.offset + result.size - 1 - *index;
    return result;
}

exprt prepareTypedPrint(exprt expression) {
    // Decode before cast rendering introduces printer-only explicit casts.
    const auto element = staticArrayElement(expression);
    // A variable index into an unpacked array declared descending or with an
    // offset: the lowered index is zero-based, the printed select is read
    // against the declared range. `md[i]' over md[3:0] printed as
    // `md[2'b00 + 2'b00 - 2'b01 - i]', another element.
    std::optional<exprt> declaredIndex;
    if (!element && expression.id() == ID_index && expression.operands().size() == 2 &&
        expression.operands()[0].type().id() == ID_array) {
        const auto& array = to_verilog_array_type(expression.operands()[0].type());
        // [0:N-1] (and `[N]') already reads zero-based; leave it as it was.
        if (array.is_unpacked() && (array.offset() != 0 || !array.increasing())) {
            // The lowered index wraps at its own width (`2'b00 - 2'b01 - i');
            // a size cast keeps that before it meets the integer arithmetic.
            exprt lowered = expression.operands()[1];
            if (can_cast_type<bitvector_typet>(lowered.type()))
                lowered = verilog_explicit_size_cast_exprt{
                    from_integer(to_bitvector_type(lowered.type()).get_width(), integer_typet{}),
                    lowered, unsignedbv_typet{to_bitvector_type(lowered.type()).get_width()}};
            const mp_integer offset = array.offset();
            const mp_integer last = offset + array.size_int() - 1;
            declaredIndex = array.increasing()
                ? static_cast<exprt>(plus_exprt{from_integer(offset, integer_typet{}), lowered})
                : static_cast<exprt>(minus_exprt{from_integer(last, integer_typet{}), lowered});
        }
    }
    for (auto& operand : expression.operands())
        operand = prepareTypedPrint(std::move(operand));
    if (element) {
        return verilog_bit_select_exprt{expression.operands()[0],
            from_integer(element->declaredIndex, integer_typet{}), expression.type()};
    }
    if (declaredIndex) {
        return verilog_bit_select_exprt{expression.operands()[0],
            prepareTypedPrint(*declaredIndex), expression.type()};
    }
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
