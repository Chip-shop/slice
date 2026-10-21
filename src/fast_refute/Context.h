#pragma once

#include "Model.h"
#include "SolverSession.h"

namespace veval::fast_refute {

Path contextPath(const std::string& text);

// Positive-conjunct relaxation of one elaborated task, independent of the
// algorithm used to discharge it. Only the four top aggregate predicates
// change; property definitions, state sorts and metadata stay byte-for-byte.
struct ContextObligation {
    std::string smt;
    std::string property;
    Path propertyPath;
    std::size_t activeGroups = 0, totalGroups = 0;
    unsigned relationChecks = 0;
};
ContextObligation checkedContext(const std::string& original, const Path& scope,
                                 SolverOptions options);

// Internal SBY executable adapter; called only inside the task's cgroup.
int contextSmtbmcMain(int argc, char** argv);

} // namespace veval::fast_refute
