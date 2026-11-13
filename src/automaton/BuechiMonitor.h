// BuechiMonitor: a property as a monitor automaton, which is the form we
// transport across the hierarchy.
//
// A property could be moved down an edge by rewriting its syntax tree, and
// for simple properties that is the same thing. The automaton is the better
// object for two reasons.
//
// First, its atomic propositions are plain word-level expressions over design
// signals, with nothing temporal left in them. Moving the property to a child
// is then a substitution on those atoms and nothing else: the states and the
// transition relation are not touched. So the transported property accepts
// the corresponding language by construction, rather than by an argument
// about how each temporal operator was rewritten.
//
// Second, the automaton is what an unbounded engine needs anyway. A monitor
// spliced into the transition system turns "does this property hold" into a
// reachability question, which k-induction, BDD and IC3 can all answer;
// bounded unwinding of the SVA is not the only option.
//
// Note the polarity. Following the underlying engine, the automaton is built
// for the NEGATION of the property, so it accepts exactly the traces that
// violate it and `errorSignal` means the property has failed. Do not read
// `errorSignal` as "the property holds here".
//
// Building a monitor shells out to Spot's `ltl2tgba`. Spot is GPL-3 and is
// not part of this repository; it is called as a separate program. When it is
// absent, or when the property falls outside the fragment that maps to LTL,
// monitors() reports that property as unsupported instead of failing the run
// — a design will generally have some properties that convert and some that
// do not.

#ifndef VEVAL_AUTOMATON_BUECHIMONITOR_H
#define VEVAL_AUTOMATON_BUECHIMONITOR_H

#include <util/std_expr.h>

#include <iosfwd>
#include <map>
#include <optional>
#include <string>
#include <vector>

class message_handlert;
class transition_systemt;

namespace veval {
namespace automaton {

// The first four-state-sensitive construct, or empty for the supported
// two-state subset. This inspection never builds a monitor or starts Spot.
std::string xzConstruct(const exprt&);

// A refused transport has two empty monitors. Share their initial state
// expression instead of allocating a new IREP map for every property/edge
// pair. IREP copy-on-write keeps later state assignments independent.
inline const symbol_exprt& emptyMonitorState() {
    static const symbol_exprt state{irep_idt{}, typet{}};
    return state;
}

struct Monitor {
    // The property this monitor came from, as the design names it.
    std::string property;

    // A RESET-CONTRACT entry rather than an ordinary property (PLAN-3a W1).
    //
    // The chip's top boundary states, once, what its host promises about
    // reset: for coral-npu, that `rstn' is asserted at the initial instant.
    // That is an ENVIRONMENT FACT, not intent -- it is never counted as a
    // property of the hardware, never appears in a chip table, and carries no
    // semantic class.
    //
    // The body is read AT THE INITIAL INSTANT ONLY. SVA has no spelling for
    // "at time zero", so the entry is written `assume property (@(posedge
    // clk) <reset is asserted>)' -- the transport channel -- and this flag is
    // what says the sentence means cycle 0 and not every cycle. Reading it as
    // an ordinary assumption would forbid the design from ever leaving reset,
    // which makes every held-in-reset property vacuous; that is exactly the
    // damage EBMC's one-shot `--reset' does from the other side, and the
    // ruling (D1, 2026-08-02) excludes both.
    //
    // Set from the entry's LABEL: `reset_contract...' and nothing else. The
    // section banner that documents it is a comment, and comments do not
    // survive elaboration, so the label is the only channel a property has
    // into the tool. See resetContractLabel().
    bool isResetContract = false;

    // An `assume' rather than an `assert'.
    //
    // The distinction survives transport and matters at the far end. An
    // assertion carried into a child is an property ON that child. An
    // assumption carried into it is an ENVIRONMENT CONSTRAINT: something the
    // module may rely on because the boundary specification says the rest of
    // the design guarantees it. A module verified alone needs an environment
    // model, and hand-writing one is where most of the work in modular
    // verification goes; transport supplies it from the same source as the
    // properties.
    bool isAssumption = false;
    // What the frontend made of the property, before conversion. Kept so a
    // reader can see what was converted.
    std::string sourceExpr;

    // The same thing as a tree, and it travels: substituteAtoms applies the
    // substitution to it alongside the automaton, so at a landing this IS the
    // property in the landing's naming. It exists for exactly one consumer --
    // the module_spec.sv writer, which needs compilable SVA over the child's
    // names, and a monitor automaton cannot be turned back into SVA. The
    // automaton stays the thing that is transported and proved; this is the
    // thing that is PRINTED, and the round-trip check is what ties the two.
    exprt sourceProperty = nil_exprt{};

