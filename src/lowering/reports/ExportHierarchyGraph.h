// THE RUN AS A GRAPH: what the design is, and where each entry went in it.
//
// `transport.json' is a list of judgments and `reach.json' aggregates them
// per entry. Neither says what the DESIGN looks like -- how deep it goes,
// which instance sits under which, how much of each edge sigma can carry --
// and every question about why an entry stopped where it did is a question
// about that. A reader with the ledger alone can tell that a property
// stopped at `u_plena.matrix_sram'; only the graph says that the edge into
// it binds 41 ports and that four of those bindings are of a kind no
// property transports across.
//
// It is DERIVED, not measured again: nodes and edges from the connection
// map, records from the transports, premises from the assume landings. The
// same execution writes all three files, so nothing here can disagree with
// `transport.json' about a run.
//
// Later specs read this file rather than the ledger: proof lifting needs the
// route, counterexample lifting needs the edge a value came down. That is
// why the schema is fixed at checkpoint 2 and versioned.

#ifndef VEVAL_LOWERING_GRAPHEXPORT_H
#define VEVAL_LOWERING_GRAPHEXPORT_H

#include <iosfwd>
#include <string>
#include <vector>

#include "lowering/connectivity/ConnectionMap.h"
#include "lowering/propagation/PropertyLowering.h"

namespace veval {
namespace lowering {

struct DesignGraph {
    struct Premise {
        std::string assume;
        // How that assume itself got here: full / partial.
        std::string arrival;
        std::string grade;
    };

    struct Node {
        std::string instance;
        std::string module;
        std::size_t depth = 0;
        // The nearest ancestor that is itself an instance; empty for a
        // direct child of the boundary. NOT the textual prefix: a generate
        // block puts a scope in the path, and a scope is not an instance.
        std::string parent;
        // The generate scopes between that parent and this instance, as the
        // path a reader would have to type. Empty when there are none.
        std::string scope;
        std::size_t ports = 0;
        // THE ENVIRONMENT AT THIS INSTANCE (checkpoint 2, ruled 2026-09-05).
        //
        // Which assumes the tool would grant here, and how each of them
        // arrived. It belongs to the instance, not to any one landing: every
        // landing at this instance stands on the same list, and repeating it
        // per record would put the same names in the file once per entry --
        // 327 times over, on coral.
        std::vector<Premise> premises;
        // Which profile decided that list: `full', `isolation' or
        // `allowlist'. A premise list read without it says nothing, because
        // an isolation run's list is empty BY CONFIGURATION rather than
        // because nothing arrived.
        std::string environmentProfile;
        // Original constant input equalities from invar(), kept separately
        // from authored/transported assumptions for consumer qualification.
        std::vector<exprt> fixedBindings;
    };

    struct Edge {
        std::string parent;
        std::string child;
        std::size_t portsBound = 0;
        // Total width of the ports bound, in bits. A port whose type has no
        // width -- an array, a struct the frontend kept structured -- counts
        // zero rather than being guessed at.
        std::size_t bitsBound = 0;
        // Bindings of a kind no property transports across whole: a computed
        // expression, or a slice/concatenation. The count a reader wants
        // when asking why an entry stopped at this edge.
        std::size_t bindingsUnsupported = 0;
    };

    struct Hop {
        // The instance this hop arrives at.
        std::string edge;
        // `binding' or `symeval'.
        std::string kind;
        // A binding hop that crossed more than one level of hierarchy.
        // PropertyLanding carries a monitor across a COMPOSED edge in one step --
        // which is why a record at depth 5 can have route_depth 0 -- so one
        // hop here can be several levels of the design. `span' says how many.
        // Reading each level's own sigma is `veval sigma''s job, not this
        // file's (checkpoint 2).
        bool composite = false;
        std::size_t span = 0;
        // For a binding hop, the parent-signal -> child-port pairs that
        // carried. For a symeval hop, the id of the `symeval.json' record
        // that re-expressed the sentence -- the file is the relation, and
        // copying it here would be a second copy to disagree with.
        std::string relation;
        // Free text the tool already prints for this hop; empty for a
        // binding hop.
        std::string detail;
    };

    struct Record {
        std::string entry;
        std::string instance;
        std::string result;
        std::vector<Hop> route;
        std::string stopReason;
    };

    std::vector<Node> nodes;
    std::vector<Edge> edges;
    std::vector<Record> records;
    // Records deliberately not in `records[]': the entry names nothing with
    // a binding at that instance, so there is no route, no coded stop and no
    // premise. Counted rather than dropped, and counted per run rather than
    // per entry -- `reach.json' has the per-entry figure.
    std::size_t untouchedRecords = 0;
};

// `environmentProfile' is recorded on every node beside its premise list:
// an isolation run's list is empty by configuration rather than because
// nothing arrived, and a reader cannot tell the two apart without it.
// The route one landing came down, as `graph.json' states it. Exported so
// that the PRODUCT prints the same route the graph records rather than a
// second reconstruction of it -- two readers of a landing would be two
// chances to disagree about how it got there, and D7 requires reach.json,
// graph.json and the product to say one thing.
std::vector<DesignGraph::Hop> routeOf(const PropertyLanding&);

DesignGraph designGraph(const std::vector<InstanceEdge>&,
                        const std::vector<PropertyLanding>&,
                        const std::string& environmentProfile);

void writeGraphJson(const DesignGraph&, std::ostream&);

}  // namespace lowering
}  // namespace veval

#endif  // VEVAL_LOWERING_GRAPHEXPORT_H
