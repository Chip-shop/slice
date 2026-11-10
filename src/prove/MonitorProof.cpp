#include "MonitorProof.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/cmdline.h>
#include <util/format_expr.h>
#include <util/namespace.h>
#include <util/replace_expr.h>
#include <util/simplify_expr.h>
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
#include <optional>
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
            // The public word (rule 7): an answer to a bounded question, never
            // a proof. The bound travels beside it, not inside the word.
            return "bounded-clean";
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

std::string livenessRefusalDetail() {
    // One sentence, spelled once, for every site that refuses. The terms are
    // the monitor's own (`isSafetyOnly false') so a reader can go from the
    // record to `veval automaton' output and find the same words.
    return "liveness: no finite-trace violation; safety fragment only -- the "
           "negated property's Buechi automaton is not co-safety "
           "(isSafetyOnly false), so the monitor's error line never fires "
           "for the liveness part and an engine would prove AG(true) "
           "vacuously; refused before any engine ran";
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

// --- THE DROPPED-PREMISE GUARD ----------------------------------------------
//
// WHAT GOES WRONG WITHOUT IT. An engine that quietly declines a premise can
// still answer, and the answer is only half safe: a proof that lost a premise
// had a harder job and stands, but a REFUTATION that lost one is a trace the
// premise forbids -- a counterexample of a question nobody asked, printed in
// the same words as a real one. That is not hypothetical. The vendored
// engine's k-induction says UNSUPPORTED and carries on
// (third_party/hw-cbmc/src/ebmc/k_induction.cpp:196-201); its BDD engine
// keeps only `sva_always' assumptions and says nothing at all about the rest
// (bdd_engine.cpp:809-831); its `--ic3' prints the constraint literal it
// built and then refutes as though it had not (reproduced on
// test/tools/dropped_assumption_unit.sv). It has already cost this project a
// round: the 2026-08-04 decoder counterfactual was invalidated and redone
// because a `|=>' assumption was dropped under k-induction.
//
// WHY THIS IS AN AUDIT AND NOT A PARSE. We do not read the engine's
// diagnostics for a word, because two of the three ways to lose a premise
// print no word to read. What is checked instead is the ONE thing every drop
// has in common: the witness. A counterexample is a concrete trace, the
// premises are expressions over the same signals, so the premises can be
// EVALUATED on it. If a premise is false somewhere in the prefix that
// constitutes the counterexample, the engine was not standing on it, whatever
// it printed. That test does not care which engine, which option, or which
// release, and it needs no agreement with the engine about vocabulary.
//
// ONE-SIDED, DELIBERATELY. A premise is reported violated only when the
// substituted expression SIMPLIFIES TO FALSE. A trace leaves signals free
// (`?'), the substitution is then partial and the expression stays symbolic,
// and a symbolic result claims nothing. So the guard cannot manufacture an
// `unknown' out of an incomplete trace; it can only miss a drop the trace
// does not exhibit, which is the direction a guard is allowed to fail in.

// One thing the attempt was allowed to stand on, and what to call it when it
// turns out the engine did not.
struct Granted {
    // The assumption's own name where there is one, empty for a derived
    // premise (which has no name of its own -- it is printed instead).
    std::string label;
    // Must hold in every audited timeframe: `!error' for an assumption
    // automaton, the premise itself for a derived premise.
    exprt constraint = nil_exprt{};
    // init() rather than invar(): said about the initial instant and about no
    // other, so auditing it past cycle 0 would be reading it as a claim it
    // does not make. See ruling D1 in prove/Environment.h.
    bool initialOnly = false;
    // Display name of a derived condition; named assumptions leave it empty.
    std::string environmentName;
};

// The values one timeframe assigns, as a substitution. Only constants: a
// signal the solver left free has a nil right-hand side, and putting a
// non-constant in the map would substitute one open term for another.
replace_mapt substitutionOf(const trans_tracet::statet& state) {
    replace_mapt map;
    for (const auto& assignment : state.assignments) {
        if (assignment.lhs.id() != ID_symbol) continue;
        if (assignment.rhs.is_nil()) continue;
        if (!assignment.rhs.is_constant()) continue;
        map.insert({assignment.lhs, assignment.rhs});
    }
    return map;
}

struct Violation {
    const Granted* premise = nullptr;
    std::size_t timeframe = 0;
};

// The first premise this trace breaks, if it breaks one.
//
// Linear in (timeframes x premises) and each timeframe's substitution is
// built ONCE for all of them, rather than once per premise: a chip's trace is
// thousands of assignments and the premise list is short, so the map is the
// expensive half (Agent.md rule 9).
std::optional<Violation> premiseViolatedBy(const trans_tracet& trace,
                                           const std::vector<Granted>& granted,
                                           const namespacet& ns,
                                           std::size_t upTo) {
    for (std::size_t t = 0; t < trace.states.size() && t <= upTo; t++) {
        const auto map = substitutionOf(trace.states[t]);
        for (const auto& premise : granted) {
            if (premise.initialOnly && t != 0) continue;
            if (premise.constraint.is_nil()) continue;
            auto copy = premise.constraint;
            replace_expr(map, copy);
            exprt value;
            try {
                value = simplify_expr(std::move(copy), ns);
            } catch (...) {
                // A premise this simplifier cannot fold is a premise this
                // guard has no opinion about. Never a violation.
                continue;
            }
            if (value.is_false()) return Violation{&premise, t};
        }
    }
    return {};
}

// What to call the premise on the line that withdraws the verdict.
std::string nameOf(const Granted& premise) {
    if (!premise.label.empty()) return "assumption `" + premise.label + "'";
    // A derived premise has no name of its own -- nobody wrote it -- so it is
    // printed instead, in the same words the product's environment block
    // spells it.
    std::ostringstream text;
    text << format(premise.constraint);
    return "derived premise `" + frontend::displayName(text.str()) + "'";
}

}  // namespace

