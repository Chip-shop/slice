#include "../util/JsonEscape.h"
#include "BuechiMonitor.h"
#include "LocalMonitor.h"
#include "Sampling.h"
#include "SafetyMonitor.h"

#include "../frontend/ElaboratedDesign.h"

#include <cstdint>
#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/format_expr.h>
#include <util/mathematical_types.h>
#include <util/replace_expr.h>
#include <util/std_expr.h>

#include <ebmc/ebmc_error.h>
#include <ebmc/ebmc_properties.h>
#include <ebmc/transition_system.h>
#include <temporal-logic/ltl_to_buechi.h>
#include <temporal-logic/normalize_property.h>
#include <trans-word-level/next_symbol.h>
#include <temporal-logic/temporal_logic.h>
#include <verilog/sva_expr.h>

#include <algorithm>
#include <ostream>
#include <functional>
#include <limits>
#include <set>
#include <sstream>

namespace veval {
namespace automaton {

namespace {

std::string asString(const exprt& expr) {
    std::ostringstream out;
    out << format(expr);
    return frontend::displayName(out.str());
}

std::string escape(const std::string& s) {
    return veval::util::jsonEscape(s);
}

// Collects design symbols, skipping the automaton's own state variable and
// the `next` form of it.
void collectAtomSymbols(const exprt& expr, const irep_idt& stateSymbol,
                        std::vector<symbol_exprt>& dest,
                        std::set<irep_idt>& seen) {
    if (expr.id() == ID_symbol) {
        const auto& symbol = to_symbol_expr(expr);
        if (symbol.get_bool("#veval_sva_function_local")) return;
        if (symbol.get_identifier() != stateSymbol &&
            seen.insert(symbol.get_identifier()).second)
            dest.push_back(symbol);
        return;
    }
    // A next-state reference carries the same identifier as the symbol it
    // refers to; the state variable must not leak in through it.
    if (expr.id() == ID_next_symbol) {
        if (expr.get(ID_identifier) != stateSymbol) {
            symbol_exprt as_symbol{expr.get(ID_identifier), expr.type()};
            if (seen.insert(as_symbol.get_identifier()).second)
                dest.push_back(as_symbol);
        }
        return;
    }
    for (const auto& op : expr.operands())
        collectAtomSymbols(op, stateSymbol, dest, seen);
}

}  // namespace

std::size_t Monitor::stateCount() const {
    // The safety monitor is a subset bitmap. Report an upper bound, saturating
    // instead of overflowing for an automaton with a wide bitmap.
    if (stateSymbol.type().id() == ID_unsignedbv) {
        const auto width = to_unsignedbv_type(stateSymbol.type()).get_width();
        return width >= std::numeric_limits<std::size_t>::digits
                   ? std::numeric_limits<std::size_t>::max() : std::size_t{1} << width;
    }
    if (stateSymbol.type().id() == ID_range) {
        const auto size = to_integer_range_type(stateSymbol.type()).size();
        return size > std::numeric_limits<std::size_t>::max()
                   ? std::numeric_limits<std::size_t>::max() : numeric_cast_v<std::size_t>(size);
    }
    return 0;
}

std::vector<symbol_exprt> Monitor::atomSymbols() const {
    std::vector<symbol_exprt> result;
    std::set<irep_idt> seen;
    const auto& state = stateSymbol.get_identifier();
    collectAtomSymbols(trans, state, result, seen);
    collectAtomSymbols(init, state, result, seen);
    collectAtomSymbols(errorSignal, state, result, seen);
    collectAtomSymbols(livenessSignal, state, result, seen);
    std::sort(result.begin(), result.end(),
              [](const symbol_exprt& a, const symbol_exprt& b) {
                  return id2string(a.get_identifier()) <
                         id2string(b.get_identifier());
              });
    return result;
}

// Does this property depend on X or Z?
//
// It must be refused, and refusing it is not a limitation -- it is the
// difference between a sound tool and one that quietly answers a different
// question. `===' and `==?' are lowered to ordinary equality before a monitor
// is built: by the time `normalized_expr' is available, `a === b' and
// `a == b' are the same expression. An author who wrote `===' was
// distinguishing X from 0 and 1; we cannot, so a monitor built from it says
// something the author did not.
//
// The distinction survives in `original_expr' as ID_verilog_case_equality and
// ID_verilog_wildcard_equality, which is where this looks. `$isunknown' does
// not get this far -- it aborts inside the frontend during elaboration -- and
// is handled by patch 0024 rather than here.
std::string xzConstruct(const exprt& expr) {
    // The mark, not the id: by this point `a === b' IS `a = b' and the two
    // are indistinguishable by shape. Patch 0024 attaches the operator that
    // was written as a comment on the lowered expression, which survives
    // copying into original_expr and normalized_expr.
    auto marked = expr.get(ID_C_verilog_xz_sensitive);
    if (!marked.empty()) return id2string(marked);

    // Belt and braces: if a path ever reaches here before lowering, the
    // original ids are still meaningful.
    if (expr.id() == ID_verilog_case_equality) return "===";
    if (expr.id() == ID_verilog_case_inequality) return "!==";
    if (expr.id() == ID_verilog_wildcard_equality) return "==?";
    if (expr.id() == ID_verilog_wildcard_inequality) return "!=?";

    for (const auto& op : expr.operands()) {
        auto found = xzConstruct(op);
        if (!found.empty()) return found;
    }
    return {};
}

namespace {

// The symbols under every `disable iff' in a property, at any depth.
//
// Walked over the original expression: normalisation turns the abort into
// ordinary boolean structure, after which no amount of looking recovers
// which signals were the guard.
void collectAbortAtoms(const exprt& expr, std::vector<symbol_exprt>& into) {
    if (expr.id() == ID_sva_disable_iff ||
        expr.id() == ID_sva_sequence_disable_iff) {
        // Binary, condition first -- sva_abort_exprt(id, condition, property).
        if (!expr.operands().empty()) {
            std::function<void(const exprt&)> gather = [&](const exprt& e) {
                if (e.id() == ID_symbol) {
                    auto symbol = to_symbol_expr(e);
                    for (const auto& seen : into)
                        if (seen.get_identifier() == symbol.get_identifier())
                            return;
                    into.push_back(symbol);
                }
                for (const auto& op : e.operands()) gather(op);
            };
            gather(expr.operands()[0]);
        }
    }
    for (const auto& op : expr.operands()) collectAbortAtoms(op, into);
}

// Is there an abort anywhere under here?
bool hasDisableIff(const exprt& expr) {
    if (expr.id() == ID_sva_disable_iff ||
        expr.id() == ID_sva_sequence_disable_iff)
        return true;
    for (const auto& op : expr.operands())
        if (hasDisableIff(op)) return true;
    return false;
}

// THE ABORT, TAKEN BACK OFF THE VENDORED NORMALISATION.
//
// `disable iff (C) BODY' must kill an evaluation attempt if C holds at ANY
// cycle the attempt occupies (1800-2017 16.12.1). The vendored normaliser
// does not do that: rewrite_disable_iff (third_party/hw-cbmc/src/
// temporal-logic/normalize_property.cpp:112-146) turns the node into
// `C ∨ BODY', which -- under the implicit `always' that is wrapped round it
// afterwards -- reads C at the attempt's FIRST cycle and at no other. The
// compiled sentence is `G(C(t) ∨ BODY(t))', so an attempt that opened while C
// was false is still required to complete even if C arrives in the middle of
// its window.
//
// DIRECTION OF THE ERROR, which is why the fix matters on both kinds of
// entry. `Φ_sva' demands BODY only for windows C never touches; `Φ_rewrite'
// demands it for every window whose first cycle is C-free. The second set of
// obligations strictly contains the first, so
//
//     Φ_rewrite  ⇒  Φ_sva     (the rewrite is STRONGER: under-disabling)
//
// On an ASSERT that makes proofs safe and REFUTATIONS suspect: the
// counterexample may violate only an obligation the rewrite invented. On an
// ASSUME it is the other way round -- the environment is over-constrained, so
// refutations carry and PROOFS may rest on traces the real assumption admits.
// One correction repairs both, because it weakens both by the same disjunct.
//
// So the abort is taken back off the normalised form and re-applied where it
// belongs, at the automaton (see monitors() below). This function does the
// first half: it hands back C and the property WITHOUT the abort, ready to be
// normalised on its own.
//
// THE SHAPE IT ACCEPTS, and nothing else. SVA hangs `disable iff' off the
// head of a property_spec and nowhere else (1800-2017 A.2.10), and the
// implicit `always' of a concurrent assertion is wrapped round the result
// afterwards (verilog_synthesis.cpp:2551-2566), so what arrives here is
// exactly
//
//     [sva_assume] sva_always( sva_disable_iff(C, BODY) )
//
// Anything else -- an abort nested under a temporal operator, two aborts, an
// abort whose condition is itself temporal -- is REFUSED as unsupported
// rather than approximated. A shape this function has not been taught is a
// shape whose per-attempt window it cannot compute, and the only encoding it
// could fall back on is the stronger one this whole comment is about.
enum class AbortShape { None, Split, Refused };

AbortShape splitAbort(const exprt& original, exprt& condition,
                      exprt& bodyProperty, std::string& refusal) {
    if (!hasDisableIff(original)) return AbortShape::None;

    exprt outer = original;
    if (outer.id() == ID_sva_assume && outer.operands().size() == 1)
        outer = to_unary_expr(outer).op();

    bool underAlways = false;
    exprt inner = outer;
    if (inner.id() == ID_sva_always && inner.operands().size() == 1) {
        underAlways = true;
        inner = to_unary_expr(inner).op();
    }

    if (inner.id() != ID_sva_disable_iff || inner.operands().size() != 2) {
        refusal =
            "DISABLE-IFF-SHAPE: the abort is not at the head of the property, "
            "where SVA puts it. Its per-attempt window cannot be computed "
            "from this shape, and the only fallback is the vendored rewrite "
            "`C or BODY', which is STRICTLY STRONGER than what was written";
        return AbortShape::Refused;
    }

    const auto& abort = to_sva_abort_expr(inner);
    condition = abort.condition();
    const auto& body = abort.property();

    if (hasDisableIff(condition) || hasDisableIff(body)) {
        refusal =
            "DISABLE-IFF-SHAPE: more than one `disable iff' in one property; "
            "which attempt each aborts is not decided by this tool";
        return AbortShape::Refused;
    }
    if (has_temporal_operator(condition)) {
        refusal =
            "DISABLE-IFF-SHAPE: the abort condition is temporal. `disable "
            "iff' takes an expression that is evaluated at each cycle of the "
            "attempt (1800-2017 16.6), and a temporal condition has no such "
            "reading here";
        return AbortShape::Refused;
    }
    if (condition.type().id() != ID_bool) {
        refusal =
            "DISABLE-IFF-SHAPE: the abort condition did not arrive as a "
            "boolean, so it cannot be conjoined to the monitor's error line "
            "as written";
        return AbortShape::Refused;
    }

    bodyProperty = underAlways ? static_cast<exprt>(sva_always_exprt{body})
                               : body;
    return AbortShape::Split;
}

}  // namespace

namespace {

exprt peelSequenceProperty(exprt e) {
    while ((e.id() == ID_sva_sequence_property || e.id() == ID_sva_implicit_weak ||
            e.id() == ID_sva_implicit_strong || e.id() == ID_sva_weak ||
            e.id() == ID_sva_strong || e.id() == ID_sva_boolean) &&
           e.operands().size() == 1) {
        exprt op = e.operands()[0];
        e = std::move(op);
    }
    return e;
}

std::optional<exprt> statePredicateExpression(const exprt& expression) {
    const auto e = peelSequenceProperty(expression);
    if (e.type().id() == ID_bool && !has_temporal_operator(e)) return e;
    // An overlapped implication between two state predicates consumes one
    // sample. Preserve its Boolean meaning for the satisfiability check too.
    if ((e.id() == ID_sva_overlapped_implication || e.id() == ID_sva_implies) &&
        e.operands().size() == 2) {
        auto lhs = statePredicateExpression(e.operands()[0]);
        auto rhs = statePredicateExpression(e.operands()[1]);
        if (lhs && rhs) return implies_exprt{*lhs, *rhs};
    }
    return {};
}

bool statePredicate(const exprt& e) {
    return statePredicateExpression(e).has_value();
}

// Is the Boolean skeleton of `b' satisfiable, reading every non-Boolean
// subexpression as an independent proposition -- the view Spot has of it?
bool propositionallySatisfiable(const exprt& expression) {
    const auto predicate = statePredicateExpression(expression);
    if (!predicate) return false;
    const auto& b = *predicate;
    std::vector<exprt> atoms;
    std::function<void(const exprt&)> collect = [&](const exprt& e) {
        if (e.is_true() || e.is_false()) return;
        if (e.id() == ID_and || e.id() == ID_or || e.id() == ID_not || e.id() == ID_implies ||
            e.id() == ID_xor ||
            ((e.id() == ID_equal || e.id() == ID_notequal) && e.operands().size() == 2 &&
             e.operands()[0].type().id() == ID_bool)) {
            for (const auto& op : e.operands()) collect(op);
            return;
        }
        if (std::find(atoms.begin(), atoms.end(), e) == atoms.end()) atoms.push_back(e);
    };
    collect(b);
    if (atoms.size() > 20) return false;  // not decided here: refuse
    std::function<bool(const exprt&, std::uint32_t)> eval = [&](const exprt& e, std::uint32_t v) -> bool {
        if (e.is_true()) return true;
        if (e.is_false()) return false;
        if (e.id() == ID_and) {
            for (const auto& op : e.operands()) if (!eval(op, v)) return false;
            return true;
        }
        if (e.id() == ID_or) {
            for (const auto& op : e.operands()) if (eval(op, v)) return true;
            return false;
        }
        if (e.id() == ID_not) return !eval(e.operands()[0], v);
        if (e.id() == ID_implies) return !eval(e.operands()[0], v) || eval(e.operands()[1], v);
        if (e.id() == ID_xor) {
            bool r = false;
            for (const auto& op : e.operands()) r ^= eval(op, v);
            return r;
        }
        if ((e.id() == ID_equal || e.id() == ID_notequal) && e.operands().size() == 2 &&
            e.operands()[0].type().id() == ID_bool)
            return (eval(e.operands()[0], v) == eval(e.operands()[1], v)) == (e.id() == ID_equal);
        const auto at = std::find(atoms.begin(), atoms.end(), e) - atoms.begin();
        return (v >> at) & 1u;
    };
    for (std::uint32_t v = 0; v < (1u << atoms.size()); ++v)
        if (eval(b, v)) return true;
    return false;
}

}  // namespace

bool abortWindowExact(const exprt& property) {
    if (hasLocalVariables(property)) return localAbortWindowExact(property);
    const auto body = peelSequenceProperty(property);
    // A state predicate: every attempt is one cycle long.
    if (statePredicate(body)) return true;
    // The product printer receives the normalized form of a |=> b:
    // (!a) or (always [1:1] b), or [k:k] for a fixed k-cycle delay.
    // Recognize the same point-window contract
    // when it comes back through the native SVA compiler. Keep the original
    // state-predicate/satisfiability conditions; arbitrary disjunctions and
    // intervals with multiple required cycles do not gain an exemption.
    if ((body.id() == ID_or || body.id() == ID_sva_or) && body.operands().size() == 2) {
        for (unsigned i = 0; i < 2; ++i) {
            const auto antecedent = peelSequenceProperty(body.operands()[i]);
            const auto delayed = peelSequenceProperty(body.operands()[1-i]);
            if (antecedent.id() != ID_not || antecedent.operands().size() != 1 ||
                !statePredicate(antecedent.operands()[0]) ||
                delayed.id() != ID_sva_ranged_always || delayed.operands().size() != 3)
                continue;
            const auto from = numeric_cast<mp_integer>(delayed.operands()[0]);
            const auto to = numeric_cast<mp_integer>(delayed.operands()[1]);
            auto required = peelSequenceProperty(delayed.operands()[2]);
            // `a |=> ##k b' is printed as (!a) or (always [1:1] ##k b).
            // A chain of fixed delays with no intervening requirement still
            // asks for one Boolean predicate at one instant. Do not accept
            // sequence prefixes, alternative delays, or multiple obligations.
            while (required.id() == ID_sva_cycle_delay && required.operands().size() == 4 &&
                   required.operands()[0].is_nil()) {
                const auto lo = numeric_cast<mp_integer>(required.operands()[1]);
                const auto hi = required.operands()[2].is_nil()
                                    ? lo : numeric_cast<mp_integer>(required.operands()[2]);
                if (!lo || !hi || *lo < 0 || *lo != *hi) break;
                required = peelSequenceProperty(required.operands()[3]);
            }
            if (from && to && *from >= 0 && *from == *to && statePredicate(required) &&
                propositionallySatisfiable(required)) return true;
        }
    }
    const bool booleanImplication = body.id() == ID_sva_implies || body.id() == ID_implies;
    if ((body.id() != ID_sva_overlapped_implication &&
         body.id() != ID_sva_non_overlapped_implication && !booleanImplication) ||
        body.operands().size() != 2)
        return false;
    // The printer spells normalized `a |-> ##k b' as `a implies (##k b)'.
    // Property implication has the same trigger only for a state antecedent.
    if (booleanImplication && !statePredicate(body.operands()[0])) return false;
    // One requirement, the same satisfiable b, at one delay or anywhere in a
    // bounded range: b true everywhere meets every open attempt at once, so
    // the automaton can only report an attempt whose own window has ended
    // with b unmet. Anything richer -- two requirements, a constant-false b
    // -- can be reported early (srcProof/Automaton B1).
    const auto consequent = peelSequenceProperty(body.operands()[1]);
    if (statePredicate(consequent)) return propositionallySatisfiable(consequent);
    // `p until q' / `p s_until q' with Boolean p and q: every open attempt
    // carries the same obligation, so q true everywhere meets them all at once,
    // and one fails only on the cycle p falls before q -- its own window end.
    if ((consequent.id() == ID_sva_until || consequent.id() == ID_sva_s_until) &&
        consequent.operands().size() == 2) {
        const auto p = peelSequenceProperty(consequent.operands()[0]);
        const auto q = peelSequenceProperty(consequent.operands()[1]);
        return statePredicate(p) && statePredicate(q) && propositionallySatisfiable(or_exprt{p, q});
    }
    // Response liveness `seq |-> s_eventually b': no finite prefix fails it,
    // so nothing can be reported early; the abort is applied to the pending
    // obligation (LiveToSafety, proved exact in srcProof/Automaton).
    if (consequent.id() == ID_sva_s_eventually && consequent.operands().size() == 1) {
        const auto eventual = peelSequenceProperty(consequent.operands()[0]);
        return statePredicate(eventual) && propositionallySatisfiable(eventual);
    }
    if (consequent.id() != ID_sva_cycle_delay || consequent.operands().size() != 4 ||
        consequent.operands()[0].is_not_nil() ||
        consequent.operands()[2].id() == ID_infinity)
        return false;
    const auto required = peelSequenceProperty(consequent.operands()[3]);
    return statePredicate(required) && propositionallySatisfiable(required);
}

bool resetContractLabel(const std::string& name) {
    auto dot = name.rfind('.');
    const auto label = dot == std::string::npos ? name : name.substr(dot + 1);
    static const std::string prefix = "reset_contract";
    return label.compare(0, prefix.size(), prefix) == 0;
}

bool engineDropsAsAssumption(const exprt& normalized) {
    // A nil expression is not a sentence the engine could keep, but it is not
    // one it could drop either -- nothing is printed for it. Saying "dropped"
    // here would put a warning on every landing whose property text this tool
    // never built, which is the opposite of loud.
    if (normalized.is_nil()) return false;

    // k_inductiont::supported(), transcribed: it accepts `sva_always', `AG'
    // and `G' alike. The BDD engine's test (bdd_engine.cpp:813-818) is
    // NARROWER -- `sva_always' only -- so an `AG'- or `G'-shaped assumption
    // that BDD would decline passes this predicate and gets no warning. That
    // gap is not reachable through the SVA frontend the product is written
    // from, which spells every assumption `sva_always', but it is a gap and
    // this says so rather than claiming the predicate covers both engines.
    if (normalized.id() != ID_sva_always && normalized.id() != ID_AG &&
        normalized.id() != ID_G)
        return true;
    if (normalized.operands().size() != 1) return true;
    return has_temporal_operator(to_unary_expr(normalized).op());
}

// Why a property cannot be compiled faithfully, or "" when it can.
std::string lostConstruct(const exprt& expr) {
    if (expr.id() == ID_sva_accept_on || expr.id() == ID_sva_reject_on ||
        expr.id() == ID_sva_sync_accept_on || expr.id() == ID_sva_sync_reject_on)
        return "accept_on/reject_on is unsupported: the available lowering reads "
               "the abort condition at the attempt's first cycle only";
    if (expr.id() == ID_verilog_past && expr.get_bool("#veval_dropped_sampling_arguments"))
        return "a gated or explicitly clocked sampled-value call is unsupported: "
               "its gate or clock is not modelled";
    for (const auto& operand : expr.operands())
        if (auto lost = lostConstruct(operand); !lost.empty()) return lost;
    return {};
}

MonitorSet monitors(const transition_systemt& transitionSystem,
                    message_handlert& messageHandler) {
    MonitorSet result;

    auto properties = ebmc_propertiest::from_transition_system(
        transitionSystem, messageHandler);
    SamplingCheck sampling(transitionSystem);

    for (const auto& property : properties.properties) {
        const auto name =
            frontend::displayName(id2string(property.identifier));

        if (!is_LTL(property.normalized_expr) &&
            !is_SVA(property.normalized_expr)) {
            result.unsupported.push_back({name, "not LTL or SVA"});
            continue;
        }

        auto xz = xzConstruct(property.original_expr);
        if (xz.empty()) xz = xzConstruct(property.normalized_expr);
        if (!xz.empty()) {
            result.unsupported.push_back(
                {name, std::string("XZ-CONSTRUCT: uses `") + xz +
                       "', whose meaning depends on X and Z. Lowering makes "
                       "it ordinary equality, so a monitor built from it "
                       "would check a different property than the one "
                       "written"});
            continue;
        }

        // Constructs whose meaning the vendored lowering loses, refused by
        // name rather than checked as something else:
        //  - accept_on/reject_on (and the sync forms) are rewritten to
        //    `c or P' / `!c and P', which read the condition at the
        //    attempt's FIRST cycle only (the defect splitAbort fixes for
        //    `disable iff');
        //  - a gated or explicitly clocked ////
        //     loses its gate or clock in synthesis.
        // A cover asks whether S CAN happen. Compiled as `always not S' it
        // came back `refuted' when reached and was counted with refutations,
        // an answer to a different question (rule 7).
        if (property.original_expr.id() == ID_sva_cover) {
            result.unsupported.push_back(
                {name, "a cover statement is not an obligation; reaching it is not a "
                       "refutation, and this tool decides obligations only"});
            continue;
        }
        if (auto lost = lostConstruct(property.original_expr); !lost.empty()) {
            result.unsupported.push_back({name, lost});
            continue;
        }
        // The clocking event, read back from the source (see Sampling.h).
        if (auto why = sampling.refusal(property.identifier, property.original_expr); !why.empty()) {
            result.unsupported.push_back({name, why});
            continue;
        }

        if (hasLocalVariables(property.original_expr)) {
            try {
                if (property.is_assumption() || resetContractLabel(name))
                    throw std::runtime_error("SVA-LOCALS: assumptions with local variables are unsupported");
                auto monitor = localViolationMonitor(property.original_expr, name).monitor;
                monitor.sourceExpr = asString(monitor.sourceProperty);
                if (auto net = sampling.clock(property.identifier, property.original_expr); !net.empty())
                    result.samplingClocks[name] = net;
                result.monitors.push_back(std::move(monitor));
            } catch (const std::exception& error) {
                result.unsupported.push_back({name, error.what()});
            }
            continue;
        }

        // THE ABORT, SEPARATED FROM THE BODY. `normalized_expr' has already
        // had `disable iff' folded into a plain disjunct by the vendored
        // normaliser, and that fold is wrong (see splitAbort). So when the
        // ORIGINAL expression still carries the abort, the body is
        // re-normalised on its own and the condition is applied to the
        // automaton below. When it does not, nothing here changes: the
        // vendored form is used exactly as before.
        exprt abortCondition = nil_exprt{};
        exprt carried = property.normalized_expr;
        {
            exprt bodyProperty;
            std::string refusal;
            auto shape = splitAbort(property.original_expr, abortCondition,
                                    bodyProperty, refusal);
            if (shape == AbortShape::Refused) {
                result.unsupported.push_back({name, refusal});
                continue;
            }
            if (shape == AbortShape::Split) {
                const exprt& written = bodyProperty.id() == ID_sva_always && bodyProperty.operands().size() == 1
                    ? bodyProperty.operands()[0] : bodyProperty;
                if (!abortWindowExact(written)) {
                    result.unsupported.push_back(
                        {name, "DISABLE-IFF-WINDOW: the monitor may report this body's failure "
                               "before the attempt's window ends, so the abort condition would "
                               "be checked over too short a window (a false counterexample on "
                               "an assert, a stronger environment on an assume). Refused until "
                               "the encoding is ruled on"});
                    continue;
                }
                try {
                    carried = normalize_property(bodyProperty);
                } catch (const std::exception& error) {
                    result.unsupported.push_back(
                        {name, std::string("the body under `disable iff' does "
                                           "not normalise: ") +
                                   error.what()});
                    continue;
                }
            }
        }

        try {
            // The automaton is built for the negation, so it accepts exactly
            // the violating traces.
            auto buechi = ltl_to_buechi(not_exprt{carried}, messageHandler);

            // Any assertion can become an assumption after transport. Keep
            // all reachable NFA states, so !error excludes EVERY violating
            // run instead of allowing the solver to choose a harmless run.
            determinizeSafety(buechi, messageHandler);

            // THE ABORT, RE-APPLIED WHERE IT BELONGS. Two lines, and each
            // says one half of what `disable iff' means for an attempt:
            //
            //   errorSignal &&= !C   an attempt may not FAIL on a cycle at
            //                        which C holds -- this is the last cycle
            //                        of the window, the one ltl_to_buechi's
            //                        error line reports.
            //   trans := C ? (the automaton's next state is an initial
            //                 state) : trans
            //                        an attempt in flight is KILLED, not
            //                        merely excused: at a cycle where C holds
            //                        the monitor restarts from `always's own
            //                        beginning, so no run can carry progress
            //                        made before C across it. This is the
            //                        half the vendored rewrite has no way to
            //                        express, and it is what makes the
            //                        condition read at EVERY cycle of the
            //                        window rather than only the first.
            //
            // Together: the error line is reachable at cycle F exactly when
            // some attempt [t0, F] violates the body with C false throughout
            // [t0, F] -- which is the SVA sentence. Being in an initial state
            // is never a loss (the initial state of a `not always ...'
            // automaton carries no obligation), so an attempt that legitimately
            // STARTS after C is unaffected.
            //
            // Sound on both kinds of entry, for the same reason: the reset
            // removes runs, an assertion is `error is unreachable' and an
            // assumption is spliced as `invar: !error'
            // (prove/MonitorProof.cpp), so fewer runs weaken both alike --
            // which is the direction splitAbort's comment says the correction
            // has to go.
            //
            // LIVENESS. The equivalence above is stated for finite windows,
            // i.e. for a safety body. All three paths that can produce a
            // verdict refuse a monitor whose negation is not co-safety BEFORE
            // any engine is asked -- prove::prove (MonitorProof.cpp),
            // prove::proveProducts (ProductProof.cpp) and the sby escalation
            // (SbyEngine.cpp rule 4), all reading isSafetyOnly(), all
            // answering `unsupported' (c5a35dd) -- so no verdict is ever
            // derived from the liveness case. Nor does the split move the
            // classification: `C or BODY' and `BODY' have the same acceptance
            // class, since a state predicate disjoined onto a formula cannot
            // add or remove an eventuality. The abort
            // is still applied there -- an aborted attempt discharges a
            // pending eventuality, which is what the reset does -- so what
            // the product PRINTS for such an entry is the property that was
            // written rather than the stronger rewrite.
            if (abortCondition.is_not_nil()) {
                exprt nextInitial = buechi.init;
                replace_mapt toNext;
                toNext.insert(
                    {buechi.state_symbol,
                     next_symbol_exprt{buechi.state_symbol.get_identifier(),
                                       buechi.state_symbol.type()}});
                replace_expr(toNext, nextInitial);

                buechi.error_signal =
                    and_exprt{buechi.error_signal, not_exprt{abortCondition}};
                buechi.trans = if_exprt{abortCondition, nextInitial,
                                        buechi.trans};
            }

            Monitor monitor;
            monitor.property = name;
            monitor.isAssumption = property.is_assumption();
            monitor.isResetContract = resetContractLabel(name);
            if (auto net = sampling.clock(property.identifier, property.original_expr); !net.empty())
                result.samplingClocks[name] = net;
            // WHAT THE PRODUCT PRINTS keeps the abort as the author wrote it.
            // The automaton is what is transported and proved; this is what is
            // WRITTEN OUT, and it must be the same sentence -- a product that
            // printed `always (C or BODY)' would hand a reader, and the sby
            // exporter, the stronger property this fix exists to stop using.
            monitor.sourceProperty =
                abortCondition.is_nil()
                    ? carried
                    : static_cast<exprt>(
                          sva_disable_iff_exprt{abortCondition, carried});
            monitor.originalProperty = property.original_expr;
            monitor.sourceExpr = asString(monitor.sourceProperty);
            monitor.stateSymbol = buechi.state_symbol;
            monitor.init = buechi.init;
            monitor.trans = buechi.trans;
            monitor.errorSignal = buechi.error_signal;
            monitor.livenessSignal = buechi.liveness_signal;
            collectAbortAtoms(property.original_expr, monitor.abortAtoms);
            result.monitors.push_back(std::move(monitor));
        } catch (const ltl_to_buechi_unsupportedt& error) {
            result.unsupported.push_back(
                {name, error.expr.id_string() + " does not convert"});
        } catch (const ebmc_errort& error) {
            // Most often a missing ltl2tgba. Report it against the property
            // rather than aborting the run: a design will usually have some
            // properties that convert and some that do not, and the caller
            // wants both lists.
            result.unsupported.push_back({name, error.what()});
        } catch (const std::exception& error) {
            result.unsupported.push_back({name, error.what()});
        } catch (const std::string& error) {
            result.unsupported.push_back({name, error});
        } catch (const char* error) {
            result.unsupported.push_back({name, error});
        }
    }
    std::map<std::string, bool> assumption;
    for (const auto& property : properties.properties)
        assumption[frontend::displayName(id2string(property.identifier))] = property.is_assumption();
    for (auto& refused : result.unsupported) {
        refused.isAssumption = assumption[refused.property];
        refused.isResetContract = resetContractLabel(refused.property);
    }

    return result;
}

std::optional<Monitor> withoutAbort(const Monitor& monitor) {
    if (monitor.isAssumption || monitor.isResetContract ||
        monitor.sourceProperty.id() != ID_sva_disable_iff ||
        monitor.sourceProperty.operands().size() != 2 ||
        monitor.trans.id() != ID_if || monitor.trans.operands().size() != 3 ||
        monitor.errorSignal.id() != ID_and || monitor.errorSignal.operands().size() != 2)
        return {};
    const auto& guard = monitor.sourceProperty.operands()[0];
    if (monitor.trans.operands()[0] != guard ||
        monitor.errorSignal.operands()[1] != not_exprt{guard}) return {};
    auto result = monitor;
    result.sourceProperty = monitor.sourceProperty.operands()[1];
    result.trans = monitor.trans.operands()[2];
    result.errorSignal = monitor.errorSignal.operands()[0];
    unsigned removed = 0;
    std::function<void(exprt&)> strip = [&](exprt& e) {
        if (e.id() == ID_sva_disable_iff && e.operands().size() == 2) {
            exprt body = e.operands()[1];
            e = std::move(body);
            ++removed;
        }
        for (auto& operand : e.operands()) strip(operand);
    };
    strip(result.originalProperty);
    if (removed != 1) return {};
    result.abortAtoms.clear();
    result.abortDropped = true;
    result.sourceExpr = asString(result.sourceProperty);
    return result;
}

Monitor substituteAtoms(const Monitor& monitor,
                        const std::map<irep_idt, exprt>& substitution) {
    replace_mapt replaceMap;
    for (const auto& entry : substitution) {
        // Both the current-state and next-state forms of a signal have to be
        // substituted, or a renamed atom would still refer to the parent one
        // timeframe out.
        const auto& replacement = entry.second;
        symbol_exprt current{entry.first, replacement.type()};
        replaceMap.insert({current, replacement});

        next_symbol_exprt next{entry.first, replacement.type()};
        exprt nextReplacement = replacement;
        if (replacement.id() == ID_symbol)
            nextReplacement = next_symbol_exprt{
                to_symbol_expr(replacement).get_identifier(),
                replacement.type()};
        // A signal carried as the complement of a port: its next-state form
        // is the complement of the port's next-state form.
        else if ((replacement.id() == ID_bitnot ||
                  replacement.id() == ID_not) &&
                 to_unary_expr(replacement).op().id() == ID_symbol) {
            const auto& port = to_symbol_expr(to_unary_expr(replacement).op());
            to_unary_expr(nextReplacement).op() =
                next_symbol_exprt{port.get_identifier(), port.type()};
        }
        replaceMap.insert({next, nextReplacement});
    }

    Monitor result = monitor;
    replace_expr(replaceMap, result.init);
    replace_expr(replaceMap, result.trans);
    replace_expr(replaceMap, result.errorSignal);
    replace_expr(replaceMap, result.livenessSignal);
    // The printable form travels with the automaton, under the SAME map --
    // so the SVA the writer emits and the monitor the prover splices can
    // never have seen different substitutions.
    replace_expr(replaceMap, result.sourceProperty);
    replace_expr(replaceMap, result.originalProperty);
    result.abortAtoms.clear();
    collectAbortAtoms(result.sourceProperty, result.abortAtoms);
    return result;
}

std::optional<Monitor> antecedentCoverMonitor(const Monitor& monitor,
                                              message_handlert& handler,
                                              std::string& refusal) {
    exprt property = monitor.originalProperty.is_nil()
                         ? monitor.sourceProperty
                         : monitor.originalProperty;
    if (property.id() == ID_sva_assume && property.operands().size() == 1)
        property = to_unary_expr(property).op();
    if (property.id() == ID_sva_always && property.operands().size() == 1)
        property = to_unary_expr(property).op();

    exprt abort = nil_exprt{};
    if (property.id() == ID_sva_disable_iff && property.operands().size() == 2) {
        const auto& split = to_sva_abort_expr(property);
        abort = split.condition();
        property = split.property();
    }

    if (property.id() != ID_implies &&
        property.id() != ID_sva_overlapped_implication &&
        property.id() != ID_sva_non_overlapped_implication) {
        refusal = "the source sentence is not an implication";
        return std::nullopt;
    }

    exprt antecedent = to_binary_expr(property).lhs();
    if (antecedent.type().id() != ID_bool ||
        has_temporal_operator(antecedent)) {
        refusal = "the implication antecedent is temporal";
        return std::nullopt;
    }
    if (abort.is_not_nil()) {
        if (abort.type().id() != ID_bool || has_temporal_operator(abort)) {
            refusal = "the implication's disable-iff guard is temporal";
            return std::nullopt;
        }
        antecedent = and_exprt{not_exprt{abort}, antecedent};
    }

    try {
        exprt unreachable = sva_always_exprt{not_exprt{antecedent}};
        auto buechi = ltl_to_buechi(not_exprt{unreachable}, handler);
        Monitor cover;
        cover.property = monitor.property + " antecedent cover";
        cover.sourceProperty = unreachable;
        cover.originalProperty = unreachable;
        cover.sourceExpr = asString(unreachable);
        cover.stateSymbol = buechi.state_symbol;
        cover.init = buechi.init;
        cover.trans = buechi.trans;
        cover.errorSignal = buechi.error_signal;
        cover.livenessSignal = buechi.liveness_signal;
        return cover;
    } catch (const ltl_to_buechi_unsupportedt& error) {
        refusal = error.expr.id_string() + " does not convert to a cover monitor";
    } catch (const std::exception& error) {
        refusal = error.what();
    }
    return std::nullopt;
}

MonitorSet filter(MonitorSet set, const std::vector<std::string>& patterns) {
    if (patterns.empty()) return set;

    auto matches = [&](const std::string& name) {
        for (const auto& pattern : patterns)
            if (name.find(pattern) != std::string::npos) return true;
        return false;
    };

    MonitorSet kept;
    kept.samplingClocks = std::move(set.samplingClocks);
    for (auto& monitor : set.monitors)
        if (matches(monitor.property)) kept.monitors.push_back(std::move(monitor));
    for (auto& unsupported : set.unsupported)
        if (matches(unsupported.property))
            kept.unsupported.push_back(std::move(unsupported));
    // A filter that matches nothing is almost always a misspelling; an empty
    // run that exits 0 reads as a clean result.
    if (kept.monitors.empty() && kept.unsupported.empty())
        throw std::runtime_error("--property matched no property");
    return kept;
}

MonitorSet selectAssertions(MonitorSet set, const std::vector<std::string>& labels) {
    if (labels.empty()) return set;
    const std::set<std::string> wanted(labels.begin(), labels.end());
    std::set<std::string> found;
    auto label = [](const std::string& name) { return name.substr(name.rfind('.') + 1); };
    MonitorSet kept;
    kept.samplingClocks = std::move(set.samplingClocks);
    for (auto& monitor : set.monitors) {
        const bool assertion = !monitor.isAssumption && !monitor.isResetContract;
        if (assertion && !wanted.count(label(monitor.property))) continue;
        if (assertion) found.insert(label(monitor.property));
        kept.monitors.push_back(std::move(monitor));
    }
    // An unsupported entry is reported only when it is one of the selection.
    for (auto& unsupported : set.unsupported)
        if (wanted.count(label(unsupported.property))) {
            found.insert(label(unsupported.property));
            kept.unsupported.push_back(std::move(unsupported));
        }
    for (const auto& name : wanted)
        if (!found.count(name)) throw std::runtime_error("--assertion " + name + " names no source assertion");
    return kept;
}

void writeText(const MonitorSet& set, std::ostream& out) {
    for (const auto& monitor : set.monitors) {
        out << monitor.property << ": " << monitor.sourceExpr << '\n';
        out << "  kind        "
            << (monitor.isSafetyOnly() ? "safety" : "safety + liveness")
            << '\n';
        out << "  state       "
            << frontend::displayName(
                   id2string(monitor.stateSymbol.get_identifier()))
            << '\n';
        out << "  init        " << asString(monitor.init) << '\n';
        out << "  error       " << asString(monitor.errorSignal) << '\n';
        if (!monitor.isSafetyOnly())
            out << "  liveness    " << asString(monitor.livenessSignal)
                << '\n';
        out << "  atoms over  ";
        auto symbols = monitor.atomSymbols();
        for (std::size_t i = 0; i < symbols.size(); i++) {
            if (i != 0) out << ", ";
            out << frontend::displayName(
                id2string(symbols[i].get_identifier()));
        }
        out << '\n';
        out << "  trans       " << asString(monitor.trans) << '\n';
        out << '\n';
    }

    for (const auto& entry : set.unsupported)
        out << entry.property << ": not converted -- " << entry.reason << '\n';

    out << set.monitors.size() << " converted, " << set.unsupported.size()
        << " not converted\n";
}

void writeJson(const MonitorSet& set, std::ostream& out) {
    out << "{\n \"monitors\": [\n";
    for (std::size_t i = 0; i < set.monitors.size(); i++) {
        const auto& monitor = set.monitors[i];
        out << "  {\"property\": \"" << escape(monitor.property)
            << "\", \"source\": \"" << escape(monitor.sourceExpr)
            << "\", \"safety_only\": "
            << (monitor.isSafetyOnly() ? "true" : "false")
            << ", \"state\": \""
            << escape(frontend::displayName(
                   id2string(monitor.stateSymbol.get_identifier())))
            << "\", \"init\": \"" << escape(asString(monitor.init))
            << "\", \"trans\": \"" << escape(asString(monitor.trans))
            << "\", \"error\": \"" << escape(asString(monitor.errorSignal))
            << "\", \"atoms_over\": [";
        auto symbols = monitor.atomSymbols();
        for (std::size_t s = 0; s < symbols.size(); s++) {
            if (s != 0) out << ", ";
            out << "\""
                << escape(frontend::displayName(
                       id2string(symbols[s].get_identifier())))
                << "\"";
        }
        out << "]}" << (i + 1 == set.monitors.size() ? "\n" : ",\n");
    }
    out << " ],\n \"unsupported\": [\n";
    for (std::size_t i = 0; i < set.unsupported.size(); i++) {
        out << "  {\"property\": \"" << escape(set.unsupported[i].property)
            << "\", \"reason\": \"" << escape(set.unsupported[i].reason)
            << "\"}" << (i + 1 == set.unsupported.size() ? "\n" : ",\n");
    }
    out << " ]\n}\n";
}

}  // namespace automaton
}  // namespace veval
