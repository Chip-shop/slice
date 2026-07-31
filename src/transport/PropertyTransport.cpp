#include "PropertyTransport.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/arith_tools.h>
#include <util/bitvector_expr.h>
#include <util/format_expr.h>
#include <util/std_expr.h>

#include <algorithm>
#include <functional>
#include <optional>
#include <map>
#include <ostream>
#include <sstream>
#include <set>

namespace veval {
namespace transport {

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
struct Segment {
    mp_integer portLo;
    mp_integer sigLo;
    mp_integer width;
};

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
};

// The runs of one symbol a binding selects.
//
// A concatenation lists its operands most significant first, so the last
// operand sits at the port's bit zero. Anything that is not a select of the
// same single symbol -- a constant filler, a second signal, arithmetic --
// makes the binding something other than a view of that signal, and the
// answer is no runs at all rather than a partial guess.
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
                // Carries no parent signal, so nothing to invert.
                break;
        }
    }

    // A signal that is bound whole somewhere is transportable, even if it
    // also feeds a computed port elsewhere. Prefer the usable binding.
    for (const auto& entry : inverse.whole) {
        inverse.partial.erase(entry.first);
        inverse.computed.erase(entry.first);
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
                        const std::map<irep_idt, irep_idt>& aliases) {
    Transport transport;
    transport.property = monitor.property;
    transport.isAssumption = monitor.isAssumption;
    transport.instance = edge.instance;
    transport.module = edge.module;
    transport.edge = edge;

    const auto inverse = invert(edge, aliases);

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
            mentionsDriven = true;
            fate.childPort = fate.parentSignal;
            fate.through = BindingKind::Whole;
            fate.reached = true;
            transport.fates.push_back(std::move(fate));
            continue;
        }

        auto whole = inverse.whole.find(key);
        if (whole != inverse.whole.end()) {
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
            // Some of its bits reach the child. Whether the PROPERTY reaches
            // it is a different question, and an answerable one: if every bit
            // the property reads lies inside one run the child carries, the
            // reads can be rewritten onto that port exactly. If any read
            // falls outside, or the signal is used whole, the property is
            // about bits the child does not have and must not be carried.
            auto runs = inverse.slices.find(key);
            if (runs != inverse.slices.end()) {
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

            fate.through = BindingKind::Partial;
            fate.blockedBy =
                "reaches the child only through a slice, and the property "
                "reads outside it";
            anyPartial = true;
            transport.fates.push_back(std::move(fate));
            continue;
        }

        auto computed = inverse.computed.find(key);
        if (computed != inverse.computed.end()) {
            fate.through = BindingKind::Computed;
            fate.blockedBy =
                "the parent computes what it drives into " + computed->second;
        } else {
            fate.blockedBy = "does not reach this instance";
        }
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

std::vector<Transport> transportAll(
    const automaton::MonitorSet& set,
    const std::vector<InstanceEdge>& edges,
    const std::map<irep_idt, irep_idt>& aliases) {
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

                auto transport = transportDown(here.monitor, edge, aliases);

                // How deep in the HIERARCHY, not how many search steps: with
                // aliases followed, a property about a chip output can reach
                // a grandchild in one step, and "one step" is not the number
                // a reader wants.
                transport.depth = static_cast<std::size_t>(
                    std::count(edge.instance.begin(), edge.instance.end(), '.'));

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
                out << "  --  " << fate.blockedBy;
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

void writeJson(const std::vector<Transport>& transports, std::ostream& out) {
    out << "{\n \"transports\": [\n";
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
                << "\", \"note\": \"" << escape(fate.blockedBy) << "\"}";
        }
        out << "]}" << (i + 1 == transports.size() ? "\n" : ",\n");
    }
    out << " ]\n}\n";
}

}  // namespace transport
}  // namespace veval