ProofResult prove(frontend::ElaboratedDesign& design,
                  const automaton::Monitor& monitor,
                  const ProveOptions& options,
                  const std::vector<automaton::Monitor>& assumptions,
                  const Environment& environment) {
    ProofResult result;
    auto started = std::chrono::steady_clock::now();

    for (const auto& premise : assumptions) if (premise.hasLocalVariables) {
        result.verdict = Verdict::Unsupported;
        result.detail = "local-variable monitor cannot be granted as an assumption: " + premise.property;
        return result;
    }

    // FAIL CLOSED ON LIVENESS (PLAN.md `SVA support matrix' item 1,
    // 2026-08-08). The monitor was built for the NEGATION of the property,
    // and the obligation handed to the engine below is `AG(!error)'. That
    // encoding is complete only when the negation is co-safety -- when every
    // accepting state of its Buechi automaton is a trap with an unconditional
    // self-loop, so that acceptance is reachability of the error line
    // (ltl_to_buechi's is_safety_only, carried here as isSafetyOnly()). When
    // it is not, a violating trace must visit the acceptance condition
    // INFINITELY OFTEN, no finite prefix exhibits it, and for a pure liveness
    // property the error line is literally `false': the obligation collapses
    // to AG(true) and every engine "proves" it whatever the design does --
    // which is how PLENA's fetch_progress was recorded `proved'. So the
    // property is refused, before any engine is asked, with a verdict of its
    // own; a liveness-to-safety transformation is out of scope by ruling.
    //
    // SEMANTIC, NOT SYNTACTIC, deliberately: the test is the acceptance
    // structure of the automaton Spot built, so `s_eventually', `s_until',
    // `s_until_with' and any future spelling whose negation is not co-safety
    // are all caught by the one predicate, while a weak `until' with no
    // eventuality -- a safety property -- passes untouched.
    if (!monitor.isSafetyOnly()) {
        result.verdict = Verdict::Unsupported;
        result.detail = livenessRefusalDetail();
        result.seconds = std::chrono::duration<double>(
                             std::chrono::steady_clock::now() - started)
                             .count();
        return result;
    }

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

        // Everything the engine is about to be handed as a premise, kept so
        // that a counterexample can be checked against it afterwards. See the
        // dropped-premise guard above.
        std::vector<Granted> granted;
        granted.reserve(assumptions.size() + environment.size());

        // FAULT INJECTION, and the only reason this switch exists.
        //
        // A detector nobody has ever seen fire is not a detector. No engine
        // this project links drops a transition-system invariant AND returns a
        // witness -- `--ic3' drops one but returns no trace at all, which is
        // caught by its own rule below -- so the witness audit cannot be
        // exercised by choosing an engine. This drops one on purpose: the
        // assumption is spliced and COUNTED as granted exactly as always, and
        // only the `invar()' conjunct that forbids its error line is left out.
        // The engine then legitimately produces a counterexample the
        // assumption forbids, which is the condition the audit is for.
        //
        // Off unless the variable is set, read once, and used by
        // test/tools/dropped_assumption_unit.sv through
        // src/prove/test_monitor_proof.cpp. It is deliberately NOT a command
        // line option: nothing a run can ask for should be able to unsound a
        // verdict.
        const bool injectDrop =
            getenv("VEVAL_INJECT_DROPPED_PREMISE") != nullptr;
        std::vector<std::string> livenessSkipped;

        // Each assumption joins the design the same way, and is then
        // CONSTRAINED never to fail. That is what "assume" means here: the
        // engine may take it as given, because another module is asked to
        // establish it.
        std::size_t index = 0;
        for (const auto& assumption : assumptions) {
            // A liveness assumption has no safety half to splice: its error
            // line is `false', so it constrained nothing while being listed
            // as in force. It is left out, and said to be (one assumption
            // fewer can only make the answer weaker, never wrong).
            if (!assumption.isSafetyOnly()) {
                livenessSkipped.push_back(frontend::displayName(assumption.property));
                result.assumptionsDropped.push_back(
                    livenessSkipped.back() +
                    " (liveness; not enforceable as a safety constraint)");
                continue;
            }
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
            if (!injectDrop)
                system.trans_expr.invar() =
                    and_exprt{system.trans_expr.invar(),
                              not_exprt{copy.errorSignal}};

            granted.push_back(
                Granted{frontend::displayName(assumption.property),
                        not_exprt{copy.errorSignal}, false});
            result.assumptionsInForce.push_back(
                frontend::displayName(assumption.property));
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
        auto environmentName = [](const exprt& constraint, const std::vector<std::string>& names,
                                  std::size_t index, const char* when) {
            if (index < names.size() && !names[index].empty()) return names[index];
            std::ostringstream shown;
            shown << format(constraint);
            return std::string(when) + frontend::displayName(shown.str());
        };
        for (std::size_t i = 0; i < environment.always.size(); ++i) {
            const auto& always = environment.always[i];
            const auto name = environmentName(always, environment.alwaysNames, i, "always:  ");
            system.trans_expr.invar() =
                and_exprt{system.trans_expr.invar(), always};
            granted.push_back(Granted{std::string(), always, false, name});
            result.environmentInForce.push_back(name);
        }
        for (std::size_t i = 0; i < environment.initial.size(); ++i) {
            const auto& initial = environment.initial[i];
            const auto name = environmentName(initial, environment.initialNames, i, "initial: ");
            system.trans_expr.init() =
                and_exprt{system.trans_expr.init(), initial};
            granted.push_back(Granted{std::string(), initial, true, name});
            result.environmentInForce.push_back(name);
        }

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

            // THE PASS-THROUGH TRIPWIRE. Nothing in this project hands the
            // engine an `sva_assume' property -- the list built above holds
            // exactly one AG obligation, and every premise went into the
            // transition system -- so the engine has nothing of ours to
            // decline as UNSUPPORTED. That is a fact about this function and
            // not a law, and the day somebody adds a second producer of this
            // list it stops being true silently. This says so instead: an
            // assumption came back from the engine, and the only way to read
            // its status is with the engine's own vocabulary, which this
            // function does not otherwise speak.
            std::string passedThrough;
            for (const auto& returned : checked.properties) {
                if (!returned.is_assumption()) continue;
                if (!returned.is_unsupported() && !returned.is_failure() &&
                    !returned.is_disabled())
                    continue;
                passedThrough =
                    frontend::displayName(id2string(returned.identifier));
                break;
            }

            // THE WITNESS AUDIT. Set when the counterexample the engine
            // returned breaks something the engine was given, or when there
            // is no counterexample to check it against. One sentence, which
            // both the record and the warning below say; the verdict is
            // withdrawn once the engine's own words have been read off the
            // property, so that nothing overwrites the reason.
            std::string withdrawn;
            auto markDropped = [&](const Granted& premise) {
                auto& kept = premise.environmentName.empty() ? result.assumptionsInForce : result.environmentInForce;
                auto& dropped = premise.environmentName.empty() ? result.assumptionsDropped : result.environmentDropped;
                const auto& label = premise.environmentName.empty() ? premise.label : premise.environmentName;
                if (label.empty()) return;
                auto inForce = std::find(kept.begin(), kept.end(), label);
                if (inForce != kept.end()) kept.erase(inForce);
                if (std::find(dropped.begin(), dropped.end(), label) == dropped.end())
                    dropped.push_back(label);
            };
            if (decided.has_witness_trace()) {
                auto failing =
                    decided.witness_trace->get_min_failing_timeframe();
                if (failing.has_value())
                    result.counterexampleAt = static_cast<long>(*failing);

                if (result.verdict == Verdict::Refuted && !granted.empty()) {
                    namespacet auditNs(system.symbol_table);
                    // The prefix that CONSTITUTES the counterexample, and no
                    // further: the timeframes past the failure are whatever
                    // satisfied the unrolling and are not offered as evidence
                    // of anything -- writeTrace stops at the same place.
                    const auto upTo =
                        failing.has_value()
                            ? *failing
                            : (decided.witness_trace->states.empty()
                                   ? 0
                                   : decided.witness_trace->states.size() - 1);
                    auto violation = premiseViolatedBy(
                        *decided.witness_trace, granted, auditNs, upTo);
                    if (violation.has_value()) {
                        markDropped(*violation->premise);
                        withdrawn =
                            "the engine's counterexample violates " +
                            nameOf(*violation->premise) +
                            ", which is false at cycle " +
                            std::to_string(violation->timeframe) +
                            " of that very trace -- a trace the premise "
                            "forbids is not a counterexample of this property";
                        // Before the trace is written, so no file is left
                        // pointing at a refutation that no longer exists.
                        result.verdict = Verdict::Inconclusive;
                        result.counterexampleAt = -1;
                    }
                }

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
            } else if (result.verdict == Verdict::Refuted && !granted.empty()) {
                // A REFUTATION WITH NO WITNESS, on an attempt that was given
                // premises: nothing here can check it, so nothing here may
                // record it.
                //
                // This is not a hypothetical shape. `--ic3' takes this branch
                // on every refutation: it prints the constraint literal it
                // built from `invar()' and then refutes as though it had not
                // (`constraint literal N' / `adding 1 unit constraints' /
                // `property FAILED', with `constr_flag = 0'), and it hands
                // back no trace, so the one check that could tell a real
                // counterexample from a premise-breaking one is unavailable.
                // Reproduced on test/tools/dropped_assumption_unit.sv, where
                // k-induction, BDD and new-ic3 all PROVE what `--ic3' refutes.
                //
                // Narrow on purpose: with no premises granted there is nothing
                // to drop and a witness-free refutation is recorded as it
                // always was.
                result.assumptionsDropped = result.assumptionsInForce;
                result.assumptionsInForce.clear();
                result.environmentDropped = result.environmentInForce;
                result.environmentInForce.clear();
                withdrawn =
                    "the engine refuted while holding " +
                    std::to_string(granted.size()) +
                    " granted premise(s) and returned NO counterexample "
                    "trace, so nothing here can check whether it stood on "
                    "them";
            }
            if (decided.failure_reason.has_value())
                result.detail = *decided.failure_reason;

            // --- the guard speaks, last, so nothing overwrites it ----------
            //
            // LAST because `failure_reason' above is the engine's own word
            // for the same field, and the engine's word is exactly what is
            // being refused here. Nothing is recorded but `unknown', under a
            // reason that NAMES what was lost: an unexplained `unknown' is
            // what sent the decoder round back to be redone.
            //
            // A PROOF IS NEVER TOUCHED. Both branches require a refutation,
            // because losing a premise only ever makes a proof harder -- the
            // answer stands whatever the engine did with the premise, and
            // withdrawing it would throw away a result that is sound.
            if (!withdrawn.empty()) {
                result.verdict = Verdict::Inconclusive;
                result.detail = "DROPPED PREMISE -- " + withdrawn +
                                ". The refutation is withdrawn";
                std::cerr
                    << "\n"
                    << "*** DROPPED PREMISE ***********************************"
                       "*********************\n"
                    << "property: " << monitor.property << "\n"
                    << "engine:   "
                    << (options.engine.empty() ? "bounded model checking"
                                               : options.engine)
                    << ", bound " << options.bound << "\n"
                    << withdrawn << ".\n"
                    << "The refutation is WITHDRAWN and this attempt is "
                       "recorded `unknown'. Re-run this\n"
                    << "landing on another engine before reading anything "
                       "into it.\n"
                    << "*******************************************************"
                       "*********************\n\n";
            } else if (result.verdict == Verdict::Refuted && !livenessSkipped.empty()) {
                // A counterexample found without a liveness assumption the
                // question included is not a counterexample to the question.
                result.verdict = Verdict::Inconclusive;
                result.detail = "DROPPED PREMISE -- liveness assumption `" + livenessSkipped.front() +
                                "' cannot be enforced as a safety constraint, so the "
                                "counterexample may violate it. The refutation is withdrawn";
            } else if (result.verdict == Verdict::Refuted &&
                       !passedThrough.empty()) {
                markDropped(Granted{passedThrough});
                result.verdict = Verdict::Inconclusive;
                result.detail =
                    "DROPPED PREMISE -- the engine declined the assumption `" +
                    passedThrough +
                    "' and answered without it. Assumptions are supposed to "
                    "reach this engine as transition-system constraints, "
                    "which it cannot decline; this one did not, so the answer "
                    "is not about the question that was asked";
                std::cerr
                    << "\n"
                    << "*** DROPPED PREMISE ***********************************"
                       "*********************\n"
                    << "property: " << monitor.property << "\n"
                    << "the engine declined the assumption `" << passedThrough
                    << "' and carried on without\n"
                    << "it. An assumption reached the engine as an SVA "
                       "property rather than as a\n"
                    << "spliced monitor automaton -- see the pass-through "
                       "tripwire in\n"
                    << "src/prove/MonitorProof.cpp. This attempt is recorded "
                       "`unknown'.\n"
                    << "*******************************************************"
                       "*********************\n\n";
            }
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
