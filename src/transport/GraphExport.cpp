#include "GraphExport.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/bitvector_types.h>
#include <util/std_expr.h>
#include <util/json_irep.h>

#include <algorithm>
#include <map>
#include <ostream>
#include <set>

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

std::string display(const irep_idt& identifier) {
    return frontend::displayName(id2string(identifier));
}

std::size_t widthOf(const typet& type) {
    if (type.id() == ID_bool) return 1;
    if (!can_cast_type<bitvector_typet>(type)) return 0;
    return to_bitvector_type(type).get_width();
}

std::size_t depthOf(const std::string& instance) {
    return static_cast<std::size_t>(
        std::count(instance.begin(), instance.end(), '.'));
}

// The nearest ancestor that is ITSELF AN INSTANCE, and empty for a direct
// child of the boundary.
//
// The textual prefix is not it. A generate block puts a SCOPE in the path --
// `select_shapes.lanes[0].u_2d' -- and `lanes[0]' is not an instance, has no
// module and no ports, and is in no ledger. Naming it as the parent gives a
// graph whose edges point at nodes it does not contain, which is a set of
// rows with a misleading name.
std::string parentOf(const std::string& instance,
                     const std::set<std::string>& instances) {
    auto at = instance.rfind('.');
    while (at != std::string::npos) {
        const auto candidate = instance.substr(0, at);
        if (instances.count(candidate)) return candidate;
        at = candidate.rfind('.');
    }
    return {};
}

// The generate scopes between that parent and this instance, if any. Kept
// because they are part of the path a reader has to type, and dropping them
// silently would make two instances of one generate look like one.
std::string scopeOf(const std::string& instance, const std::string& parent) {
    const auto last = instance.rfind('.');
    if (last == std::string::npos) return {};
    const auto prefix = instance.substr(0, last);
    return prefix == parent ? std::string() : prefix;
}

}  // namespace

std::vector<DesignGraph::Hop> routeOf(const Transport& transport) {
    std::vector<DesignGraph::Hop> route;
    for (const auto& flow : transport.flowEdges)
        route.push_back({transport.instance, flow.kind, false, 0, flow.record,
                         flow.detail});

    if (transport.result == TransportResult::Blocked) return route;

    std::string relation;
    for (const auto& fate : transport.fates) {
        if (!fate.reached || fate.childPort.empty()) continue;
        if (!relation.empty()) relation += "; ";
        relation += fate.parentSignal + " -> " + fate.childPort;
    }
    DesignGraph::Hop hop;
    hop.edge = transport.instance;
    hop.kind = "binding";
    // How many levels of hierarchy this ONE hop crossed. Transport composes
    // sigma down the whole path in a single step, so the depth of the
    // instance is the span, and a span above one says the hop is a
    // composition rather than a single port map.
    hop.span = transport.depth;
    hop.composite = transport.depth > 1;
    hop.relation = relation;
    route.push_back(std::move(hop));
    return route;
}

DesignGraph designGraph(const std::vector<InstanceEdge>& edges,
                        const std::vector<Transport>& transports,
                        const std::string& environmentProfile) {
    DesignGraph graph;

    std::set<std::string> known;
    for (const auto& edge : edges) known.insert(edge.instance);

    for (const auto& edge : edges) {
        DesignGraph::Node node;
        node.instance = edge.instance;
        node.module = edge.module;
        node.depth = depthOf(edge.instance);
        node.parent = parentOf(edge.instance, known);
        node.scope = scopeOf(edge.instance, node.parent);

        DesignGraph::Edge wire;
        wire.parent = node.parent;
        wire.child = edge.instance;

        std::set<std::string> ports;
        for (const auto& binding : edge.bindings) {
            const auto name = display(binding.port.get_identifier());
            const auto prefix = edge.instance + ".";
            if (binding.kind == BindingKind::Constant && !binding.isOutput &&
                name.compare(0, prefix.size(), prefix) == 0 &&
                name.find('.', prefix.size()) == std::string::npos)
                node.fixedBindings.push_back(equal_exprt{binding.port, binding.parentExpr});
            // A port bound in both directions -- an inout, or the same net
            // read back -- is ONE port. Counting the bindings instead would
            // make a design's port count depend on how its nets are read.
            if (!ports.insert(name).second) continue;
            wire.portsBound++;
            wire.bitsBound += widthOf(binding.port.type());
            if (binding.kind != BindingKind::Whole) wire.bindingsUnsupported++;
        }
        node.ports = ports.size();
        node.environmentProfile = environmentProfile;

        graph.nodes.push_back(std::move(node));
        graph.edges.push_back(std::move(wire));
    }

    // The assumes that landed at each instance, for the premise lists. An
    // assume the tool would not grant is not a premise of anything, so the
    // gate here is the same one usableAsAssumption applies -- a list that
    // named refused landings would say a proof stood on something it did
    // not.
    std::map<std::string, std::vector<DesignGraph::Premise>> premises;
    for (const auto& transport : transports) {
        if (!usableAsAssumption(transport)) continue;
        premises[transport.instance].push_back(
            {transport.property, toString(transport.result),
             transport.isAssumption ? toString(assumeGrade(transport))
                                    : std::string()});
    }
    for (auto& [instance, list] : premises) {
        std::sort(list.begin(), list.end(),
                  [](const DesignGraph::Premise& a,
                     const DesignGraph::Premise& b) {
                      return a.assume < b.assume;
                  });
        list.erase(std::unique(list.begin(), list.end(),
                               [](const DesignGraph::Premise& a,
                                  const DesignGraph::Premise& b) {
                                   return a.assume == b.assume;
                               }),
                   list.end());
    }

    for (const auto& transport : transports) {
        // UNTOUCHED RECORDS ARE NOT IN THE GRAPH, and their count is, so
        // nothing is dropped silently. A record where sigma has no entry for
        // any signal the entry names has no route, no stop worth a code and
        // no premises: it is the entry having nothing to say at that
        // instance, which `reach.json' counts. On coral that is 279,803 of
        // 426,735 records, all of them identical.
        bool anyCoded = false;
        for (const auto& fate : transport.fates)
            if (fate.reached || !fate.reasons().empty()) anyCoded = true;
        if (!anyCoded) {
            graph.untouchedRecords++;
            continue;
        }

        DesignGraph::Record record;
        record.entry = transport.evidenceOrigin.empty()
                           ? transport.property
                           : transport.evidenceOrigin;
        record.instance = transport.instance;
        record.result = toString(transport.result);
        record.stopReason = stopReason(transport);

        // THE ROUTE, as the tool actually recorded it rather than as a
        // hierarchy walk would reconstruct it.
        //
        // A checked symbolic-evaluation hop is a recorded fact with an id in
        // `symeval.json'; a binding hop is not recorded per hierarchy level,
        // because transport carries a monitor across a COMPOSED edge in one
        // step -- which is why a record at depth 5 can have route_depth 0.
        // So the route is: the symeval hops in order, then the binding hop
        // that landed it, and the hierarchy path is read from `nodes[]'.
        // Inventing intermediate hops here would put edges in the file that
        // nothing measured.
        record.route = routeOf(transport);

        // A landing that did not arrive stands on nothing, so it gets no
        // premise list. The assumes are still at that instance and every
        // landing that DID arrive there names them.
        graph.records.push_back(std::move(record));
    }

    for (auto& node : graph.nodes) {
        auto found = premises.find(node.instance);
        if (found == premises.end()) continue;
        node.premises = found->second;
    }

    std::sort(graph.nodes.begin(), graph.nodes.end(),
              [](const DesignGraph::Node& a, const DesignGraph::Node& b) {
                  return a.instance < b.instance;
              });
    std::sort(graph.edges.begin(), graph.edges.end(),
              [](const DesignGraph::Edge& a, const DesignGraph::Edge& b) {
                  return a.child < b.child;
              });
    std::sort(graph.records.begin(), graph.records.end(),
              [](const DesignGraph::Record& a, const DesignGraph::Record& b) {
                  return a.entry == b.entry ? a.instance < b.instance
                                            : a.entry < b.entry;
              });
    return graph;
}

