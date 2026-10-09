#ifndef VEVAL_PROVE_SBYENGINEINTERNAL_H
#define VEVAL_PROVE_SBYENGINEINTERNAL_H
#include "SbyAdapterProcess.h"
#include "SbyEngine.h"
#include <iosfwd>
namespace veval::prove::detail {
void recordAdapterFailure(const AdapterResult& answer, bool livenessCandidate,
                          transport::ProofLine& line,
                          SbyStats::Outcomes& total,
                          SbyStats::Outcomes* wholeDesign,
                          std::ostream& progress);
}
#endif
