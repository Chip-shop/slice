#pragma once

#include "transport/SymbolicEval.h"
#include "prove/VerdictRecord.h"

namespace veval::cli {
using SymEvalRecordIndex = std::map<std::string, const symbolic::Record*>;
SymEvalRecordIndex symEvalRecordIndex(const std::vector<symbolic::Record>&);
void attachSymEvalProvenance(const std::vector<transport::Transport>&,
                             prove::VerdictMap&, const std::vector<symbolic::Record>&);
void attachSymEvalProvenance(const transport::Transport&, transport::ProofLine&,
                             const SymEvalRecordIndex&);
} // namespace veval::cli
