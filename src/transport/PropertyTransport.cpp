#include "PropertyTransport.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/format_expr.h>
#include <util/std_expr.h>

#include <algorithm>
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
struct Inverse {
    // parent signal -> the child port that equals it
    std::map<irep_idt, exprt> whole;
    // parent signal -> how it reaches the child, when not whole
    std::map<irep_idt, BindingKind> partial;
    // parent signal -> the port it feeds through parent-side computation
    std::map<irep_idt, std::string> computed;
};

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
                if (symbols.size() == 1)
                    inverse.whole.emplace(
                        canonical(symbols.front().get_identifier()),
                        binding.port);
                break;

            case BindingKind::Partial:
                for (const auto& symbol : symbols)
                    inverse.partial.emplace(
                        canonical(symbol.get_identifier()),
                                            BindingKind::Partial);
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

    for (const auto& symbol : monitor.atomSymbols()) {
        const auto& identifier = symbol.get_identifier();
        const auto key = canonical(identifier);

        SignalFate fate;
        fate.parentSignal = display(identifier);

        // Already inside. A specification written over an architectural
        // interface -- the decoded instruction bundle a scheduler hands its
        // execution units, say -- names it by a hierarchical reference, and
        // such a name is below the instance before transport does anything.
        // Reporting "does not reach this instance" about a signal that is
        // already there is absurd, and it is what stopped ISA-level intent
        // from travelling at all.
        const auto inside = edge.instance + '.';
        if (fate.parentSignal.compare(0, inside.size(), inside) == 0) {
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

            substitution.emplace(identifier, replacement);
            transport.fates.push_back(std::move(fate));
            continue;
        }

        auto partial = inverse.partial.find(key);
        if (partial != inverse.partial.end()) {
            // The signal does reach the child, but only some of its bits. We
            // do not substitute: a port carrying part of `sig` is not `sig`,
            // and pretending otherwise would silently change the property.
            fate.through = BindingKind::Partial;
            fate.blockedBy = "reaches the child only through a slice";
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

    if (transport.result != TransportResult::Blocked)
        transport.monitor = automaton::substituteAtoms(monitor, substitution);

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
            << transport.module << "   [" << toString(transport.result)
            << "]\n";

        for (const auto& fate : transport.fates) {
            out << "    " << fate.parentSignal;
            if (fate.reached)
                out << "  ->  " << fate.childPort;
            else
                out << "  --  " << fate.blockedBy;
            out << '\n';
        }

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

    out << full << " full, " << partial << " partial, " << blocked
        << " blocked\n";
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
