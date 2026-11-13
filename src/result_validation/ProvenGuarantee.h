#pragma once
#include "LoweringDatabase.h"

namespace veval::result_validation {
bool hasGuarantee(const J &result);
std::vector<std::string> premiseIdentities(const J &);
J designIdentities(const J &job);
std::string guaranteeId(J record);
const J &guaranteeSupport(const J &record);
// Read and bind a content-addressed record to the actual compiled premise.
// Support eligibility is resolved in the current proof graph, never trusted
// from the tier saved by the builder.
J guaranteeRecord(Database &, Files &, const J &premise,
                  const std::string &entry, const std::string &instance);
}
