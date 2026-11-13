#include "../util/JsonEscape.h"
#include "CorrespondenceReport.h"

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
namespace lowering {

namespace {

std::string escape(const std::string& text) {
    return veval::util::jsonEscape(text);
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

void writeMonitor(const sva::Monitor& monitor, std::ostream& out,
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

void writeCertificates(const std::vector<PropertyLanding>& transports,
                       const transition_systemt& system, std::ostream& out,
                       std::size_t hops, std::size_t evidenceBytes) {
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

    std::vector<const PropertyLanding*> landings;
    for (const auto& transport : transports) {
        if (transport.result == LoweringCoverage::Blocked) continue;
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

    // Rendered into a buffer first, because the size cap has to be applied
    // BEFORE `complete' is written and `complete' comes first in the file.
    // The buffer is bounded by the cap, which is the point of having one.
    std::ostringstream equalities;
    std::size_t evidenceWritten = 0, exported = 0;
    bool truncated = false;
    for (auto index : selected) {
        auto text = tree(all[index]);
        if (evidenceWritten + text.size() > evidenceBytes) {
            truncated = true;
            break;
        }
        if (exported) equalities << ",\n";
        equalities << "    " << text;
        evidenceWritten += text.size();
        exported++;
    }

    // The format string is a contract with scripts/check_roundtrip.py, which
    // refuses anything that is not `/1'. New sibling fields are additive and
    // it ignores them; the shape of `equalities' and of `landings' is not
    // ours to change without moving the checker in the same commit.
    out << "{\n \"format\": \"veval-transport-certificate/1\",\n";
    out << " \"evidence\": {\"kind\": \"elaborated-invariant-conjuncts\",\n";
    out << "   \"closure_hops\": " << hops << ",\n";
    out << "   \"byte_limit\": " << evidenceBytes << ",\n";
    out << "   \"conjuncts_in_design\": " << all.size() << ",\n";
    out << "   \"conjuncts_selected\": " << selected.size() << ",\n";
    out << "   \"conjuncts_exported\": " << exported << ",\n";
    out << "   \"evidence_bytes\": " << evidenceWritten << ",\n";
    // False when the walk was still going at the hop bound OR when the cap
    // cut the export short. Either way the checker cannot rebuild every
    // mapping and must report those landings unverified -- never passed.
    out << "   \"complete\": "
        << (frontier.empty() && !truncated ? "true" : "false") << ",\n";
    out << "   \"equalities\": [\n";
    out << equalities.str();
    out << "\n   ]},\n";

    // Buffered for one reason only: to be able to SAY how big they are. Not
    // one is ever dropped -- see the header. A missing landing is a smaller
    // denominator and nothing in the checker's output would say so.
    std::ostringstream landingText;
    std::ostream& out2 = landingText;
    for (std::size_t i = 0; i < landings.size(); i++) {
        const auto& transport = *landings[i];
        out2 << "  {\"property\": \"" << escape(transport.property)
            << "\", \"instance\": \"" << escape(transport.instance)
            << "\", \"module\": \"" << escape(transport.module)
            << "\", \"result\": \"" << toString(transport.result) << "\",\n";

        out2 << "   \"source\":\n";
        writeMonitor(transport.source, out2, "    ");
        if (transport.abortDropped) {
            out2 << ",\n   \"relation\": \"target-implies-source\",\n   \"source_body\":\n";
            const auto body = transport.source.abortDropped
                ? std::optional<sva::Monitor>{transport.source}
                : sva::withoutAbort(transport.source);
            if (!body) throw std::logic_error("abort-dropped certificate lacks a source body");
            writeMonitor(*body, out2, "    ");
        }
        out2 << ",\n   \"transported\":\n";
        writeMonitor(transport.monitor, out2, "    ");

        out2 << ",\n   \"claimed_substitution\": [";
        bool firstEntry = true;
        for (const auto& entry : transport.claimedSubstitution) {
            if (!firstEntry) out2 << ",";
            firstEntry = false;
            out2 << "\n    {\"from\": \"" << escape(id2string(entry.first))
                 << "\", \"to\": " << tree(entry.second) << "}";
        }
        out2 << "],\n   \"claimed_rebases\": [";
        bool firstRebase = true;
        for (const auto& one : transport.claimedRebases) {
            if (!firstRebase) out2 << ",";
            firstRebase = false;
            out2 << "\n    {\"signal\": \""
                 << escape(id2string(one.name.get_identifier()))
                 << "\", \"port\": \""
                 << escape(id2string(one.port.get_identifier()))
                 << "\", \"segments\": [";
            bool firstSegment = true;
            for (const auto& segment : one.segments) {
                if (!firstSegment) out2 << ", ";
                firstSegment = false;
                out2 << "{\"port_lo\": " << segment.portLo
                     << ", \"sig_lo\": " << segment.sigLo
                     << ", \"width\": " << segment.width << "}";
            }
            out2 << "]";
            // Additive, and emitted only where it is true, so a certificate
            // over bindings that have no such run is byte for byte what it
            // was. It says the port carries this signal ENTIRE as one member
            // of a concatenation -- which is what licenses a BARE read of the
            // signal to have become a select of the port's own bits, and an
            // outside checker redoing the arithmetic has to know that was
            // claimed rather than infer it from a run that happens to cover
            // the signal (a sign extension has one of those too).
            if (one.wholeSignal) out2 << ", \"whole_signal\": true";
            // ... and whether the property took that licence up: a read of
            // the signal as a whole became this select, which is the one
            // rewrite a checker cannot re-derive from the segments alone.
            if (one.wholeRead) out2 << ", \"whole_read\": true";
            out2 << "}";
        }
        out2 << "]}" << (i + 1 == landings.size() ? "\n" : ",\n");
    }

    // What the landings cost, next to what the evidence cost. The cap is on
    // the evidence, so the day the landings become the problem this is the
    // line that says so -- rather than a run that produces a file nobody can
    // open and no field that explains why.
    out << " \"landing_bytes\": " << landingText.str().size() << ",\n";
    out << " \"landings\": [\n";
    out << landingText.str();
    out << " ]\n}\n";
}

}  // namespace lowering
}  // namespace veval
