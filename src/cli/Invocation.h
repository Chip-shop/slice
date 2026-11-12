#pragma once

#include "Config.h"
#include "frontend/ElaboratedDesign.h"
#include "transport/Certificate.h"
#include <optional>
#include <set>

namespace veval::cli {

// CLI values and their provenance. Parsing does not change runtime policy.
struct Invocation {
    std::string command;
    // Every option spelled on the command line, so that one a command would
    // ignore can be refused rather than silently dropped.
    std::set<std::string> given;
    std::string program;
    veval::frontend::ElaborateOptions options;
    std::optional<std::size_t> sequentialHops;
    bool json = false;
    std::string engine;
    // Whether --engine was given at all. The bounded engine IS the empty
    // name, so "not chosen" and "chosen bounded" are otherwise the same
    // value, and transport --prove has to tell them apart.
    bool engineChosen = false;
    std::size_t bound = 10;
    bool skipMonolithic = false;
    bool entailment = false;
    bool showTrans = false;
    bool blind = false;
    // `--out': the tool's PRODUCT. For transport, a directory of per-module
    // specification files; for freex, the rewritten netlist. Everything else
    // any command prints is a log.
    std::string outPath;
    // Explicit local sampling port for transported verification products.
    std::string clockPort;
    // Products are checked with every clock event (SBY multiclock): sample on
    // the instance port the source clock reaches, and tie platform constants
    // and shared clocks in the product's own connections.
    bool multiclock = false;
    std::string productInstance;
    bool unifiedResultLayout = false;
    bool tier2Notes = false;
    bool symEval = false;
    std::string generationProfile;
    std::optional<std::size_t> generationThreads;
    std::size_t symEvalConeCap = 2000;
    double symEvalTimeoutSeconds = 60;
    bool symEvalCrosscheck = false;
    std::string symEvalConstraints;
    std::string explainProperty;
    // `--log': where transport writes its machine-readable record. The
    // experiment reads this; the tool's product never depends on it.
    std::string logDir;
    // SQLite already contains the records needed by native bundle consumers.
    // Keep the legacy JSON exports by default for existing reporting tools.
    std::string logFormat = "both";
    std::string freeXList;
    std::string taintList;
    std::string certificate;
    std::size_t certificateHops = veval::transport::defaultEvidenceHops;
    std::string jsonOut;
    double timeoutSeconds = 0;
    double memoryLimitGb = 0;
    // `--validate-premises': the pass that owes every planted assumption a
    // formal proof obligation in its justifying context. Independent of
    // `--prove' -- the obligations are about the transport and the premise
    // derivation, not about the campaign's verdicts -- and additive: it
    // writes premise_validation.json and nothing else.
    bool validatePremises = false;
    // transport --prove and its two valves. Separate from --timeout/--memory,
    // which belong to `evaluate': one command's budget is not the other's.
    bool prove = false;
    double proveTimeoutSeconds = 60;
    // Both valves are RULED (Leiqi, the proving round): 60 seconds and, since
    // the refinement round, 32 gigabytes per attempt -- raised from 8, where
    // the cap was firing on attempts a workstation could have finished and so
    // the budget rather than the module was deciding the table. The memory
    // valve defaults to a budget rather than to no cap all the same: an
    // uncapped attempt makes the verdict a property of whichever host it ran
    // on, which is not a verdict. `--prove-memory 0' still asks for no cap,
    // explicitly and on the record.
    double proveMemoryGb = 32;
    // The BMC scout, ruled in the same round: one bounded attempt after an
    // unknown, at this bound and this clock. `--scout-bound 0' turns it off.
    std::size_t scoutBound = 20;
    double scoutTimeoutSeconds = 30;
    // How many signals a counterexample trace writes per timeframe before it
    // says what it cut. A cap, not a budget: it exists so that a refutation
    // on a chip submodule leaves readable evidence rather than a megabyte of
    // every wire the engine kept, and it is on the command line because a
    // reader chasing one signal down a wide module should be able to raise it
    // without editing the tool. `0' asks for no cap, explicitly.
    std::size_t traceSignals = 200;
    // `--escalate NAME': the outside engine a landing is handed to after the
    // in-process attempt and the BMC scout have both left it unknown. Empty
    // is the default and the whole of the default behaviour -- with no name
    // here, not one line of prove/SbyEngine.cpp is reached and the run writes
    // the files it wrote before the flag existed.
    // `--redeem FILE': the redemption pass (Leiqi, 2026-08-13). Decide ONLY
    // the landings the file names -- the frozen ledgers' unknowns -- at the
    // big budget, batched per instance context, whole-design landings
    // attempted in-process. See prove/Redemption.h. Uncommitted measurement
    // driver; the production pass is untouched when the flag is absent.
    std::string redeemTargets;
    double redeemSharedMemoryGb = 0;
    double redeemDeadlineEpoch = 0;
    bool coverAntecedent = false;
    std::size_t coverBound = 25;
    std::string escalate;
    double escalateTimeoutSeconds = 600;
    double escalateMemoryGb = 32;
    std::string escalateLadder = "prove:5,prove:10,bmc:25";
    std::string escalateWork;
    std::string escalateAdapter;
    std::string escalateOssCad;
    std::size_t minDepth = 1;
    std::string boundary;
    std::string reachTo;
    std::size_t boundaryDepth = 0;
    std::size_t minSignals = 3;
    bool internalBoundary = false;
    std::vector<std::string> propertyFilters;
    // `--assertion': exact assertion labels; assumptions are always kept.
    std::vector<std::string> assertionLabels;
    std::string environmentProfile = "full";
    std::string environmentAllowlist;
    // `--placement single-path|split': see transport::singlePathPlacement.
    std::string placement = "single-path";
    // `--config FILE': the run's settings file. Parsed after the command
    // line and applied OVER it -- see Config.h for why that direction.
    std::string configPath;
    veval::Config config;
    // The command line verbatim, for the effective record. Nothing reads it
    // to decide behaviour; it exists so that `effective_config.json' can say
    // what was asked for as well as what was used.
    std::vector<std::string> argv;
};

Invocation parseArgs(int argc, const char* const* argv);
void applyConfig(Invocation&);
void validateInvocation(const Invocation&);
void applyRuntimePolicy(const Invocation&);
void usage();

} // namespace veval::cli
