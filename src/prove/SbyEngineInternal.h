#ifndef VEVAL_PROVE_SBYENGINEINTERNAL_H
#define VEVAL_PROVE_SBYENGINEINTERNAL_H
#include "SbyAdapterProcess.h"
#include "SbyEngine.h"
#include <iosfwd>
namespace veval::prove::detail {
void recordAdapterFailure(const AdapterResult& answer, bool livenessCandidate,
                          transport::ProofLine& line, SbyStats& stats,
                          bool wholeDesign,
                          std::ostream& progress);
void tallyOutcome(SbyStats& stats, bool wholeDesign,
                  std::size_t SbyStats::Outcomes::*outcome);
}
#endif
