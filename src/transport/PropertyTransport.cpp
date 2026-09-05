#include "PropertyTransport.h"

#include "SymbolicEval.h"

#include "../frontend/ElaboratedDesign.h"

#include <ebmc/transition_system.h>

#include <util/arith_tools.h>
#include <util/bitvector_expr.h>
#include <util/format_expr.h>
#include <util/mathematical_types.h>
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

// The frozen precedence table, highest first (讨论.md three-way merge
// ruling, v1).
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

// The flat forms, rendered from the three axes.
//
// Both are total functions of the axes: given the same measurement they
// produce the same list, whatever order the code that took the measurement
// happens to be written in. That is the property the old accumulating design
// did not have, and it is why the catch-all could mask a premise for every
// input in existence.
std::vector<ReasonCode> SignalFate::reasons() const {
    // A landing has no failed premise. Nothing about the target -- a
    // blackboxed module, a guard that is also read elsewhere -- turns a
    // carried observation into a refused one.
    if (reached) return {};

    std::vector<ReasonCode> codes;

    // Both of these are premises about an observation sigma has NO binding
    // for, and they are scoped to that case on purpose. A blackboxed module's
    // PORTS are an ordinary landing -- the interface contract survives the
    // body being abstracted -- so only a read with no binding at all is a
    // read of its internals. And when the guard's signal does have a binding,
    // whatever went wrong is that binding's failure and carries that
    // binding's code; `the guard could not be carried' is the case where
    // there was nothing to carry it through.
    if (edge.kind == EdgeFact::Kind::None) {
        if (edge.blackboxTarget)
            codes.push_back(ReasonCode::BlackboxInterface);
        if (role == RoleFact::AbortAtom)
            codes.push_back(ReasonCode::DisableIffIncompatible);
    }
    if (edge.tiedOff) codes.push_back(ReasonCode::Constant);

    // The base code is the ABSENCE of same-cycle evidence, and the upgrade
    // stands alongside it rather than replacing it: the observation still has
    // no same-cycle witness, and that is what forbids the transport.
    if (fall == FallFact::Registered) {
        codes.push_back(ReasonCode::Registered);
        codes.push_back(ReasonCode::NoSameCycleWitness);
    } else if (fall == FallFact::CrossClock) {
        codes.push_back(ReasonCode::CrossClock);
        codes.push_back(ReasonCode::NoSameCycleWitness);
    }

    if (edge.parentComputes) codes.push_back(ReasonCode::ComputedComb);

    if (edge.kind == EdgeFact::Kind::SliceOutside)
        codes.push_back(ReasonCode::ReadOutsideSlice);

    if (edge.kind == EdgeFact::Kind::SliceRefused) {
        // Classified Partial with no recorded shape at all: the binding kind
        // is the only thing known about it.
        if (edge.shapeCodes.empty())
            codes.push_back(ReasonCode::ComputedComb);
        else
            for (auto shape : edge.shapeCodes) codes.push_back(shape);
    }

    return codes;
}

std::vector<std::string> SignalFate::path() const {
    std::vector<std::string> tags;

    switch (edge.kind) {
        case EdgeFact::Kind::AlreadyLocal:
            // Neither a refusal nor a mapping, and no branch routed it.
            return tags;
        case EdgeFact::Kind::Whole:
            tags.push_back("whole");
            if (edge.retyped) tags.push_back("typecast");
            return tags;
        case EdgeFact::Kind::SliceCarried:
            tags.push_back("partial");
            tags.push_back("slice-runs");
            return tags;
        case EdgeFact::Kind::SliceOutside:
            tags.push_back("partial");
            tags.push_back("slice-runs");
            tags.push_back("read-outside");
            return tags;
        case EdgeFact::Kind::SliceRefused:
            // No runs were recorded -- that is what makes it Refused rather
            // than Outside -- so there is no `slice-runs' step to report.
            tags.push_back("partial");
            tags.push_back("shape-refused");
            return tags;
        case EdgeFact::Kind::None:
            break;
    }

    // Sigma had nothing, so attribution ran. Its branches, in the order it
    // takes them.
    if (edge.blackboxTarget) tags.push_back("blackbox");
    if (role == RoleFact::AbortAtom) tags.push_back("abort-atom");
    if (edge.tiedOff) tags.push_back("constant");
    if (fall == FallFact::Registered) tags.push_back("seq-registered");
    if (fall == FallFact::CrossClock) tags.push_back("seq-crossclock");
    if (edge.parentComputes) tags.push_back("computed");
    if (reasons().empty()) tags.push_back("no-relation");

    return tags;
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

std::string toString(AssumeGrade grade) {
    switch (grade) {
        case AssumeGrade::ClaimedSyntactic:
            return "claimed-syntactic";
        case AssumeGrade::SoundAsConstraint:
            return "sound-as-constraint";
        case AssumeGrade::Refused:
            return "refused";
    }
    return "?";
}

const char* const kNoPortBinding = "no-port-binding";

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
    // The port carries this signal ENTIRE, as one member of a concatenation
    // of whole signals (PLAN-2c milestone 1). Then -- and only then -- a read
    // of the signal AS A WHOLE is a read of one contiguous field of the port
    // and rewrites as a single select of it.
    //
    // Set by the layout that licensed it rather than measured off the
    // segments afterwards, and the difference is not cosmetic. A sign
    // extension `{signed_exp_a[6], signed_exp_a}' also has a run covering all
    // of `signed_exp_a'; a whole read of it must stay refused, because bit 6
    // arrives twice and the binding does not say which copy the rewritten
    // property should read.
    bool wholeSignal = false;
};

// How many bits a type is, or zero when the answer is not a plain width.
mp_integer bitWidth(const typet& type) {
    if (type.id() == ID_bool) return 1;
    if (can_cast_type<bitvector_typet>(type))
        return to_bitvector_type(type).get_width();
    return 0;
}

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
    // parent signal -> which MEMBER of a refused concatenation stopped it.
    //
    // The codes say what the side-condition was; on a sixteen-member binding
    // they do not say which member violated it, and re-deriving that from the
    // printed expression is work the refusal can do once. Populated only for
    // concatenations of two or more members.
    std::map<irep_idt, std::string> partialWitness;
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

