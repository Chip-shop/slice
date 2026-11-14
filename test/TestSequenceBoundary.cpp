// The expressions are read unchanged from the existing sequence crosscheck
// corpus and the upstream pending-within regression; no RTL is generated here.
#include "frontend/rtl/ElaboratedDesign.h"
#include <ebmc/ebmc_properties.h>
#include <trans-word-level/sequence.h>
#include <algorithm>
#include <iostream>
#include <stdexcept>

namespace {
unsigned checks = 0;
void check(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
    ++checks;
}

const exprt* within(const exprt& expression) {
    if (expression.id() == ID_sva_sequence_within) return &expression;
    for (const auto& operand : expression.operands())
        if (const auto* found = within(operand)) return found;
    return nullptr;
}

exprt sequence(const std::string& file, const std::string& top,
               const std::string& label) {
    veval::frontend::ElaborateOptions options;
    options.files = {file};
    options.top = top;
    options.verbosity = 0;
    auto design = veval::frontend::ElaboratedDesign::elaborate(options);
    const auto properties = ebmc_propertiest::from_transition_system(
        design.transitionSystem(), design.messageHandler());
    for (const auto& property : properties.properties) {
        const auto name = veval::frontend::displayName(id2string(property.identifier));
        if (name == top + "." + label) {
            const auto* expression = within(property.normalized_expr);
            check(expression != nullptr, "the sourced property must contain within");
            return *expression;
        }
    }
    throw std::runtime_error("missing sourced property " + label);
}

bool pending(const sequence_matchest& matches) {
    return std::any_of(matches.begin(), matches.end(),
                       [](const auto& match) { return match.is_pending(); });
}

// Independent finite-word oracle for the unchanged bad_within corpus:
// (never ##1 one) within (one ##1 one ##1 one). Enumerate all completions
// of its two Boolean atoms across the three-sample outer window. The
// observed prefix has never=0 and one=1, as driven by that corpus.
bool extendable(unsigned samples) {
    const auto prefix = (1U << samples) - 1;
    for (unsigned never = 0; never < 8; ++never)
        for (unsigned one = 0; one < 8; ++one) {
            if ((never & prefix) || (one & prefix) != prefix) continue;
            const bool outer = one == 7;
            const bool innerAt0 = (never & 1) && (one & 2);
            const bool innerAt1 = (never & 2) && (one & 4);
            if (outer && (innerAt0 || innerAt1)) return true;
        }
    return false;
}
} // namespace

int main(int argc, char** argv) {
    try {
        if (argc != 3)
            throw std::runtime_error("expected sequence_ops.sv and pending_within1.sv");
        check(extendable(1), "the t=0 prefix still has a matching continuation");
        check(!extendable(2), "the t=1 prefix has no matching continuation");
        check(!extendable(3), "the completed t=2 window also fails");
        for (const auto& label : {"ok_within", "bad_within"}) {
            const auto expression = sequence(argv[1], "top", label);
            for (unsigned frames : {1U, 2U}) {
                const auto matches = instantiate_sequence(expression, 0, frames);
                check(pending(matches), "an unfinished containing window remains pending");
            }
            for (unsigned frames : {3U, 4U, 7U}) {
                const auto matches = instantiate_sequence(expression, 0, frames);
                check(!matches.empty(), "the closed window must have concrete conditions");
                check(!pending(matches),
                      "an inner match beyond the bound cannot reopen a closed outer window");
                check(std::all_of(matches.begin(), matches.end(), [](const auto& match) {
                    return match.end_time() == 2;
                }), "contained matches end at the containing window's end");
            }
        }
        const auto expression = sequence(argv[2], "m", "a1");
        for (unsigned frames : {1U, 2U, 3U, 11U})
            check(pending(instantiate_sequence(expression, 0, frames)),
                  "a genuinely pending RHS must survive (upstream issue 1763)");
        std::cout << "PASS: " << checks << " sourced sequence-boundary checks\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