    // The frontend's original SVA shape, carried under the same substitutions
    // as sourceProperty. A cover pass needs the antecedent as written, before
    // normalisation rewrites an implication into an equivalent disjunction.
    exprt originalProperty = nil_exprt{};

    // The automaton's own state. Not a design signal, and never substituted.
    symbol_exprt stateSymbol = emptyMonitorState();
    // Constraints over stateSymbol and the design's signals.
    //
    // `trans' CARRIES THE ABORT for a property written `disable iff (C)':
    // it reads `C ? (the next state is an initial state) : <the automaton>',
    // so every cycle at which C holds kills whatever attempt was in flight.
    // The condition is read at every cycle of the window that way, which is
    // what SVA means and what the vendored normalisation does not do. See
    // monitors() in the .cpp.
    exprt init, trans;
    // True on a trace that violates the property.
    //
    // The other half of the abort lives here: for a `disable iff (C)'
    // property this line carries `&& !C', so an attempt may not be reported
    // as failing on a cycle at which C holds.
    exprt errorSignal;
    // Non-false when the property has a liveness part.
    exprt livenessSignal;

    // Upper bound on encoded states, saturated at size_t's maximum. Safety
    // monitors use one bit per NFA state, representing a set of active runs.
    std::size_t stateCount() const;

    // Every accepting state has an unconditional self-loop, so the property
    // is decided by reachability alone.
    bool isSafetyOnly() const { return livenessSignal.is_false(); }

    // The signals the `disable iff' condition mentions.
    //
    // Kept apart from the rest because they fail differently. An abort
    // condition that cannot be carried does not make the property partly
    // true of the child -- it makes the transported property abort on a
    // condition the child does not have, which is not the property that was
    // written. `partition_a' inside PLENA's FP adder is the shape: a purely
    // combinational submodule with no reset port at all, so
    // `disable iff (rst)' has nowhere to land, while the observation itself
    // carries perfectly.
    //
    // Read from the ORIGINAL expression, which is where the abort survives
    // as an abort: the vendored normalisation folds it into ordinary boolean
    // structure and the distinction is gone in `normalized_expr'. monitors()
    // reads the same original to take the condition back off that fold and
    // re-apply it to `trans' and `errorSignal' above; this list is the
    // TRANSPORT's separate interest in it -- which signals have to be carried
    // for the guard to still mean what it says.
    std::vector<symbol_exprt> abortAtoms;

    // The assertion's abort was removed at an earlier binding. This is a
    // stronger obligation, never an automatically granted assumption.
    bool abortDropped = false;

    // This assertion monitor guesses one launch/antecedent match. Negating
    // its error is not an exact environment constraint over all launches.
    bool hasLocalVariables = false;

