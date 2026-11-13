#pragma once
#include "WorkflowSupport.h"
#include "result_validation/LoweringDatabase.h"

namespace veval::workflow {
// Generation depends on the complete source set, not the requested checks.
std::string loweringKey(const Input &, const J &inventory, const J &effective);
fs::path ensureLowering(Process &, const Input &, const J &inventory, const J &effective,
                        const fs::path &binary, const fs::path &bundle);
// The existing one-shot driver retains its qualification/replay contracts.
void restoreLowering(const fs::path &bundle, const fs::path &transport, const J &inventory);
int lowerMain(int argc, char **argv);
}
