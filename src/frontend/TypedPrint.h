#ifndef VEVAL_FRONTEND_TYPEDPRINT_H
#define VEVAL_FRONTEND_TYPEDPRINT_H

#include <util/expr.h>
#include <util/mp_arith.h>
#include <optional>

namespace veval {
namespace frontend {
struct StaticArrayElement {
    mp_integer internalIndex, declaredIndex, offset, size;
    bool increasing;
};
// Decode a constant, in-bounds unpacked-array element through its typed layout.
std::optional<StaticArrayElement> staticArrayElement(const exprt& expression);

// Make implicit bit-vector conversions visible to the existing SV printer.
// Resize using the operand's signing first, then change the interpretation.
exprt prepareTypedPrint(exprt expression);
}
}
#endif
