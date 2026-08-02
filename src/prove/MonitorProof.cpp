#include "MonitorProof.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/cmdline.h>
#include <util/format_expr.h>
#include <util/namespace.h>
#include <util/replace_expr.h>
#include <util/std_expr.h>
#include <util/symbol.h>
#include <util/ui_message.h>

#include <ebmc/ebmc_properties.h>
#include <ebmc/property_checker.h>
#include <ebmc/transition_system.h>
#include <temporal-logic/ctl.h>
#include <trans-netlist/trans_trace.h>
#include <trans-word-level/next_symbol.h>
#include <verilog/expr2verilog.h>

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <set>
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

// --- the counterexample trace ----------------------------------------------
//
// The engine's witness, written out in the plainest form there is: a header
// that says what was asked and what it was allowed to stand on, then one
// block per timeframe of `signal = value' lines. Not the engine's own
// show_trans_trace, for two reasons -- it writes to std::cout whatever stream
// it is handed, and it says nothing about the property, the instance or the
// premises, which is exactly what a reader of `log/<bench>/cex/' has no other
// way to learn.

// One value, in the design's own language. expr2verilog is what the product
// prints premises with, so a trace and the specification beside it spell the
// same constant the same way; a value the solver left free is `?'.
std::string valueOf(const exprt& value, const namespacet& ns) {
    if (value.is_nil()) return "?";
    try {
        return expr2verilog(value, ns);
    } catch (...) {
        std::ostringstream fallback;
        fallback << format(value);
        return fallback.str();
    }
}

// The identifiers the property and the premises name.
//
// These go first in every timeframe. A counterexample is read by looking at
// the signals the sentence is about, and on a chip submodule they would
// otherwise be four lines somewhere inside a thousand -- or, past the cap,
// not in the file at all.
std::set<irep_idt> signalsOfInterest(const automaton::Monitor& monitor,
                                     const Environment& environment) {
    std::set<irep_idt> interesting;
    for (const auto& atom : monitor.atomSymbols())
        interesting.insert(atom.get_identifier());

    std::function<void(const exprt&)> gather = [&](const exprt& expr) {
        if (expr.id() == ID_symbol || expr.id() == ID_next_symbol)
            interesting.insert(expr.get(ID_identifier));
        for (const auto& op : expr.operands()) gather(op);
    };
    for (const auto& premise : environment.initial) gather(premise);
    for (const auto& premise : environment.always) gather(premise);
    return interesting;
}

// A signal under the name the DESIGN has for it: the harness scope the child
// was elaborated in, swapped back for the instance path the property landed
// on. The inverse of transport::rerootToChild, applied to a name rather than
// to an expression.
std::string designName(const std::string& shown, const std::string& scope,
                       const std::string& instance) {
    if (scope.empty() || instance.empty()) return shown;
    const auto prefix = scope + '.';
    if (shown.compare(0, prefix.size(), prefix) != 0) return shown;
    return instance + '.' + shown.substr(prefix.size());
}

// One timeframe: the interesting signals, then the rest, then what was cut.
void writeTimeframe(std::ostream& out, std::size_t timeframe,
                    const trans_tracet::statet& state, const namespacet& ns,
                    const std::set<irep_idt>& interesting, std::size_t cap,
                    const std::string& scope, const std::string& instance) {
    out << "timeframe " << timeframe << (state.property_failed
                                             ? "  (the property fails here)"
                                             : "")
        << "\n";

    // Two passes over ONE timeframe's assignments, which is linear in the
    // trace and not a scan of the design per signal (Agent.md rule 9): the
    // interesting set is built once for the whole attempt and looked up here.
    std::size_t written = 0, skipped = 0;
    for (int pass = 0; pass < 2; pass++) {
        for (const auto& assignment : state.assignments) {
            if (assignment.lhs.id() != ID_symbol) continue;
            const symbolt* symbol = nullptr;
            if (ns.lookup(to_symbol_expr(assignment.lhs).get_identifier(),
                          symbol))
                continue;
            // The monitor's state and the harness's scaffolding are not
            // signals of the design; the engine marks them, so this is its
            // own judgement rather than a name test of ours.
            if (symbol->is_auxiliary) continue;

            const bool wanted =
                interesting.count(symbol->name) != 0 ? pass == 0 : pass == 1;
            if (!wanted) continue;

            if (cap != 0 && written >= cap) {
                skipped++;
                continue;
            }
            out << "  "
                << designName(id2string(symbol->display_name()), scope,
                              instance)
                << " = " << valueOf(assignment.rhs, ns) << "\n";
            written++;
        }
    }

    if (skipped != 0)
        out << "  ... truncated: " << skipped
            << " more signal(s) in this timeframe (cap " << cap << ")\n";
    out << "\n";
}

