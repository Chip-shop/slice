#include "Environment.h"

#include "../frontend/ElaboratedDesign.h"
#include "../frontend/TypedPrint.h"
#include "../transport/ModuleSpec.h"

#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/format_expr.h>
#include <util/namespace.h>
#include <util/replace_expr.h>
#include <util/std_expr.h>
#include <util/symbol.h>

#include <ebmc/transition_system.h>
#include <temporal-logic/temporal_logic.h>
#include <trans-word-level/next_symbol.h>
#include <verilog/expr2verilog.h>

#include <algorithm>
#include <functional>
#include <iostream>
#include <optional>
#include <set>
#include <sstream>
#include <utility>

namespace veval {
namespace prove {

namespace {

std::string display(const irep_idt& id) {
    return frontend::displayName(id2string(id));
}

std::string lastComponent(const std::string& name) {
    auto dot = name.rfind('.');
    return dot == std::string::npos ? name : name.substr(dot + 1);
}

// A premise as the fingerprint sees it. Never read by a person, so it keeps
// the full hierarchical naming and whatever spelling format() uses -- what it
// has to be is the SAME string for the same premise on the next run.
std::string asString(const exprt& expr) {
    std::ostringstream out;
    out << format(expr);
    return out.str();
}

// --- the reset contract (W1) ------------------------------------------------

// Is this expression a state predicate -- something with a truth value at one
// instant, with nothing temporal in it?
//
// The gate on a reset contract's body. A cycle-0 premise is a constraint on
// ONE state, so a body carrying `until' or a delay has no meaning as one, and
// silently taking its top-level operand would feed the engine a sentence
// nobody wrote. Such an entry is refused (and said aloud) rather than
// guessed at.
bool statePredicate(const exprt& expr) {
    if (expr.id() == ID_next_symbol) return false;
    if (is_temporal_operator(expr)) return false;
    for (const auto& op : expr.operands())
        if (!statePredicate(op)) return false;
    return true;
}

}  // namespace

// The state predicate inside a reset-contract entry's body, or nothing.
//
// The entry is written `assume property (@(posedge clk) <predicate>)', which
// the frontend normalises to `sva_always(<predicate>)'. The `always' is an
// artefact of the only SVA spelling available -- there is none for "at time
// zero" -- and the kind is what carries the meaning. So the always is peeled
// off and its operand is the premise. Exported (declared in Environment.h)
// so the premise-validation pass reads the entry with the same eyes.
std::optional<exprt> resetContractStatePredicate(const exprt& body) {
    exprt inner = body;
    if (inner.id() == ID_sva_always || inner.id() == ID_G ||
        inner.id() == ID_AG) {
        if (inner.operands().size() != 1) return std::nullopt;
        inner = to_unary_expr(inner).op();
    }
    if (!statePredicate(inner)) return std::nullopt;
    return inner;
}

namespace {

// --- structural clamps (W2b) ------------------------------------------------

// Every `symbol == expression' of the parent's invariant, as a lookup.
//
// Built ONCE for the whole run and keyed by the symbol, because the shape
// this replaces -- rescanning the invariant per port -- is the quadratic
// habit that has cost this project four runs (Agent.md rule 9).
using Definitions = std::map<irep_idt, exprt>;

Definitions definitions(const transition_systemt& system) {
    Definitions defined;

    std::function<void(const exprt&)> walk = [&](const exprt& expr) {
        if (expr.id() == ID_and) {
            for (const auto& op : expr.operands()) walk(op);
            return;
        }
        if (expr.id() != ID_equal || expr.operands().size() != 2) return;
        const auto& lhs = to_binary_expr(expr).op0();
        const auto& rhs = to_binary_expr(expr).op1();
        // The written direction only, and only where one side is a plain
        // symbol: `assign w = e' is emitted as `w == e', and reading it
        // backwards would make every constant a definition of everything.
        if (lhs.id() == ID_symbol && rhs.id() != ID_symbol)
            defined.emplace(to_symbol_expr(lhs).get_identifier(), rhs);
        else if (rhs.id() == ID_symbol && lhs.id() != ID_symbol)
            defined.emplace(to_symbol_expr(rhs).get_identifier(), lhs);
        else if (lhs.id() == ID_symbol && rhs.id() == ID_symbol)
            // A pure rename. Recorded in the written direction so an alias
            // chain (`queue_capacity_internal = _11_ = _09_') can be walked;
            // emplace keeps the first, so a symbol never gets two.
            defined.emplace(to_symbol_expr(lhs).get_identifier(), rhs);
    };

    walk(system.trans_expr.invar());
    return defined;
}

// Follow renames until something that is not a bare symbol, or the budget
// runs out. The budget is what makes a combinational loop terminate.
exprt resolved(const exprt& expr, const Definitions& defined, int budget) {
    exprt current = expr;
    while (budget-- > 0 && current.id() == ID_symbol) {
        auto found = defined.find(to_symbol_expr(current).get_identifier());
        if (found == defined.end()) return current;
        current = found->second;
    }
    return current;
}

// The value under a widening. Yosys writes the comparison of a 4-bit signal
// against 8 as `{28'h0, x} > 32'd8', and the clamp is only recognisable once
// both sides are talking about `x'. Only ZERO-widening is peeled: a
// sign-extension changes which values the comparison is about.
exprt widened(const exprt& expr) {
    exprt current = expr;
    for (int guard = 0; guard < 8; guard++) {
        if (current.id() == ID_typecast && current.operands().size() == 1) {
            const auto& inner = to_unary_expr(current).op();
            // Widening an UNSIGNED value keeps its value, and Verilog's own
            // integer promotion is where this comes from: `remaining_count >
            // 4'd8' is elaborated as a comparison in 32-bit signed, so the
            // signal under the comparison and the signal in the else arm are
            // the same net with a cast in between. Narrowing, and anything
            // starting from a signed value, may change the value and stops
            // here.
            if (inner.type().id() != ID_unsignedbv) return current;
            const auto from = to_unsignedbv_type(inner.type()).get_width();
            if (current.type().id() == ID_unsignedbv) {
                if (to_unsignedbv_type(current.type()).get_width() < from)
                    return current;
            } else if (current.type().id() == ID_signedbv) {
                // Strictly wider, or the sign bit is one of the value's own.
                if (to_signedbv_type(current.type()).get_width() <= from)
                    return current;
            } else {
                return current;
            }
            current = inner;
            continue;
        }
        if (current.id() == ID_concatenation && current.operands().size() == 2) {
            const auto& high = current.operands()[0];
            const auto value = numeric_cast<mp_integer>(high);
            if (!value.has_value() || *value != 0) return current;
            current = current.operands()[1];
            continue;
        }
        return current;
    }
    return current;
}

// One signal, under whatever wideners and RENAMES stand between the
// expression and it.
//
// The renames are why this exists. `assign w = v' puts both names in the
// invariant, and the two ends of a clamp reach the net by different routes:
// the else arm is followed through the parent's own port to the wrapper's
// `remaining_count', the comparison's operand is not followed at all. Two
// names for one net compared as strings is a clamp not recognised, which is
// how this read on the first measurement. Only symbol-to-symbol definitions
// are followed -- a rename is an identity, and anything else is logic.
exprt canonicalSignal(const exprt& expr, const Definitions& defined) {
    exprt current = widened(expr);
    for (int guard = 0; guard < 16; guard++) {
        if (current.id() != ID_symbol) return current;
        auto found = defined.find(to_symbol_expr(current).get_identifier());
        if (found == defined.end()) return current;
        auto next = widened(found->second);
        if (next.id() != ID_symbol) return current;
        current = next;
    }
    return current;
}

bool sameSignal(const exprt& a, const exprt& b, const Definitions& defined) {
    const auto left = canonicalSignal(a, defined);
    const auto right = canonicalSignal(b, defined);
    if (left.id() != ID_symbol || right.id() != ID_symbol) return false;
    return to_symbol_expr(left).get_identifier() ==
           to_symbol_expr(right).get_identifier();
}

// The upper bound a min-clamp puts on its result, or nothing.
//
// FOUR SHAPES and no more, all of them the same clamp written differently:
//
//     x >  K ? K : x        x <  K ? x : K
//     x >= K ? K : x        x <= K ? x : K
//
// with the comparison's operands in either order. In every one of them the
// result is at most K by inspection of the expression alone: the true arm IS
// K, and the false arm is the very value the comparison just bounded. That is
// the whole soundness argument, and it is why the two sides must be the same
// signal and the two constants the same number -- a clamp whose arms disagree
// would need a reachability argument, and this file does not make those.
//
// THE TWO ARMS ARE READ AT DIFFERENT DEPTHS, and that is deliberate. The
// constant arm is followed through renames until something that is not a
// name, because a constant can sit behind one (`assign _12_ = 4'h8'). The
// SIGNAL arm is not: it is handed to canonicalSignal exactly as the ternary
// wrote it, and canonicalSignal stops at the LAST NAME on the chain, which is
// the same place it stops for the comparison's operand. Resolving the signal
// arm first is what broke this on the real netlist -- coral's compared signal
// is a sibling instance's output port and is a bit-select inside that
// instance, so the arm resolved all the way to `extractbits(backend._059_, 0)'
// while the comparison's operand stopped at the name `remaining_count_cq2rvs',
// and one net read at two depths is not equal to itself
// (test/tools/derived_premise_netlist_unit.sv is that shape, and fails
// without this). Comparing at the same depth is not a weakening: an arm that
// is not the compared net still canonicalises to something else and is still
// refused.
std::optional<mp_integer> clampBound(const exprt& driver,
                                     const Definitions& defined) {
    const auto expr = resolved(driver, defined, 8);
    if (expr.id() != ID_if || expr.operands().size() != 3) return std::nullopt;

    const auto& condition = resolved(expr.operands()[0], defined, 8);
    const auto& whenTrue = expr.operands()[1];
    const auto& whenFalse = expr.operands()[2];

    if (condition.operands().size() != 2) return std::nullopt;
    auto relation = condition.id();
    exprt signalSide = condition.operands()[0];
    exprt boundSide = condition.operands()[1];

    // `K < x' is `x > K' read from the other end.
    if (numeric_cast<mp_integer>(widened(signalSide)).has_value()) {
        std::swap(signalSide, boundSide);
        if (relation == ID_lt) relation = ID_gt;
        else if (relation == ID_le) relation = ID_ge;
        else if (relation == ID_gt) relation = ID_lt;
        else if (relation == ID_ge) relation = ID_le;
    }

    const auto bound = numeric_cast<mp_integer>(widened(boundSide));
    if (!bound.has_value()) return std::nullopt;

    // Which arm has to be the constant, and which the compared signal.
    const exprt* constantArm = nullptr;
    const exprt* signalArm = nullptr;
    if (relation == ID_gt || relation == ID_ge) {
        constantArm = &whenTrue;
        signalArm = &whenFalse;
    } else if (relation == ID_lt || relation == ID_le) {
        constantArm = &whenFalse;
        signalArm = &whenTrue;
    } else {
        return std::nullopt;
    }

    const auto arm =
        numeric_cast<mp_integer>(widened(resolved(*constantArm, defined, 8)));
    if (!arm.has_value() || *arm != *bound) return std::nullopt;
    if (!sameSignal(*signalArm, signalSide, defined)) return std::nullopt;

    return *bound;
}

// --- assembling ------------------------------------------------------------

std::string bareName(const symbol_exprt& symbol) {
    return lastComponent(display(symbol.get_identifier()));
}

// An expression in the names the child module itself uses, for a premise line
// a reader (or the SBY wrapper) must be able to state inside that module.
std::string localText(exprt expr, const namespacet& ns) {
    std::function<void(exprt&)> rename = [&](exprt& e) {
        if (e.id() == ID_symbol) {
            auto& symbol = to_symbol_expr(e);
            symbol.set_identifier(bareName(symbol));
            return;
        }
        for (auto& operand : e.operands()) rename(operand);
    };
    rename(expr);
    // With its casts: the printer drops an implicit one, and the SBY wrapper
    // assumes this text as written.
    return expr2verilog(frontend::prepareTypedPrint(expr), ns);
}

}  // namespace

std::map<std::string, InstanceEnvironment> environment(
    const std::vector<transport::Transport>& transports,
    const std::vector<transport::InstanceEdge>& edges,
    const transition_systemt& system, const namespacet& ns) {
    std::map<std::string, InstanceEnvironment> byInstance;
    // Sorted so the digest does not depend on the order edges and transports
    // happen to be produced in; a fingerprint that moves on its own would
    // retire every verdict on every run.
    std::map<std::string, std::set<std::string>> digestLines;

    // A RESET CONTRACT THAT LANDED AND FED NOTHING, said aloud.
    //
    // Every `continue' in the loop below is a landing that produced no
    // premise, and each of them used to be silent. That is the wrong kind of
    // quiet: the entry was written to decide something, the properties it was
    // meant to decide come back refuted, and nothing anywhere connects the
    // two. Dropping the premise stays the sound direction -- one premise
    // fewer never makes a proof succeed -- so nothing here changes what the
    // run does.
    //
    // Aggregated by (label, reason) rather than printed per landing: a chip
    // boundary's contract lands on every instance the reset reaches (coral:
    // 1085), and a diagnostic that can print a thousand lines is a
    // diagnostic that gets filtered out of the log.
    struct Dropped {
        std::size_t landings = 0;
        std::vector<std::string> examples;
    };
    std::map<std::pair<std::string, std::string>, Dropped> dropped;
    auto drop = [&dropped](const std::string& property,
                           const std::string& reason,
                           const std::string& instance) {
        auto& record = dropped[{property, reason}];
        record.landings++;
        if (record.examples.size() < 3) record.examples.push_back(instance);
    };

    // W1: the reset contract, wherever it landed.
    for (const auto& row : transports) {
        if (!row.isResetContract) continue;
        // Not a landing at all: the property never reached this instance, so
        // there is nothing here to have swallowed. Warning per blocked row
        // would say `no premise' about every module a reset does not reach.
        if (row.result == transport::TransportResult::Blocked || !row.placed) continue;
        // The same gate every assumption passes: a landing whose round trip
        // failed would constrain the child with a sentence nobody wrote, and
        // a wrong assumption is the one error that makes proofs succeed.
        if (!row.roundTrips) {
            drop(row.property,
                 "its round trip failed here, so the sentence that would be "
                 "fed is not the one the boundary wrote",
                 row.instance);
            continue;
        }
        // And the direction gate the assumption channel applies: every signal
        // it names arrives through an input of this instance, so the module
        // cannot violate it. A "reset contract" over something the child
        // drives would be a constraint on the child's own output, which is
        // not an environment fact whatever it is labelled.
        if (!row.isAssumptionHere) {
            drop(row.property,
                 row.isAssumption
                     ? "it names a signal this instance DRIVES, so it is not "
                       "a fact about this instance's environment"
                     : "it is an `assert' over a signal this instance DRIVES; "
                       "the reserved `reset_contract' prefix makes it neither "
                       "an obligation nor a premise",
                 row.instance);
            continue;
        }

        // A `disable iff' entry lands here too, and lands in the branch
        // below. That is deliberate: since 2026-08-11 `sourceProperty' keeps
        // the abort at the head of the property instead of folding it into a
        // disjunct, so a reset contract written `disable iff (C) <reset is
        // asserted>' is no longer a state predicate and is DROPPED, by name,
        // with its reason. It should be: a sentence that aborts on a
        // condition is not a statement about the initial instant, and the old
        // fold quietly turned it into one. No spec in the corpus writes such
        // a contract -- all four are bare booleans -- so nothing moves today.
        auto predicate = resetContractStatePredicate(row.monitor.sourceProperty);
        if (!predicate.has_value()) {
            drop(row.property,
                 "its body is not a state predicate, so it has no reading at "
                 "the initial instant",
                 row.instance);
            continue;
        }

        Premise premise;
        premise.when = Premise::When::Initial;
        premise.source = Premise::Source::ResetContract;
        premise.constraint = *predicate;
        // The predicate itself, in the module's own port names: the SBY
        // wrapper used to guess the reset port and its polarity from names
        // (`rstn', `rst', ...), and with two reset-like ports it assumed
        // the wrong one.
        premise.shown = "reset asserted at the initial instant, from `" +
                        row.property + "' (predicate: " + localText(*predicate, ns) + ")";
        premise.digestLine = "initial: " + asString(*predicate);
        byInstance[row.instance].premises.push_back(std::move(premise));
        digestLines[row.instance].insert("initial: " + asString(*predicate));
    }

    for (const auto& [what, record] : dropped) {
        std::cerr << "reset contract `" << what.first
                  << "' fed no initial premise at " << record.landings
                  << " landing(s): " << what.second << " -- ";
        for (std::size_t i = 0; i < record.examples.size(); i++)
            std::cerr << (i == 0 ? "" : ", ") << record.examples[i];
        if (record.landings > record.examples.size())
            std::cerr << ", and " << (record.landings - record.examples.size())
                      << " more";
        std::cerr << "\n";
    }

    const auto defined = definitions(system);

    for (const auto& edge : edges) {
        // W2a: what the design itself ties off. Read from the one function
        // the product's own tie-off lines are read from.
        for (const auto& binding :
             veval::transport::constantInputBindings(edge, ns)) {
            if (binding.port.type() != binding.value.type()) continue;
            Premise premise;
            premise.when = Premise::When::Always;
            premise.source = Premise::Source::TieOff;
            premise.constraint = equal_exprt{binding.port, binding.value};
            premise.shown = bareName(binding.port) + " == " +
                            expr2verilog(binding.value, ns) +
                            " (the design's own tie-off)";
            premise.digestLine = "always: " + asString(premise.constraint);
            digestLines[edge.instance].insert(premise.digestLine);
            byInstance[edge.instance].premises.push_back(std::move(premise));
        }

        // W2b: what the parent's own driving expression clamps.
        std::set<irep_idt> seen;
        const auto prefix = edge.instance + '.';
        for (const auto& binding : edge.bindings) {
            if (binding.isOutput) continue;
            if (binding.kind != veval::transport::BindingKind::Whole) continue;

            const auto id = binding.port.get_identifier();
            const auto shown = display(id);
            if (shown.compare(0, prefix.size(), prefix) != 0 ||
                shown.find('.', prefix.size()) != std::string::npos)
                continue;
            if (!seen.insert(id).second) continue;

            const symbolt* symbol = nullptr;
            if (ns.lookup(id, symbol) || !symbol->is_input) continue;
            // Unsigned only. `<=' on a signed type is a different question
            // and a one-sided bound would say nothing about it.
            if (binding.port.type().id() != ID_unsignedbv) continue;

            auto bound = clampBound(binding.parentExpr, defined);
            if (!bound.has_value()) continue;

            const auto width =
                to_unsignedbv_type(binding.port.type()).get_width();
            // A bound the port's own width already implies is the field-width
            // tautology the R3 audit deleted from the corpus; it is not
            // written here either.
            mp_integer widest = 1;
            for (std::size_t bit = 0; bit < width; bit++) widest *= 2;
            widest -= 1;
            if (*bound < 0 || *bound >= widest) continue;

            Premise premise;
            premise.when = Premise::When::Always;
            premise.source = Premise::Source::Clamp;
            const auto limit = from_integer(*bound, binding.port.type());
            premise.constraint =
                binary_relation_exprt{binding.port, ID_le, limit};
            premise.shown = bareName(binding.port) + " <= " +
                            expr2verilog(limit, ns) +
                            " (the parent drives it through a clamp)";
            premise.digestLine = "always: " + asString(premise.constraint);
            digestLines[edge.instance].insert(premise.digestLine);
            byInstance[edge.instance].premises.push_back(std::move(premise));
        }
    }

    // THE ASSUMPTIONS GO INTO THE DIGEST TOO, though they are not premises in
    // this sense -- they are spliced in as monitors, not as expressions. They
    // are as much of what an attempt stood on as any clamp is, and leaving
    // them out is the gap this closes: adding or editing an assumption used
    // to leave every verdict at the instance in place, answering a question
    // that had changed.
    for (const auto& row : transports) {
        if (!veval::transport::usableAsAssumption(row)) continue;
        digestLines[row.instance].insert(
            "assumed: " + row.property + " " +
            veval::transport::propertyFingerprint(row, ns));
    }

    for (const auto& [instance, lines] : digestLines) {
        std::string digest;
        for (const auto& line : lines) digest += line + "\n";
        byInstance[instance].digest = std::move(digest);
    }
    return byInstance;
}

Environment forChild(const InstanceEnvironment& instanceEnvironment,
                     const std::string& instance,
                     const std::string& childTop) {
    Environment environment;
    const auto instancePrefix = instance + '.';

    for (const auto& premise : instanceEnvironment.premises) {
        const auto shown = (premise.when == Premise::When::Initial ? "initial: "
                                                                 : "always:  ") + premise.shown;
        // The same rename transport::rerootToChild performs on a monitor:
        // `top.u_c1.port' is `<childTop>.port' in the child's own
        // elaboration. A premise mentioning anything outside the instance is
        // dropped rather than renamed -- it would name nothing in the child,
        // become a free variable, and constrain the wrong thing.
        replace_mapt map;
        bool outside = false;

        std::function<void(const exprt&)> gather = [&](const exprt& expr) {
            if (expr.id() == ID_symbol || expr.id() == ID_next_symbol) {
                const auto id = expr.get(ID_identifier);
                const auto shown = display(id);
                if (shown.compare(0, instancePrefix.size(), instancePrefix) !=
                    0) {
                    outside = true;
                    return;
                }
                const auto renamed =
                    childTop + '.' + shown.substr(instancePrefix.size());
                if (expr.id() == ID_symbol)
                    map.insert({symbol_exprt{id, expr.type()},
                                symbol_exprt{renamed, expr.type()}});
                else
                    map.insert({next_symbol_exprt{id, expr.type()},
                                next_symbol_exprt{renamed, expr.type()}});
                return;
            }
            for (const auto& op : expr.operands()) gather(op);
        };
        gather(premise.constraint);
        if (outside) {
            environment.rejected.push_back(shown);
            continue;
        }

        auto constraint = premise.constraint;
        replace_expr(map, constraint);
        (premise.when == Premise::When::Initial ? environment.initial
                                                : environment.always)
            .push_back(std::move(constraint));
        // Only now, past the two ways a premise can fail to be fed. What a
        // counterexample header lists has to be what the engine actually
        // stood on.
        environment.shown.push_back(shown);
        (premise.when == Premise::When::Initial ? environment.initialNames
                                               : environment.alwaysNames).push_back(shown);
    }

    return environment;
}

}  // namespace prove
}  // namespace veval
