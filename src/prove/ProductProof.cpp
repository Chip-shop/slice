#include "ProductProof.h"

#include "../evaluate/Isolate.h"
#include "../frontend/InstanceHarness.h"

#include <filesystem>
#include <iomanip>
#include <ostream>
#include <istream>
#include <sstream>
#include <system_error>

namespace veval {
namespace prove {

namespace {

// Which engines decide a property for all time. Everything else answers a
// question about the first N cycles, and the product must say so: a bounded
// run that finds nothing is `unknown (bounded k=N clean)', never `proved'.
bool unbounded(const std::string& engine) {
    return engine == "k-induction" || engine == "bdd" || engine == "ic3" ||
           engine == "new-ic3";
}

// What the attempt has to say, in the words the `proof:' line uses. Rendered
// inside the child, where the ProofResult still exists -- what crosses back
// from an isolated attempt is a verdict and one string, and packing four
// fields into that string to unpack them again in the parent would be the
// same rendering written twice.
std::string renderDetail(const ProofResult& result,
                         const ProductProofOptions& options,
                         std::size_t assumed) {
    std::ostringstream out;
    const auto reached =
        result.bound != 0 ? result.bound : options.prove.bound;
    switch (result.verdict) {
        case Verdict::Proved:
            if (unbounded(options.prove.engine)) {
                out << options.prove.engine;
                if (result.bound != 0) out << ", k=" << result.bound;
            } else {
                // A bounded engine that finds nothing is `bounded-clean', its
                // own status -- never folded into `proved' and never folded
                // into `unknown' either.
                out << "k=" << reached;
            }
            break;
        case Verdict::ProvedWithBound:
            // The red line. The engine found nothing as far as it looked, and
            // how far it looked is the whole of what it established.
            out << "k=" << reached;
            break;
        case Verdict::Refuted:
            out << "counterexample";
            if (result.counterexampleAt >= 0)
                out << " at cycle " << result.counterexampleAt;
            out << ", from "
                << (options.prove.engine.empty() ? "bounded"
                                                 : options.prove.engine);
            break;
        case Verdict::Inconclusive:
            out << "the engine could not decide";
            break;
        case Verdict::Unsupported:
            out << "the engine cannot take this property";
            break;
        case Verdict::Timeout:
            out << "timeout";
            break;
        case Verdict::Error:
            out << "the attempt failed";
            break;
    }
    if (!result.detail.empty()) out << "; " << result.detail;
    out << "; assuming " << assumed << " environment constraint(s)";
    return out.str();
}

// Does this failure actually say `allocation'? Only two things do: the
// engine's own bad_alloc, and a kill that the kernel delivers for memory.
// Everything else -- an invariant violation, a frontend abort, a child that
// answered nothing -- would happen with or without a cap in force, and
// printing `memory cap NG' over it hands a reader a diagnosis nobody made.
bool allocationFailure(const std::string& detail) {
    static const char* signatures[] = {"bad_alloc", "Cannot allocate memory",
                                       "cannot allocate memory",
                                       "out of memory", "Out of memory",
                                       // SIGKILL: what an OOM killer sends.
                                       // RLIMIT_AS itself fails the
                                       // allocation instead, which lands in
                                       // one of the strings above.
                                       "died on signal 9"};
    for (const char* signature : signatures)
        if (detail.find(signature) != std::string::npos) return true;
    return false;
}

// The generated harness, owned by whoever holds this. The file used to be
// created inside the forked child, where its name died with the child: the
// parent never learned it, so nothing could remove it, and one
// veval_harness_*.sv was left behind per Tier-1 attempt (1017 of them in one
// reviewed session). Built in the parent instead, the name outlives every way
// a child can end -- answer, timeout, kill, throw -- and this destructor is
// the one place that removes it.
struct HarnessFile {
    std::string path;
    ~HarnessFile() {
        if (path.empty()) return;
        std::error_code ignored;
        std::filesystem::remove(path, ignored);
    }
};

}  // namespace

VerdictMap proveProducts(const std::vector<transport::Transport>& transports,
                         const ProductProofOptions& options,
                         std::ostream& progress) {
    VerdictMap verdicts;

    const long memoryKb =
        options.memoryGb > 0
            ? static_cast<long>(options.memoryGb * 1024 * 1024)
            : 0;

    for (const auto& transport : transports) {
        if (!veval::transport::isTier1(transport)) continue;

        const auto key =
            veval::transport::proofKey(transport.instance, transport.property);

        // An assumption is not an obligation. A module cannot be asked to
        // establish something about signals it only receives, and asking
        // anyway produces a refutation that says nothing about the module --
        // it is the same property, assumed a few lines below in the same
        // file, so proving it here would be proving what has just been
        // granted. The product says so on the line rather than leaving a
        // reader to wonder why no engine ran.
        if (veval::transport::usableAsAssumption(transport)) {
            verdicts[key] = {"unknown",
                             "not attempted: assumed here, discharged where "
                             "it is asserted"};
            continue;
        }

        progress << "prove " << transport.property << " -> "
                 << transport.instance << " : " << transport.module << "  ";
        progress.flush();

        // The wrapper the child will elaborate, written HERE. Not
        // `top = transport.module': a module elaborated on its own takes its
        // DEFAULT parameters, which is usually not the module the design
        // instantiated. The harness gives it the instance's own. The parent
        // writes it so the parent can delete it; see HarnessFile.
        veval::frontend::Harness built;
        HarnessFile harnessFile;
        std::string harnessError;
        try {
            built = veval::frontend::harness(options.design, transport.module,
                                             transport.edge.parameters,
                                             options.workDir);
            harnessFile.path = built.file;
        } catch (const std::exception& error) {
            harnessError = error.what();
        }

        if (!harnessError.empty()) {
            transport::ProofLine failed = {
                "unknown", "the harness could not be written: " + harnessError};
            progress << failed.status << " (" << failed.detail << ")\n";
            verdicts[key] = failed;
            continue;
        }

        // The child, on its own. This is the claim being tested: that the
        // property can be discharged without the parent in the picture.
        auto work = [&]() -> evaluate::Work {
            evaluate::Work computed;
            try {
                auto child =
                    veval::frontend::ElaboratedDesign::elaborate(built.options);
                auto childScope = child.top() + '.' + built.instancePath;

                std::vector<automaton::Monitor> given;
                for (const auto& other : transports) {
                    if (other.instance != transport.instance) continue;
                    if (!veval::transport::usableAsAssumption(other)) continue;
                    given.push_back(
                        veval::transport::rerootToChild(other, childScope));
                }

                auto rerooted =
                    veval::transport::rerootToChild(transport, childScope);
                auto result =
                    prove(child, rerooted, options.prove, given);

                computed.verdict = result.verdict;
                computed.detail = renderDetail(result, options, given.size());
            } catch (const std::exception& error) {
                computed.verdict = Verdict::Error;
                computed.detail =
                    std::string("the child did not elaborate: ") +
                    error.what();
            }
            return computed;
        };

        auto isolated =
            evaluate::isolate(work, options.timeoutSeconds, memoryKb);

        transport::ProofLine line;
        if (isolated.timedOut) {
            std::ostringstream detail;
            detail << "timeout " << options.timeoutSeconds << "s";
            line = {"unknown", detail.str()};
        } else if (memoryKb > 0 && isolated.verdict == Verdict::Error &&
                   allocationFailure(isolated.detail)) {
            // An allocation failed while a cap was in force. The honest
            // reading is the cap: the answer is a property of the budget, so
            // the budget is printed with it and the engine's own words are
            // kept behind it. Only when the failure SAYS allocation -- a
            // generic death under a cap is not evidence about memory, and
            // used to be filed as one.
            std::ostringstream detail;
            detail << "memory cap " << options.memoryGb << "G";
            if (!isolated.detail.empty()) detail << " -- " << isolated.detail;
            line = {"unknown", detail.str()};
        } else if (isolated.verdict == Verdict::Error) {
            // The attempt failed and nothing here knows why. Print what the
            // engine or the isolate said, labelled as the error it is, rather
            // than a cause this code guessed at.
            line = {"unknown",
                    "error: " + (isolated.detail.empty()
                                     ? std::string("the attempt produced no "
                                                   "answer")
                                     : isolated.detail)};
        } else if (isolated.verdict == Verdict::Proved &&
                   unbounded(options.prove.engine)) {
            line = {"proved", isolated.detail};
        } else if (isolated.verdict == Verdict::ProvedWithBound ||
                   (isolated.verdict == Verdict::Proved &&
                    !unbounded(options.prove.engine))) {
            // FOUR values, not three (Leiqi, 2026-08-03). A bounded run that
            // reached its bound with no counterexample established something
            // -- that no execution of N cycles breaks the property -- and
            // filing it under `unknown' throws that away. It is not a proof
            // either, and the status says so in the word itself, so no reader
            // and no table can promote it by mistake.
            line = {"bounded-clean", isolated.detail};
        } else if (isolated.verdict == Verdict::Refuted) {
            auto detail = isolated.detail;
            if (!options.verdictsPath.empty())
                detail += "; recorded in " + options.verdictsPath;
            line = {"refuted", detail};
        } else {
            line = {"unknown", isolated.detail.empty() ? "the attempt produced "
                                                         "no answer"
                                                       : isolated.detail};
        }

        progress << line.status;
        if (!line.detail.empty()) progress << " (" << line.detail << ")";
        progress << "  " << isolated.seconds << "s\n";

        verdicts[key] = line;
    }

    return verdicts;
}

// --- the verdict record -----------------------------------------------------
//
// JSON, written and read here rather than through a library: the file has one
// shape, this is its only writer and its only reader, and the vendored tree's
// JSON parser is not in veval's link line. What a script needs -- one object
// per landing, one field per column -- it gets.

namespace {

std::string escape(const std::string& text) {
    std::string out;
    for (char ch : text) {
        if (ch == '"' || ch == '\\') out += '\\';
        if (ch == '\n') {
            out += "\\n";
            continue;
        }
        out += ch;
    }
    return out;
}

// The value of `"<field>": "..."' inside one object, or nothing.
bool field(const std::string& object, const std::string& name,
           std::string& value) {
    auto at = object.find("\"" + name + "\"");
    if (at == std::string::npos) return false;
    at = object.find(':', at);
    if (at == std::string::npos) return false;
    at = object.find('"', at);
    if (at == std::string::npos) return false;
    value.clear();
    for (std::size_t i = at + 1; i < object.size(); i++) {
        if (object[i] == '\\' && i + 1 < object.size()) {
            char next = object[++i];
            value += next == 'n' ? '\n' : next;
            continue;
        }
        if (object[i] == '"') return true;
        value += object[i];
    }
    return false;
}

}  // namespace

void writeVerdicts(const VerdictMap& verdicts, std::ostream& out) {
    out << "{\n  \"verdicts\": [\n";
    bool first = true;
    for (const auto& [key, line] : verdicts) {
        auto tab = key.find('\t');
        auto instance = key.substr(0, tab);
        auto property = tab == std::string::npos ? std::string()
                                                 : key.substr(tab + 1);
        out << (first ? "" : ",\n") << "    {\"instance\": \""
            << escape(instance) << "\", \"property\": \"" << escape(property)
            << "\", \"status\": \"" << escape(line.status)
            << "\", \"detail\": \"" << escape(line.detail)
            // What the engine was asked. A verdict replayed onto a property
            // whose text has since changed would be an answer to a question
            // nobody asked; with this in the record, the product can tell.
            << "\", \"content\": \"" << escape(line.content) << "\"}";
        first = false;
    }
    out << "\n  ]\n}\n";
}

VerdictMap readVerdicts(std::istream& in) {
    VerdictMap verdicts;
    std::string text((std::istreambuf_iterator<char>(in)),
                     std::istreambuf_iterator<char>());

    // One object per landing and no nesting, so an entry is `"instance"' with
    // the brace before it and the brace after it. Keyed on the field rather
    // than on the layout, so hand-editing the file to re-run one verdict does
    // not silently drop the rest.
    std::size_t at = 0;
    while ((at = text.find("\"instance\"", at)) != std::string::npos) {
        auto open = text.rfind('{', at);
        auto end = text.find('}', at);
        if (open == std::string::npos || end == std::string::npos) break;
        auto object = text.substr(open, end - open + 1);
        at = end + 1;

        std::string instance, property, status, detail, content;
        if (!field(object, "instance", instance)) continue;
        if (!field(object, "property", property)) continue;
        if (!field(object, "status", status)) continue;
        field(object, "detail", detail);
        // A record written before this field existed has no content, which
        // matches no property text and is therefore not replayed. That is the
        // whole of the migration: re-run --prove and it is decided again.
        field(object, "content", content);
        verdicts[veval::transport::proofKey(instance, property)] = {
            status, detail, content};
    }
    return verdicts;
}

}  // namespace prove
}  // namespace veval