void writeTrace(const trans_tracet& trace, const namespacet& ns,
                const ProveOptions& options, const automaton::Monitor& monitor,
                const Environment& environment,
                const std::optional<std::size_t>& failing) {
    const auto& request = options.trace;
    // A refutation with no states is not a thing the engine produces, and a
    // file claiming to be a trace of nothing would be worse than the absent
    // file a reader can see is absent.
    if (trace.states.empty()) return;

    std::error_code ignored;
    std::filesystem::create_directories(
        std::filesystem::path(request.path).parent_path(), ignored);
    std::ofstream out(request.path);
    if (!out) {
        std::cerr << "could not write the counterexample to " << request.path
                  << "\n";
        return;
    }

    // Nothing after the failure is evidence of anything: the solver returns a
    // full-depth trace whether the property broke at the first step or the
    // last, and the timeframes past the break are whatever satisfied the
    // unrolling. The engine's own printer stops at the same place.
    const auto last = failing.has_value()
                          ? *failing
                          : (trace.states.empty() ? 0 : trace.states.size() - 1);
    const auto shown = request.timeframes != 0
                           ? std::min<std::size_t>(last + 1, request.timeframes)
                           : last + 1;

    out << "veval counterexample trace\n"
        << "==========================\n"
        << "\n"
        << "property:     " << request.property << "\n"
        << "instance:     " << request.instance << "\n"
        << "module:       " << request.module << "\n"
        << "engine:       "
        << (options.engine.empty() ? "bounded model checking" : options.engine)
        << ", bound " << options.bound << "\n";
    if (failing.has_value())
        out << "fails at:     cycle " << *failing << "\n";
    else
        out << "fails at:     not marked in the trace\n";
    out << "timeframes:   " << shown << " written of " << trace.states.size()
        << " in the trace\n";

    out << "premises:     " << environment.size()
        << " fed at this instance\n";
    for (const auto& line : environment.shown) out << "  - " << line << "\n";
    if (environment.size() != 0 && environment.shown.empty())
        out << "  - (the premises carry no printable form)\n";
    out << "assumptions:  " << request.assumptions.size()
        << " carried here\n";
    for (const auto& label : request.assumptions) out << "  - " << label << "\n";

    // The child's scope as a reader sees it, not as the symbol table spells
    // it (`Verilog::$root.veval_dut.u_dut'), which is also the form the
    // trace's own display names are in.
    const auto scope = request.childScope.empty()
                           ? std::string()
                           : frontend::displayName(request.childScope);

    out << "\n"
        << "Signals are named as the design names them: the module was\n"
        << "elaborated on its own, where this scope is `" << scope << "'.\n"
        << "The signals the property and the premises name come first in each\n"
        << "timeframe; the rest follow in the engine's own order. `?' is a\n"
        << "value the solver left free. This file is DERIVED EVIDENCE: it is\n"
        << "regenerated by the run that decides the property and is not part\n"
        << "of the verdict.\n"
        << "\n";

    const auto interesting = signalsOfInterest(monitor, environment);
    for (std::size_t t = 0; t < shown; t++)
        writeTimeframe(out, t, trace.states[t], ns, interesting,
                       request.signalsPerTimeframe, scope, request.instance);

    if (shown < last + 1)
        out << "... truncated: " << (last + 1 - shown)
            << " more timeframe(s) up to the failure (cap "
            << request.timeframes << ")\n";

    // DID IT ALL GET THERE? A stream that fills the disk keeps taking writes
    // and reports the failure only when it is asked, so without this the file
    // that a `proof: refuted' line points at can be a trace that stops in the
    // middle of a timeframe -- evidence with no way to tell it is partial.
    // The half-written file is removed rather than left: the pointer is
    // added by the parent only if the file exists, so removing it here is
    // also what stops the line pointing at it.
    out.flush();
    if (!out) {
        std::error_code ignored;
        std::filesystem::remove(request.path, ignored);
        std::cerr << "the counterexample could not be written in full to "
                  << request.path << " -- the partial file was removed\n";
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

                // THE WITNESS, WRITTEN OUT. Only for a refutation, and only
                // when a caller asked for a file: everything else has no
                // counterexample to write, and the alternative to writing it
                // here is not writing it at all -- the trace lives in the
                // property the checker returns, in this process, and this
                // attempt is an isolated child that is about to exit.
                //
                // UNDER ITS OWN CATCH, because a verdict is not a file. The
                // enclosing handler turns any exception into `Verdict::Error',
                // which for this attempt would be a genuine refutation
                // reported as a failed attempt -- and the exception most
                // likely to arrive here is a bad_alloc, since the child is
                // nearest its address-space cap exactly when it has just
                // finished solving something large. So the evidence is
                // allowed to fail: the partial file goes, the reader is told,
                // and the answer stands.
                if (result.verdict == Verdict::Refuted &&
                    !options.trace.path.empty()) {
                    try {
                        namespacet traceNs(system.symbol_table);
                        writeTrace(*decided.witness_trace, traceNs, options,
                                   renamed, environment, failing);
                    } catch (const std::exception& error) {
                        std::error_code ignored;
                        std::filesystem::remove(options.trace.path, ignored);
                        std::cerr << "the counterexample could not be written "
                                     "to " << options.trace.path << ": "
                                  << error.what()
                                  << " -- the refutation stands\n";
                    } catch (...) {
                        std::error_code ignored;
                        std::filesystem::remove(options.trace.path, ignored);
                        std::cerr << "the counterexample could not be written "
                                     "to " << options.trace.path
                                  << " -- the refutation stands\n";
                    }
                }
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