    // Design signals the atomic propositions mention, in a stable order.
    // These, and only these, are what a transport substitutes.
    std::vector<symbol_exprt> atomSymbols() const;
};

inline const Monitor& emptyMonitor() {
    static const Monitor monitor;
    return monitor;
}

struct UnsupportedProperty {
    std::string property;
    std::string reason;
    // What the refused entry was, so an inventory can tell a refused
    // assertion from a refused assumption.
    bool isAssumption = false;
    bool isResetContract = false;
};

struct MonitorSet {
    std::vector<Monitor> monitors;
    std::vector<UnsupportedProperty> unsupported;
    // By property: the net of its source `@(posedge X)' as the design names
    // it (`top.clk'), when read back. Kept here, once per property, rather
    // than in Monitor, which every transport row copies.
    std::map<std::string, std::string> samplingClocks;
};

// Is this property's name the name of a reset-contract entry?
//
// THE SPEC SYNTAX, in one sentence: an entry whose label begins with
// `reset_contract' is a reset-contract entry, and everything else is not.
// `name' may be hierarchical (`rvvcore_spec.reset_contract_power_on'); only
// the last component is read.
//
// A convention rather than a keyword because a comment cannot cross
// elaboration and a side table would drift from the corpus -- the same reason
// the kind sections carry their provenance in the specification itself. It
// fails loudly rather than quietly: an entry meant as a reset contract but
// labelled otherwise lands in a kind section with no `semantic_class:' line,
// and scripts/table.py stops on it.
bool resetContractLabel(const std::string& name);

// Can a `disable iff (C) property' be compiled exactly here? The abort is
// applied at the automaton's error line, and Spot's minimised automaton may
// report a failure before the SVA attempt's window ends, so C would be checked
// over too short a window (srcProof/Automaton B1). True only for bodies whose
// failure can be reported no earlier than the window end; the rest are
// refused until the encoding is ruled on (docs/PLAN.md section 4).
bool abortWindowExact(const exprt& property);

// Remove the exact outer abort encoding installed by monitors(). Refuse
// assumptions, reset contracts, and any monitor whose encoding disagrees.
std::optional<Monitor> withoutAbort(const Monitor& monitor);

// Would the vendored engine THROW THIS ASSUMPTION AWAY if it were handed the
// SVA sentence rather than the automaton?
//
// This project never finds out the hard way: prove/MonitorProof.cpp splices
// every assumption in as a monitor automaton whose error line is constrained,
// so what the engine receives is a transition-system invariant and not an
// `sva_assume' property it could decline. The predicate exists for the OTHER
// end of the tool -- the generated `<module>_spec.sv', which prints the same
// assumptions as SVA text and whose header tells a reader to run
// `ebmc <prereqs> <this file> --top <wrapper>'. On that route the engine does
// decline, and declines QUIETLY:
//
//   k-induction  third_party/hw-cbmc/src/ebmc/k_induction.cpp:196-201 marks
//                the assumption UNSUPPORTED and carries on without it. Since
//                6.0 it also demotes any refutation to INCONCLUSIVE
//                (k_induction.cpp:223-230), so the damage is a wasted budget
//                rather than a false counterexample -- but only for THIS
//                engine.
//   BDD          third_party/hw-cbmc/src/ebmc/bdd_engine.cpp:809-831 uses an
//                assumption only when it is `sva_always' over a state
//                predicate, and says NOTHING about the ones it skips: they
//                are still printed `ASSUMED' in the results table while the
//                assertion beside them is refuted without them. That is a
//                false counterexample presented as if the premise held.
//   IC3          declines the whole run ("no support for assumptions").
//
// The shape both engines accept is the same one k_inductiont::supported()
// tests for, so this mirrors it: `always p' (or AG/G) with no temporal
// operator left inside p. `a |=> b' is not that shape; `a |-> b' folds into
// it and is.
//
// Takes the NORMALISED expression -- Monitor::sourceProperty -- because that
// is what the engine's own test is applied to.
//
// A property that keeps its `disable iff' head is not `sva_always' and so is
// reported here as dropped, which is the truth twice over: the vendored
// k-induction declines it as an assumption, AND the vendored normalisation it
// would go through first re-introduces the `C or BODY' fold this tool exists
// to stop using. The product's `run ebmc on this file yourself' route
// therefore does not inherit veval's own abort semantics, and the warning is
// where that is said.
bool engineDropsAsAssumption(const exprt& normalized);

// Convert every property of the design into a monitor.
MonitorSet monitors(const transition_systemt&, message_handlert&);

// Substitute design signals throughout the atomic propositions. The state
// symbol, the states and the transition structure are left alone, which is
// what makes the result the same automaton over a renamed alphabet.
//
// Symbols absent from `substitution` are kept as they are; it is the
// caller's job to decide whether a monitor that still mentions signals
// outside the child is usable.
Monitor substituteAtoms(const Monitor&,
                        const std::map<irep_idt, exprt>& substitution);

// Build the bounded-cover question for an implication's antecedent: an
// assertion that the antecedent is never reached. A bounded refutation of the
// returned monitor therefore means the antecedent WAS reached. Returns no
// monitor when the source is not an implication or its antecedent is temporal.
std::optional<Monitor> antecedentCoverMonitor(const Monitor&,
                                              message_handlert&,
                                              std::string& refusal);

// Keep only the properties whose name contains one of `patterns'. An empty
// pattern list keeps everything.
//
// This is not a convenience. Industrial RTL carries its own immediate
// assertions -- PLENA's vector machine elaborates to 599 properties, of
// which 592 are `assert' statements inside its arithmetic, replicated by
// generate loops. A measurement of a hand-written gold spec has to be able
// to say which properties it means, or it measures the design's own
// assertions instead.
MonitorSet filter(MonitorSet, const std::vector<std::string>& patterns);

// A run over some of the boundary's assertions: those whose label (the last
// name component) is exactly one of `labels', with every assumption and
// reset contract kept, so the selected checks keep their whole environment.
// A label that names no assertion is an error.
MonitorSet selectAssertions(MonitorSet, const std::vector<std::string>& labels);

void writeText(const MonitorSet&, std::ostream&);
void writeJson(const MonitorSet&, std::ostream&);

}  // namespace automaton
}  // namespace veval

#endif  // VEVAL_AUTOMATON_BUECHIMONITOR_H
