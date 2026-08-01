#include "PropertyTransport.h"

#include "../frontend/ElaboratedDesign.h"

#include <ebmc/transition_system.h>

#include <util/arith_tools.h>
#include <util/bitvector_expr.h>
#include <util/format_expr.h>
#include <util/std_expr.h>

#include <algorithm>
#include <functional>
#include <optional>
#include <map>
#include <iostream>
#include <ostream>
#include <sstream>
#include <set>

namespace veval {
namespace transport {

// The frozen precedence table, highest first (讨论.md "三方合流裁定" v1).
//
// The order is endorsed by the formal side and mirrors the order in which
// formal core v2 presents the judgment's rules, so that a notice saying
// "stopped at premise X" and the paper's rule named X are the same thing.
//
// Two placements are load-bearing rather than aesthetic. ComputedComb is
// LAST, globally: as a within-stage fallback it masked every later premise,
// and MultiSignalAggregate could not be reported by any input. And
// NoSameCycleWitness sits above the slice side-conditions because a timing
// failure is the more fundamental fact -- which bits carry is moot if they
// carry a cycle late.
const ReasonCode PRECEDENCE[] = {
    ReasonCode::BlackboxInterface,
    ReasonCode::DisableIffIncompatible,
    ReasonCode::Constant,
    ReasonCode::NoSameCycleWitness,
    ReasonCode::Registered,
    ReasonCode::CrossClock,
    ReasonCode::DynamicSelect,
    ReasonCode::MultiSignalAggregate,
    ReasonCode::WidthType,
    ReasonCode::ReadOutsideSlice,
    ReasonCode::ComputedComb,
};

std::size_t sequentialHops = maxSequentialHops;

std::string toString(ReasonCode code) {
    switch (code) {
        case ReasonCode::BlackboxInterface:
            return "BLACKBOX-INTERFACE";
        case ReasonCode::DisableIffIncompatible:
            return "DISABLE-IFF-INCOMPATIBLE";
        case ReasonCode::Constant:
            return "CONSTANT";
        case ReasonCode::NoSameCycleWitness:
            return "NO-SAME-CYCLE-WITNESS";
        case ReasonCode::Registered:
            return "REGISTERED";
        case ReasonCode::CrossClock:
            return "CROSS-CLOCK";
        case ReasonCode::DynamicSelect:
            return "DYNAMIC-SELECT";
        case ReasonCode::MultiSignalAggregate:
            return "MULTI-SIGNAL-AGGREGATE";
        case ReasonCode::WidthType:
            return "WIDTH-TYPE";
        case ReasonCode::ReadOutsideSlice:
            // Renders under WIDTH-TYPE until the closed-set extension is
            // adjudicated; see the note in 讨论.md, 2026-08-01.
            return "WIDTH-TYPE/read-outside";
        case ReasonCode::ComputedComb:
            return "COMPUTED-COMB";
    }
    return "?";
}

ReasonCode primaryReason(const std::vector<ReasonCode>& reasons) {
    for (auto candidate : PRECEDENCE)
        for (auto reason : reasons)
            if (reason == candidate) return candidate;
    return ReasonCode::ComputedComb;
}

std::string toString(TransportResult result) {
    switch (result) {
        case TransportResult::Full:
            return "full";
        case TransportResult::Partial:
            return "partial";
        case TransportResult::Blocked:
            return "blocked";
    }
    return "?";
}

namespace {

std::string display(const irep_idt& identifier) {
    return frontend::displayName(id2string(identifier));
}

std::string escape(const std::string& s) {
    std::string result;
    result.reserve(s.size() + 8);
    for (char ch : s) {
        if (ch == '"' || ch == '\\')
            result += '\\', result += ch;
        else if (ch == '\n')
            result += "\\n";
        else if (static_cast<unsigned char>(ch) >= 0x20)
            result += ch;
    }
    return result;
}

// The inverse of sigma, as far as it exists.
//
// Sigma binds a child port to a parent expression. Going down, we want the
// other direction, and it is only available when the parent expression is a
// bare signal -- then that signal IS the port, seen from outside. A slice
// binding is recorded too, because the signal does reach the child, just not
// whole; the caller downgrades the transport rather than substituting, since
// substituting `sig` by a port that only carries some of its bits would be
// wrong.
// One run of a parent signal that a child port carries:
// `port[portLo +: width] == sig[sigLo +: width]'. Direction does not matter --
// it is an equality among the state constraints either way.
//
// A binding is a LIST of these, because a port is often a concatenation of
// pieces of one bundle rather than one contiguous slice of it. On PLENA every
// partial binding into a datapath module is such a concatenation, so handling
// only the single-run case carried almost nothing.
struct Slice {
    symbol_exprt port;
    std::vector<Segment> segments;
};

struct Inverse {
    // parent signal -> the child port that equals it
    std::map<irep_idt, exprt> whole;
    // the ports the child DRIVES, by identifier
    std::set<irep_idt> driven;
    // The same fact keyed by the PARENT signal's alias class rather than by
    // the port chosen for it.
    //
    // One net can reach a child through more than one port -- an output wired
    // straight back in, a signal read under two names -- and the alias
    // machinery collapses those to one canonical key, after which whichever
    // binding was seen first supplies the port. That is sound for the
    // substitution, since the ports are the same net, but it decides the
    // self/contextual classification by accident of iteration order: a
    // property the author wrote about an OUTPUT can land on the input the
    // output is wired from and be counted as a statement about the module's
    // environment.
    //
    // That error runs in the direction that flatters the experiment, so the
    // question is asked of the alias class instead: if any binding in it is
    // driven by the child, the child drives that net, and a module-only
    // author could have written about it.
    std::set<irep_idt> drivenKeys;
    // parent signal -> the runs of it a child port carries
    std::map<irep_idt, std::vector<Slice>> slices;
    // parent signal -> how it reaches the child, when not whole
    std::map<irep_idt, BindingKind> partial;
    // parent signal -> the port it feeds through parent-side computation
    std::map<irep_idt, std::string> computed;
    // parent signal -> which side-conditions its refused Partial bindings
    // violate. Populated only for bindings asSlice turned down.
    std::map<irep_idt, std::vector<ReasonCode>> partialShapes;
    // Parent signals whose only route into this child is a port tied to a
    // literal. Recorded so the refusal can name CONSTANT rather than fall to
    // the "nothing to do with this instance" default -- a tied-off port is a
    // fact about the design worth reporting, not an absence.
    std::set<irep_idt> constants;
};

// The runs of one symbol a binding selects.
//
// A concatenation lists its operands most significant first, so the last
// operand sits at the port's bit zero. Anything that is not a select of the
// same single symbol -- a constant filler, a second signal, arithmetic --
// makes the binding something other than a view of that signal, and the
// answer is no runs at all rather than a partial guess.
// Which admitted-fragment side-conditions does this binding violate?
//
// Answered from the binding's shape, exhaustively -- a binding can violate
// more than one, and an earlier design that returned only the first made one
// of the codes unreachable by any input. Consulted only when asSlice has
// already refused; it explains a refusal and never licenses one.
std::vector<ReasonCode> whySliceRefused(const PortBinding& binding) {
    std::vector<ReasonCode> reasons;
    bool dynamicIndex = false, secondSignal = false, notASelect = false;
    irep_idt seen;

    std::function<void(const exprt&)> look = [&](const exprt& expr) {
        const exprt* e = &expr;
        while (e->id() == ID_typecast) e = &to_typecast_expr(*e).op();

        const exprt* src = nullptr;
        if (e->id() == ID_extractbits) {
            const auto& extract = to_extractbits_expr(*e);
            if (!numeric_cast<mp_integer>(extract.index()).has_value())
                dynamicIndex = true;
            src = &extract.src();
        } else if (e->id() == ID_extractbit) {
            const auto& extract = to_extractbit_expr(*e);
            if (!numeric_cast<mp_integer>(extract.index()).has_value())
                dynamicIndex = true;
            src = &extract.src();
        } else if (e->id() == ID_symbol) {
            src = e;
        } else if (e->is_constant()) {
            // Constant fill inside a concatenation: the port is not a view of
            // one signal, it is a signal padded out.
            secondSignal = true;
            return;
        } else {
            notASelect = true;
            return;
        }

        if (src->id() != ID_symbol) {
            notASelect = true;
            return;
        }
        auto name = to_symbol_expr(*src).get_identifier();
        if (seen.empty())
            seen = name;
        else if (seen != name)
            secondSignal = true;
    };

    const exprt* top = &binding.parentExpr;
    while (top->id() == ID_typecast) top = &to_typecast_expr(*top).op();
    if (top->id() == ID_concatenation)
        for (const auto& op : top->operands()) look(op);
    else
        look(*top);

    if (dynamicIndex) reasons.push_back(ReasonCode::DynamicSelect);
    if (secondSignal) reasons.push_back(ReasonCode::MultiSignalAggregate);
    if (notASelect) reasons.push_back(ReasonCode::ComputedComb);
    if (reasons.empty()) reasons.push_back(ReasonCode::WidthType);
    return reasons;
}

std::optional<Slice> asSlice(const PortBinding& binding) {
    auto width_of = [](const typet& type) -> mp_integer {
        if (type.id() == ID_bool) return 1;
        if (can_cast_type<bitvector_typet>(type))
            return to_bitvector_type(type).get_width();
        return 0;
    };

    // One operand: the run of `sig' it selects, and how wide it is.
    std::function<std::optional<std::pair<mp_integer, mp_integer>>(
        const exprt&, irep_idt&)>
        one = [&](const exprt& expr,
                  irep_idt& sig) -> std::optional<std::pair<mp_integer, mp_integer>> {
        const exprt* e = &expr;
        while (e->id() == ID_typecast) e = &to_typecast_expr(*e).op();

        const exprt* src = nullptr;
        mp_integer lo = 0, width = 0;

        if (e->id() == ID_extractbits) {
            const auto& extract = to_extractbits_expr(*e);
            auto index = numeric_cast<mp_integer>(extract.index());
            if (!index.has_value()) return {};
            src = &extract.src();
            lo = *index;
            width = width_of(e->type());
        } else if (e->id() == ID_extractbit) {
            const auto& extract = to_extractbit_expr(*e);
            auto index = numeric_cast<mp_integer>(extract.index());
            if (!index.has_value()) return {};
            src = &extract.src();
            lo = *index;
            width = 1;
        } else if (e->id() == ID_symbol) {
            src = e;
            lo = 0;
            width = width_of(e->type());
        } else {
            return {};
        }

        if (src->id() != ID_symbol || width == 0) return {};

        auto name = to_symbol_expr(*src).get_identifier();
        if (sig.empty())
            sig = name;
        else if (sig != name)
            return {};

        return std::make_pair(lo, width);
    };

    const exprt* top = &binding.parentExpr;
    while (top->id() == ID_typecast) top = &to_typecast_expr(*top).op();

    std::vector<const exprt*> pieces;
    if (top->id() == ID_concatenation) {
        for (const auto& op : top->operands()) pieces.push_back(&op);
    } else {
        pieces.push_back(top);
    }

    // Most significant first, so walk backwards to lay them out from bit
    // zero upwards.
    irep_idt sig;
    std::vector<Segment> segments;
    mp_integer portLo = 0;

    for (auto it = pieces.rbegin(); it != pieces.rend(); ++it) {
        auto run = one(**it, sig);
        if (!run.has_value()) return {};
        segments.push_back({portLo, run->first, run->second});
        portLo += run->second;
    }

    if (segments.empty()) return {};
    return Slice{binding.port, std::move(segments)};
}

// Rewrite every read of `name' into the same read of `port', shifted down by
// `lo'. Fails -- and leaves `expr' unusable -- when `name' is read outside
// the run, or read as a whole, because then the property is not about what
// the child has.
bool rebase(exprt& expr, const irep_idt& name, const symbol_exprt& port,
            const std::vector<Segment>& segments) {
    auto reads = [&name](const exprt& src) {
        return src.id() == ID_symbol &&
               to_symbol_expr(src).get_identifier() == name;
    };

    // Where a read of `name' bits [from, from+taken) lands in the port, or
    // nothing when those bits are not all inside ONE run. Bits that the port
    // carries in two pieces are not contiguous there, so the read cannot be
    // rewritten as a single select.
    auto landing = [&segments](const mp_integer& from, const mp_integer& taken)
        -> std::optional<mp_integer> {
        for (const auto& segment : segments)
            if (from >= segment.sigLo &&
                from + taken <= segment.sigLo + segment.width)
                return segment.portLo + (from - segment.sigLo);
        return {};
    };

    if (expr.id() == ID_extractbits) {
        auto& extract = to_extractbits_expr(expr);
        if (reads(extract.src())) {
            auto index = numeric_cast<mp_integer>(extract.index());
            if (!index.has_value()) return false;

            mp_integer taken = expr.type().id() == ID_bool
                                   ? 1
                                   : to_bitvector_type(expr.type()).get_width();
            auto at = landing(*index, taken);
            if (!at.has_value()) return false;

            extract.src() = port;
            extract.index() = from_integer(*at, extract.index().type());
            return true;
        }
    } else if (expr.id() == ID_extractbit) {
        auto& extract = to_extractbit_expr(expr);
        if (reads(extract.src())) {
            auto index = numeric_cast<mp_integer>(extract.index());
            if (!index.has_value()) return false;
            auto at = landing(*index, 1);
            if (!at.has_value()) return false;

            extract.src() = port;
            extract.index() = from_integer(*at, extract.index().type());
            return true;
        }
    }

    // A bare use is a use of the whole signal.
    if (reads(expr)) return false;

    for (auto& op : expr.operands())
        if (!rebase(op, name, port, segments)) return false;

    return true;
}

// Put back what `rebase' took away: a read of `port' at bit k becomes a read
// of `name' at the bit the run says k came from.
//
// Only the runs are needed, not the direction the transport went, because a
// segment is an equality between two bit ranges.
bool unrebase(exprt& expr, const symbol_exprt& port, const symbol_exprt& name,
              const std::vector<Segment>& segments) {
    auto reads = [&port](const exprt& src) {
        return src.id() == ID_symbol &&
               to_symbol_expr(src).get_identifier() == port.get_identifier();
    };

    auto source = [&segments](const mp_integer& at, const mp_integer& taken)
        -> std::optional<mp_integer> {
        for (const auto& segment : segments)
            if (at >= segment.portLo &&
                at + taken <= segment.portLo + segment.width)
                return segment.sigLo + (at - segment.portLo);
        return {};
    };

    if (expr.id() == ID_extractbits || expr.id() == ID_extractbit) {
        auto& extract = expr.id() == ID_extractbits
                            ? static_cast<exprt&>(to_extractbits_expr(expr))
                            : static_cast<exprt&>(to_extractbit_expr(expr));
        auto& src = extract.operands()[0];
        auto& index = extract.operands()[1];

        if (reads(src)) {
            auto at = numeric_cast<mp_integer>(index);
            if (!at.has_value()) return false;

            mp_integer taken =
                expr.id() == ID_extractbit || expr.type().id() == ID_bool
                    ? 1
                    : to_bitvector_type(expr.type()).get_width();

            auto back = source(*at, taken);
            if (!back.has_value()) return false;

            src = name;
            index = from_integer(*back, index.type());
            return true;
        }
    }

    for (auto& op : expr.operands())
        if (!unrebase(op, port, name, segments)) return false;

    return true;
}

// Delayed drives: which signals reach a register's input.
//
// Sigma is read from invar(), and a register is not there. `always_ff q <= d'
// appears in trans() as `next(q) == d' and nowhere in invar(), so a property
// naming d, transported towards a child whose port is bound to q, finds no
// entry for d at all and gets reported as "does not reach this instance" --
// which is false. It does reach; it arrives a cycle later.
//
// This map exists ONLY to say that in a refusal. It is never consulted while
// building a substitution, and the function that builds substitutions does
// not take it as a parameter, so the blindness is structural rather than
// remembered. A property about this cycle must never be rewritten onto a
// signal that holds the value one cycle later.
// Which net drives each instance's clock.
//
// CROSS-CLOCK cannot be read from trans(): probed on
// benchmark/crossclock_unit.sv, the transition relation contains ZERO
// occurrences of either clock, because hw-cbmc's word-level flow models one
// global step. The next-state equation of a register on the slow clock and
// one on the fast clock are indistinguishable there.
//
// The information is in invar() instead, as an ordinary port binding: an
// instance's clock port is bound to whichever net the instantiation passed.
// So the detector reads sigma rather than the transition relation, and the
// rule is: a sequential path whose register lives in an instance clocked by
// one net, feeding an instance clocked by another, crosses domains.
//
// A clock port is recognised by name, the same disclosed convention isGlobal
// uses. A design naming its clock something else is misclassified, which is
// a limitation to state rather than a bug to hide.
}  // namespace

std::map<std::string, std::string> clockNets(
    const std::vector<InstanceEdge>& edges,
    const std::map<irep_idt, irep_idt>& aliases) {
    std::map<std::string, std::string> clocks;
    for (const auto& edge : edges)
        for (const auto& binding : edge.bindings) {
            if (binding.isOutput) continue;
            auto port = display(binding.port.get_identifier());
            auto dot = port.rfind('.');
            auto base = dot == std::string::npos ? port : port.substr(dot + 1);
            if (base != "clk" && base != "clock" && base != "clk_i" &&
                base.compare(0, 3, "clk") != 0)
                continue;
            auto symbols = binding.parentSymbols();
            if (symbols.size() != 1) continue;

            // The ALIAS CLASS of the driving net, not its name.
            //
            // One clock has a different name at every level -- `plena_spec.clk'
            // at the boundary, `plena_spec.u_plena.clk' one level down -- and
            // comparing the names says every level is a different domain. On
            // the two-module unit corpus the names happen to coincide, so this
            // passed there and then labelled all 25 of PLENA's drift refusals
            // CROSS-CLOCK on a design with one clock.
            auto identifier = symbols.front().get_identifier();
            auto alias = aliases.find(identifier);
            clocks[edge.instance] =
                display(alias == aliases.end() ? identifier : alias->second);
        }
    return clocks;
}

namespace {

// Read it out of trans().
//
// The shapes were probed before this was written rather than assumed, and one
// of them was not what was expected (`veval sigma --show-trans' is the window
// that did it):
//
//   one bit      next_symbol("q") <=> d
//   wide         next_symbol("q") = (en ? d : q)  the enable and the hold
//                                                 are inside the term
//
// The `<=>' in the first is only how `format' prints an ID_equal over
// booleans -- there is no separate iff id, which is worth writing down
// because the printed form suggests otherwise and sent this code looking for
// one that does not exist.
//
// Both are recorded, and the guard is deliberately not examined: `q <= en ? d
// : q' still means d can reach q a cycle later on some path, which is exactly
// what a refusal needs to say. Recording the hold term as a source too is
// harmless -- q feeding itself adds a self-edge the visited set absorbs.
}  // namespace

DelayedDrives delayedDrives(const transition_systemt& system) {
    DelayedDrives drives;

    std::function<void(const exprt&)> walk = [&](const exprt& expr) {
        if (expr.id() == ID_and) {
            for (const auto& op : expr.operands()) walk(op);
            return;
        }
        if (expr.id() != ID_equal) return;
        if (expr.operands().size() != 2) return;

        const auto& lhs = expr.operands()[0];
        const auto& rhs = expr.operands()[1];
        auto next = [](const exprt& side) {
            return side.id() == ID_next_symbol ? side.get(ID_identifier)
                                               : irep_idt{};
        };

        auto record = [&](const exprt& target, const exprt& source) {
            auto name = next(target);
            if (name.empty()) return;
            std::function<void(const exprt&)> gather = [&](const exprt& e) {
                if (e.id() == ID_symbol || e.id() == ID_next_symbol)
                    drives[name].insert(e.get(ID_identifier));
                for (const auto& op : e.operands()) gather(op);
            };
            gather(source);
        };

        record(lhs, rhs);
        record(rhs, lhs);
    };

    walk(system.trans_expr.trans());

    return drives;
}

DelayedDrives combinationalDrives(const transition_systemt& system) {
    DelayedDrives drives;

    std::function<void(const exprt&)> walk = [&](const exprt& expr) {
        if (expr.id() == ID_and) {
            for (const auto& op : expr.operands()) walk(op);
            return;
        }
        if (expr.id() != ID_equal || expr.operands().size() != 2) return;

        // One side names a signal; the other names what decides it. Recorded
        // in the direction rhs -> lhs only: an equality has no direction, but
        // following it both ways reaches 99.3% of PLENA from a single signal,
        // which would make every answer "yes" and the code worthless. Taking
        // the written direction is a choice with a cost, and the cost is
        // stated rather than hidden -- a binding written the other way round
        // is a path this will miss.
        auto record = [&](const exprt& target, const exprt& source) {
            if (target.id() != ID_symbol) return;
            auto name = target.get(ID_identifier);
            std::function<void(const exprt&)> gather = [&](const exprt& e) {
                if (e.id() == ID_symbol || e.id() == ID_next_symbol) {
                    auto from = e.get(ID_identifier);
                    if (from != name) drives[name].insert(from);
                }
                for (const auto& op : e.operands()) gather(op);
            };
            gather(source);
        };

        record(expr.operands()[0], expr.operands()[1]);
        record(expr.operands()[1], expr.operands()[0]);
    };

    walk(system.trans_expr.invar());

    return drives;
}

namespace {

// Is this instance's module a blackbox -- an interface with no body?
//
// Only reads of its INTERNALS fail: a landing on its ports is an ordinary
// landing and may be certified. The interface contract survives the body
// being abstracted away.
// Is this instance's module a blackbox -- an interface with no body?
//
// NOT IMPLEMENTED, and this comment records why the obvious implementation
// is wrong, because I shipped it and it was wrong.
//
// The facts, measured. PLENA's netlist has 3941 modules of which 3 have no
// body: the two scalar SRAMs and the vector SRAM, blackboxed on purpose by
// scripts/plena_netlist.sh. coral has none, tiny-tpu has none. The blackboxed
// instance IS in the connection map -- `vector_sram_spec.u_dut.vect_storage',
// module `prim_generic_ram_2p$plena.vector_sram.vect_storage' -- and ten
// transports are refused at it. So there are real targets.
//
// The attempt was "an instance with bindings and no output among them". It
// cannot fire: that instance's bindings are 12 in and 2 out, because port
// DIRECTION comes from the module header, which a blackbox still has. Across
// all 508 instances of that boundary, zero have inputs only. Replacing a stub
// that returned false with a heuristic that returns false is not progress,
// and reporting it as implemented would have been worse than the stub.
//
// The criterion that would work is about the BODY, not the interface: a
// blackboxed module contributes no internal signals at all, so the test is
// whether the elaborated design holds any symbol strictly under the instance
// path that is not one of its ports. That needs the symbol set, which this
// function is not given; wiring it in is the outstanding work.
//
// Until then the status is `cannot-fire', and a per-code table must say so
// rather than print a zero (PD2-20260801-021 §1).
bool looksBlackboxed(const InstanceEdge&) {
    return false;
}

// Why asSlice refused a binding the classifier had called Partial.
//
// Re-derived from the binding rather than remembered, because asSlice returns
// only success or failure. That is a small duplication of its shape tests,
// and the golden corpus (benchmark/reason_unit.sv) keeps the two in step: if
// they ever disagree, a case there reports the wrong code.
//
// Exhaustive, like everything else here: an aggregate that ALSO indexes
// dynamically records both.
void attributeSlice(SignalFate& fate, const irep_idt& key,
                    const Inverse& inverse) {
    auto shapes = inverse.partialShapes.find(key);
    if (shapes == inverse.partialShapes.end() || shapes->second.empty()) {
        // Classified Partial with no recorded shape at all: the binding kind
        // is the only thing known about it.
        fate.reasons.push_back(ReasonCode::ComputedComb);
        return;
    }
    for (auto shape : shapes->second) fate.reasons.push_back(shape);
}

// Record every premise this observation fails.
//
// No early exit anywhere: exhaustiveness is what makes `all_reason_codes'
// stable under a revision of the precedence table, and it is what stopped
// the fallback from masking MULTI-SIGNAL-AGGREGATE.
void attribute(SignalFate& fate, const irep_idt& key, const Inverse& inverse,
               const SequentialReach& reach, bool blackboxTarget,
               bool isAbortAtom,
               const std::function<irep_idt(const irep_idt&)>& canonical,
               const std::map<std::string, std::string>& clocks,
               const std::string& targetInstance) {
    if (blackboxTarget) {
        fate.path.push_back("blackbox");
        fate.reasons.push_back(ReasonCode::BlackboxInterface);
    }

    // The `disable iff' guard could not be carried. The transported property
    // would then abort on a condition the child does not have, which is not
    // the property anybody wrote -- a different failure from an observation
    // that did not carry, and the reason this has its own premise.
    //
    // 32 pairs in the frozen corpus, in two shapes: the guard reaches the
    // instance only through a register (14), or does not reach it at all
    // (18, e.g. `partition_a', a combinational submodule with no reset port).
    // Both were reported as having no reason at all before this.
    if (isAbortAtom) {
        fate.path.push_back("abort-atom");
        fate.reasons.push_back(ReasonCode::DisableIffIncompatible);
    }

    if (inverse.constants.count(key)) {
        fate.path.push_back("constant");
        fate.reasons.push_back(ReasonCode::Constant);
    }

    // Timing. The base code is the ABSENCE of same-cycle evidence, not the
    // presence of a register: a port bound to a register's output is a
    // legitimate same-cycle landing. What cannot be done is to treat a
    // register's INPUT as a same-cycle rename of its output.
    //
    // The upgrade to REGISTERED(k) needs the sequential path itself as
    // evidence, so it is searched for rather than guessed -- but the search
    // itself is not here. It belongs to the SIGNAL, not to this pair, and
    // doing it here is how the same walk came to be repeated 1,330,443 times
    // over 123 distinct signals. `reach' is that walk, done once.
    //
    // What is left here is the only part that depends on the instance: does
    // anything the signal reaches, across at least one clock edge, bind into
    // THIS child?
    // The fewest clocked stages, not the first match found: a signal that
    // reaches this child both one stage and three stages away is one stage
    // away, and reporting three because the map happened to be walked in that
    // order would be a number nobody could reproduce by reading the RTL.
    irep_idt landed;
    std::size_t landedStages = 0;
    for (const auto& arrival : reach.byClass) {
        // Keyed by alias class throughout: sigma is keyed by the class
        // representative, and a register's output reaches a port under
        // whatever name the instantiation used. Comparing raw names finds
        // nothing, and finding nothing looks exactly like "there is no
        // sequential path".
        if (!inverse.whole.count(arrival.first) &&
            !inverse.slices.count(arrival.first) &&
            !inverse.computed.count(arrival.first))
            continue;
        auto stages = reach.stages.at(arrival.second);
        if (landed.empty() || stages < landedStages) {
            landed = arrival.second;
            landedStages = stages;
        }
    }

    const bool sequential = !landed.empty();
    if (sequential) {
        const std::pair<const irep_idt, std::size_t> arrival{landed,
                                                             landedStages};

        // Which upgrade? The register lives in some instance; if that
        // instance is clocked by a different net from the one being
        // transported into, the path crosses domains and "a cycle later" is
        // not even a well-formed statement.
        auto ownerOf = [](const std::string& signal) {
            auto dot = signal.rfind('.');
            return dot == std::string::npos ? std::string{}
                                            : signal.substr(0, dot);
        };
        auto here = clocks.find(targetInstance);
        auto there = clocks.find(
            ownerOf(display(reach.lastRegister.at(arrival.first))));
        bool crosses = here != clocks.end() && there != clocks.end() &&
                       here->second != there->second;

        fate.path.push_back(crosses ? "seq-crossclock" : "seq-registered");
        fate.reasons.push_back(crosses ? ReasonCode::CrossClock
                                       : ReasonCode::Registered);
        fate.witnessKind = "delayed-path";

        // The route from the observation, so a reader can check the claim
        // against the RTL rather than take it.
        std::ostringstream path;
        path << "reaches this instance after " << arrival.second
             << " clocked stage(s), via ";
        const auto& route = reach.route.at(arrival.first);
        for (std::size_t i = 0; i < route.size(); i++) {
            if (i) path << " -> ";
            path << display(route[i]);
        }
        // Never "corresponds k cycles later": a mux, stall, flush or reset
        // between the stages breaks that reading and nothing here has looked
        // for one.
        if (crosses)
            path << ", which is clocked by " << there->second
                 << " while this instance is clocked by " << here->second;
        path << ". A potential sequential dependency; no same-cycle transport "
                "certificate";
        fate.witness = path.str();

        // The base code stands alongside the upgrade: the observation still
        // has no same-cycle witness, and that is what forbids the transport.
        fate.reasons.push_back(ReasonCode::NoSameCycleWitness);
    }

    auto computed = inverse.computed.find(key);
    if (computed != inverse.computed.end()) {
        fate.through = BindingKind::Computed;
        fate.blockedBy =
            "the parent computes what it drives into " + computed->second;
        fate.witnessKind = "computed-term";
        fate.witness = computed->second;
        fate.path.push_back("computed");
        fate.reasons.push_back(ReasonCode::ComputedComb);
    }

    if (fate.reasons.empty()) {
        fate.path.push_back("no-relation");
        // Nothing about this instance mentions the signal at all. Not a
        // refusal of anything -- the property simply has nothing to say
        // here, and this pair is `irrelevant' rather than `noticed'.
        fate.blockedBy = "does not reach this instance";
        return;
    }

    if (fate.blockedBy.empty()) {
        // The primary code already leads the printed line, so the prose must
        // add something rather than repeat it. The witness carries the
        // detail; when there is none, name the premise in words.
        switch (primaryReason(fate.reasons)) {
            case ReasonCode::NoSameCycleWitness:
            case ReasonCode::Registered:
                fate.blockedBy = "no same-cycle bit-source for this "
                                 "observation";
                break;
            case ReasonCode::Constant:
                fate.blockedBy = "the port is tied to a literal";
                break;
            case ReasonCode::BlackboxInterface:
                fate.blockedBy = "the property reads inside a module with no "
                                 "body";
                break;
            default:
                fate.blockedBy = "the admitted fragment does not certify this "
                                 "binding";
                break;
        }
    }
}

Inverse invert(const InstanceEdge& edge,
               const std::map<irep_idt, irep_idt>& aliases) {
    Inverse inverse;

    // Every name is looked up through its alias class, on both sides: the
    // property names the boundary's signal and sigma names the one the
    // instantiation happened to use, and on real RTL those differ by a
    // rename more often than not.
    auto canonical = [&aliases](const irep_idt& name) {
        auto it = aliases.find(name);
        return it == aliases.end() ? name : it->second;
    };

    for (const auto& binding : edge.bindings) {
        auto symbols = binding.parentSymbols();

        switch (binding.kind) {
            case BindingKind::Whole:
                // Exactly one symbol, and it is the whole of it.
                if (symbols.size() == 1) {
                    inverse.whole.emplace(
                        canonical(symbols.front().get_identifier()),
                        binding.port);
                    if (binding.isOutput) {
                        inverse.driven.insert(binding.port.get_identifier());
                        inverse.drivenKeys.insert(
                            canonical(symbols.front().get_identifier()));
                    }
                }
                break;

            case BindingKind::Partial:
                for (const auto& symbol : symbols) {
                    // Record the run when the binding is one contiguous
                    // select of one signal. A property that only reads bits
                    // inside that run can be rewritten exactly; one that
                    // reads outside it cannot, and saying which is the
                    // difference between carrying a property and guessing.
                    if (auto slice = asSlice(binding)) {
                        inverse.slices[canonical(symbol.get_identifier())]
                            .push_back(*slice);
                        if (binding.isOutput) {
                            inverse.driven.insert(
                                binding.port.get_identifier());
                            inverse.drivenKeys.insert(
                                canonical(symbol.get_identifier()));
                        }
                    }

                    else {
                        // asSlice refused it: record WHY, so a refusal can
                        // name the side-condition instead of the bucket.
                        auto& shapes =
                            inverse.partialShapes[canonical(
                                symbol.get_identifier())];
                        for (auto reason : whySliceRefused(binding))
                            if (std::find(shapes.begin(), shapes.end(),
                                          reason) == shapes.end())
                                shapes.push_back(reason);
                    }

                    inverse.partial.emplace(canonical(symbol.get_identifier()),
                                            BindingKind::Partial);
                }
                break;

            case BindingKind::Computed:
                for (const auto& symbol : symbols)
                    inverse.computed.emplace(
                        canonical(symbol.get_identifier()),
                        display(binding.port.get_identifier()));
                break;

            case BindingKind::Constant:
                // Carries no parent signal, so nothing to invert -- but note
                // which signals were bound this way, so the refusal can say
                // so instead of reporting the instance as unrelated.
                for (const auto& symbol : symbols)
                    inverse.constants.insert(
                        canonical(symbol.get_identifier()));
                break;
        }
    }

    // A signal that is bound whole somewhere is transportable, even if it
    // also feeds a computed port elsewhere. Prefer the usable binding.
    for (const auto& entry : inverse.whole) {
        inverse.partial.erase(entry.first);
        inverse.computed.erase(entry.first);
        inverse.constants.erase(entry.first);
    }

    return inverse;
}

}  // namespace

std::vector<std::string> Transport::unreachable() const {
    std::vector<std::string> result;
    for (const auto& fate : fates)
        if (!fate.reached) result.push_back(fate.parentSignal);
    return result;
}

Transport transportDown(const automaton::Monitor& monitor,
                        const InstanceEdge& edge,
                        const std::map<irep_idt, irep_idt>& aliases,
                        const Attribution& attribution,
                        const AliasClasses& classes, ReachCache* cache) {
    Transport transport;
    transport.property = monitor.property;
    transport.isAssumption = monitor.isAssumption;
    transport.instance = edge.instance;
    transport.module = edge.module;
    transport.edge = edge;

    // Built here only when a caller did not supply one -- once per call is
    // linear and honest; once per refused signal is not. transportAll always
    // supplies it, so on a whole chip this branch does not run.
    AliasClasses local;
    if (classes.empty() && !aliases.empty()) local = aliasClasses(aliases);
    const AliasClasses& classIndex = classes.empty() ? local : classes;

    // Likewise for the reach cache: a caller that supplies one gets the walk
    // done once per signal for the whole run, and a caller that does not gets
    // a private one that at least does not repeat within this edge.
    ReachCache privateCache;
    ReachCache& reachCache = cache ? *cache : privateCache;

    // The guard's signals, so a refusal can tell an observation that did not
    // carry apart from an abort condition that did not carry.
    std::set<irep_idt> abortAtoms;
    for (const auto& atom : monitor.abortAtoms)
        abortAtoms.insert(atom.get_identifier());

    const auto inverse = invert(edge, aliases);

    // Attribution inputs. The delayed-drive map is empty until A3 builds it
    // from trans(); passing it here now fixes the shape of the call so that
    // adding the data later is one line and cannot accidentally reach the
    // substitution path -- which takes no such parameter and never will.
    const bool blackboxTarget = looksBlackboxed(edge);

    auto canonical = [&aliases](const irep_idt& name) {
        auto it = aliases.find(name);
        return it == aliases.end() ? name : it->second;
    };

    std::map<irep_idt, exprt> substitution;
    bool anyPartial = false, anyBlocked = false;

    // Rewrites of bit selects happen on the monitor itself rather than
    // through the substitution map: a slice changes what the surrounding
    // extractbits means, not just which symbol it names.
    auto rewritten = monitor;

    // What was rebased, so the round trip can be undone and checked.
    struct Rebased {
        symbol_exprt name;
        symbol_exprt port;
        std::vector<Segment> segments;
    };
    std::vector<Rebased> rebased;

    // Does the child drive any signal this property mentions? If not, the
    // property constrains only what arrives at it.
    bool mentionsDriven = false;
    bool mentionsArriving = false;

    // Clock and reset arrive at every module and are not what "context"
    // means here. Somebody writing a specification for one module in
    // isolation uses them freely -- they are in its port list and their
    // meaning is not in question -- so a property guarded by reset is still
    // one that could have been written from the module alone.
    //
    // Recognised by name, which is a convention rather than a derivation.
    // A design that calls its reset something else would be misclassified,
    // and the classification is a measurement rather than a check, so that
    // is a limitation to state rather than a bug to fix.
    auto isGlobal = [](const std::string& shown) {
        auto last = shown.rfind('.');
        auto base = last == std::string::npos ? shown : shown.substr(last + 1);
        return base == "clk" || base == "clock" || base == "clk_i" ||
               base == "rst" || base == "reset" || base == "rst_n" ||
               base == "rst_ni" || base == "resetn" || base == "rstn";
    };

    for (const auto& symbol : monitor.atomSymbols()) {
        const auto& identifier = symbol.get_identifier();
        const auto key = canonical(identifier);

        SignalFate fate;
        fate.parentSignal = display(identifier);

        // Already inside: the child owns the signal outright, so anything
        // said about it is an property on the child.
        // A specification written over an architectural
        // interface -- the decoded instruction bundle a scheduler hands its
        // execution units, say -- names it by a hierarchical reference, and
        // such a name is below the instance before transport does anything.
        // Reporting "does not reach this instance" about a signal that is
        // already there is absurd, and it is what stopped ISA-level intent
        // from travelling at all.
        const auto inside = edge.instance + '.';
        if (fate.parentSignal.compare(0, inside.size(), inside) == 0) {
            // already-local: 不是拒绝也不是映射,是第三种去向

            mentionsDriven = true;
            fate.childPort = fate.parentSignal;
            fate.through = BindingKind::Whole;
            fate.reached = true;
            transport.fates.push_back(std::move(fate));
            continue;
        }

        auto whole = inverse.whole.find(key);
        if (whole != inverse.whole.end()) {
            fate.path.push_back("whole");
            fate.childPort = display(to_symbol_expr(whole->second)
                                         .get_identifier());
            fate.through = BindingKind::Whole;
            fate.reached = true;

            // The port may be the same net under a different SHAPE -- a
            // packed struct at the boundary and the vector it is laid out as
            // inside. Same bits, so the substitution is sound, but the
            // expression around it was typed against the original and a bare
            // swap would leave it ill-typed.
            exprt replacement = whole->second;
            if (replacement.type() != symbol.type())
                fate.path.push_back("typecast"),
                replacement = typecast_exprt{replacement, symbol.type()};

            if (inverse.driven.count(
                    to_symbol_expr(whole->second).get_identifier()) ||
                inverse.drivenKeys.count(key))
                mentionsDriven = true;
            else if (!isGlobal(fate.childPort))
                mentionsArriving = true;

            substitution.emplace(identifier, replacement);
            transport.fates.push_back(std::move(fate));
            continue;
        }

        auto partial = inverse.partial.find(key);
        if (partial != inverse.partial.end()) {
            fate.path.push_back("partial");
            // Some of its bits reach the child. Whether the PROPERTY reaches
            // it is a different question, and an answerable one: if every bit
            // the property reads lies inside one run the child carries, the
            // reads can be rewritten onto that port exactly. If any read
            // falls outside, or the signal is used whole, the property is
            // about bits the child does not have and must not be carried.
            auto runs = inverse.slices.find(key);
            if (runs != inverse.slices.end()) {
                fate.path.push_back("slice-runs");
                for (const auto& run : runs->second) {
                    auto attempt = rewritten;
                    if (rebase(attempt.init, identifier, run.port,
                               run.segments) &&
                        rebase(attempt.trans, identifier, run.port,
                               run.segments) &&
                        rebase(attempt.errorSignal, identifier, run.port,
                               run.segments) &&
                        rebase(attempt.livenessSignal, identifier, run.port,
                               run.segments)) {
                        rewritten = std::move(attempt);
                        rebased.push_back({symbol, run.port, run.segments});
                        if (inverse.driven.count(run.port.get_identifier()) ||
                            inverse.drivenKeys.count(key))
                            mentionsDriven = true;
                        else if (!isGlobal(display(run.port.get_identifier())))
                            mentionsArriving = true;
                        fate.childPort =
                            display(run.port.get_identifier());
                        fate.through = BindingKind::Partial;
                        fate.reached = true;
                        break;
                    }
                }
            }

            if (fate.reached) {
                transport.fates.push_back(std::move(fate));
                continue;
            }

            // Two different failures share this branch and must not share a
            // code. The classifier said Partial -- some view of this signal
            // reaches the child -- and then either
            //
            //   runs recorded, reads outside      the binding is clean and
            //                                     carries specific bits; THIS
            //                                     property reads others. A
            //                                     property over the carried
            //                                     bits would transport across
            //                                     the same edge.
            //   no runs recorded                  asSlice refused the binding
            //                                     itself: it tiles several
            //                                     signals, pads with a
            //                                     constant, or indexes
            //                                     dynamically. No property
            //                                     transports across it.
            //
            // Reporting the second as "reads outside" tells the reader to go
            // and look at bits that were never carried.
            fate.through = BindingKind::Partial;
            const bool anyRunsRecorded =
                runs != inverse.slices.end() && !runs->second.empty();

            if (anyRunsRecorded) {
                fate.path.push_back("read-outside");
                fate.blockedBy =
                    "reaches the child only through a slice, and the property "
                    "reads outside it";
                fate.reasons.push_back(ReasonCode::ReadOutsideSlice);
                fate.witnessKind = "partial-bits";
                std::ostringstream carried;
                for (const auto& run : runs->second) {
                    if (!carried.str().empty()) carried << ", ";
                    carried << display(run.port.get_identifier());
                }
                fate.witness = "carried by " + carried.str();
            } else {
                fate.path.push_back("shape-refused");
                fate.blockedBy =
                    "the binding is a view the admitted fragment does not "
                    "certify";
                attributeSlice(fate, key, inverse);
            }
            anyPartial = true;
            transport.fates.push_back(std::move(fate));
            continue;
        }

        // Every premise, not the first that fails.
        //
        // The order below is only the order the tests are WRITTEN in; it has
        // no effect on the answer, because nothing here exits early. The
        // order that matters is the frozen precedence table, applied to the
        // collected set by primaryReason(). That separation is the whole
        // point: revising the table relabels, it never moves the record.
        auto cached = reachCache.find(key);
        if (cached == reachCache.end())
            cached = reachCache
                         .emplace(key, sequentialReach(key, aliases, classIndex,
                                                       attribution))
                         .first;

        attribute(fate, key, inverse, cached->second, blackboxTarget,
                  abortAtoms.count(identifier) != 0, canonical,
                  attribution.clocks, edge.instance);
        anyBlocked = true;
        transport.fates.push_back(std::move(fate));
    }

    // `substitution.empty()' no longer implies blocked: a property whose
    // signals are all already inside the instance needs no substitution and
    // is nonetheless entirely about that instance.
    bool anyReached = false;
    for (const auto& fate : transport.fates)
        if (fate.reached) anyReached = true;

    if (anyBlocked || !anyReached)
        transport.result = TransportResult::Blocked;
    else if (anyPartial)
        transport.result = TransportResult::Partial;
    else
        transport.result = TransportResult::Full;

    transport.isAssumptionHere =
        transport.result != TransportResult::Blocked && !mentionsDriven;
    transport.mentionsInput = mentionsArriving;

    if (transport.result != TransportResult::Blocked) {
        transport.monitor = automaton::substituteAtoms(rewritten, substitution);

        // The two ends and the claim, for an outside checker. `source' is the
        // monitor as it arrived -- before the bit-select rebasing, not after
        // -- so a checker that trusts nothing here has to redo the segment
        // arithmetic itself. Handing it `rewritten' would quietly excuse the
        // rebaser from being checked at all.
        transport.source = monitor;
        transport.claimedSubstitution = substitution;
        for (const auto& one : rebased)
            transport.claimedRebases.push_back({one.name, one.port,
                                                one.segments});

        // Undo it all and see whether the property comes back.
        auto back = transport.monitor;
        bool undone = true;

        std::map<irep_idt, exprt> reverse;
        for (const auto& entry : substitution) {
            const exprt* target = &entry.second;
            while (target->id() == ID_typecast)
                target = &to_typecast_expr(*target).op();
            if (target->id() != ID_symbol) {
                undone = false;
                break;
            }
            reverse.emplace(to_symbol_expr(*target).get_identifier(),
                            symbol_exprt{entry.first, target->type()});
        }

        if (undone) back = automaton::substituteAtoms(back, reverse);

        for (const auto& one : rebased) {
            if (!undone) break;
            undone = unrebase(back.init, one.port, one.name, one.segments) &&
                     unrebase(back.trans, one.port, one.name, one.segments) &&
                     unrebase(back.errorSignal, one.port, one.name,
                              one.segments) &&
                     unrebase(back.livenessSignal, one.port, one.name,
                              one.segments);
        }

        transport.roundTrips =
            undone && back.errorSignal == monitor.errorSignal &&
            back.trans == monitor.trans && back.init == monitor.init;
    }

    return transport;
}

automaton::Monitor rerootToChild(const Transport& transport,
                                 const std::string& childTop) {
    // `top.u_c1.' -> `<childTop>.'
    const auto instancePrefix = transport.instance + '.';

    std::map<irep_idt, exprt> substitution;

    for (const auto& symbol : transport.monitor.atomSymbols()) {
        auto shown = display(symbol.get_identifier());
        if (shown.compare(0, instancePrefix.size(), instancePrefix) != 0)
            continue;

        auto member = shown.substr(instancePrefix.size());

        // childTop is already a full identifier -- ElaboratedDesign::top()
        // gives the frontend's own namespacing -- so append the member to it
        // directly. Re-adding the language prefix would produce
        // `Verilog::$root.Verilog::child.v_o' and refer to nothing.
        auto renamed = childTop + '.' + member;

        substitution.emplace(symbol.get_identifier(),
                             symbol_exprt{renamed, symbol.type()});
    }

    return automaton::substituteAtoms(transport.monitor, substitution);
}

// The delayed map read the other way: source -> the registers it feeds.
//
// The search walks FORWARD -- from an observation towards a port -- while the
// map is keyed by the register. Scanning it for every frontier signal makes
// the search quadratic in the design, which is precisely the mistake the
// first connectionMap made (a walk of the whole invariant per instance, which
// never finished on PLENA). Here it turned a five-and-a-half-minute chip
// transport into one still running after half an hour. Invert once, look up
// afterwards.
DelayedDrives invertDrives(const DelayedDrives& drives) {
    DelayedDrives back;
    for (const auto& entry : drives)
        for (const auto& source : entry.second)
            back[source].insert(entry.first);
    return back;
}

SequentialReach sequentialReach(const irep_idt& key,
                                const std::map<irep_idt, irep_idt>& aliases,
                                const AliasClasses& classes,
                                const Attribution& attribution) {
    SequentialReach reach;
    if (attribution.empty()) return reach;

    // A node is (name, has a clock edge been crossed yet). The flag is part
    // of the identity, not a property of the name: a wire can be reachable
    // same-cycle AND, by another route, a cycle later, and collapsing the two
    // loses whichever arrives second. Only the flagged half is an answer --
    // a same-cycle route is not a refusal reason, it is a landing.
    struct Node {
        irep_idt name;
        bool afterClock;
        std::size_t stages;
        std::vector<irep_idt> route;
        irep_idt lastRegister;
    };

    std::set<std::pair<irep_idt, bool>> visited;
    std::vector<Node> frontier;

    // Start from the whole alias class, not just its representative. The
    // representative is whichever name the union-find happened to keep, and
    // it is frequently a port -- `u_whole.a' rather than `wide'. The drive
    // maps are keyed by the names the elaboration actually uses, so searching
    // from the representative alone can find nothing at all, and finding
    // nothing is indistinguishable from "there is no sequential path".
    auto seed = [&](const irep_idt& name) {
        if (visited.insert({name, false}).second)
            frontier.push_back({name, false, 0, {name}, irep_idt{}});
    };
    auto members = classes.find(key);
    if (members != classes.end())
        for (const auto& member : members->second) seed(member);
    seed(key);

    for (std::size_t hop = 1; hop <= sequentialHops && !frontier.empty();
         hop++) {
        std::vector<Node> next;
        auto step = [&](const Node& from, const irep_idt& to, bool delayed) {
            const bool afterClock = from.afterClock || delayed;
            if (!visited.insert({to, afterClock}).second) return;
            const std::size_t stages = from.stages + (delayed ? 1 : 0);
            auto route = from.route;
            route.push_back(to);
            const irep_idt lastRegister = delayed ? to : from.lastRegister;
            next.push_back({to, afterClock, stages, route, lastRegister});
            if (!afterClock) return;
            auto seen = reach.stages.find(to);
            if (seen == reach.stages.end() || stages < seen->second) {
                reach.stages[to] = stages;
                reach.route[to] = std::move(route);
                reach.lastRegister[to] = lastRegister;
            }
        };

        for (const auto& from : frontier) {
            auto comb = attribution.combinational.find(from.name);
            if (comb != attribution.combinational.end())
                for (const auto& to : comb->second) step(from, to, false);
            auto delayed = attribution.delayed.find(from.name);
            if (delayed != attribution.delayed.end())
                for (const auto& to : delayed->second) step(from, to, true);
        }
        frontier = std::move(next);
    }

    // Keyed by alias class, holding whichever name got there in the fewest
    // stages, because that is the form every per-instance lookup wants and
    // doing it here is what makes the lookup cheap enough to run per pair.
    for (const auto& arrival : reach.stages) {
        auto alias = aliases.find(arrival.first);
        auto klass = alias == aliases.end() ? arrival.first : alias->second;
        auto held = reach.byClass.find(klass);
        if (held == reach.byClass.end() ||
            arrival.second < reach.stages.at(held->second))
            reach.byClass[klass] = arrival.first;
    }

    return reach;
}

Attribution attributionInputs(const transition_systemt& system,
                              const std::vector<InstanceEdge>& edges,
                              const std::map<irep_idt, irep_idt>& aliases) {
    Attribution attribution;
    attribution.delayed = invertDrives(delayedDrives(system));
    attribution.combinational = invertDrives(combinationalDrives(system));
    attribution.clocks = clockNets(edges, aliases);
    return attribution;
}

// The same inversion, for the same reason, over the alias map.
AliasClasses aliasClasses(const std::map<irep_idt, irep_idt>& aliases) {
    AliasClasses classes;
    for (const auto& alias : aliases) classes[alias.second].push_back(alias.first);
    return classes;
}

std::vector<Transport> transportAll(
    const automaton::MonitorSet& set,
    const std::vector<InstanceEdge>& edges,
    const std::map<irep_idt, irep_idt>& aliases,
    const Attribution& attribution) {
    // Inverted once for the whole run, not once per edge: the search walks
    // forward and the map is keyed the other way.
    const auto classes = aliasClasses(aliases);

    // One cache for the whole run. The walk depends on the signal and the
    // design, never on which instance is being asked about: on the frozen
    // drift run that is 123 distinct signals against 1,330,443 refused
    // triples, so per-pair searching repeats the same work a million times
    // over. This is the same lesson as the three inverted indices above,
    // arriving from a fourth direction.
    ReachCache reachCache;
    std::vector<Transport> result;

    for (const auto& monitor : set.monitors) {
        // What has arrived somewhere and can be pushed further. Each entry is
        // a monitor named in some instance's scope, plus that instance.
        struct Arrival {
            automaton::Monitor monitor;
            std::string instance;  // empty at the top
            std::size_t depth = 0;
        };

        std::vector<Arrival> frontier{{monitor, std::string{}, 0}};
        std::set<std::string> visited;

        while (!frontier.empty()) {
            auto here = std::move(frontier.back());
            frontier.pop_back();

            for (const auto& edge : edges) {
                // Only edges below where we are. At the top that is all of
                // them; deeper, an edge elsewhere in the hierarchy cannot be
                // reached from here and trying it would report a blocked
                // transport that was never on the table.
                if (!here.instance.empty()) {
                    const auto prefix = here.instance + '.';
                    if (edge.instance.compare(0, prefix.size(), prefix) != 0)
                        continue;
                }

                if (visited.count(edge.instance)) continue;

                auto transport =
                    transportDown(here.monitor, edge, aliases, attribution,
                                  classes, &reachCache);

                // How deep in the HIERARCHY, not how many search steps: with
                // aliases followed, a property about a chip output can reach
                // a grandchild in one step, and "one step" is not the number
                // a reader wants.
                transport.depth = static_cast<std::size_t>(
                    std::count(edge.instance.begin(), edge.instance.end(), '.'));
                transport.routeDepth = here.depth;

                if (transport.result != TransportResult::Blocked) {
                    visited.insert(edge.instance);
                    // Partial transports are not pushed further: the monitor
                    // is already about only some of the bits, and taking a
                    // slice of a slice compounds an approximation this code
                    // does not track.
                    if (transport.result == TransportResult::Full)
                        frontier.push_back(
                            {transport.monitor, edge.instance, transport.depth});
                }

                result.push_back(std::move(transport));
            }
        }
    }

    // An instance is tried from every ancestor the search passes through, so
    // the same edge can be reported blocked from the top and full from its
    // own parent. Only the arrival is news; keep the blocked report only for
    // instances the property never reached at all.
    std::set<std::string> arrived;
    for (const auto& transport : result)
        if (transport.result != TransportResult::Blocked)
            arrived.insert(transport.property + '\0' + transport.instance);

    result.erase(
        std::remove_if(result.begin(), result.end(),
                       [&](const Transport& transport) {
                           return transport.result == TransportResult::Blocked &&
                                  arrived.count(transport.property + '\0' +
                                                transport.instance) != 0;
                       }),
        result.end());

    // One row per (property, instance), because that is what the pair IS.
    //
    // An instance is tried from every ancestor the search passes through, so
    // the same pair is evaluated once from the boundary and again from each
    // level in between. The filter above already removes a blocked report
    // when the pair arrived by some route; what is left is the same verdict
    // reached twice, differing only in which scope named the parent signals
    // (`mcu_spec.empty_in_progress' from the top, `mcu_spec.u_dut.
    // empty_in_progress' one level down). On the frozen corpus that is
    // 26,086 rows for 13,050 pairs at the mcu boundary alone.
    //
    // It never changed a count -- landings are counted as a set -- but it
    // breaks the manifest, whose whole claim is that every candidate pair
    // appears exactly once, and it makes `prove' attempt the same obligation
    // twice. The shallowest route is kept: its names are the ones closest to
    // the specification the reader will go and look at.
    //
    // Two routes disagreeing on the verdict would be a real finding rather
    // than bookkeeping, so it is reported rather than resolved silently.
    // Measured across five boundaries when this was written: zero.
    //
    // Ordered by route depth first so that "the shallowest route survives" is
    // a property of the code rather than of the search's traversal order.
    std::stable_sort(result.begin(), result.end(),
                     [](const Transport& a, const Transport& b) {
                         if (a.property != b.property)
                             return a.property < b.property;
                         if (a.instance != b.instance)
                             return a.instance < b.instance;
                         return a.routeDepth < b.routeDepth;
                     });
    std::map<std::string, TransportResult> verdict;
    std::size_t collapsed = 0, disagreed = 0;
    result.erase(
        std::remove_if(result.begin(), result.end(),
                       [&](const Transport& transport) {
                           auto key =
                               transport.property + '\0' + transport.instance;
                           auto known = verdict.find(key);
                           if (known == verdict.end()) {
                               verdict.emplace(key, transport.result);
                               return false;
                           }
                           collapsed++;
                           if (known->second != transport.result) {
                               disagreed++;
                               std::cerr
                                   << "two routes disagree: "
                                   << transport.property << " at "
                                   << transport.instance << " is "
                                   << toString(known->second) << " and "
                                   << toString(transport.result) << "\n";
                           }
                           return true;
                       }),
        result.end());
    if (collapsed)
        std::cerr << collapsed << " duplicate (property, instance) row(s) "
                  << "collapsed, " << disagreed << " with disagreeing verdicts"
                  << "\n";

    std::stable_sort(result.begin(), result.end(),
                     [](const Transport& a, const Transport& b) {
                         if (a.property != b.property) return a.property < b.property;
                         if (a.depth != b.depth) return a.depth < b.depth;
                         return a.instance < b.instance;
                     });

    return result;
}

void writeText(const std::vector<Transport>& transports, std::ostream& out) {
    std::size_t full = 0, partial = 0, blocked = 0;

    for (const auto& transport : transports) {
        out << transport.property << "  ->  " << transport.instance << " : "
            << transport.module << "   [" << toString(transport.result);
        if (transport.result != TransportResult::Blocked)
            out << (transport.isAssumptionHere ? ", assume" : ", assert")
                << (transport.mentionsInput ? ", contextual" : ", self");
        out << "]\n";

        for (const auto& fate : transport.fates) {
            out << "    " << fate.parentSignal;
            if (fate.reached)
                out << "  ->  " << fate.childPort;
            else
                out << "  --  ";
                // The primary code leads, so a human scanning the log sees
                // the same label the manifest will carry; the prose and the
                // witness follow it.
                if (!fate.reasons.empty())
                    out << "[" << toString(primaryReason(fate.reasons))
                        << "] ";
                out << fate.blockedBy;
                if (!fate.witness.empty()) out << " -- " << fate.witness;
            out << '\n';
        }

        if (transport.result != TransportResult::Blocked && !transport.roundTrips)
            out << "    ROUND TRIP FAILED -- substituting sigma back does not "
                   "recover the property\n";

        if (transport.result != TransportResult::Blocked)
            out << "    error  " << [&] {
                std::ostringstream s;
                s << format(transport.monitor.errorSignal);
                return frontend::displayName(s.str());
            }() << '\n';

        out << '\n';

        switch (transport.result) {
            case TransportResult::Full:
                full++;
                break;
            case TransportResult::Partial:
                partial++;
                break;
            case TransportResult::Blocked:
                blocked++;
                break;
        }
    }

    std::size_t roundTripped = 0;
    for (const auto& transport : transports)
        if (transport.result != TransportResult::Blocked && transport.roundTrips)
            roundTripped++;

    std::size_t constraints = 0;
    for (const auto& transport : transports)
        if (transport.isAssumptionHere) constraints++;

    out << full << " full, " << partial << " partial, " << blocked
        << " blocked; " << roundTripped << " of " << (full + partial)
        << " round-trip\n";
    out << (full + partial - constraints) << " assertion(s) and "
        << constraints << " assumption(s)\n";
}

void writeJson(const std::vector<Transport>& transports, std::ostream& out,
               const std::vector<automaton::UnsupportedProperty>& refused) {
    out << "{\n \"excluded\": [";
    for (std::size_t i = 0; i < refused.size(); i++)
        out << (i ? ",\n  " : "\n  ")
            << "{\"property\": \"" << escape(refused[i].property)
            << "\", \"reason\": \"" << escape(refused[i].reason) << "\"}";
    out << (refused.empty() ? "" : "\n ") << "],\n";
    out << " \"transports\": [\n";
    for (std::size_t i = 0; i < transports.size(); i++) {
        const auto& transport = transports[i];
        out << "  {\"property\": \"" << escape(transport.property)
            << "\", \"instance\": \"" << escape(transport.instance)
            << "\", \"module\": \"" << escape(transport.module)
            << "\", \"result\": \"" << toString(transport.result)
            << "\", \"signals\": [";
        for (std::size_t f = 0; f < transport.fates.size(); f++) {
            const auto& fate = transport.fates[f];
            if (f != 0) out << ", ";
            out << "{\"parent\": \"" << escape(fate.parentSignal)
                << "\", \"reached\": " << (fate.reached ? "true" : "false")
                << ", \"child_port\": \"" << escape(fate.childPort)
                << "\", \"note\": \"" << escape(fate.blockedBy) << "\"";
            if (!fate.reasons.empty()) {
                out << ", \"primary_reason_code\": \""
                    << toString(primaryReason(fate.reasons)) << "\"";
                out << ", \"all_reason_codes\": [";
                // In precedence order, not discovery order, so two runs
                // agree byte for byte whatever order the premises were
                // written in.
                bool firstCode = true;
                for (auto candidate : PRECEDENCE)
                    for (auto reason : fate.reasons)
                        if (reason == candidate) {
                            if (!firstCode) out << ", ";
                            firstCode = false;
                            out << "\"" << toString(candidate) << "\"";
                        }
                out << "]";
            }
            if (!fate.path.empty()) {
                out << ", \"path\": [";
                for (std::size_t k = 0; k < fate.path.size(); k++)
                    out << (k ? ", " : "") << "\"" << fate.path[k] << "\"";
                out << "]";
            }
            if (!fate.witnessKind.empty())
                out << ", \"witness_kind\": \"" << escape(fate.witnessKind)
                    << "\", \"witness\": \"" << escape(fate.witness) << "\"";
            out << "}";
        }
        out << "]}" << (i + 1 == transports.size() ? "\n" : ",\n");
    }
    out << " ]\n}\n";
}

}  // namespace transport
}  // namespace veval
