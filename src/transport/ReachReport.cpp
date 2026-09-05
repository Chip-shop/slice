#include "ReachReport.h"

#include <algorithm>
#include <map>
#include <ostream>
#include <set>
#include <sstream>
#include <stdexcept>

namespace veval {
namespace transport {

namespace {

std::string escape(const std::string& text) {
    std::string out;
    out.reserve(text.size() + 8);
    for (char c : text) {
        if (c == '"' || c == '\\') {
            out.push_back('\\');
            out.push_back(c);
        } else if (c == '\n') {
            out += "\\n";
        } else {
            out.push_back(c);
        }
    }
    return out;
}

// Did a checked symbolic-evaluation edge have to re-express this entry before
// ordinary binding transport could carry it? The flow edges are the record of
// that; a landing with none of them got here by port bindings alone.
std::string via(const Transport& transport) {
    for (const auto& edge : transport.flowEdges)
        if (edge.kind == "symeval") return "symeval";
    return "binding";
}

// A record where sigma has no entry for ANY signal the entry names. Not a
// refusal: the entry has nothing to say at this instance.
bool untouched(const Transport& transport) {
    for (const auto& fate : transport.fates) {
        if (fate.reached) return false;
        if (!fate.reasons().empty()) return false;
    }
    return !transport.fates.empty();
}

// Which of two records about the same (entry, instance) the report keeps.
//
// A run with symeval enabled can produce two: the binding attempt and the
// one a checked symbolic edge re-expressed. They are not competing claims --
// the second exists BECAUSE the first stopped -- so the report keeps the one
// that got furthest, and `via' then says which route that was.
int rank(const Transport& transport) {
    switch (transport.result) {
        case TransportResult::Full:
            return 3;
        case TransportResult::Partial:
            return 2;
        case TransportResult::Blocked:
            return untouched(transport) ? 0 : 1;
    }
    return 0;
}

}  // namespace

namespace {

// ONE ROW PER AUTHORED ENTRY, which is not the same as one row per record's
// `property'.
//
// A run with symeval enabled transports DERIVED monitors too -- the decoded
// re-expression of an authored entry, under a synthetic name like
// `symeval__p_foo__1'. Those are not entries a specification author wrote,
// and they are not evaluated at every instance either: they exist only along
// the edge the symbolic evaluation crossed. Reporting them as entries in
// their own right would put a row in the file for something nobody stated,
// with a denominator that is not the design's.
//
// So a derived record is attributed to the entry it came from, and shows up
// there as a landing with `via: symeval'. That is what the column is for.
const std::string& authoredEntry(const Transport& transport) {
    return transport.evidenceOrigin.empty() ? transport.property
                                            : transport.evidenceOrigin;
}

}  // namespace

std::vector<ReachRow> reachReport(const std::vector<Transport>& transports) {
    // The denominator, counted once for the run, over the AUTHORED records
    // only: transport evaluates every authored entry at every instance, so
    // this is the design's instance count and every row shares it.
    std::set<std::string> instances;
    for (const auto& transport : transports)
        if (transport.evidenceOrigin.empty())
            instances.insert(transport.instance);

    // (entry, instance) -> the record that got furthest.
    std::map<std::string, std::map<std::string, const Transport*>> best;
    std::map<std::string, bool> isAssume;
    for (const auto& transport : transports) {
        const auto& entry = authoredEntry(transport);
        // A derived record about an instance no authored record covers would
        // break the identity and mean the two sets disagree about what the
        // design is; there is no such case, and this says so rather than
        // producing a row that does not add up.
        if (!instances.count(transport.instance)) continue;
        auto& row = best[entry];
        // The keyword comes from the AUTHORED monitor. A derived monitor
        // carries whatever the re-expression produced, which is not what the
        // specification says the entry is.
        if (transport.evidenceOrigin.empty())
            isAssume[entry] = transport.isAssumption;
        else
            isAssume.emplace(entry, transport.isAssumption);
        auto found = row.find(transport.instance);
        if (found == row.end() || rank(transport) > rank(*found->second))
            row[transport.instance] = &transport;
    }

    std::vector<ReachRow> report;
    for (const auto& [entry, landings] : best) {
        ReachRow row;
        row.entry = entry;
        row.kind = isAssume[entry] ? "assume" : "property";
        row.designInstances = instances.size();

        for (const auto& [instance, transport] : landings) {
            switch (transport->result) {
                case TransportResult::Full:
                    row.full.push_back(
                        {instance, transport->depth, via(*transport)});
                    break;
                case TransportResult::Partial: {
                    ReachRow::Partial partial;
                    partial.instance = instance;
                    partial.depth = transport->depth;
                    partial.arrived = transport->arrived();
                    partial.dropped = transport->dropped();
                    if (transport->isAssumption)
                        partial.grade = toString(assumeGrade(*transport));
                    row.partial.push_back(std::move(partial));
                    break;
                }
                case TransportResult::Blocked:
                    if (untouched(*transport)) {
                        row.untouched++;
                        break;
                    }
                    row.blocked.push_back({instance, transport->depth,
                                           stopReason(*transport),
                                           stopReasons(*transport)});
                    break;
            }
        }
        report.push_back(std::move(row));
    }
    return report;
}

void writeJson(const std::vector<ReachRow>& report, std::ostream& out) {
    out << "{\n \"schema\": \"consflow-reach/1\",\n \"entries\": [\n";
    for (std::size_t i = 0; i < report.size(); i++) {
        const auto& row = report[i];

        // THE IDENTITY, CHECKED WHERE IT IS WRITTEN. A report whose buckets
        // do not add up has dropped a record, and every other form of that
        // failure is silent -- the number simply gets quoted.
        const auto counted =
            row.full.size() + row.partial.size() + row.blocked.size() +
            row.untouched;
        if (counted != row.designInstances) {
            std::ostringstream message;
            message << "reach.json: " << row.entry << " accounts for "
                    << counted << " instance(s) (" << row.full.size()
                    << " full + " << row.partial.size() << " partial + "
                    << row.blocked.size() << " blocked + " << row.untouched
                    << " untouched) but the design has " << row.designInstances;
            throw std::runtime_error(message.str());
        }

        out << "  {\"entry\": \"" << escape(row.entry) << "\", \"kind\": \""
            << row.kind << "\", \"design_instances\": " << row.designInstances
            << ",\n   \"full\": [";
        for (std::size_t f = 0; f < row.full.size(); f++)
            out << (f ? ",\n            " : "")
                << "{\"instance\": \"" << escape(row.full[f].instance)
                << "\", \"depth\": " << row.full[f].depth << ", \"via\": \""
                << row.full[f].via << "\"}";
        out << "],\n   \"partial\": [";
        for (std::size_t p = 0; p < row.partial.size(); p++) {
            const auto& partial = row.partial[p];
            out << (p ? ",\n               " : "") << "{\"instance\": \""
                << escape(partial.instance) << "\", \"depth\": "
                << partial.depth << ", \"arrived\": [";
            for (std::size_t a = 0; a < partial.arrived.size(); a++)
                out << (a ? ", " : "") << "\"" << escape(partial.arrived[a])
                    << "\"";
            out << "], \"dropped\": [";
            for (std::size_t d = 0; d < partial.dropped.size(); d++) {
                out << (d ? ", " : "") << "{\"signal\": \""
                    << escape(partial.dropped[d].signal) << "\", \"reason\": \""
                    << partial.dropped[d].reason << "\", \"reasons\": [";
                for (std::size_t r = 0; r < partial.dropped[d].reasons.size();
                     r++)
                    out << (r ? ", " : "") << "\""
                        << partial.dropped[d].reasons[r] << "\"";
                out << "]}";
            }
            out << "]";
            if (!partial.grade.empty())
                out << ", \"grade\": \"" << partial.grade << "\"";
            out << "}";
        }
        out << "],\n   \"blocked\": [";
        for (std::size_t b = 0; b < row.blocked.size(); b++) {
            out << (b ? ",\n               " : "") << "{\"instance\": \""
                << escape(row.blocked[b].instance) << "\", \"depth\": "
                << row.blocked[b].depth << ", \"reason\": \""
                << row.blocked[b].reason << "\", \"reasons\": [";
            for (std::size_t r = 0; r < row.blocked[b].reasons.size(); r++)
                out << (r ? ", " : "") << "\"" << row.blocked[b].reasons[r]
                    << "\"";
            out << "]}";
        }
        out << "],\n   \"untouched\": " << row.untouched << "}"
            << (i + 1 == report.size() ? "\n" : ",\n");
    }
    out << " ]\n}\n";
}

}  // namespace transport
}  // namespace veval
