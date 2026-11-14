#pragma once
#include "WorkflowSupport.h"
#include "util/database/LoweringDatabase.h"
#include <ostream>
namespace veval::workflow {
J reuseCommandCosts(const J &commands);
J reuseProperty(Database &, const std::string &entry, const std::string &mode, const J &costs, std::ostream &);
J reuseSummary(Database &, const std::string &mode, std::ostream &);
}
