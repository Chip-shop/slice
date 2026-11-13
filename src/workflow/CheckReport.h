#pragma once
#include "RunJournal.h"
#include "result_validation/LoweringDatabase.h"
namespace veval::workflow {
void publishReport(Process &, Journal &, Database &, const J &inventory, const J &index,
                   const J &ledger, const J &replay, const std::string &runStatus);
}
