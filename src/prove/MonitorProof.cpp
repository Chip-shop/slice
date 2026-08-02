#include "MonitorProof.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/cmdline.h>
#include <util/format_expr.h>
#include <util/replace_expr.h>
#include <util/std_expr.h>
#include <util/symbol.h>
#include <util/ui_message.h>

#include <ebmc/ebmc_properties.h>
#include <ebmc/property_checker.h>
#include <ebmc/transition_system.h>
#include <temporal-logic/ctl.h>
#include <trans-word-level/next_symbol.h>

#include <chrono>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <vector>

namespace veval {
namespace prove {

std::string toString(Verdict verdict) {
    switch (verdict) {
        case Verdict::Proved:
            return "proved";
        case Verdict::ProvedWithBound:
            return "proved-with-bound";
        case Verdict::Refuted:
            return "refuted";
        case Verdict::Inconclusive:
            return "inconclusive";
        case Verdict::Unsupported:
            return "unsupported";
        case Verdict::Timeout:
            return "timeout";
        case Verdict::Error:
            return "error";
    }
    return "?";
}

namespace {

// The engine reads its own options off a command line, so build one rather
// than teach the rest of this project how it spells them.
struct EngineCommandLine {
    cmdlinet cmdline;
    std::vector<std::string> strings;
    std::vector<const char*> argv;

