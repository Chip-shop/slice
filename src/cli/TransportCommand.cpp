#include "Commands.h"
#include "CommandSupport.h"
#include "RunMetadata.h"
#include "SymEvalProvenance.h"
#include "profile/GenerationProfile.h"
#include "qualify/Export.h"
#include "transport/Discharge.h"
#include "prove/Environment.h"
#include "prove/PremiseValidation.h"
#include "prove/Redemption.h"
#include "TransportOutput.h"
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

int runTransport(const Invocation& invocation) {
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
        veval::qualify::checkDatabaseDestination(invocation.logDir);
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
    // Checked before a single edge is walked, for the same reason ruling 8's
    // gate is: a bad escalation invocation should cost an elaboration, not an
    // evening.
    auto sby = sbyOptions(invocation);
    const auto profile = environmentProfile(invocation);
    // The premise-validation record needs a home before anything runs, for
    // the same reason the sby cells do: evidence a verdict points at has to
    // be written somewhere a reader can find it.
    if (invocation.validatePremises && invocation.logDir.empty())
        throw std::runtime_error(
            "--validate-premises writes premise_validation.json into the "
            "run's log directory; give --log DIR");
    if (invocation.symEval && invocation.logDir.empty())
        throw std::runtime_error(
            "--symeval writes symeval.json beside transport.json; give --log DIR");
    if (invocation.unifiedResultLayout && invocation.outPath.empty())
        throw std::runtime_error("--result-layout needs --out Result/<bench>");

    auto design = generation::timed("frontend.elaborate", [&] {
        return veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    });
    auto set = generation::timed("frontend.monitors", [&] {
        return veval::automaton::selectAssertions(veval::automaton::filter(
            veval::automaton::monitors(design.transitionSystem(), design.messageHandler()),
            invocation.propertyFilters), invocation.assertionLabels);
    });
    reportRefusals(set);
    // Ruling 8: before a single edge is walked, so a mislabelled entry costs
    // one elaboration and never reaches a product, a log or an engine.
    if (reportReservedLabels(set) != 0) return 2;
    auto edges = generation::timed("design.connection-map", [&] {
        return veval::transport::connectionMap(design.transitionSystem());
    });
    auto aliases = generation::timed("design.aliases", [&] {
        return veval::transport::signalAliases(design.transitionSystem());
    });
    // Attribution only: see DelayedDrives. `--blind' withholds it, which is
    // how the CI check that transport cannot see it is written -- the two
    // runs must produce identical landings.
    auto attribution = generation::timed("design.attribution", [&] {
        return invocation.blind ? veval::transport::Attribution{}
            : veval::transport::attributionInputs(design.transitionSystem(), edges, aliases,
                                                  invocation.generationThreads.value_or(1));
    });
    // Which instances have no body, computed once. Read from the symbol
    // table, not from trans(), so it is a sigma-side fact and `--blind' does
    // not withhold it.
    auto blackboxes = generation::timed("design.blackboxes", [&] {
        return veval::transport::blackboxInstances(design.transitionSystem(), edges);
    });
    std::vector<veval::transport::StoppedAbove> stoppedAbove;
    auto transports = generation::timed("transport.initial", [&] {
        return veval::transport::transportAll(set, edges, aliases, attribution, blackboxes,
                                              &stoppedAbove);
    });
    veval::transport::SymEvalSummary symEval;
    if (invocation.symEval) {
        veval::transport::SymEvalOptions symEvalOptions;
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
        symEval = veval::transport::fuseSymEval(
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
        veval::transport::authoredAssumesOverDriven(transports);
    // Whether this run writes a manifest at all: without one there is no file
    // for the block to point at, and a pointer to a file nobody wrote is
    // worse than no pointer.
    const bool manifestWritten = !invocation.logDir.empty() ||
                                 invocation.json ||
                                 !invocation.jsonOut.empty();
    veval::transport::warnAuthoredAssumesOverDriven(
        authoredOverDriven, std::cerr, manifestWritten);

    if (invocation.json)
        veval::transport::writeJson(transports, std::cout, set.unsupported,
                                    authoredOverDriven, stoppedAbove);
    else
        veval::transport::writeText(transports, std::cout);

    // THE ENVIRONMENT, computed ONCE for the run and read by three places:
    // the prover (what an attempt may stand on), the verdict record (what it
    // stood on, so a change retires the answer) and the product (what a
    // reader is told it stood on). One computation, so the three can never
    // describe different environments.
    namespacet environmentNs(design.transitionSystem().symbol_table);
    auto environment = generation::timed("environment", [&] {
        return veval::prove::environment(
            transports, edges, design.transitionSystem(), environmentNs);
    });

    std::map<std::string, std::string> environmentFingerprint;
    std::map<std::string, std::vector<std::string>> environmentShown;
    std::map<std::string, std::set<std::string>> selectedAssumptions;
    if (!profile.isFull()) {
        for (const auto& transport : transports)
            if (veval::transport::usableAsAssumption(transport) &&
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
        environmentFingerprint[instance] = veval::transport::fingerprintOf(digest);
        for (const auto& premise : own.premises)
            // The tie-offs are already written out as statements of the
            // module; listing them again as prose would be the same fact
            // twice in one file.
            if (premise.source != veval::prove::Premise::Source::TieOff)
                environmentShown[instance].push_back(premise.shown);
    }

    // THE VERDICTS. Loaded before the product is written and merged into it,
    // so that regenerating a product does not silently downgrade every
    // `proof:' line back to unknown: the tool's product must stay rebuildable
    // in one command, and a rebuild that loses what an engine established is
    // not a rebuild.
    veval::prove::VerdictMap verdicts;
    std::string verdictsPath;
    std::string coverPath;
    if (!invocation.logDir.empty()) {
        verdictsPath =
            (std::filesystem::path(invocation.logDir) / "verdicts.json")
                .string();
        if (invocation.coverAntecedent) {
            coverPath =
                (std::filesystem::path(invocation.logDir) / "cover.json")
                    .string();
        } else {
            std::ifstream previous(verdictsPath);
            if (previous) {
                verdicts = veval::prove::readVerdicts(previous, verdictsPath);
                std::cerr << "read " << verdicts.size() << " previous verdict(s) "
                          << "from " << verdictsPath << "\n";
                // A stored verdict is keyed by property text and environment,
                // neither of which covers the design: after an RTL change the
                // product still printed the old `proof: proved'. Replayed
                // only when the elaborated design is the same (designDigest).
                if (!verdicts.empty() && readText(verdictsPath + ".design") != designDigest(design.transitionSystem())) {
                    std::cerr << "retired " << verdicts.size() << " previous verdict(s): "
                              << "the design changed, or its digest was not recorded\n";
                    verdicts.clear();
                }
            }
        }
    }

    if (invocation.prove) {
        veval::prove::ProductProofOptions proveOptions;
        proveOptions.design = invocation.options;
        proveOptions.parent = &design.transitionSystem();
        proveOptions.prove.bound = invocation.bound;
        // A bounded engine can never write the line --prove exists for, so
        // the flag chooses the engine when the user has not.
        proveOptions.prove.engine =
            invocation.engineChosen ? invocation.engine : "k-induction";
        proveOptions.prove.verbosity = invocation.options.verbosity;
        proveOptions.timeoutSeconds = invocation.proveTimeoutSeconds;
        proveOptions.memoryGb = invocation.proveMemoryGb;
        proveOptions.scoutBound = invocation.coverAntecedent
                                      ? 0
                                      : invocation.scoutBound;
        proveOptions.scoutTimeoutSeconds = invocation.scoutTimeoutSeconds;
        proveOptions.verdictsPath = invocation.coverAntecedent
                                        ? coverPath
                                        : verdictsPath;
        // WHERE A REFUTATION'S COUNTEREXAMPLE GOES. Beside the record that
        // points at it, under the same `--log' directory the run was given,
        // so the evidence travels with the log rather than with whatever
        // directory the tool was launched from. Only refutations write here;
        // the directory is created by the attempt that first needs it.
        if (!invocation.logDir.empty())
            proveOptions.traceDir =
                (std::filesystem::path(invocation.logDir) /
                 (invocation.coverAntecedent ? "cover-cex" : "cex"))
                    .string();
        proveOptions.prove.trace.signalsPerTimeframe = invocation.traceSignals;
        // WHICH INSTANCE IS THE DESIGN ENTIRE, from the connection map this
        // run already built. Landings there are not attempted: that is the
        // monolithic proof, which is what this tool is measured against.
        proveOptions.wholeDesignInstance =
            veval::prove::wholeDesignInstance(edges);
        proveOptions.environment = environment;
        proveOptions.environmentProfile = profile;

        veval::prove::VerdictMap fresh;
        if (!invocation.redeemTargets.empty()) {
            // THE REDEMPTION PASS. Only the named landings are decided;
            // everything else in the record (read back above from the log
            // directory this run was pointed at) survives untouched, so the
            // written verdicts.json is frozen-union-redeemed by construction.
            veval::prove::RedemptionOptions redemption;
            redemption.base = proveOptions;
            redemption.targetsPath = invocation.redeemTargets;
            redemption.sharedMemoryGb = invocation.redeemSharedMemoryGb;
            redemption.deadlineEpoch = invocation.redeemDeadlineEpoch;
            redemption.coverAntecedent = invocation.coverAntecedent;
            redemption.coverBound = invocation.coverBound;
            if (!invocation.logDir.empty())
                redemption.ledgerPath =
                    (std::filesystem::path(invocation.logDir) /
                     (invocation.coverAntecedent ? "cover.jsonl"
                                                 : "redemption.jsonl"))
                        .string();
            fresh = veval::prove::redeemProducts(transports, redemption,
                                                 std::cerr);
        } else {
            fresh =
                veval::prove::proveProducts(transports, proveOptions, std::cerr);
        }

        // WHAT THE ENGINE WAS ASKED, stored with what it answered. The
        // fingerprint of the property text as the product prints it: on a
        // later regeneration the product replays a verdict only onto the
        // sentence it was decided against, so editing a property at the
        // boundary retires its old answer instead of inheriting it.
        namespacet proofNs(design.transitionSystem().symbol_table);
        for (const auto& transport : transports) {
            if (!veval::transport::isTier1(transport)) continue;
            auto key = veval::transport::proofKey(transport.instance,
                                                  transport.property);
            auto found = fresh.find(key);
            if (found == fresh.end()) continue;
            found->second.content =
                veval::transport::propertyFingerprint(transport, proofNs);
            // And what it was allowed to stand on. Same map the product reads
            // when it decides whether to replay this answer.
            auto environmentAt = environmentFingerprint.find(transport.instance);
            found->second.environment =
                environmentAt == environmentFingerprint.end()
                    ? std::string()
                    : environmentAt->second;
        }

        if (invocation.coverAntecedent) {
            if (!coverPath.empty()) {
                veval::util::writeAtomic(coverPath, [&](std::ostream& file) {
                    veval::prove::writeVerdicts(fresh, file);
                });
                std::cerr << "wrote " << fresh.size()
                          << " antecedent-cover result(s) to " << coverPath
                          << "\n";
            }
        } else {
            for (const auto& [key, line] : fresh) verdicts[key] = line;
        }
    }

    // Both engine staging and final export use this product context. Only
    // verdicts and discharge change after escalation has answered.
    auto productOptions = makeProductOptions(invocation, set,
        environmentFingerprint, environmentShown, profile);
    productOptions.proofs = verdicts;

    veval::prove::SbyStats sbyStats;
    if (invocation.prove && sby.enabled && !invocation.coverAntecedent) {
        namespacet productNs(design.transitionSystem().symbol_table);
        std::filesystem::create_directories(sby.workDir);
        std::filesystem::create_directories(sby.productDir);
        std::cerr << "escalating unknown and whole-design landings to "
                  << invocation.escalate
                  << " -- adapter " << sby.adapter << ", cells in "
                  << sby.workDir << ", ladder";
        for (const auto& stage : sby.stages)
            std::cerr << " " << stage.mode << ":" << stage.depth;
        std::cerr << ", caps " << sby.wallLimitSeconds << "s / "
                  << sby.memoryGb << "G per stage\n";

        sbyStats = veval::prove::escalate(transports, aliases, productNs,
                                          productOptions, sby, verdicts,
                                          std::cerr);
    }

    // THE DISCHARGE REPORT: which instance owes each assumption this run
    // grants, and what became of it. Computed once, from the verdicts as they
    // now stand -- this run's, or the ones a regeneration read back -- and
    // read by three places, exactly as the environment above is: the
    // product's `proof:' line on every assumed entry, the run's own summary,
    // and log/<bench>/discharge.json. One computation, so the three can never
    // pair the same property differently.
    namespacet dischargeNs(design.transitionSystem().symbol_table);
    auto discharge = veval::transport::dischargeReport(
        transports, verdicts, environmentFingerprint, dischargeNs);
    if (invocation.symEval)
        veval::transport::foldSymEvalPremiseTiers(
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

    if (invocation.prove && !verdictsPath.empty() &&
        !invocation.coverAntecedent) {
        std::filesystem::create_directories(invocation.logDir);
        veval::util::writeAtomic(verdictsPath, [&](std::ostream& file) {
            veval::prove::writeVerdicts(verdicts, file);
        });
        veval::util::writeAtomic(verdictsPath + ".design", [&](std::ostream& file) {
            file << designDigest(design.transitionSystem());
        });
        std::cerr << "wrote " << verdicts.size() << " verdict(s) to "
                  << verdictsPath << "\n";
    }

    // THE PER-ENGINE SPLIT, printed only by a run that had two engines. A run
    // with one engine has nothing to split, and printing a line about the
    // absent one would change what every existing run prints to say nothing.
    if (invocation.prove && sby.enabled)
        veval::prove::writeEngineSplit(verdicts, sbyStats, std::cerr);

    veval::transport::writeText(discharge, std::cerr,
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

    // THE PREMISE VALIDATION (ruling, Leiqi, 2026-08-12): a formal proof
    // obligation for every assumption this run plants, each decided in the
    // context that justifies it. AFTER the record and the product, because it
    // changes neither: verdicts.json, discharge.json and the module specs are
    // byte for byte what they were, and premise_validation.json is laid down
    // beside them. See prove/PremiseValidation.h for the obligations and the
    // soundness argument.
    if (invocation.validatePremises) {
        veval::prove::PremiseValidationOptions validation;
        validation.design = invocation.options;
        validation.environmentProfile = profile;
        validation.prove.bound = invocation.bound;
        // The same engine rule as --prove: only an unbounded engine can
        // write `proved', which is the one word this ledger exists for.
        validation.prove.engine =
            invocation.engineChosen ? invocation.engine : "k-induction";
        validation.prove.verbosity = invocation.options.verbosity;
        validation.prove.trace.signalsPerTimeframe = invocation.traceSignals;
        validation.timeoutSeconds = invocation.proveTimeoutSeconds;
        validation.memoryGb = invocation.proveMemoryGb;
        validation.traceDir =
            (std::filesystem::path(invocation.logDir) / "premise_cex")
                .string();
        std::filesystem::create_directories(validation.traceDir);
        validation.wholeDesignInstance =
            veval::prove::wholeDesignInstance(edges);

        auto validated = veval::prove::validatePremises(
            design, transports, set, edges, environment, validation,
            std::cerr);

        auto path = std::filesystem::path(invocation.logDir) /
                    "premise_validation.json";
        veval::util::writeAtomic(path.string(), [&](std::ostream& file) {
            veval::prove::writeJson(validated, file);
        });
        veval::prove::writeSummary(validated, std::cerr, path.string());
    }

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
            veval::transport::writeJson(transports, file, set.unsupported,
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
            veval::transport::writeCertificates(transports,
                                                design.transitionSystem(), file,
                                                invocation.certificateHops);
        });
        std::cerr << "wrote certificate to " << invocation.certificate << "\n";
    }

    return 0;
}


} // namespace veval::cli
