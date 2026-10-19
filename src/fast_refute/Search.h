#pragma once

#include "Model.h"
#include "SolverSession.h"

#include <functional>
#include <map>
#include <memory>
#include <ostream>
#include <string>
#include <vector>

namespace veval::fast_refute {

struct SearchOptions {
    unsigned depth = 20;
    Path seed;
    std::string strategy = "core";
    std::string solver = "z3";
    std::string activation = "scoped";
    std::string validationSession = "shared";
    std::string fullQuery = "incremental";
    bool eager = false;
    bool activeProjection = false;
    std::chrono::milliseconds queryTimeout{10000};
    std::function<bool()> cancelled;
    std::ostream* log = nullptr;
    std::ostream* dump = nullptr;
    std::ostream* validationDump = nullptr;
};
struct QueryEvent {
    std::string phase, status;
    unsigned frame = 0;
    std::size_t activeGroups = 0, loadedDefinitions = 0;
    double elapsedMs = 0;
};
using Trace = std::vector<std::map<std::string, std::string>>;
struct SearchResult {
    std::string verdict, reason, property, propertyInstance, activation, validationSession, fullQuery;
    unsigned depth = 0, cleanFrames = 0, lastFrame = 0, refinements = 0;
    std::size_t activeGroups = 0, totalGroups = 0, loadedDefinitions = 0, totalDefinitions = 0;
    std::size_t validationLoadedDefinitions = 0;
    bool cleanupConfirmed = false, witnessChecked = false;
    double elapsedMs = 0;
    std::vector<QueryEvent> queries;
    Trace trace;
    void writeJson(std::ostream& stream) const;
};

class Search {
public:
    Search(const Model& model, SearchOptions options);
    ~Search();
    SearchResult run();
private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

// Direct, fresh-session witness check: no partition guards, projection or
// refinement state. All visible signal values and the original failure are
// required together. Tests also replay via unmodified yosys-smtbmc.
void verifyWitness(const Model& model, const SearchOptions& options, const SearchResult& result);

} // namespace veval::fast_refute
