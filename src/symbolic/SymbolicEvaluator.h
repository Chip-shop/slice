// Symbolic evaluation of a module's input-output relation over veval's
// elaborated transition-system IR. "Lowering" is the paper's term for the
// phenomenon this discharges (see docs/report.md); the mechanism here is
// symbolic evaluation of the module's combinational cone.

#ifndef VEVAL_SYMBOLIC_SYMBOLICEVALUATOR_H
#define VEVAL_SYMBOLIC_SYMBOLICEVALUATOR_H

#include <util/irep.h>
#include <util/json.h>

#include <cstddef>
#include <filesystem>
#include <optional>
#include <string>
#include <vector>

class transition_systemt;

namespace veval {
namespace transport {
struct InstanceEdge;
}
namespace symbolic {

struct BitRange {
    std::size_t high = 0;
    std::size_t low = 0;
};

struct Mapping {
    BitRange source;
    BitRange target;
    std::string kind;
    bool invertible = false;
};

struct Obligation {
    std::string engine = "cvc5";
    std::string status = "unchecked";
    double timeSeconds = 0.0;
    std::string witness;
};

// The source predicate that licenses a symbolic-evaluation edge. It is
// filled after transport has settled its verdict and discharge reports.
struct Antecedent {
    std::string property;
    std::string instance;
    std::string role = "assert";
    std::string status = "unknown";
    std::string tier = "n/a";
};

struct Record {
    std::string schema = "consflow-symeval/2";
    // Property-level typed field evidence. Kept separate from the /2 map.
    std::string fieldEvidence;
    // Same-producer projection for product export only. Full evidence stays
    // serialized unchanged; both blobs are content-bound before consumption.
    struct ProductProjection {
        jsont values;
        std::string fieldSha256, projectionSha256;
    };
    std::optional<ProductProjection> productProjection;
    std::string targetLabel;
    std::string targetClock;
    std::string targetRole;
    std::string id;
    std::string sourceProperty;
    std::string module;
    std::string instance;
    std::vector<std::string> x;
    std::vector<std::string> y;
    std::size_t cells = 0;
    std::string coneSha256;
    std::string coneKind = "combinational";
    std::string sourceText;
    std::string targetText;
    std::vector<Mapping> mappings;
    std::vector<std::string> strengthened;
    Antecedent antecedent;
    Obligation obligation;
    std::string status = "failed";
    std::string reason;
};

struct Options {
    std::vector<std::string> inputFiles;
    std::vector<std::string> includePaths, defines;
    std::string top;
    std::string clockPort;
    bool systemVerilog = true;
    std::size_t coneCap = 2000;
    double timeoutSeconds = 60;
    bool crosscheck = false;
    std::filesystem::path evidenceDirectory;
};

// The request is deliberately small: transport owns monitor construction and
// supplies its candidate atom substitution, while this native engine owns the
// cone relation and the proof that the substitution is sound.
struct Request {
    std::string sourceProperty;
    std::string antecedentProperty;
    std::string antecedentInstance;
    std::string module;
    std::string instance;
    std::string x;
    std::string y;
    irep_idt coneInput;
    irep_idt coneOutput;
    std::size_t inputWidth = 1;
    std::size_t outputWidth = 1;
    std::string sourceText;
    std::string targetText;
    std::optional<BitRange> sourceRange;
    std::optional<BitRange> expectedTargetRange;
    bool falseTarget = false;
};

struct StandaloneConstraint {
    std::string sourceName;
    std::string targetName;
    std::string sourceText;
    std::string targetText;
    std::optional<BitRange> sourceRange;
    std::optional<BitRange> expectedTargetRange;
    bool falseTarget = false;
};

// Symbolically evaluate one candidate from an instantiated module. `edge'
// carries the elaborated local equations, not source text or a second parser.
Record evaluateEdge(const transition_systemt&, const transport::InstanceEdge&,
                    const Request&, const Options&);

// Symbolically evaluate one direct top-level decoder cone. It uses the same
// evaluator and obligation checker as transport, with a null instance in the
// record.
Record standalone(const transition_systemt&, const std::string& module,
                  const StandaloneConstraint&, const Options&);

// Parse the small standalone constraint format: `x[hi:lo] -> y[hi:lo]' or
// `x -> false'. Empty input means one whole-value identity request.
std::vector<StandaloneConstraint> readConstraints(
    const std::filesystem::path&);

// Stable, sorted-key JSON for symeval.json and standalone output.
std::string writeRecords(const std::vector<Record>&);
std::string evidenceDigest(const std::string&);

}  // namespace symbolic
}  // namespace veval

#endif  // VEVAL_SYMBOLIC_SYMBOLICEVALUATOR_H
