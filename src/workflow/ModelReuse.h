#pragma once
#include "ProvenAssumptions.h"
#include "RunJournal.h"

namespace veval::workflow {
bool circularGuarantee(const J &ledger, const std::string &attempt, const std::string &targetEntry);
class Reuse {
    Process &p;
    Journal &journal;
    Database &db;
    J runId, inventory;
    Input input;
    fs::path binary;
    J bindings;
    J freezeDecision(const J &, const J &);
    void importDecision(const fs::path &);
    J finish(const J &);
public:
    Reuse(Process &, Journal &, Database &, J runId, J inventory, Input, fs::path binary);
    // Registered rows are loaded before any Result can be adopted on resume.
    std::vector<J> restore();
    J prepare(const J &plainRow, const J &ledger);
};
}