// The runs of ONE signal a binding selects, or nothing.
//
// Everything this accepts is a view of a single signal: a slice, a
// concatenation of slices of the same signal, a sign extension. A second
// signal makes it refuse -- that shape is wholeMemberConcat's, below, and the
// two are disjoint by construction so that adding the second one changed
// nothing about the first.
std::optional<Slice> asSlice(const PortBinding& binding) {
    auto width_of = bitWidth;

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

// `port = {s_k, ..., s_0}', every member a whole signal: which run of the port
// carries each member. PLAN-2c milestone 1.
//
// A concatenation lists its operands most significant first, so the last one
// sits at the port's bit zero and member i occupies
// `[lo_i + |s_i| - 1 : lo_i]', with lo_i the widths of everything to its
// right. An observation reading `s_i[a:b]' therefore reads
// `port[lo_i + a : lo_i + b]' -- which is exactly what `rebase' computes from
// the member's segment, so the arithmetic lives in one place for both shapes.
//
// EVERY member must be a bare symbol of its own full width, and no symbol may
// appear twice. A member that is a slice, a constant pad, a repeat (a sign
// extension is one), a dynamic index or an implicit width change is refused
// here and stays refused: those bits are traceable too, but not by this
// arithmetic, and milestone 2 is where per-member sourcing belongs. The
// refusal names the member -- see blockingMember.
//
// Single-signal shapes are left to asSlice: this returns nothing unless at
// least two DISTINCT signals sit side by side, so nothing that used to carry
// takes a different route now.
std::vector<std::pair<irep_idt, Slice>> wholeMemberConcat(
    const PortBinding& binding) {
    const exprt* top = &binding.parentExpr;
    while (top->id() == ID_typecast) top = &to_typecast_expr(*top).op();
    if (top->id() != ID_concatenation) return {};

    std::vector<std::pair<irep_idt, Slice>> members;
    std::set<irep_idt> seen;
    mp_integer portLo = 0;

    const auto& operands = top->operands();
    for (auto it = operands.rbegin(); it != operands.rend(); ++it) {
        // The width the member occupies ON THE PORT is the operand's own,
        // which a cast can make differ from the signal's. When it does, the
        // port holds bits the signal does not have and which they are is the
        // cast's business, not the binding's: refuse rather than guess.
        const auto occupies = bitWidth(it->type());

        const exprt* member = &*it;
        while (member->id() == ID_typecast)
            member = &to_typecast_expr(*member).op();
        if (member->id() != ID_symbol) return {};

        const auto& symbol = to_symbol_expr(*member);
        const auto width = bitWidth(symbol.type());
        if (width == 0 || occupies != width) return {};
        if (!seen.insert(symbol.get_identifier()).second) return {};

        members.emplace_back(
            symbol.get_identifier(),
            Slice{binding.port, {Segment{portLo, 0, width}}, true});
        portLo += width;
    }

    // One member is a single signal wearing a concatenation, which is
    // asSlice's business and always was.
    if (members.size() < 2) return {};
    return members;
}

// The printed form of an expression, in the names a reader of the RTL uses.
std::string shown(const exprt& expr) {
    std::ostringstream out;
    out << format(expr);
    return frontend::displayName(out.str());
}

// Which member of a concatenation stops it from carrying, and why.
//
// Milestone 1 carries `port = {s_k, ..., s_0}' when every member is a whole
// signal. The shapes it cannot carry stay refused, and a refusal that says
// only "the admitted fragment does not certify this binding" sends the reader
// to re-derive, from a binding that can be sixteen members long, which member
// was the problem. The witness names it: its position counted from bit zero,
// its printed form, the port bits it occupies, and what it is.
//
// Empty for anything that is not a concatenation of at least two members --
// there is no member to name then -- and empty for a concatenation every
// member of which is whole, which is not a refusal at all.
std::string blockingMember(const PortBinding& binding) {
    const exprt* top = &binding.parentExpr;
    while (top->id() == ID_typecast) top = &to_typecast_expr(*top).op();
    if (top->id() != ID_concatenation || top->operands().size() < 2) return {};

    std::map<irep_idt, std::size_t> seen;
    mp_integer portLo = 0;
    std::size_t position = 0;

    for (auto it = top->operands().rbegin(); it != top->operands().rend();
         ++it, ++position) {
        const auto occupies = bitWidth(it->type());

        const exprt* member = &*it;
        while (member->id() == ID_typecast)
            member = &to_typecast_expr(*member).op();

        std::string what;
        if (member->is_constant()) {
            what = "a constant pad";
        } else if (member->id() == ID_extractbits ||
                   member->id() == ID_extractbit) {
            const auto& source = member->operands()[0];
            const bool dynamic =
                !numeric_cast<mp_integer>(member->operands()[1]).has_value();
            what = dynamic ? "a dynamically indexed select of `" +
                                 shown(source) + "'"
                           : "a slice of `" + shown(source) + "'";
        } else if (member->id() != ID_symbol) {
            what = "a term the parent computes";
        } else {
            const auto& symbol = to_symbol_expr(*member);
            const auto width = bitWidth(symbol.type());
            auto repeat = seen.find(symbol.get_identifier());
            if (repeat != seen.end())
                what = "a second copy of `" + shown(symbol) +
                       "', already carried by member " +
                       std::to_string(repeat->second);
            else if (width == 0)
                what = "a member whose width the frontend does not state";
            else if (occupies != width)
                what = "an implicit width change of `" + shown(symbol) + "'";
            else
                seen.emplace(symbol.get_identifier(), position);
        }

        if (!what.empty()) {
            std::ostringstream out;
            out << "member " << position << " of the concatenation, `"
                << shown(*it) << "'";
            if (occupies > 0)
                out << ", at port bits [" << (portLo + occupies - 1) << ":"
                    << portLo << "]";
            out << ", is " << what
                << "; a concatenation carries only when every member is a "
                   "whole signal";
            return out.str();
        }

        if (occupies == 0) return {};  // no bit arithmetic past an unknown width
        portLo += occupies;
    }

    return {};
}

// Rewrite every read of `name' into the same read of `port', shifted down by
// `lo'. Fails -- and leaves `expr' unusable -- when `name' is read outside
// the runs, because then the property is not about what the child has.
//
// A read of the signal AS A WHOLE fails too, with one exception: when the port
// carries the whole signal in one run, as a member of a whole-member
// concatenation (`wholeSignal'). Those bits are then a contiguous field of the
// port, and the read becomes one select of that field. Outside that shape a
// whole read has nowhere to go -- through a sign extension the signal's bits
// are on the port twice, and through a slice they are not all there at all.
//
// `wholeRead', when given, is set if such a read was rewritten. Undoing the
// rewrite needs to know: `s' and `s[|s|-1:0]' are different expressions that
// rebase onto the SAME select of the port, so which of them to put back is not
// a function of the segments.
bool rebase(exprt& expr, const irep_idt& name, const symbol_exprt& port,
            const std::vector<Segment>& segments, bool wholeSignal,
            bool* wholeRead = nullptr) {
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

    // A bare use is a use of the whole signal: carried only by a run that
    // holds the whole signal, and then as a select of the port's own bits.
    if (reads(expr)) {
        if (!wholeSignal || segments.size() != 1) return false;
        const auto& segment = segments.front();
        const auto width = bitWidth(expr.type());
        if (width == 0 || segment.sigLo != 0 || width != segment.width)
            return false;

        // The index type the Verilog frontend itself uses for a part select,
        // so a rebased read and an elaborated one are the same expression.
        auto at = from_integer(segment.portLo, integer_typet{});
        if (expr.type().id() == ID_bool)
            expr = extractbit_exprt{port, std::move(at)};
        else
            expr = extractbits_exprt{port, std::move(at), expr.type()};
        if (wholeRead != nullptr) *wholeRead = true;
        return true;
    }

    for (auto& op : expr.operands())
        if (!rebase(op, name, port, segments, wholeSignal, wholeRead))
            return false;

    return true;
}

// The rebases of one transport, indexed by the port they landed on.
using RebasesByPort =
    std::map<irep_idt, std::vector<const Transport::ClaimedRebase*>>;

// Put back what `rebase' took away: a read of `port' at bit k becomes a read
// of the signal the run says bit k came from.
//
// Only the runs are needed, not the direction the transport went, because a
// segment is an equality between two bit ranges.
//
// ONE pass over ALL the rebases, rather than one pass each. A whole-member
// concatenation puts SEVERAL signals on the SAME port, and undoing them a
// signal at a time each pass meets the other members' selects of that port,
// finds no run of its own that covers them, and reports the round trip failed
// on a transport that is exactly right.
//
// A read of a rebased port that NO run covers is still a failure, as it was:
// it is a read of bits nothing claims to have carried. Ports that were never
// rebased are left alone, also as before -- nothing here claims anything about
// them.
bool unrebase(exprt& expr, const RebasesByPort& byPort) {
    if (expr.id() == ID_extractbits || expr.id() == ID_extractbit) {
        auto& extract = expr.id() == ID_extractbits
                            ? static_cast<exprt&>(to_extractbits_expr(expr))
                            : static_cast<exprt&>(to_extractbit_expr(expr));
        auto& src = extract.operands()[0];
        auto& index = extract.operands()[1];

        auto rebases = src.id() == ID_symbol
                           ? byPort.find(to_symbol_expr(src).get_identifier())
                           : byPort.end();

        if (rebases != byPort.end()) {
            auto at = numeric_cast<mp_integer>(index);
            if (!at.has_value()) return false;

            mp_integer taken =
                expr.id() == ID_extractbit || expr.type().id() == ID_bool
                    ? 1
                    : to_bitvector_type(expr.type()).get_width();

            for (const auto* rebased : rebases->second)
                for (const auto& segment : rebased->segments) {
                    if (*at < segment.portLo ||
                        *at + taken > segment.portLo + segment.width)
                        continue;
                    const auto back = segment.sigLo + (*at - segment.portLo);

                    // `rebase' turned a BARE read of the signal into this
                    // select, so the bare read is what has to come back. A
                    // full-width select of the signal is a different
                    // expression, and putting that back instead would fail
                    // the comparison on a landing that is right.
                    if (rebased->wholeRead && back == 0 &&
                        taken == bitWidth(rebased->name.type()))
                        expr = rebased->name;
                    else {
                        src = rebased->name;
                        index = from_integer(back, index.type());
                    }
                    return true;
                }

            return false;
        }
    }

    for (auto& op : expr.operands())
        if (!unrebase(op, byPort)) return false;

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
// A clock port is recognised by name, by a convention of its own: a bare
// port name of `clock', or any name beginning with `clk'. That is
// deliberately WIDER than globalClockOrReset below, and the two are not
// interchangeable -- this one has to admit `clk_fast' and `clk_slow', since
// a design with two clock domains has two clock ports and neither is a
// single global net, while globalClockOrReset asks whether a signal is THE
// global clock or reset and answers from a closed list that includes the
// reset names this one must not admit. A design naming its clock something
// else is misclassified, which is a limitation to state rather than a bug to
// hide.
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
bool looksBlackboxed(const InstanceEdge& edge,
                     const BlackboxSet& blackboxes) {
    return blackboxes.count(edge.instance) != 0;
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
    // The member that blocked a concatenation, when the binding is one. A
    // refusal that cannot say where it stopped is a refusal the reader has to
    // re-derive; naming the member is the difference between "this binding is
    // not certified" and "member 0 is a constant pad".
    auto member = inverse.partialWitness.find(key);
    if (member != inverse.partialWitness.end() && fate.witness.empty()) {
        fate.witnessKind = "aggregate-member";
        fate.witness = member->second;
    }

    auto shapes = inverse.partialShapes.find(key);
    if (shapes == inverse.partialShapes.end()) return;
    // Left empty when nothing was recorded: reasons() renders the bare
    // SliceRefused kind as the fallback, which is what "the binding kind is
    // the only thing known about it" means.
    fate.edge.shapeCodes = shapes->second;
}

// Record every premise this observation fails.
//
// No early exit anywhere: exhaustiveness is what makes `all_reason_codes'
// stable under a revision of the precedence table, and it is what stopped
// the fallback from masking MULTI-SIGNAL-AGGREGATE.
void attribute(SignalFate& fate, const irep_idt& key, const Inverse& inverse,
               const SequentialReach& reach, bool blackboxTarget,
               bool isAbortAtom,
               const std::map<std::string, std::string>& clocks,
               const std::string& targetInstance) {
    fate.edge.blackboxTarget = blackboxTarget;

    // The `disable iff' guard could not be carried. The transported property
    // would then abort on a condition the child does not have, which is not
    // the property anybody wrote -- a different failure from an observation
    // that did not carry, and the reason this has its own premise.
    //
    // 32 pairs in the frozen corpus, in two shapes: the guard reaches the
    // instance only through a register (14), or does not reach it at all
    // (18, e.g. `partition_a', a combinational submodule with no reset port).
    // Both were reported as having no reason at all before this.
    fate.role = isAbortAtom ? RoleFact::AbortAtom : RoleFact::Observation;

    fate.edge.tiedOff = inverse.constants.count(key) != 0;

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

        fate.fall = crosses ? FallFact::CrossClock : FallFact::Registered;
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
    }

    auto computed = inverse.computed.find(key);
    if (computed != inverse.computed.end()) {
        fate.through = BindingKind::Computed;
        fate.blockedBy =
            "the parent computes what it drives into " + computed->second;
        fate.witnessKind = "computed-term";
        fate.witness = computed->second;
        fate.edge.parentComputes = true;
    }

    // No premise fired at all. Nothing about this instance mentions the
    // signal, this cycle or later: not a refusal of anything -- the property
    // simply has nothing to say here, and this pair is `irrelevant' rather
    // than `noticed'. Axis 2 says so explicitly rather than by the absence of
    // everything else.
    const auto codes = fate.reasons();
    if (codes.empty()) {
        if (fate.fall == FallFact::NotAsked) fate.fall = FallFact::NoRelation;
        fate.blockedBy = "does not reach this instance";
        return;
    }

    if (fate.blockedBy.empty()) {
        // The primary code already leads the printed line, so the prose must
        // add something rather than repeat it. The witness carries the
        // detail; when there is none, name the premise in words.
        switch (primaryReason(codes)) {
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

            case BindingKind::Partial: {
                // TWO shapes sigma can invert, and they are disjoint by
                // construction. ONE signal seen through one or more runs -- a
                // slice, a same-signal concatenation, a sign extension -- is
                // asSlice's, and it refuses the moment a second signal
                // appears. SEVERAL signals side by side, each a whole one, is
                // wholeMemberConcat's, and it requires at least two. So the
                // second shape cannot reroute anything the first used to
                // carry.
                //
                // The runs are per SIGNAL, not per binding: a port bound to
                // `{s_1, s_0}' carries s_1 in one run and s_0 in another, and
                // each member is recorded against itself. Recording the
                // binding's whole layout against every member -- which is what
                // asking asSlice once per symbol would have done -- would
                // claim each member is at every other member's bits.
                auto single = asSlice(binding);
                auto members = single.has_value()
                                   ? std::vector<std::pair<irep_idt, Slice>>{}
                                   : wholeMemberConcat(binding);

                for (const auto& symbol : symbols) {
                    const auto key = canonical(symbol.get_identifier());

                    // Record the run when the binding carries this signal
                    // over bits it names. A property that only reads bits
                    // inside such a run can be rewritten exactly; one that
                    // reads outside it cannot, and saying which is the
                    // difference between carrying a property and guessing.
                    const Slice* carries = nullptr;
                    if (single.has_value())
                        carries = &*single;
                    else
                        for (const auto& member : members)
                            if (member.first == symbol.get_identifier())
                                carries = &member.second;

                    if (carries != nullptr) {
                        inverse.slices[key].push_back(*carries);
                        if (binding.isOutput) {
                            inverse.driven.insert(
                                binding.port.get_identifier());
                            inverse.drivenKeys.insert(key);
                        }
                    }

                    else {
                        // The binding was refused: record WHY, so a refusal
                        // can name the side-condition instead of the bucket,
                        // and WHERE -- which member of the concatenation it
                        // stopped at.
                        auto& shapes = inverse.partialShapes[key];
                        for (auto reason : whySliceRefused(binding))
                            if (std::find(shapes.begin(), shapes.end(),
                                          reason) == shapes.end())
                                shapes.push_back(reason);

                        auto member = blockingMember(binding);
                        if (!member.empty())
                            inverse.partialWitness.emplace(key,
                                                           std::move(member));
                    }

                    inverse.partial.emplace(key, BindingKind::Partial);
                }
                break;
            }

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

std::vector<std::string> Transport::arrived() const {
    std::vector<std::string> result;
    for (const auto& fate : fates)
        if (fate.reached) result.push_back(fate.parentSignal);
    return result;
}

std::vector<Transport::Dropped> Transport::dropped() const {
    std::vector<Dropped> result;
    for (const auto& fate : fates) {
        if (fate.reached) continue;
        Dropped entry;
        entry.signal = fate.parentSignal;
        const auto codes = fate.reasons();
        // No code at all is itself the answer, and it has a name: sigma has
        // no entry for this observation anywhere in this instance. Reporting
        // it as an empty reason would make the vocabulary partial exactly
        // where the largest bucket is.
        entry.reason = codes.empty() ? kNoPortBinding
                                     : toString(primaryReason(codes));
        for (auto candidate : PRECEDENCE)
            for (auto code : codes)
                if (code == candidate) entry.reasons.push_back(toString(code));
        result.push_back(std::move(entry));
    }
    return result;
}

std::string stopReason(const Transport& transport) {
    bool anyDropped = false;
    std::vector<ReasonCode> codes;
    for (const auto& fate : transport.fates) {
        if (fate.reached) continue;
        anyDropped = true;
        for (auto code : fate.reasons()) codes.push_back(code);
    }
    if (!anyDropped) return {};
    // No code on ANY dropped signal is itself the answer: sigma has no entry
    // for them anywhere in this instance. `primaryReason' would answer
    // COMPUTED-COMB for an empty list, which is a claim about the parent's
    // logic that nothing here measured.
    if (codes.empty()) return kNoPortBinding;
    return toString(primaryReason(codes));
}

std::vector<std::string> stopReasons(const Transport& transport) {
    // CODES ONLY. `no-port-binding' is the name for the ABSENCE of a code
    // and is not one, so it appears in `reason' -- where something has to be
    // said -- and never in this list. Same rule at the signal level
    // (Transport::dropped), so the two forms of the same fact agree.
    std::set<ReasonCode> codes;
    for (const auto& fate : transport.fates) {
        if (fate.reached) continue;
        for (auto code : fate.reasons()) codes.insert(code);
    }
    std::vector<std::string> named;
    for (auto candidate : PRECEDENCE)
        if (codes.count(candidate)) named.push_back(toString(candidate));
    return named;
}

AssumeGrade assumeGrade(const Transport& transport) {
    // The round trip is the only check there is that a transported sentence
    // still says what it said at the boundary. Without it there is nothing to
    // grade -- not the whole sentence, not a weaker one.
    if (!transport.roundTrips) return AssumeGrade::Refused;

    switch (transport.result) {
        case TransportResult::Full:
            return AssumeGrade::ClaimedSyntactic;
        case TransportResult::Blocked:
            return AssumeGrade::Refused;
        case TransportResult::Partial:
            break;
    }

    // THE LINE D6 DRAWS, and the reason widening `partial' does not widen
    // what may be assumed.
    //
    // A slice binding carries some bits of the signal and the transport
    // certifies the monitor over exactly those bits: what lands is a
    // statement about this module's own port, weaker than the author's and
    // implied by it. That is a sound constraint.
    //
    // A signal sigma has no entry for is not weaker, it is elsewhere. The
    // atom cannot be dropped (that changes the sentence) and cannot be kept
    // (it names something this module does not have). Refused -- and such a
    // landing has no certified monitor either, so there would be nothing to
    // grant even if the argument went the other way.
    return transport.certified ? AssumeGrade::SoundAsConstraint
                               : AssumeGrade::Refused;
}

// Clock and reset arrive at every module and are not what "context" means
// here. Somebody writing a specification for one module in isolation uses
// them freely -- they are in its port list and their meaning is not in
// question -- so a property guarded by reset is still one that could have
// been written from the module alone.
//
// Recognised by name, which is a convention rather than a derivation. A
// design that calls its reset something else would be misclassified, and the
// classification is a measurement rather than a check, so that is a
// limitation to state rather than a bug to fix.
bool globalClockOrReset(const std::string& shown) {
    auto last = shown.rfind('.');
    auto base = last == std::string::npos ? shown : shown.substr(last + 1);
    return base == "clk" || base == "clock" || base == "clk_i" ||
           base == "rst" || base == "reset" || base == "rst_n" ||
           base == "rst_ni" || base == "resetn" || base == "rstn";
}

// ---------------------------------------------------------------------------
// transportDown, as five steps with five signatures. TODO.md 2 and 3.
//
// It used to be one function of six parameters that built the index, judged
// every observation, attributed the refusals, checked the round trip and
// exported the certificate. Three edits in one day had to be made carefully
// around the others.
//
// The split is not tidying. `attribution' -- the delayed edges read from
// trans() -- was in scope for the whole of it, and the ONLY thing stopping
// the substitution from reading it was a convention plus a CI check. Reading
// it would rewrite a property about THIS cycle onto a signal that holds the
// value one cycle later: a transported property that is perfectly provable
// and about the wrong thing, which no count can detect. Adding `--hops'
// nearly passed it in.
//
//   indexEdge       build the per-edge index, once
//   carry           WHICH OBSERVATIONS CARRY, and the rewriting that carries
//                   them. Takes no Attribution -- the blindness is a type
//                   rather than a habit, and a future edit cannot restore it
//                   by accident
//   attributeAll    why the rest did not carry. The only step that sees
//                   Attribution, and it writes no substitution
//   roundTripsBack  undo it all and compare against what arrived
//   exportClaims    what this code says it did, for the outside checker
// ---------------------------------------------------------------------------

namespace {

// ---- 1. the index --------------------------------------------------------

struct EdgeIndex {
    Inverse inverse;
    // The guard's signals, so a refusal can tell an observation that did not
    // carry apart from an abort condition that did not carry.
    std::set<irep_idt> abortAtoms;
    bool blackbox = false;
};

EdgeIndex indexEdge(const automaton::Monitor& monitor, const InstanceEdge& edge,
                    const std::map<irep_idt, irep_idt>& aliases,
                    const BlackboxSet& blackboxes) {
    EdgeIndex index;
    index.inverse = invert(edge, aliases);
    for (const auto& atom : monitor.abortAtoms)
        index.abortAtoms.insert(atom.get_identifier());
    index.blackbox = looksBlackboxed(edge, blackboxes);
    return index;
}

// ---- 2. the judgment -----------------------------------------------------

// One observation sigma has no usable edge for, held until attribution runs.
//
// Both names are kept. `key' is the alias class, which is what sigma and the
// sequential search are keyed by; `identifier' is the name the PROPERTY used,
// which is what the abort-atom set is keyed by. Collapsing the two makes a
// guard whose signal is renamed between levels stop being recognised as a
// guard.
struct Unexplained {
    std::size_t fate;
    irep_idt identifier;
    irep_idt key;
};

// Everything the substitution side produced, and everything it is allowed to
// know. There is no delayed-edge information in this structure and there is
// no path from it to any.
struct Carried {
    // The monitor with its bit selects rebased. Not yet substituted.
    automaton::Monitor rewritten;
    std::map<irep_idt, exprt> substitution;
    std::vector<Transport::ClaimedRebase> rebased;
    std::vector<SignalFate> fates;
    std::vector<Unexplained> unexplained;

    bool mentionsDriven = false;
    bool mentionsArriving = false;
    bool rebasePrintable = true;
};

// WHICH OBSERVATIONS CARRY, and the rewriting that carries them.
//
// THE SIGNATURE IS THE SPECIFICATION. There is no Attribution parameter and
// there must never be one: everything this function may consult comes from
// invar() -- the port bindings -- and from the property's own syntax. The
// transition relation says what a signal becomes A CYCLE LATER, and that is
// never grounds for rewriting a property about this cycle.
//
// Observations sigma has no usable edge for are recorded in `unexplained'
// with an empty fate, for attributeAll to finish. Splitting it that way is
// what lets this function be blind: it can say "nothing here", which needs no
// trans(), without being able to say why, which does.
Carried carry(const automaton::Monitor& monitor, const InstanceEdge& edge,
              const std::map<irep_idt, irep_idt>& aliases,
              const EdgeIndex& index) {
    Carried carried;
    carried.rewritten = monitor;

    const auto& inverse = index.inverse;

    auto canonical = [&aliases](const irep_idt& name) {
        auto it = aliases.find(name);
        return it == aliases.end() ? name : it->second;
    };

    for (const auto& symbol : monitor.atomSymbols()) {
        const auto& identifier = symbol.get_identifier();
        const auto key = canonical(identifier);

        SignalFate fate;
        fate.parentSignal = display(identifier);
        // AXIS 3, from the property's syntax, and AXIS 1's target flag: both
        // are known here whatever happens next, so they are recorded here
        // rather than only where they happen to be consulted.
        fate.role = index.abortAtoms.count(identifier) != 0
                        ? RoleFact::AbortAtom
                        : RoleFact::Observation;
        fate.edge.blackboxTarget = index.blackbox;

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
            // already-local: neither a refusal nor a mapping -- the third
            // destination

            carried.mentionsDriven = true;
            fate.driven = true;
            fate.edge.kind = EdgeFact::Kind::AlreadyLocal;
            fate.childPort = fate.parentSignal;
            fate.through = BindingKind::Whole;
            fate.reached = true;
            carried.fates.push_back(std::move(fate));
            continue;
        }

        auto whole = inverse.whole.find(key);
        if (whole != inverse.whole.end()) {
            fate.edge.kind = EdgeFact::Kind::Whole;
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
                fate.edge.retyped = true,
                replacement = typecast_exprt{replacement, symbol.type()};

            if (inverse.driven.count(
                    to_symbol_expr(whole->second).get_identifier()) ||
                inverse.drivenKeys.count(key)) {
                carried.mentionsDriven = true;
                fate.driven = true;
            } else if (!globalClockOrReset(fate.childPort))
                carried.mentionsArriving = true;

            carried.substitution.emplace(identifier, replacement);
            carried.fates.push_back(std::move(fate));
            continue;
        }

        auto partial = inverse.partial.find(key);
        if (partial != inverse.partial.end()) {
            // Some of its bits reach the child. Whether the PROPERTY reaches
            // it is a different question, and an answerable one: if every bit
            // the property reads lies inside one run the child carries, the
            // reads can be rewritten onto that port exactly. If any read
            // falls outside, or the signal is used whole, the property is
            // about bits the child does not have and must not be carried.
            auto runs = inverse.slices.find(key);
            if (runs != inverse.slices.end()) {
                for (const auto& run : runs->second) {
                    auto attempt = carried.rewritten;
                    // Whether a read of the whole signal was rewritten, over
                    // the AUTOMATON only: the round trip checks the automaton,
                    // and the printed form is rebased separately below.
                    bool wholeRead = false;
                    if (rebase(attempt.init, identifier, run.port,
                               run.segments, run.wholeSignal, &wholeRead) &&
                        rebase(attempt.trans, identifier, run.port,
                               run.segments, run.wholeSignal, &wholeRead) &&
                        rebase(attempt.errorSignal, identifier, run.port,
                               run.segments, run.wholeSignal, &wholeRead) &&
                        rebase(attempt.livenessSignal, identifier, run.port,
                               run.segments, run.wholeSignal, &wholeRead)) {
                        // The printed form travels the same way, and is
                        // conjoined SEPARATELY on purpose: a printed tree
                        // that will not rebase must cost the landing its
                        // SVA, never the landing itself. Rebased on a copy
                        // because a failed rebase leaves its argument half
                        // rewritten.
                        bool printed = false;
                        if (run.segments.size() == 1 &&
                            attempt.sourceProperty.is_not_nil()) {
                            exprt candidate = attempt.sourceProperty;
                            if (rebase(candidate, identifier, run.port,
                                       run.segments, run.wholeSignal)) {
                                attempt.sourceProperty = std::move(candidate);
                                printed = true;
                            }
                        }
                        if (!printed) carried.rebasePrintable = false;

                        carried.rewritten = std::move(attempt);
                        carried.rebased.push_back({symbol, run.port,
                                                   run.segments,
                                                   run.wholeSignal,
                                                   wholeRead});
                        if (inverse.driven.count(run.port.get_identifier()) ||
                            inverse.drivenKeys.count(key)) {
                            carried.mentionsDriven = true;
                            fate.driven = true;
                        } else if (!globalClockOrReset(
                                     display(run.port.get_identifier())))
                            carried.mentionsArriving = true;
                        fate.childPort =
                            display(run.port.get_identifier());
                        fate.edge.kind = EdgeFact::Kind::SliceCarried;
                        fate.through = BindingKind::Partial;
                        fate.reached = true;
                        break;
                    }
                }
            }

            if (fate.reached) {
                carried.fates.push_back(std::move(fate));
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
                fate.edge.kind = EdgeFact::Kind::SliceOutside;
                fate.blockedBy =
                    "reaches the child only through a slice, and the property "
                    "reads outside it";
                fate.witnessKind = "partial-bits";
                std::ostringstream carriedBits;
                for (const auto& run : runs->second) {
                    if (!carriedBits.str().empty()) carriedBits << ", ";
                    carriedBits << display(run.port.get_identifier());
                }
                fate.witness = "carried by " + carriedBits.str();
            } else {
                fate.edge.kind = EdgeFact::Kind::SliceRefused;
                fate.blockedBy =
                    "the binding is a view the admitted fragment does not "
                    "certify";
                attributeSlice(fate, key, inverse);
            }
            carried.fates.push_back(std::move(fate));
            continue;
        }

        // Sigma has no edge at all for this observation. Whether that is
        // "nothing to do with this instance" or "it arrives a cycle later"
        // is a question about trans(), which this function cannot see and
        // must not answer.
        carried.unexplained.push_back({carried.fates.size(), identifier, key});
        carried.fates.push_back(std::move(fate));
    }

    return carried;
}

// ---- 3. attribution ------------------------------------------------------

// Why the observations that did not carry did not carry.
//
// The only step that sees Attribution, and it writes nothing that any
// substitution reads: it fills in `blockedBy', the reason codes and the
// witness on fates `carry' already decided against.
void attributeAll(Carried& carried, const InstanceEdge& edge,
                  const std::map<irep_idt, irep_idt>& aliases,
                  const EdgeIndex& index, const Attribution& attribution,
                  const AliasClasses& classes, ReachCache& cache) {
    for (const auto& pending : carried.unexplained) {
        // The walk belongs to the SIGNAL, not to this pair -- see
        // SequentialReach. Done once per signal for the whole run when a
        // caller supplied the cache.
        auto cached = cache.find(pending.key);
        if (cached == cache.end())
            cached = cache.emplace(pending.key,
                                   sequentialReach(pending.key, aliases,
                                                   classes, attribution))
                         .first;

        attribute(carried.fates[pending.fate], pending.key, index.inverse,
                  cached->second, index.blackbox,
                  index.abortAtoms.count(pending.identifier) != 0,
                  attribution.clocks, edge.instance);
    }
}

// ---- 4. the round trip ---------------------------------------------------

// Does substituting sigma back recover the property that arrived?
//
// The only check there is that a landing says what it should. Everything else
// counts landings, and a count is indifferent to whether a bit index was
// rebased onto the wrong half of a port -- that failure produces a property
// about the child which is perfectly provable and about the wrong thing.
bool roundTripsBack(const automaton::Monitor& arrived,
                    const automaton::Monitor& landed,
                    const std::map<irep_idt, exprt>& substitution,
                    const std::vector<Transport::ClaimedRebase>& rebased) {
    auto back = landed;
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

    // Indexed by port, and undone in one pass: a whole-member concatenation
    // lands several signals on the same port, and a pass per signal would
    // meet the others' selects and call a sound transport unrecovered.
    RebasesByPort byPort;
    for (const auto& one : rebased)
        byPort[one.port.get_identifier()].push_back(&one);

    if (undone && !byPort.empty())
        undone = unrebase(back.init, byPort) && unrebase(back.trans, byPort) &&
                 unrebase(back.errorSignal, byPort) &&
                 unrebase(back.livenessSignal, byPort);

    return undone && back.errorSignal == arrived.errorSignal &&
           back.trans == arrived.trans && back.init == arrived.init;
}

// ---- 5. the export -------------------------------------------------------

// The two ends and the claim, for an outside checker.
//
// `source' is the monitor as it ARRIVED -- before the bit-select rebasing,
// not after -- so a checker that trusts nothing here has to redo the segment
// arithmetic itself. Handing it the rebased monitor would quietly excuse the
// rebaser from being checked at all.
//
// Deliberately not the basis of any check here either: the checker rebuilds
// its own map from the raw elaborated equalities and then compares, so a
// disagreement between the rebuilt map and this one is itself a finding.
void exportClaims(Transport& transport, const automaton::Monitor& source,
                  const std::map<irep_idt, exprt>& substitution,
                  const std::vector<Transport::ClaimedRebase>& rebased) {
    transport.source = source;
    transport.claimedSubstitution = substitution;
    transport.claimedRebases = rebased;
}

}  // namespace

Transport transportDown(const automaton::Monitor& monitor,
                        const InstanceEdge& edge,
                        const std::map<irep_idt, irep_idt>& aliases,
                        const Attribution& attribution,
                        const AliasClasses& classes, ReachCache* cache,
                        const BlackboxSet& blackboxes) {
    Transport transport;
    transport.property = monitor.property;
    transport.isAssumption = monitor.isAssumption;
    transport.isResetContract = monitor.isResetContract;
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

    const auto index = indexEdge(monitor, edge, aliases, blackboxes);

    auto carried = carry(monitor, edge, aliases, index);
    attributeAll(carried, edge, aliases, index, attribution, classIndex,
                 reachCache);

    transport.fates = std::move(carried.fates);

    // `substitution.empty()' no longer implies blocked: a property whose
    // signals are all already inside the instance needs no substitution and
    // is nonetheless entirely about that instance.
    // D6 (SPEC-broadcast): PART ARRIVED IS ITS OWN ANSWER.
    //
    // The classification is now a function of the fates and nothing else --
    // all arrived, none arrived, or some of each -- so the ledger's three
    // values and the `arrived'/`dropped' lists beside them cannot disagree.
    //
    // What this REPLACED, and why it was wrong to report: a record with one
    // signal carried whole and one signal sigma has no entry for used to be
    // written `blocked', indistinguishable from a record about an instance
    // the property has nothing to do with. That is the largest bucket in
    // every ledger and it was hiding the landings that very nearly worked.
    //
    // What it does NOT change is what may be assumed or asserted here: the
    // new partials grade `refused' (assumeGrade), and Tier-1 has always
    // required Full. See the grade's own comment for the argument.
    bool anyReached = false;
    bool anyDropped = false;
    // A dropped observation sigma has NO ENTRY for anywhere in this instance,
    // as opposed to one it carries only part of the bits of. The difference
    // is the whole of D6: bits of a slice are a weaker statement about this
    // module, an absent signal is a statement about somewhere else.
    bool anyUnbound = false;
    // CLOCK AND RESET ARE NOT AN ARRIVAL. They reach every instance in the
    // design by construction, so counting them would make `partial' mean
    // "this property mentions a clock" -- true of nearly every record in
    // every ledger, and worth nothing.
    bool anySubstantive = false;
    for (const auto& fate : transport.fates) {
        if (!fate.reached) {
            anyDropped = true;
            if (fate.edge.kind == EdgeFact::Kind::None) anyUnbound = true;
            continue;
        }
        anyReached = true;
        if (!globalClockOrReset(fate.childPort.empty() ? fate.parentSignal
                                                       : fate.childPort))
            anySubstantive = true;
    }

    // THE NARROW JUDGMENT, unchanged by D6: every observation carried across
    // a binding sigma admits. It is what the substituted monitor, the round
    // trip, the claims and every consumer of them stand on, and widening the
    // REPORT must not widen any of that. Before D6 this was `result !=
    // Blocked'; it now has a name of its own because `result' no longer
    // means it.
    const bool carriedWhole = anyReached && !anyUnbound;

    // D6 (SPEC-broadcast): PART ARRIVED IS ITS OWN ANSWER.
    //
    // What this replaced, and why it was wrong to report: a record with one
    // signal carried whole and one signal sigma has no entry for was written
    // `blocked', indistinguishable from a record about an instance the
    // property has nothing to do with. That is the largest bucket in every
    // ledger and it was hiding the landings that very nearly worked.
    //
    // `full' is exactly what it was -- nothing dropped -- so Tier-1, which
    // stands on it, does not move.
    if (anyReached && !anyDropped)
        transport.result = TransportResult::Full;
    else if (carriedWhole || anySubstantive)
        transport.result = TransportResult::Partial;
    else
        transport.result = TransportResult::Blocked;

    transport.certified = carriedWhole;
    transport.isAssumptionHere = carriedWhole && !carried.mentionsDriven;
    transport.mentionsInput = carried.mentionsArriving;
    transport.rebasePrintable = carried.rebasePrintable;

    if (carriedWhole) {
        transport.monitor =
            automaton::substituteAtoms(carried.rewritten, carried.substitution);
        exportClaims(transport, monitor, carried.substitution, carried.rebased);
        transport.roundTrips = roundTripsBack(monitor, transport.monitor,
                                              carried.substitution,
                                              carried.rebased);
    }

    return transport;
}


bool usableAsAssumption(const Transport& transport) {
    // A RESET CONTRACT IS NOT AN ALWAYS-ASSUMPTION. This function licenses
    // splicing a monitor in and constraining it never to fail, i.e. `at every
    // instant'; a reset contract says `at the initial instant', and granting
    // it at every instant would hold the design in reset forever -- every
    // held-in-reset property would then be vacuously true, which is precisely
    // the failure ruling D1 excludes. It is fed as an initial-state premise
    // instead; see prove::environment().
    if (transport.isResetContract) return false;
    // EVERYTHING ELSE IS THE GRADE, and only the grade (SPEC-broadcast D6).
    //
    // Blocked, a failed round trip, and a partial landing that lost a signal
    // sigma has no binding for are all `refused' there, which is exactly the
    // set this test excluded before D6 widened `partial'. A partial landing
    // that lost only bits of a slice still grades sound-as-constraint and is
    // still admitted, on the argument assumeGrade states.
    if (assumeGrade(transport) == AssumeGrade::Refused) return false;
    return transport.isAssumption || transport.isAssumptionHere;
}

std::vector<AuthoredAssumeOverDriven> authoredAssumesOverDriven(
    const std::vector<Transport>& transports) {
    std::vector<AuthoredAssumeOverDriven> found;
    for (const auto& transport : transports) {
        // The author's keyword is the whole reason this landing is an
        // assumption. A reset contract is excluded because it is not an
        // always-assumption at all -- it is an initial-instant premise, and
        // it is STATED at a boundary about signals the design drives as a
        // matter of course.
        if (!transport.isAssumption || transport.isResetContract) continue;
        // The same gate usableAsAssumption applies: a landing this tool
        // would not grant is not a landing worth warning about, because
        // nothing stands on it.
        if (assumeGrade(transport) == AssumeGrade::Refused) continue;
        // ... and this is the direction fact, unchanged: every signal
        // arriving through an input means nothing here drives it.
        if (transport.isAssumptionHere) continue;

        AuthoredAssumeOverDriven pair;
        pair.property = transport.property;
        pair.instance = transport.instance;
        pair.module = transport.module;
        for (const auto& fate : transport.fates)
            if (fate.driven) {
                pair.signal = fate.childPort.empty() ? fate.parentSignal
                                                     : fate.childPort;
                break;
            }
        found.push_back(std::move(pair));
    }
    std::sort(found.begin(), found.end(),
              [](const AuthoredAssumeOverDriven& a,
                 const AuthoredAssumeOverDriven& b) {
                  return a.property == b.property ? a.instance < b.instance
                                                  : a.property < b.property;
              });
    return found;
}

void warnAuthoredAssumesOverDriven(
    const std::vector<AuthoredAssumeOverDriven>& driven, std::ostream& out,
    bool recorded) {
    for (const auto& pair : driven) {
        // One fact per line, and the two long names on lines of their own: a
        // chip's property and instance paths are most of a terminal width by
        // themselves, and a warning nobody can read is a warning nobody acts
        // on.
        out << "warning: AUTHORED ASSUME OVER A NET THIS DESIGN DRIVES\n"
            << "warning:   property: " << pair.property << "\n"
            << "warning:   driver:   " << pair.instance << " : "
            << pair.module << "\n"
            << "warning:   drives:   "
            << (pair.signal.empty() ? "a signal this property names"
                                    : pair.signal)
            << "\n"
            << "warning:   An `assert' of the same sentence would have been "
               "an obligation\n"
            << "warning:   there and an engine would have been asked. "
               "Written `assume' it\n"
            << "warning:   is granted instead -- at that driver, and "
               "everywhere else it\n"
            << "warning:   lands.\n"
            // INFORMATION, NOT A DEFECT (ruling, Leiqi, 2026-08-06). The
            // tool takes the specification as its author wrote it: this is
            // not an error, nothing is flipped, and no run behaves
            // differently for having been told. It is said because an
            // assumption nobody was asked to discharge is otherwise
            // invisible to a reader of a proof table.
            << "warning:   NOTHING CHANGED, HERE OR ANYWHERE. The tool takes "
               "the boundary\n"
            << "warning:   specification as written; this is information "
               "about what is\n"
            << "warning:   trusted, not a defect and not a refusal.\n";
        if (recorded)
            out << "warning:   The pair is in the manifest under "
                   "`authored_assume_over_driven'.\n";
    }
    if (!driven.empty())
        out << "warning: " << driven.size() << " authored assumption landing"
            << (driven.size() == 1 ? "" : "s")
            << " over nets the design drives.\n";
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
BlackboxSet blackboxInstances(const transition_systemt& system,
                              const std::vector<InstanceEdge>& edges) {
    std::set<std::string> instances;
    for (const auto& edge : edges) instances.insert(edge.instance);

    std::set<std::string> hasBody;

    // An instance under an instance is a body. A wrapper that declares no
    // wire of its own still instantiates something, and the instantiation is
    // what a blackbox does not have.
    for (const auto& inner : instances) {
        auto dot = inner.rfind('.');
        while (dot != std::string::npos) {
            auto ancestor = inner.substr(0, dot);
            if (instances.count(ancestor)) hasBody.insert(ancestor);
            dot = ancestor.rfind('.');
        }
    }

    // Any symbol under an instance that is not one of its own ports is a
    // body. Walked from the SYMBOL up to its nearest enclosing instance: the
    // other direction is a loop over a design-sized container inside a loop
    // over another one.
    for (const auto& entry : system.symbol_table.symbols) {
        const auto& symbol = entry.second;
        if (symbol.is_input || symbol.is_output) continue;
        auto shown = display(entry.first);
        auto dot = shown.rfind('.');
        while (dot != std::string::npos) {
            auto scope = shown.substr(0, dot);
            if (instances.count(scope)) {
                hasBody.insert(scope);
                break;
            }
            dot = scope.rfind('.');
        }
    }

    // A constraint relating two names strictly under the SAME instance is
    // that instance's own doing, and is a body. Read from BOTH invar() and
    // trans(): a module whose entire body is `always_ff q <= d' over its own
    // ports leaves nothing in the invariant at all -- `hs_stage' in
    // test/tools/class_handshake.sv is exactly that, and it was reported as a
    // blackbox until trans() was added here.
    //
    // This clause is what a symbol census alone misses, and the case was
    // measured rather than imagined: `module passthru(...); assign
    // a_rdata_o = a_wdata_i; endmodule' leaves NO symbol behind -- both names
    // are ports -- and instantiates nothing, so the first two clauses call it
    // a blackbox. It is not; it has a body, and the body is right there in
    // invar() as `u_pt.a_rdata_o = u_pt.a_wdata_i'.
    //
    // The parent's own bindings do not trip it, which is the whole reason it
    // works: `u_bb.a_wdata_i = top.wdata' has one name under the instance and
    // one outside, so their deepest common scope is the parent, not the
    // instance.
    std::function<void(const exprt&)> walk = [&](const exprt& expr) {
        if (expr.id() == ID_and) {
            for (const auto& op : expr.operands()) walk(op);
            return;
        }

        std::set<std::string> names;
        std::function<void(const exprt&)> gather = [&](const exprt& e) {
            if (e.id() == ID_symbol || e.id() == ID_next_symbol)
                names.insert(display(e.get(ID_identifier)));
            for (const auto& op : e.operands()) gather(op);
        };
        gather(expr);
        if (names.size() < 2) return;

        // The deepest scope containing all of them, by dotted component --
        // not by character, or `u_a1' and `u_a2' would share `u_a'.
        auto components = [](const std::string& name) {
            std::vector<std::string> parts;
            std::size_t at = 0;
            while (true) {
                auto dot = name.find('.', at);
                if (dot == std::string::npos) {
                    parts.push_back(name.substr(at));
                    break;
                }
                parts.push_back(name.substr(at, dot - at));
                at = dot + 1;
            }
            return parts;
        };

        std::vector<std::string> common = components(*names.begin());
        for (const auto& name : names) {
            auto parts = components(name);
            std::size_t keep = 0;
            while (keep < common.size() && keep < parts.size() &&
                   common[keep] == parts[keep])
                keep++;
            common.resize(keep);
        }

        // The names themselves are inside the scope, so the last shared
        // component is the scope only when every name has more beyond it.
        // Trim upwards until an instance is found.
        while (!common.empty()) {
            std::string scope = common.front();
            for (std::size_t i = 1; i < common.size(); i++)
                scope += '.' + common[i];
            if (instances.count(scope)) {
                hasBody.insert(scope);
                return;
            }
            common.pop_back();
        }
    };
    walk(system.trans_expr.invar());
    walk(system.trans_expr.trans());

    BlackboxSet blackboxes;
    for (const auto& instance : instances)
        if (hasBody.count(instance) == 0) blackboxes.insert(instance);
    return blackboxes;
}

AliasClasses aliasClasses(const std::map<irep_idt, irep_idt>& aliases) {
    AliasClasses classes;
    for (const auto& alias : aliases) classes[alias.second].push_back(alias.first);
    return classes;
}

std::vector<Transport> transportAll(
    const automaton::MonitorSet& set,
    const std::vector<InstanceEdge>& edges,
    const std::map<irep_idt, irep_idt>& aliases,
    const Attribution& attribution, const BlackboxSet& blackboxes) {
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
                                  classes, &reachCache, blackboxes);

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
            const auto codes = fate.reasons();
            out << "    " << fate.parentSignal;
            if (fate.reached)
                out << "  ->  " << fate.childPort;
            else
                out << "  --  ";
                // The primary code leads, so a human scanning the log sees
                // the same label the manifest will carry; the prose and the
                // witness follow it.
                if (!codes.empty())
                    out << "[" << toString(primaryReason(codes))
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
        if (!transport.flowEdges.empty())
            out << "    route  " << symEvalRoute(transport) << '\n';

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
    // How many of those assumption landings are RESET CONTRACTS -- said only
    // when there are any, so a corpus without one prints the line it always
    // printed. The mechanical tally above counts every landing that arrives
    // through inputs, and a reset contract does; but a reader adding this
    // line up against a chip table would be adding an environment fact to a
    // count of intent, so the line says how many to take out.
    std::size_t resetContracts = 0;
    for (const auto& transport : transports)
        if (transport.isResetContract && transport.isAssumptionHere)
            resetContracts++;

    out << (full + partial - constraints) << " assertion(s) and "
        << constraints << " assumption(s)";
    if (resetContracts != 0)
        out << " (" << resetContracts
            << " of them reset-contract landing(s), which are environment "
               "facts and not intent)";
    out << "\n";
}

void writeJson(const std::vector<Transport>& transports, std::ostream& out,
               const std::vector<automaton::UnsupportedProperty>& refused,
               const std::vector<AuthoredAssumeOverDriven>& driven) {
    out << "{\n \"excluded\": [";
    for (std::size_t i = 0; i < refused.size(); i++)
        out << (i ? ",\n  " : "\n  ")
            << "{\"property\": \"" << escape(refused[i].property)
            << "\", \"reason\": \"" << escape(refused[i].reason) << "\"}";
    out << (refused.empty() ? "" : "\n ") << "],\n";
    // THE GUARD'S LEDGER, and only when it has something in it. A run that
    // found none writes the manifest it always wrote, which is what keeps
    // every recorded baseline in test/tools/ a statement about transport
    // rather than about this key.
    if (!driven.empty()) {
        out << " \"authored_assume_over_driven\": [\n";
        for (std::size_t i = 0; i < driven.size(); i++)
            out << "  {\"property\": \"" << escape(driven[i].property)
                << "\", \"instance\": \"" << escape(driven[i].instance)
                << "\", \"module\": \"" << escape(driven[i].module)
                << "\", \"signal\": \"" << escape(driven[i].signal) << "\"}"
                << (i + 1 == driven.size() ? "\n" : ",\n");
        out << " ],\n";
    }
    out << " \"transports\": [\n";
    for (std::size_t i = 0; i < transports.size(); i++) {
        const auto& transport = transports[i];
        out << "  {\"property\": \"" << escape(transport.property)
            << "\", \"instance\": \"" << escape(transport.instance)
            << "\", \"module\": \"" << escape(transport.module)
            << "\", \"result\": \"" << toString(transport.result)
            << "\", \"round_trip\": " << (transport.roundTrips ? "true" : "false")
            << ", \"depth\": " << transport.depth
            << ", \"route_depth\": " << transport.routeDepth
            << ", \"assume_here\": "
            << (transport.isAssumptionHere ? "true" : "false")
            << ", \"certified\": "
            << (transport.certified ? "true" : "false");
        // D6's two lists. Written on every record, including `full' (empty
        // `dropped') and `blocked' (empty `arrived'), so that a reader can
        // check `result' against them rather than take it, and so that a
        // consumer never has to ask whether an absent key means empty or
        // means an older run.
        const auto arrived = transport.arrived();
        out << ", \"arrived\": [";
        for (std::size_t a = 0; a < arrived.size(); a++)
            out << (a ? ", " : "") << "\"" << escape(arrived[a]) << "\"";
        out << "], \"dropped\": [";
        const auto dropped = transport.dropped();
        for (std::size_t d = 0; d < dropped.size(); d++) {
            if (d) out << ", ";
            out << "{\"signal\": \"" << escape(dropped[d].signal)
                << "\", \"reason\": \"" << escape(dropped[d].reason)
                << "\", \"reasons\": [";
            for (std::size_t r = 0; r < dropped[d].reasons.size(); r++)
                out << (r ? ", " : "") << "\"" << escape(dropped[d].reasons[r])
                    << "\"";
            out << "]}";
        }
        out << "]";
        // The premise grade, on the records where the author's keyword makes
        // it a premise question. An assertion has no grade -- it is Tier-1 or
        // it is a note -- and printing one there would invite a reader to
        // treat `sound-as-constraint' as a claim about the assertion.
        if (transport.isAssumption)
            out << ", \"assume_grade\": \""
                << toString(assumeGrade(transport)) << "\"";
        out << ", \"signals\": [";
        for (std::size_t f = 0; f < transport.fates.size(); f++) {
            const auto& fate = transport.fates[f];
            const auto codes = fate.reasons();
            const auto route = fate.path();
            if (f != 0) out << ", ";
            out << "{\"parent\": \"" << escape(fate.parentSignal)
                << "\", \"reached\": " << (fate.reached ? "true" : "false")
                << ", \"child_port\": \"" << escape(fate.childPort)
                << "\", \"note\": \"" << escape(fate.blockedBy) << "\"";
            if (fate.edge.kind == EdgeFact::Kind::AlreadyLocal)
                out << ", \"edge\": \"already-local\"";
            if (!codes.empty()) {
                out << ", \"primary_reason_code\": \""
                    << toString(primaryReason(codes)) << "\"";
                out << ", \"all_reason_codes\": [";
                // In precedence order, not discovery order, so two runs
                // agree byte for byte whatever order the premises were
                // written in.
                bool firstCode = true;
                for (auto candidate : PRECEDENCE)
                    for (auto reason : codes)
                        if (reason == candidate) {
                            if (!firstCode) out << ", ";
                            firstCode = false;
                            out << "\"" << toString(candidate) << "\"";
                        }
                out << "]";
            }
            if (!route.empty()) {
                out << ", \"path\": [";
                for (std::size_t k = 0; k < route.size(); k++)
                    out << (k ? ", " : "") << "\"" << route[k] << "\"";
                out << "]";
            }
            if (!fate.witnessKind.empty())
                out << ", \"witness_kind\": \"" << escape(fate.witnessKind)
                    << "\", \"witness\": \"" << escape(fate.witness) << "\"";
            out << "}";
        }
        out << "]";
        if (!transport.flowEdges.empty()) {
            out << ", \"edges\": [{\"kind\": \"binding\"}";
            for (const auto& flow : transport.flowEdges) {
                out << ", {\"kind\": \"" << escape(flow.kind) << "\"";
                if (!flow.record.empty())
                    out << ", \"record\": \"" << escape(flow.record) << "\"";
                if (!flow.detail.empty())
                    out << ", \"instance\": \"" << escape(flow.detail) << "\"";
                out << "}";
            }
            out << ", {\"kind\": \"binding\"}]";
            out << ", \"evidence_origin\": \""
                << escape(transport.evidenceOrigin) << "\"";
        }
        out << "}" << (i + 1 == transports.size() ? "\n" : ",\n");
    }
    out << " ]\n}\n";
}

}  // namespace transport
}  // namespace veval
