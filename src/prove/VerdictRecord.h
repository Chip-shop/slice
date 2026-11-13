#pragma once
// Import/export proof annotations without running a solver. Existing records
// remain readable; current verification is performed by the SBY runtime.
#include "../transport/ModuleSpec.h"
#include <iosfwd>
#include <map>
#include <string>

namespace veval::prove {
using VerdictMap = std::map<std::string, transport::ProofLine>;
void writeVerdicts(const VerdictMap&, std::ostream&);
VerdictMap readVerdicts(std::istream&, const std::string& sourcePath = {});
}