    explicit EngineCommandLine(const ProveOptions& options) {
        strings.push_back("veval");
        strings.push_back("--bound");
        strings.push_back(std::to_string(options.bound));
        if (!options.engine.empty()) strings.push_back("--" + options.engine);

        argv.reserve(strings.size());
        for (const auto& s : strings) argv.push_back(s.c_str());

        cmdline.parse(static_cast<int>(argv.size()), argv.data(),
                      "(bound):(k-induction)(bdd)(ic3)(new-ic3)(aig)(smt2)"
                      "(trace)(property):");
    }
};

Verdict verdictOf(const ebmc_propertiest::propertyt& property) {
    using statust = ebmc_propertiest::propertyt::statust;
    switch (property.status) {
        case statust::PROVED:
            return Verdict::Proved;
        case statust::PROVED_WITH_BOUND:
            return Verdict::ProvedWithBound;
        case statust::REFUTED:
        case statust::REFUTED_WITH_BOUND:
            return Verdict::Refuted;
        case statust::UNSUPPORTED:
            return Verdict::Unsupported;
        case statust::INCONCLUSIVE:
        case statust::UNKNOWN:
        case statust::DROPPED:
            return Verdict::Inconclusive;
        default:
            return Verdict::Error;
    }
}

}  // namespace

ProofResult prove(frontend::ElaboratedDesign& design,
                  const automaton::Monitor& monitor,
                  const ProveOptions& options,
                  const std::vector<automaton::Monitor>& assumptions,
                  const Environment& environment) {
    ProofResult result;
    auto started = std::chrono::steady_clock::now();

    auto& system = design.transitionSystem();

    if(getenv("VEVAL_TRACE"))
    {
        std::cerr << "TRACE top=" << system.main_symbol->name << "\n";
        for(auto &a : monitor.atomSymbols())
            std::cerr << "TRACE atom=" << a.get_identifier()
                      << (system.symbol_table.has_symbol(a.get_identifier())
                              ? "  [present]" : "  [ABSENT]") << "\n";
    }

    // Does this design actually have the signals the property is about,
    // with the types the property was written against?
    //
    // Two failures hide here and neither announces itself. An atom that names
    // nothing becomes a free input, so the property fails with no diagnostic
    // -- that one cost a debugging session. Worse, a module elaborated on its
    // own takes its DEFAULT parameters, while the instance the property
    // came from was given others: PLENA's reduction unit is four levels deep
    // standing alone and five as instantiated, so a proof about the first
    // says nothing whatever about the second. The types are what give that
    // away, since a differently-parameterised module has differently-sized
    // ports.
    for (const auto& atom : monitor.atomSymbols()) {
        const auto* symbol =
            system.symbol_table.lookup(atom.get_identifier());

        if (symbol == nullptr) {
            result.verdict = Verdict::Unsupported;
            result.detail = "this design has no `" +
                            frontend::displayName(
                                id2string(atom.get_identifier())) +
                            "'; the property is not about it";
            result.seconds = std::chrono::duration<double>(
                                 std::chrono::steady_clock::now() - started)
                                 .count();
            return result;
        }

        if (symbol->type != atom.type()) {
            result.verdict = Verdict::Unsupported;
            result.detail =
                "`" +
                frontend::displayName(id2string(atom.get_identifier())) +
                "' has a different type here than where the property was "
                "stated -- the module was almost certainly elaborated with "
                "its default parameters rather than the ones the instance "
                "was given";
            result.seconds = std::chrono::duration<double>(
                                 std::chrono::steady_clock::now() - started)
                                 .count();
            return result;
        }
    }

    try {
        // The monitor's state joins the design's, under a name that cannot
        // collide with anything the design declared.
        auxiliary_symbolt state{
            id2string(system.main_symbol->name) + "::veval::monitor_state",
            monitor.stateSymbol.type(), system.main_symbol->mode};
        state.is_state_var = true;
        state.module = system.main_symbol->module;

        auto renamed = monitor;
        {
            auto old_symbol = monitor.stateSymbol;
            auto new_symbol = state.symbol_expr();
            replace_mapt map;
            map.insert({old_symbol, new_symbol});
            map.insert({next_symbol_exprt{old_symbol.get_identifier(),
                                          old_symbol.type()},
                        next_symbol_exprt{new_symbol.get_identifier(),
                                          new_symbol.type()}});
            replace_expr(map, renamed.init);
            replace_expr(map, renamed.trans);
            replace_expr(map, renamed.errorSignal);
            replace_expr(map, renamed.livenessSignal);
            renamed.stateSymbol = new_symbol;
        }

        system.symbol_table.add(std::move(state));

        system.trans_expr.init() =
            and_exprt{system.trans_expr.init(), renamed.init};
        system.trans_expr.trans() =
            and_exprt{system.trans_expr.trans(), renamed.trans};

        // Each assumption joins the design the same way, and is then
        // CONSTRAINED never to fail. That is what "assume" means here: the
        // engine may take it as given, because another module is asked to
        // establish it.
        std::size_t index = 0;
        for (const auto& assumption : assumptions) {
            auxiliary_symbolt state{
                id2string(system.main_symbol->name) + "::veval::assumption" +
                    std::to_string(index++),
                assumption.stateSymbol.type(), system.main_symbol->mode};
            state.is_state_var = true;
            state.module = system.main_symbol->module;

            auto copy = assumption;
            {
                auto old_symbol = assumption.stateSymbol;
                auto new_symbol = state.symbol_expr();
                replace_mapt map;
                map.insert({old_symbol, new_symbol});
                map.insert({next_symbol_exprt{old_symbol.get_identifier(),
                                              old_symbol.type()},
                            next_symbol_exprt{new_symbol.get_identifier(),
                                              new_symbol.type()}});
                replace_expr(map, copy.init);
                replace_expr(map, copy.trans);
                replace_expr(map, copy.errorSignal);
            }

            system.symbol_table.add(std::move(state));

            system.trans_expr.init() =
                and_exprt{system.trans_expr.init(), copy.init};
            system.trans_expr.trans() =
                and_exprt{system.trans_expr.trans(), copy.trans};
            // The automaton was built for the NEGATION, so its error signal
            // firing means the assumed property failed. Rule that out.
            system.trans_expr.invar() =
                and_exprt{system.trans_expr.invar(),
                          not_exprt{copy.errorSignal}};
        }

        // THE DERIVED ENVIRONMENT (PLAN-3a, ruling D1). Two conjunctions, and
        // which one a premise joins is its meaning.
        //
        // invar() holds at every instant, which is what a tie-off and a clamp
        // say: the parent binds this input to that constant, or drives it
        // through that clamp, for as long as the module runs.
        //
        // init() holds at the initial instant and says nothing about any
        // other, which is what a reset contract says. Note what this does NOT
        // do: it does not zero a single register. `!rstn' at the initial
        // instant reaches the flip-flops through the design's own reset
        // logic and through nothing else -- one clock edge later for a
        // transition system, since a transition relation has no way to
        // express an asynchronous clear of the state it starts in. So a
        // property refuted AT CYCLE 0 by a free register stays refuted, and
        // that is the truthful answer rather than a hole plugged with an
        // invented register-zero assumption.
        for (const auto& always : environment.always)
            system.trans_expr.invar() =
                and_exprt{system.trans_expr.invar(), always};
        for (const auto& initial : environment.initial)
            system.trans_expr.init() =
                and_exprt{system.trans_expr.init(), initial};

        // Reaching the error signal is the property failing: the automaton
        // was built for its negation.
        ebmc_propertiest properties;
        ebmc_propertiest::propertyt property;
        property.number = 0;
        property.identifier = "veval::transported";
        property.name = "veval::transported";
        property.mode = system.main_symbol->mode;
        property.normalized_expr = AG_exprt{not_exprt{renamed.errorSignal}};
        property.original_expr = property.normalized_expr;
        property.description = monitor.property;
        properties.properties.push_back(std::move(property));

        EngineCommandLine engine{options};
        ui_message_handlert message_handler(engine.cmdline, "veval");
        message_handler.set_verbosity(options.verbosity);

        auto checked = property_checker(engine.cmdline, system, properties,
                                        message_handler);

        if (checked.properties.empty()) {
            result.verdict = Verdict::Error;
            result.detail = "the engine returned no property";
        } else {
            const auto& decided = checked.properties.front();
            result.verdict = verdictOf(decided);
            result.bound = decided.bound;
            if (decided.has_witness_trace()) {
                auto failing =
                    decided.witness_trace->get_min_failing_timeframe();
                if (failing.has_value())
                    result.counterexampleAt = static_cast<long>(*failing);
            }
            if (decided.failure_reason.has_value())
                result.detail = *decided.failure_reason;
        }
    } catch (const std::exception& error) {
        result.verdict = Verdict::Error;
        result.detail = error.what();
    } catch (const std::string& error) {
        result.verdict = Verdict::Error;
        result.detail = error;
    } catch (const char* error) {
        result.verdict = Verdict::Error;
        result.detail = error;
    } catch (int) {
        result.verdict = Verdict::Error;
        result.detail = "the engine gave up";
    }

    result.seconds = std::chrono::duration<double>(
                         std::chrono::steady_clock::now() - started)
                         .count();
    return result;
}

}  // namespace prove
}  // namespace veval
