#pragma once
#include "Journal.h"
#include "qualify/Database.h"
namespace veval::check {
void publishReport(Process &, Journal &, Database &, const J &inventory, const J &index,
                   const J &ledger, const J &replay, const std::string &runStatus);
}
