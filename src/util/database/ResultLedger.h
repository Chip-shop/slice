#pragma once
#include "ProofDependencies.h"

namespace veval::result_validation {
struct LedgerContext {
    std::string arm, role, scope, root;
    fs::path log;
    std::string failure;
};
// Pure serialization of completed qualification. Refusals and dependency
// propagation must finish before this function is called. Repeated rendering
// cannot change eligibility, including on timeout/error paths.
J makeLedger(const std::vector<Node> &, const LedgerContext &);
} // namespace veval::result_validation
