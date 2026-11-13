#pragma once
#include "WorkflowSupport.h"
#include "result_validation/ProvenGuarantee.h"
#include "result_validation/GeneratedProperty.h"

namespace veval::workflow {
int reuseFrontend(int argc, char **argv);
// Bindings are emitted by the original-top typed frontend, not inferred from
// printed expressions. Each identifier is substituted exactly once.
std::string renameGuarantee(const std::string &, const J &edge);
J buildGuarantee(const J &result, const fs::path &resultPath, const J &sourceJob,
                 const J &targetJob, const fs::path &targetJobPath,
                 const Product &targetProduct, const J &edge, const J &supportTier);
std::string guaranteeBlock(const J &, const std::string &label);
std::string guaranteeVariant(const std::string &original, const std::vector<J> &records);
fs::path productPath(const J &job);
}
