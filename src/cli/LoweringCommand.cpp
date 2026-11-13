#include "Commands.h"
#include "CommandSupport.h"
#include "RunMetadata.h"
#include "SymbolicProvenance.h"
#include "util/GenerationProfile.h"
#include "result_validation/LoweringDatabaseWriter.h"
#include "lowering/AssumptionDependencies.h"
#include "artifacts/LocalEnvironment.h"
#include "artifacts/SavedVerdicts.h"
#include "LoweringOutput.h"
#include "util/AtomicOutput.h"
#include <ebmc/transition_system.h>
#include <util/namespace.h>
#include <algorithm>
#include <cstdint>
#include <functional>
#include <map>
#include <sstream>
#include <vector>
#include <filesystem>
#include <fstream>
#include <iostream>

namespace generation = veval::profile;

namespace veval::cli {

namespace {

// The design a stored verdict was decided on, by CONTENT: init, invar and
// trans of the elaborated design, which hold no property. Comments
// (`#source_location') are skipped, so an edit that only moves lines or
// rewrites a property keeps the digest; named children are combined in the
// order of their spelled names, so string-table numbering does not matter.
// Shared subtrees are hashed once.
std::string designDigest(const transition_systemt& system) {
    std::map<const void*, std::uint64_t> memo;
    const auto mix = [](std::uint64_t h, const std::string& text) {
        for (unsigned char c : text) { h ^= c; h *= 1099511628211ull; }
        h ^= 0xff; h *= 1099511628211ull;
        return h;
    };
    std::function<std::uint64_t(const irept&)> hash = [&](const irept& node) -> std::uint64_t {
        const void* key = &node.read();
        if (auto found = memo.find(key); found != memo.end()) return found->second;
        std::uint64_t h = mix(1469598103934665603ull, node.id_string());
        for (const auto& sub : node.get_sub()) h = mix(h, std::to_string(hash(sub)));
        std::vector<std::pair<std::string, std::uint64_t>> named;
        for (const auto& [name, sub] : node.get_named_sub()) {
            const auto spelled = id2string(name);
            if (!spelled.empty() && spelled[0] == '#') continue;
            named.emplace_back(spelled, hash(sub));
        }
        std::sort(named.begin(), named.end());
        for (const auto& [name, value] : named) h = mix(mix(h, name), std::to_string(value));
        memo.emplace(key, h);
        return h;
    };
    std::ostringstream out;
    out << std::hex << hash(system.trans_expr.init()) << ' ' << hash(system.trans_expr.invar()) << ' '
        << hash(system.trans_expr.trans()) << '\n';
    return out.str();
}

}  // namespace

int runLowering(const CommandLineOptions& invocation) {
    // Otherwise an older JSON report could silently describe a different run
    // from the new database. Never remove an existing diagnostic on the user's
    // behalf; refuse before elaborating and require a separate destination.
    if (invocation.logFormat == "sqlite") {
        for (const auto* name : {"transport.json", "reach.json", "graph.json", "discharge.json"})
            if (std::filesystem::exists(std::filesystem::path(invocation.logDir) / name))
                throw std::runtime_error(
                    "--log-format sqlite requires a log directory without legacy JSON reports; "
                    "choose a fresh log directory");
    }
    if (!invocation.logDir.empty())
        veval::result_validation::checkDatabaseDestination(invocation.logDir);
    if (!invocation.generationProfile.empty()) {
        const auto destination = std::filesystem::weakly_canonical(
            std::filesystem::absolute(invocation.generationProfile));
        const auto same = [&](const std::string& path) {
            return !path.empty() && destination == std::filesystem::weakly_canonical(
                std::filesystem::absolute(path));
        };
        const auto inside = [&](const std::string& directory) {
            if (directory.empty()) return false;
            const auto root = std::filesystem::weakly_canonical(std::filesystem::absolute(directory));
            auto d = destination.begin();
            for (auto part = root.begin(); part != root.end(); ++part, ++d)
                if (d == destination.end() || *part != *d) return false;
            return true;
        };
        if (inside(invocation.outPath) || inside(invocation.logDir) ||
            same(invocation.jsonOut) || same(invocation.certificate) ||
            std::any_of(invocation.options.files.begin(), invocation.options.files.end(), same))
            throw std::runtime_error("generation profile must be separate from input/product/log/report targets");
    }
    generation::Sink timing(invocation.generationProfile);
    generation::Phase whole("generation");
    const auto profile = environmentProfile(invocation);
    if (invocation.symEval && invocation.logDir.empty())
        throw std::runtime_error(
            "--symeval writes symeval.json beside transport.json; give --log DIR");
    if (invocation.unifiedResultLayout && invocation.outPath.empty())
        throw std::runtime_error("--result-layout needs --out Result/<bench>");

    auto design = generation::timed("frontend.elaborate", [&] {
        return veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    });
    auto set = generation::timed("frontend.monitors", [&] {
        return veval::sva::selectAssertions(veval::sva::filter(
            veval::sva::monitors(design.transitionSystem(), design.messageHandler()),
            invocation.propertyFilters), invocation.assertionLabels);
    });
    reportRefusals(set);
    // Ruling 8: before a single edge is walked, so a mislabelled entry costs
    // one elaboration and never reaches a product, a log or an engine.
    if (reportReservedLabels(set) != 0) return 2;
    auto edges = generation::timed("design.connection-map", [&] {
        return veval::lowering::connectionMap(design.transitionSystem());
    });
    auto aliases = generation::timed("design.aliases", [&] {
        return veval::lowering::signalAliases(design.transitionSystem());
    });
    // Attribution only: see DelayedDrives. `--blind' withholds it, which is
    // how the CI check that transport cannot see it is written -- the two
    // runs must produce identical landings.
    auto attribution = generation::timed("design.attribution", [&] {
        return invocation.blind ? veval::lowering::Attribution{}
            : veval::lowering::attributionInputs(design.transitionSystem(), edges, aliases,
                                                  invocation.generationThreads.value_or(1));
    });
    // Which instances have no body, computed once. Read from the symbol
    // table, not from trans(), so it is a sigma-side fact and `--blind' does
    // not withhold it.
    auto blackboxes = generation::timed("design.blackboxes", [&] {
        return veval::lowering::blackboxInstances(design.transitionSystem(), edges);
    });
    std::vector<veval::lowering::StoppedAbove> stoppedAbove;
    auto transports = generation::timed("transport.initial", [&] {
        return veval::lowering::lowerProperties(set, edges, aliases, attribution, blackboxes,
                                              &stoppedAbove);
    });
    veval::lowering::SymEvalSummary symEval;
    if (invocation.symEval) {
        veval::lowering::SymEvalOptions symEvalOptions;
        symEvalOptions.enabled = true;
        symEvalOptions.inputFiles = invocation.options.files;
        symEvalOptions.includePaths = invocation.options.includePaths;
        symEvalOptions.defines = invocation.options.defines;
        symEvalOptions.top = invocation.options.top;
        symEvalOptions.clockPort = invocation.clockPort;
        symEvalOptions.systemVerilog = invocation.options.systemVerilog;
        symEvalOptions.coneCap = invocation.symEvalConeCap;
        symEvalOptions.timeoutSeconds = invocation.symEvalTimeoutSeconds;
        symEvalOptions.crosscheck = invocation.symEvalCrosscheck;
        const auto symEvalRoot = invocation.logDir.empty()
                                      ? std::filesystem::temp_directory_path()
                                      : std::filesystem::path(invocation.logDir);
        symEvalOptions.evidenceDirectory = std::filesystem::absolute(
            symEvalRoot / "symeval-obligations").string();
        generation::Phase symbolicPhase("symeval.fusion");
        symEval = veval::lowering::propagateThroughLogic(
            design.transitionSystem(), set, transports, edges, aliases, attribution,
            blackboxes,
            symEvalOptions);
        std::cerr << "symeval: " << symEval.candidates
                  << " candidate edges (blocked-by-logic) -- "
                  << symEval.full << " full (obligations proved), "
                  << symEval.partial << " partial, " << symEval.failed
                  << " failed";
        if (!symEval.reasons.empty()) {
            std::vector<std::pair<std::size_t, std::string>> reasons;
            for (const auto& [reason, count] : symEval.reasons)
                reasons.emplace_back(count, reason);
            std::sort(reasons.begin(), reasons.end(),
                      [](const auto& left, const auto& right) {
                          return left.first != right.first
                                     ? left.first > right.first
                                     : left.second < right.second;
                      });
            std::cerr << " (top reasons: ";
            for (std::size_t i = 0; i < reasons.size() && i != 3; i++)
                std::cerr << (i == 0 ? "" : ", ") << reasons[i].second
                          << " (" << reasons[i].first << ")";
            std::cerr << ")";
        }
        std::cerr << "; " << symEval.recovered
                  << " landing(s) now reachable\n";
    }

    generation::Phase preparation("products.prepare");
    // THE GUARD, at transport time and before anything is written: an
    // authored `assume' over a net the design itself drives. It changes
    // nothing -- the landing stays an assumption everywhere -- and it is said
    // out loud here, and recorded in the manifest below, because an
    // assumption nobody can be asked to discharge is exactly what a reader of
    // a proof table cannot see.
    auto authoredOverDriven =
        veval::lowering::authoredAssumesOverDriven(transports);
    // Whether this run writes a manifest at all: without one there is no file
    // for the block to point at, and a pointer to a file nobody wrote is
    // worse than no pointer.
    const bool manifestWritten = !invocation.logDir.empty() ||
                                 invocation.json ||
                                 !invocation.jsonOut.empty();
    veval::lowering::warnAuthoredAssumesOverDriven(
        authoredOverDriven, std::cerr, manifestWritten);

    if (invocation.json)
        veval::lowering::writeJson(transports, std::cout, set.unsupported,
                                    authoredOverDriven, stoppedAbove);
    else
        veval::lowering::writeText(transports, std::cout);

    // THE ENVIRONMENT, computed ONCE for the run and read by three places:
    // the prover (what an attempt may stand on), the verdict record (what it
    // stood on, so a change retires the answer) and the product (what a
    // reader is told it stood on). One computation, so the three can never
    // describe different environments.
    namespacet environmentNs(design.transitionSystem().symbol_table);
    auto environment = generation::timed("environment", [&] {
        return veval::artifacts::environment(
            transports, edges, design.transitionSystem(), environmentNs);
    });

    std::map<std::string, std::string> environmentFingerprint;
    std::map<std::string, std::vector<std::string>> environmentShown;
    std::map<std::string, std::set<std::string>> selectedAssumptions;
    if (!profile.isFull()) {
        for (const auto& transport : transports)
            if (veval::lowering::usableAsAssumption(transport) &&
                profile.usesAssumption(transport.instance, transport.property))
                selectedAssumptions[transport.instance].insert(
                    transport.property);
    }
    for (const auto& [instance, own] : environment) {
        std::string digest = own.digest;
        if (!profile.isFull()) {
            digest += "\nenvironment-profile: " + profile.name();
            for (const auto& property : selectedAssumptions[instance])
                digest += "\nassumption: " + property;
        }
        environmentFingerprint[instance] = veval::lowering::fingerprintOf(digest);
        for (const auto& premise : own.premises)
            // The tie-offs are already written out as statements of the
            // module; listing them again as prose would be the same fact
            // twice in one file.
            if (premise.source != veval::artifacts::Premise::Source::TieOff)
                environmentShown[instance].push_back(premise.shown);
    }

    // THE VERDICTS. Loaded before the product is written and merged into it,
    // so that regenerating a product does not silently downgrade every
    // `proof:' line back to unknown: the tool's product must stay rebuildable
    // in one command, and a rebuild that loses what an engine established is
    // not a rebuild.
    veval::artifacts::VerdictMap verdicts;
    std::string verdictsPath;
    if (!invocation.logDir.empty()) {
        verdictsPath = (std::filesystem::path(invocation.logDir) / "verdicts.json").string();
        std::ifstream previous(verdictsPath);
        if (previous) {
            verdicts = veval::artifacts::readVerdicts(previous, verdictsPath);
            std::cerr << "read " << verdicts.size() << " previous verdict(s) from " << verdictsPath << "\n";
            if (!verdicts.empty() && readText(verdictsPath + ".design") != designDigest(design.transitionSystem())) {
                std::cerr << "retired " << verdicts.size() << " previous verdict(s): the design changed, or its digest was not recorded\n";
                verdicts.clear();
            }
        }
    }
    auto productOptions = makeProductOptions(invocation, set,
        environmentFingerprint, environmentShown, profile);
    productOptions.proofs = verdicts;

    // THE DISCHARGE REPORT: which instance owes each assumption this run
    // grants, and what became of it. Computed once, from the verdicts as they
    // now stand -- this run's, or the ones a regeneration read back -- and
    // read by three places, exactly as the environment above is: the
    // product's `proof:' line on every assumed entry, the run's own summary,
    // and log/<bench>/discharge.json. One computation, so the three can never
    // pair the same property differently.
    namespacet dischargeNs(design.transitionSystem().symbol_table);
    auto discharge = veval::lowering::buildAssumptionDependencies(
        transports, verdicts, environmentFingerprint, dischargeNs);
    if (invocation.symEval)
        veval::lowering::foldSymEvalPremiseTiers(
            discharge, transports, verdicts, symEval.records);

    // WHAT EACH DECIDED VERDICT STOOD ON, written into the record beside it.
    // Additive: only the landings this run has a tier for are touched, so an
    // entry from an earlier run with a different property filter keeps the
    // word that run wrote rather than being blanked by this one.
    for (const auto& [key, tier] : discharge.premiseTier) {
        auto found = verdicts.find(key);
        if (found != verdicts.end()) found->second.premiseTier = tier;
    }
    attachSymEvalProvenance(transports, verdicts, symEval.records);

    veval::lowering::writeText(discharge, std::cerr,
                                !invocation.logDir.empty());

    preparation.stop();
    productOptions.proofs = verdicts;
    productOptions.discharge = &discharge;
    namespacet outputNs(design.transitionSystem().symbol_table);
    const auto fieldProductOmissions = writeTransportProducts(
        invocation, transports, aliases, outputNs, std::move(productOptions), symEval);
    writeTransportLogs(invocation,
        {transports, edges, set, authoredOverDriven, stoppedAbove, symEval, discharge},
        fieldProductOmissions);

    // Both forms from one elaboration.
    //
    // The two are for different readers -- text for a person, JSON for the
    // manifest -- and running the tool twice to get them would double the
    // chip boundary's seven minutes and, worse, leave two runs that could in
    // principle disagree. The manifest's whole claim is that every candidate
    // pair is accounted for exactly once; it should not be reading a
    // different execution from the one a human checked.
    if (!invocation.jsonOut.empty()) {
        veval::util::writeAtomic(invocation.jsonOut, [&](std::ostream& file) {
            veval::lowering::writeJson(transports, file, set.unsupported,
                                        authoredOverDriven, stoppedAbove);
        });
        std::cerr << "wrote JSON report to " << invocation.jsonOut << "\n";
    }

    // A separate file, and off by default. The certificate carries whole
    // expression trees plus the elaborated equalities behind them, so it is
    // much larger than the report; writing it into the ordinary output would
    // make every run pay for a check almost no run performs.
    if (!invocation.certificate.empty()) {
        veval::util::writeAtomic(invocation.certificate, [&](std::ostream& file) {
            veval::lowering::writeCertificates(transports,
                                                design.transitionSystem(), file,
                                                invocation.certificateHops);
        });
        std::cerr << "wrote certificate to " << invocation.certificate << "\n";
    }

    return 0;
}


} // namespace veval::cli
