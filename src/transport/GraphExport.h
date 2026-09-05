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

#ifndef VEVAL_TRANSPORT_GRAPHEXPORT_H
#define VEVAL_TRANSPORT_GRAPHEXPORT_H

#include <iosfwd>
#include <string>
#include <vector>

#include "ConnectionMap.h"
#include "PropertyTransport.h"

namespace veval {
namespace transport {

struct DesignGraph {
    struct Node {
        std::string instance;
        std::string module;
        std::size_t depth = 0;
        // The instance path with its last component removed; empty for a
        // direct child of the boundary.
        std::string parent;
        std::size_t ports = 0;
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
        // For a binding hop, the parent-signal -> child-port pairs that
        // carried. For a symeval hop, the id of the `symeval.json' record
        // that re-expressed the sentence -- the file is the relation, and
        // copying it here would be a second copy to disagree with.
        std::string relation;
        // Free text the tool already prints for this hop; empty for a
        // binding hop.
        std::string detail;
    };

    struct Premise {
        std::string assume;
        // How that assume itself got here: full / partial / blocked.
        std::string arrival;
        std::string grade;
    };

    struct Record {
        std::string entry;
        std::string instance;
        std::string result;
        std::vector<Hop> route;
        std::string stopReason;
        std::vector<Premise> premises;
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

DesignGraph designGraph(const std::vector<InstanceEdge>&,
                        const std::vector<Transport>&);

void writeGraphJson(const DesignGraph&, std::ostream&);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_GRAPHEXPORT_H
