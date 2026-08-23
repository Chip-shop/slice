// Native semantic lowering over veval's elaborated transition-system IR.

#ifndef VEVAL_LOWER_NATIVELOWERING_H
#define VEVAL_LOWER_NATIVELOWERING_H

#include <util/irep.h>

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
namespace lower {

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

struct Record {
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
    Obligation obligation;
    std::string status = "failed";
    std::string reason;
};

struct Options {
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

// Lower one candidate from an instantiated module. `edge' carries the
// elaborated local equations, not source text or a second parser.
Record lower(const transition_systemt&, const transport::InstanceEdge&,
             const Request&, const Options&);

// Lower one direct top-level decoder cone. It uses the same evaluator and
// obligation checker as transport, with a null instance in the record.
Record standalone(const transition_systemt&, const std::string& module,
                  const StandaloneConstraint&, const Options&);

// Parse the small standalone constraint format: `x[hi:lo] -> y[hi:lo]' or
// `x -> false'. Empty input means one whole-value identity request.
std::vector<StandaloneConstraint> readConstraints(
    const std::filesystem::path&);

// Stable, sorted-key JSON for lowering.json and standalone output.
std::string writeRecords(const std::vector<Record>&);

}  // namespace lower
}  // namespace veval

#endif  // VEVAL_LOWER_NATIVELOWERING_H