void writeGraphJson(const DesignGraph& graph, std::ostream& out) {
    out << "{\n \"schema\": \"consflow-graph/1\",\n"
        << " \"untouched_records\": " << graph.untouchedRecords << ",\n"
        << " \"nodes\": [\n";
    for (std::size_t i = 0; i < graph.nodes.size(); i++) {
        const auto& node = graph.nodes[i];
        out << "  {\"instance\": \"" << escape(node.instance)
            << "\", \"module\": \"" << escape(node.module)
            << "\", \"depth\": " << node.depth << ", \"parent\": \""
            << escape(node.parent) << "\", \"scope\": \""
            << escape(node.scope) << "\", \"ports\": " << node.ports
            << ", \"environment_profile\": \""
            << escape(node.environmentProfile) << "\", \"premises\": [";
        for (std::size_t p = 0; p < node.premises.size(); p++) {
            out << (p ? ", " : "") << "{\"assume\": \""
                << escape(node.premises[p].assume) << "\", \"arrival\": \""
                << node.premises[p].arrival << "\"";
            if (!node.premises[p].grade.empty())
                out << ", \"grade\": \"" << node.premises[p].grade << "\"";
            out << "}";
        }
        out << "], \"fixed_bindings\": [";
        for (std::size_t b = 0; b < node.fixedBindings.size(); ++b) {
            if (b) out << ',';
            out << json_irept(false).convert_from_irep(node.fixedBindings[b]);
        }
        out << "]}" << (i + 1 == graph.nodes.size() ? "\n" : ",\n");
    }
    out << " ],\n \"edges\": [\n";
    for (std::size_t i = 0; i < graph.edges.size(); i++) {
        const auto& edge = graph.edges[i];
        out << "  {\"parent\": \"" << escape(edge.parent)
            << "\", \"child\": \"" << escape(edge.child)
            << "\", \"ports_bound\": " << edge.portsBound
            << ", \"bits_bound\": " << edge.bitsBound
            << ", \"bindings_unsupported\": " << edge.bindingsUnsupported
            << "}" << (i + 1 == graph.edges.size() ? "\n" : ",\n");
    }
    out << " ],\n \"records\": [\n";
    for (std::size_t i = 0; i < graph.records.size(); i++) {
        const auto& record = graph.records[i];
        out << "  {\"entry\": \"" << escape(record.entry)
            << "\", \"instance\": \"" << escape(record.instance)
            << "\", \"result\": \"" << record.result
            << "\", \"stop_reason\": \"" << escape(record.stopReason)
            << "\",\n   \"route\": [";
        for (std::size_t r = 0; r < record.route.size(); r++) {
            out << (r ? ", " : "") << "{\"edge\": \""
                << escape(record.route[r].edge) << "\", \"kind\": \""
                << escape(record.route[r].kind) << "\", \"relation\": \""
                << escape(record.route[r].relation) << "\"";
            if (record.route[r].kind == "binding")
                out << ", \"composite\": "
                    << (record.route[r].composite ? "true" : "false")
                    << ", \"span\": " << record.route[r].span;
            if (!record.route[r].detail.empty())
                out << ", \"detail\": \"" << escape(record.route[r].detail)
                    << "\"";
            out << "}";
        }
        out << "]}" << (i + 1 == graph.records.size() ? "\n" : ",\n");
    }
    out << " ]\n}\n";
}

}  // namespace transport
}  // namespace veval
