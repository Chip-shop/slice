#include "Commands.h"
#include "CommandSupport.h"
#include "frontend/InstanceHarness.h"
#include "transport/Landing.h"
#include "prove/Environment.h"
#include "prove/MonitorProof.h"
#include "evaluate/Evaluation.h"
#include <ebmc/transition_system.h>
#include <util/namespace.h>
#include <cstdio>
#include <fstream>
#include <iostream>

namespace veval::cli {

// Transport every property down every edge, then decide the ones that
// arrived -- each against the child on its own, elaborated fresh.
int runProve(const Invocation& invocation) {
    const auto profile = environmentProfile(invocation);
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto monitors = veval::automaton::filter(
        veval::automaton::monitors(design.transitionSystem(),
                                   design.messageHandler()),
        invocation.propertyFilters);
    reportRefusals(monitors);
    // Ruling 8, the same gate on the same set: nothing is proved either.
    if (reportReservedLabels(monitors) != 0) return 2;
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports = veval::transport::transportAll(
        monitors, edges, aliases, {},
        veval::transport::blackboxInstances(design.transitionSystem(), edges));

    // The same guard `transport' prints, on the same transports. This command
    // grants the same assumptions to every attempt it makes below, so it owes
    // a reader the same disclosure.
    // `prove' writes no manifest at all, so the block leaves out the line
    // that points at one.
    veval::transport::warnAuthoredAssumesOverDriven(
        veval::transport::authoredAssumesOverDriven(transports), std::cerr,
        false);

    namespacet environmentNs(design.transitionSystem().symbol_table);
    auto environment = veval::prove::environment(
        transports, edges, design.transitionSystem(), environmentNs);

    // One bucket per word, in the words the requested engine admits (rule 7):
    // a bounded engine answers bounded-clean, never proved, and nothing here
    // adds the two together.
    std::size_t proved = 0, boundedClean = 0, refuted = 0, unknown = 0, unsupported = 0,
                assumed = 0, withheld = 0, notElaborated = 0, harnessDiffers = 0;

    for (const auto& transport : transports) {
        if (veval::transport::usableAsAssumption(transport)) {
            assumed++;
            continue;
        }
        const auto obligation = veval::transport::admitLanding(
            transport, veval::transport::LandingUse::Obligation);
        if (!obligation) {
            if (obligation.refusal() == veval::transport::LandingRefusal::RoundTripFailed) {
                withheld++;
                std::cout << transport.property << "  ->  " << transport.instance
                          << " : " << transport.module
                          << "   not attempted: " << toString(obligation.refusal())
                          << " (the transported sentence does not recover the original)\n";
            }
            continue;
        }

        // The child, on its own. This is the claim being tested: that the
        // property can be discharged without the parent in the picture.
        // Not `top = transport.module': a module elaborated on its own takes
        // its DEFAULT parameters, which is usually not the module the design
        // instantiated. The harness gives it the instance's own.
        auto built = veval::frontend::harness(
            invocation.options, transport.module, transport.edge->parameters,
            "/tmp");

        veval::prove::ProveOptions proveOptions;
        proveOptions.bound = invocation.bound;
        proveOptions.engine = invocation.engine;
        proveOptions.verbosity = invocation.options.verbosity;

        std::cout << transport.property << "  ->  " << transport.instance
                  << " : " << transport.module << "   ";

        try {
            auto child =
                veval::frontend::ElaboratedDesign::elaborate(built.options);
            auto childScope = child.top() + '.' + built.instancePath;

            auto mismatch = veval::transport::elaborationMismatch(
                design.transitionSystem(), *transport.edge,
                child.transitionSystem(), childScope);
            if (!mismatch.empty()) {
                // The standalone child is not the instance the design has, so
                // nothing was attempted: an undecided landing in its own
                // bucket, never `unsupported', which rule 7 keeps for a
                // property no safety encoding can carry.
                harnessDiffers++;
                std::cout << "not attempted: " << mismatch << "\n";
                continue;
            }

            auto rerooted = obligation.forChild(childScope);

            // Everything that arrived at THIS instance as an environment
            // constraint, spliced in alongside. Without it the module is
            // elaborated with every input free, and a property whose truth
            // depends on the context it is used in -- which is most of what a
            // boundary specification says -- is refuted for a reason that has
            // nothing to do with the module. That is the whole of TODO.md 5:
            // 109 systolic landings, 109 refutations, none of them about the
            // design.
            //
            // Per INSTANCE and not per module: a constraint carried to `u_a'
            // is guaranteed by u_a's context and says nothing about u_b's,
            // even when both are the same module. Same partition as the
            // product files.
            //
            // This is assume-guarantee, and it is sound only because every
            // assumption used here is discharged as an assertion somewhere
            // else in the same run -- a property of the run, not of this
            // call.
            std::vector<veval::automaton::Monitor> given;
            for (const auto& other : transports) {
                if (other.instance != transport.instance) continue;
                const auto premise = veval::transport::admitLanding(
                    other, veval::transport::LandingUse::Assumption);
                if (!premise) continue;
                if (!profile.usesAssumption(other.instance, other.property))
                    continue;
                given.push_back(premise.forChild(childScope));
            }

            auto found = environment.find(transport.instance);
            auto premises = found == environment.end()
                                ? veval::prove::Environment{}
                                : veval::prove::forChild(
                                      found->second, transport.instance,
                                      childScope);

            auto result = veval::prove::prove(child, rerooted, proveOptions,
                                              given, premises);

            switch (result.verdict) {
                case veval::prove::Verdict::Proved: proved++; break;
                case veval::prove::Verdict::ProvedWithBound: boundedClean++; break;
                case veval::prove::Verdict::Refuted: refuted++; break;
                case veval::prove::Verdict::Unsupported: unsupported++; break;
                case veval::prove::Verdict::Inconclusive:
                case veval::prove::Verdict::Timeout:
                case veval::prove::Verdict::Error: unknown++; break;
            }

            std::cout << veval::prove::toString(result.verdict);
            if (result.bound != 0 || result.verdict == veval::prove::Verdict::ProvedWithBound) std::cout << " (bound " << result.bound << ")";
            std::cout << "  " << result.seconds << "s";
            // How many were assumed is part of the verdict, not decoration:
            // a proof standing on nothing and a proof standing on four
            // environment constraints are different claims.
            std::cout << "  [assuming " << given.size() << "]";
            if (!result.detail.empty()) std::cout << "  " << result.detail;
        } catch (const std::exception& error) {
            notElaborated++;
            std::cout << "child did not elaborate: " << error.what();
            // Kept: the first thing to look at is what was elaborated.
            built.file.clear();
        }
        // The harness has done its job; one per landing piled up in /tmp.
        if (!built.file.empty()) std::remove(built.file.c_str());

        std::cout << "\n";
    }

    // The question asked, in the words the user used: the bounded engine is
    // the empty name internally, and its answers mean nothing without the
    // bound they were asked at.
    std::cout << "\nengine " << (invocation.engine.empty() ? "bounded" : invocation.engine)
              << (invocation.engine.empty() ? " (bound " + std::to_string(invocation.bound) + ")" : std::string())
              << ": " << proved << " proved, " << boundedClean
              << " bounded-clean, " << refuted << " refuted, " << unknown << " unknown"
              << "; non-verdicts: " << unsupported << " unsupported, " << assumed
              << " assume-only (environment constraints, assumed rather than proved)"
              << (withheld ? "; " + std::to_string(withheld) +
                                 " landing(s) withheld: round trip failed"
                           : std::string())
              << (notElaborated ? "; " + std::to_string(notElaborated) +
                                      " landing(s) not attempted: child did not elaborate"
                                : std::string())
              << (harnessDiffers ? "; " + std::to_string(harnessDiffers) +
                                       " landing(s) not attempted: the standalone child is not the instance"
                                 : std::string())
              << "\n";
    return 0;
}

// The measurement the project exists to make: every property decided twice,
// once against the whole design and once against each child it reaches.
int runEvaluate(const Invocation& invocation) {
    veval::evaluate::EvaluateOptions options;
    options.environmentProfile = environmentProfile(invocation);
    options.design = invocation.options;
    options.prove.bound = invocation.bound;
    options.prove.engine = invocation.engine;
    options.prove.verbosity = invocation.options.verbosity;
    options.skipMonolithic = invocation.skipMonolithic;
    options.entailment = invocation.entailment;
    options.timeoutSeconds = invocation.timeoutSeconds;
    options.memoryLimitGb = invocation.memoryLimitGb;
    if (!invocation.taintList.empty()) {
        std::ifstream list(invocation.taintList);
        // An unreadable list read as empty made every verdict look like
        // "check not asked for".
        if (!list) throw std::runtime_error("--tainted: cannot read " + invocation.taintList);
        std::string name;
        while (std::getline(list, name))
            if (!name.empty()) options.taintedSignals.insert(name);
    }
    options.minDepth = invocation.minDepth;
    options.propertyFilters = invocation.propertyFilters;

    auto evaluation = veval::evaluate::evaluate(options);
    if (!evaluation.reservedLabelAsserts.empty()) {
        for (const auto& property : evaluation.reservedLabelAsserts)
            std::cerr << "error: reserved label -- " << property
                      << ": `reset_contract...' is reserved for an `assume property' "
                         "reset contract; as an `assert' it would be granted as an "
                         "initial-state premise instead of being checked. Rename it, or "
                         "write it as an assumption.\n";
        std::cerr << "error: nothing was evaluated (ruling 8, 2026-08-04).\n";
        return 2;
    }

    if (invocation.json)
        veval::evaluate::writeJson(evaluation, std::cout);
    else
        veval::evaluate::writeText(evaluation, std::cout);

    return evaluation.topElaborationError.empty() ? 0 : 1;
}


} // namespace veval::cli
