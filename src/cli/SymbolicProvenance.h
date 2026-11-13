#pragma once

#include "lowering/LogicPropagation.h"
#include "artifacts/SavedVerdicts.h"

namespace veval::cli {
using SymEvalRecordIndex = std::map<std::string, const symbolic::Record*>;
SymEvalRecordIndex symEvalRecordIndex(const std::vector<symbolic::Record>&);
void attachSymEvalProvenance(const std::vector<lowering::PropertyLanding>&,
                             artifacts::VerdictMap&, const std::vector<symbolic::Record>&);
void attachSymEvalProvenance(const lowering::PropertyLanding&, lowering::ProofLine&,
                             const SymEvalRecordIndex&);
} // namespace veval::cli
