#include "Certificate.h"

#include "../frontend/ElaboratedDesign.h"

#include <ebmc/transition_system.h>
#include <util/json.h>
#include <util/json_irep.h>
#include <util/std_expr.h>

#include <deque>
#include <map>
#include <ostream>
#include <set>
#include <vector>

namespace veval {
namespace transport {

namespace {

std::string escape(const std::string& text) {
    std::string out;
    for (char c : text) {
        if (c == '"' || c == '\\') out += '\\';
        out += c;
    }
    return out;
}

// The serializer is shared with the tool being checked, and that is allowed:
// a checker needs to read the same trees, and a serializer that lost
// information would show up as trees that do not compare equal, not as a
// transport that wrongly passes. What must not be shared is the REWRITER,
// and none of it is reachable from here.
std::string tree(const exprt& expr) {
    std::ostringstream out;
    out << json_irept(false).convert_from_irep(expr);
    return out.str();
}

void symbolsOf(const exprt& expr, std::set<irep_idt>& into) {
    if (expr.id() == ID_symbol || expr.id() == ID_next_symbol)
        into.insert(expr.get(ID_identifier));
    for (const auto& op : expr.operands()) symbolsOf(op, into);
}

// Split on conjunction and nothing else.
//
// A structural decomposition, not a reading: `a & b' is two constraints in
// any interpretation. Deciding which conjuncts are port bindings is exactly
// the judgement the checker exists to make independently, so it is not made
// here.
void conjuncts(const exprt& expr, std::vector<exprt>& into) {
    if (expr.id() == ID_and) {
        for (const auto& op : expr.operands()) conjuncts(op, into);
        return;
    }
    into.push_back(expr);
}

void writeMonitor(const automaton::Monitor& monitor, std::ostream& out,
                  const char* indent) {
    out << indent << "{\"property\": \"" << escape(monitor.property)
        << "\",\n"
        << indent << " \"is_assumption\": "
        << (monitor.isAssumption ? "true" : "false") << ",\n"
        << indent << " \"state_symbol\": \""
        << escape(id2string(monitor.stateSymbol.get_identifier())) << "\",\n"
        << indent << " \"atoms\": [";
    bool first = true;
    for (const auto& atom : monitor.atomSymbols()) {
        if (!first) out << ", ";
        first = false;
        out << "\"" << escape(id2string(atom.get_identifier())) << "\"";
    }
    out << "],\n"
        << indent << " \"init\": " << tree(monitor.init) << ",\n"
        << indent << " \"trans\": " << tree(monitor.trans) << ",\n"
        << indent << " \"error\": " << tree(monitor.errorSignal) << ",\n"
        << indent << " \"liveness\": " << tree(monitor.livenessSignal) << "}";
}

}  // namespace

void writeCertificates(const std::vector<Transport>& transports,
                       const transition_systemt& system, std::ostream& out,
                       std::size_t hops) {
    std::vector<exprt> all;
    conjuncts(system.trans_expr.invar(), all);

    // Indexed once, for the fourth time of asking. Scanning every conjunct
    // per seed symbol is the same quadratic shape that has now cost this
    // project three separate runs; the index is built before any search
    // starts and every lookup goes through it.
    std::map<irep_idt, std::vector<std::size_t>> mentions;
    std::vector<std::set<irep_idt>> named(all.size());
    for (std::size_t i = 0; i < all.size(); i++) {
        symbolsOf(all[i], named[i]);
        for (const auto& name : named[i]) mentions[name].push_back(i);
    }

    // Seeded from BOTH ends. The parent-side atoms are where the checker
    // starts; the child-side ports are where it has to arrive, and a closure
    // that only grew from one end would leave the last equality out of the
    // file and turn every landing into an unverified one.
    std::set<irep_idt> seen;
    std::deque<irep_idt> frontier;
    auto seed = [&](const irep_idt& name) {
        if (seen.insert(name).second) frontier.push_back(name);
    };

    std::vector<const Transport*> landings;
    for (const auto& transport : transports) {
        if (transport.result == TransportResult::Blocked) continue;
        landings.push_back(&transport);
        for (const auto& atom : transport.source.atomSymbols())
            seed(atom.get_identifier());
        for (const auto& atom : transport.monitor.atomSymbols())
            seed(atom.get_identifier());
        for (const auto& entry : transport.claimedSubstitution) {
            seed(entry.first);
            std::set<irep_idt> reached;
            symbolsOf(entry.second, reached);
            for (const auto& name : reached) seed(name);
        }
    }

    std::set<std::size_t> selected;
    for (std::size_t hop = 0; hop < hops && !frontier.empty(); hop++) {
        std::deque<irep_idt> next;
        while (!frontier.empty()) {
            auto name = frontier.front();
            frontier.pop_front();
            auto found = mentions.find(name);
            if (found == mentions.end()) continue;
            for (auto index : found->second) {
                if (!selected.insert(index).second) continue;
                for (const auto& reached : named[index])
                    if (seen.insert(reached).second) next.push_back(reached);
            }
        }
        frontier = std::move(next);
    }

    out << "{\n \"format\": \"veval-transport-certificate/1\",\n";
    out << " \"evidence\": {\"kind\": \"elaborated-invariant-conjuncts\",\n";
    out << "   \"closure_hops\": " << hops << ",\n";
    out << "   \"conjuncts_in_design\": " << all.size() << ",\n";
    out << "   \"conjuncts_exported\": " << selected.size() << ",\n";
    out << "   \"complete\": " << (frontier.empty() ? "true" : "false")
        << ",\n";
    out << "   \"equalities\": [\n";
    bool firstConjunct = true;
    for (auto index : selected) {
        if (!firstConjunct) out << ",\n";
        firstConjunct = false;
        out << "    " << tree(all[index]);
    }
    out << "\n   ]},\n";

    out << " \"landings\": [\n";
    for (std::size_t i = 0; i < landings.size(); i++) {
        const auto& transport = *landings[i];
        out << "  {\"property\": \"" << escape(transport.property)
            << "\", \"instance\": \"" << escape(transport.instance)
            << "\", \"module\": \"" << escape(transport.module)
            << "\", \"result\": \"" << toString(transport.result) << "\",\n";

        out << "   \"source\":\n";
        writeMonitor(transport.source, out, "    ");
        out << ",\n   \"transported\":\n";
        writeMonitor(transport.monitor, out, "    ");

        out << ",\n   \"claimed_substitution\": [";
        bool firstEntry = true;
        for (const auto& entry : transport.claimedSubstitution) {
            if (!firstEntry) out << ",";
            firstEntry = false;
            out << "\n    {\"from\": \"" << escape(id2string(entry.first))
                << "\", \"to\": " << tree(entry.second) << "}";
        }
        out << "],\n   \"claimed_rebases\": [";
        bool firstRebase = true;
        for (const auto& one : transport.claimedRebases) {
            if (!firstRebase) out << ",";
            firstRebase = false;
            out << "\n    {\"signal\": \""
                << escape(id2string(one.name.get_identifier()))
                << "\", \"port\": \""
                << escape(id2string(one.port.get_identifier()))
                << "\", \"segments\": [";
            bool firstSegment = true;
            for (const auto& segment : one.segments) {
                if (!firstSegment) out << ", ";
                firstSegment = false;
                out << "{\"port_lo\": " << segment.portLo
                    << ", \"sig_lo\": " << segment.sigLo
                    << ", \"width\": " << segment.width << "}";
            }
            out << "]}";
        }
        out << "]}" << (i + 1 == landings.size() ? "\n" : ",\n");
    }
    out << " ]\n}\n";
}

}  // namespace transport
}  // namespace veval
