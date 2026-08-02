#include "ModuleSpec.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/bitvector_types.h>
#include <util/namespace.h>
#include <util/std_expr.h>
#include <util/symbol.h>
#include <verilog/expr2verilog.h>

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <map>
#include <set>
#include <sstream>

namespace veval {
namespace transport {

namespace {

std::string display(const irep_idt& id) {
    return frontend::displayName(id2string(id));
}

// A filename a filesystem accepts, from a netlist module name that carries
// its instance path (`fp_sfu$plena.scalar_machine_init.fp_sfu_init').
std::string sanitize(const std::string& name) {
    std::string out;
    out.reserve(name.size());
    for (char ch : name)
        out += (std::isalnum(static_cast<unsigned char>(ch)) || ch == '_')
                   ? ch
                   : '_';
    return out;
}

// A Verilog identifier reference: escaped when it has to be.
std::string identifier(const std::string& name) {
    bool plain = !name.empty() && !std::isdigit(static_cast<unsigned char>(name[0]));
    for (char ch : name)
        plain = plain &&
                (std::isalnum(static_cast<unsigned char>(ch)) || ch == '_');
    // The trailing space is part of the escaped-identifier syntax.
    return plain ? name : "\\" + name + " ";
}

// The port's bare name: the identifier with the instance path stripped.
std::string bareName(const symbol_exprt& port) {
    auto name = display(port.get_identifier());
    auto dot = name.rfind('.');
    return dot == std::string::npos ? name : name.substr(dot + 1);
}

struct Port {
    std::string name;
    bool isOutput;
    std::size_t width;
};

std::string portDeclaration(const Port& port) {
    std::ostringstream out;
    out << (port.isOutput ? "output" : "input") << " logic";
    if (port.width > 1) out << " [" << port.width - 1 << ":0]";
    out << " " << port.name;
    return out.str();
}

// The clock port of this instance, by the same convention clockNets uses:
// an input whose bare name starts with `clk' or is `clock'. Empty when the
// module has none, which a purely combinational module legitimately hasn't.
std::string clockPort(const InstanceEdge& edge) {
    for (const auto& binding : edge.bindings) {
        if (binding.isOutput) continue;
        auto base = bareName(binding.port);
        if (base == "clock" || base.compare(0, 3, "clk") == 0) return base;
    }
    return {};
}

// Rewrite every symbol under this instance to its bare port name, so the
// printed property reads over the wrapper's ports. Symbols outside the
// instance are left alone -- a Full transport has none.
exprt bare(exprt expr, const std::string& instanceDisplay) {
    if (expr.id() == ID_symbol) {
        auto name = display(to_symbol_expr(expr).get_identifier());
        if (name.compare(0, instanceDisplay.size() + 1,
                         instanceDisplay + ".") == 0)
            return symbol_exprt{name.substr(instanceDisplay.size() + 1),
                                expr.type()};
        return expr;
    }
    for (auto& op : expr.operands()) op = bare(std::move(op), instanceDisplay);
    return expr;
}

std::string lastComponent(const std::string& name) {
    auto dot = name.rfind('.');
    return dot == std::string::npos ? name : name.substr(dot + 1);
}

// Is this Blocked row worth a notice? The manifest's rule: something arrived,
// or a real refusal code fired. A pair where nothing arrived and no premise
// failed is the ordinary "unrelated" answer and stays out of the file.
bool concerned(const Transport& transport) {
    for (const auto& fate : transport.fates)
        if (fate.reached || !fate.reasons().empty()) return true;
    return false;
}

// Can this landing be written out as SVA over the wrapper's ports?
//
// Three things have to hold, and each of them has cost a wrong file:
//
//   every signal reached   a Partial landing still names, in the printed
//                          tree, a signal the module does not have. The
//                          monitor is certified over the carried bits; the
//                          SENTENCE is not a sentence about this module.
//   the round trip held    substituting sigma back recovers the property.
//   the rebase printed     the bit selects were rewritten in the printed
//                          form too, and in a shape a select can express.
//                          See Transport::rebasePrintable.
//
// Anything else is recorded as a comment that says which of the three
// failed. A comment claims nothing; a property under the label `equivalent'
// claims everything, and the two must never be decided by the same test.
bool printableAsSva(const Transport& transport) {
    return transport.result == TransportResult::Full && transport.roundTrips &&
           transport.rebasePrintable &&
           transport.monitor.sourceProperty.is_not_nil();
}

// The DECLARED ports of the module, from the symbol table, deduplicated.
//
// The edge's bindings are the wrong source for a port list twice over. Sigma
// carries equalities for the auxiliary wires elaboration invents (`o_aux0'),
// which are not ports; and an edge deliberately holds the SECOND-LEVEL
// equalities too -- a port also bound onward to a grandchild appears again
// with its direction inverted, because that is the edge a property needs to
// travel a second level down. So: the binding supplies the port's NAME, the
// symbol table supplies its existence and its direction, and each port is
// listed once however many equalities mention it.
std::vector<Port> declaredPorts(const InstanceEdge& edge,
                                const namespacet& ns) {
    std::vector<Port> declared;
    std::set<irep_idt> seen;
    for (const auto& binding : edge.bindings) {
        auto id = binding.port.get_identifier();
        if (!seen.insert(id).second) continue;
        // The flattened symbol -- `Verilog::$root.<instance>.<port>' -- keeps
        // the input/output flags.
        const symbolt* symbol = nullptr;
        if (ns.lookup(id, symbol)) continue;
        if (!symbol->is_input && !symbol->is_output) continue;
        std::size_t width = 1;
        const auto& type = symbol->type;
        if (type.id() == ID_unsignedbv)
            width = to_unsignedbv_type(type).get_width();
        else if (type.id() == ID_signedbv)
            width = to_signedbv_type(type).get_width();
        declared.push_back({bareName(binding.port), symbol->is_output, width});
    }
    return declared;
}

struct DesignContract {
    std::string port;
    std::string value;
};

// Constant bindings for THIS instance's declared input ports. An edge also
// carries equalities used to continue into grandchildren, so both the direct
// path check and the symbol-table direction check are part of the filter.
std::vector<DesignContract> designContracts(const InstanceEdge& edge,
                                            const namespacet& ns) {
    std::vector<DesignContract> contracts;
    std::set<irep_idt> seen;
    const auto prefix = edge.instance + '.';

    for (const auto& binding : edge.bindings) {
        if (binding.kind != BindingKind::Constant || binding.isOutput)
            continue;

        const auto id = binding.port.get_identifier();
        const auto shown = display(id);
        if (shown.compare(0, prefix.size(), prefix) != 0 ||
            shown.find('.', prefix.size()) != std::string::npos)
            continue;
        if (!seen.insert(id).second) continue;

        const symbolt* symbol = nullptr;
        if (ns.lookup(id, symbol) || !symbol->is_input) continue;
        contracts.push_back(
            {bareName(binding.port), expr2verilog(binding.parentExpr, ns)});
    }
    return contracts;
}

}  // namespace

ModuleSpecStats writeModuleSpecs(const std::vector<Transport>& transports,
                                 const std::map<irep_idt, irep_idt>&,
                                 const namespacet& ns,
                                 const std::string& outDir,
                                 const std::string& boundary) {
    ModuleSpecStats stats;

    // One bucket per INSTANCE, because an obligation belongs to an instance:
    // an environment constraint carried to `u_a' is guaranteed by u_a's
    // context and says nothing about u_b's. On a fully specialised netlist a
    // module has exactly one instance and the bucket IS the module -- the
    // file is named by the module alone. When a module is shared (hand
    // written sources, unspecialised netlists) each instance gets its own
    // file, with the instance path in the name, and mixing their obligations
    // into one file is exactly the unsoundness this partition exists to
    // prevent.
    std::map<std::string, std::vector<const Transport*>> byInstance;
    std::map<std::string, std::set<std::string>> instancesOf;
    for (const auto& transport : transports) {
        byInstance[transport.instance].push_back(&transport);
        instancesOf[transport.module].insert(transport.instance);
    }

    std::filesystem::create_directories(outDir);

    for (const auto& [instanceKey, rows] : byInstance) {
        const auto& module = rows.front()->module;
        bool shared = instancesOf.at(module).size() > 1;
        std::vector<const Transport*> full, partial, noticed;
        for (const auto* row : rows) {
            if (printableAsSva(*row))
                full.push_back(row);
            else if (row->result != TransportResult::Blocked && row->roundTrips)
                // Certified as a monitor, not writable as a sentence about
                // this module: a Partial landing, or a rebase the printed
                // form could not express. Both are comments, and the comment
                // says which.
                partial.push_back(row);
            else if (row->result == TransportResult::Blocked && concerned(*row))
                noticed.push_back(row);
        }
        const auto& edge = rows.front()->edge;
        auto contracts = designContracts(edge, ns);
        if (full.empty() && partial.empty() && noticed.empty() &&
            contracts.empty())
            continue;
        auto clock = clockPort(edge);
        bool virtualClock = clock.empty();
        if (virtualClock) clock = "clk";

        auto wrapper =
            sanitize(shared ? module + "__" + instanceKey : module) + "_spec";
        auto path = std::filesystem::path(outDir) / (wrapper + ".sv");
        std::ofstream out(path);
        if (!out)
            throw std::runtime_error("cannot write " + path.string());

        out << "// " << wrapper << ".sv -- GENERATED by veval transport."
            << " Do not edit; regenerate.\n"
            << "//\n"
            << "// module:   " << module << "\n"
            << "// instance: " << edge.instance << "\n"
            << "// boundary: " << boundary << " -- broadcast entries below "
               "were stated there\n"
            << "// and carried here; design-stated entries instead come from "
               "this\n"
            << "// instance's sigma bindings.\n"
            << "//\n"
            << "// Claims, one per entry, never mixed:\n"
            << "//   design-stated  constant input binding, entailed by this "
               "instance;\n"
            << "//                  not broadcast intent and not Tier-1\n"
            << "//   equivalent  proving it here proves the boundary property "
               "on this edge\n"
            << "//   partial     certified as a monitor, not written out as a "
               "property:\n"
            << "//               either part of it did not carry, or a "
               "bit-select rebase\n"
            << "//               that a select cannot express. The entry says "
               "which\n"
            << "//   notice      NOT carried; nothing asserted or assumed\n";
        if (virtualClock)
            out << "//\n"
                << "// The module has no clock port; `clk' below is the "
                   "wrapper's own\n"
                << "// sampling clock, the usual convention for a "
                   "combinational DUT.\n";
        out << "\n" << "module " << wrapper << "(\n";

        auto ports = declaredPorts(edge, ns);
        bool first = true;
        if (virtualClock) {
            out << "    input logic clk";
            first = false;
        }
        for (const auto& port : ports) {
            out << (first ? "" : ",\n") << "    " << portDeclaration(port);
            first = false;
        }
        out << "\n);\n\n  " << identifier(module) << " u_dut(\n";
        first = true;
        for (const auto& port : ports) {
            out << (first ? "" : ",\n") << "      ." << port.name << "("
                << port.name << ")";
            first = false;
        }
        out << "\n  );\n";

        auto instanceDisplay = edge.instance;
        std::set<std::string> usedLabels;

        if (!contracts.empty()) {
            out << "\n  // ------------------------------------------------"
                << "---------------------\n"
                << "  // Sigma tie-off contracts. claim: design-stated.\n"
                << "  // Design-stated and entailed by construction; these are "
                   "not broadcast intent.\n"
                << "  // ------------------------------------------------"
                << "---------------------\n";
        }
        for (std::size_t i = 0; i < contracts.size(); i++) {
            const auto label = "sigma_tie_" + std::to_string(i);
            usedLabels.insert(label);
            out << "\n  // claim: design-stated -- constant input binding "
                   "from sigma\n"
                << "  " << label << ": assume property (@(posedge " << clock
                << ")\n      " << contracts[i].port << " == "
                << contracts[i].value << ");\n";
            stats.designStated++;
        }

        if (!contracts.empty() && !full.empty()) {
            out << "\n  // ------------------------------------------------"
                << "---------------------\n"
                << "  // Broadcast properties. claim: equivalent when stated "
                   "per entry.\n"
                << "  // ------------------------------------------------"
                << "---------------------\n";
        }

        for (const auto* row : full) {
            auto label = lastComponent(row->property);
            while (!usedLabels.insert(label).second) label += "_";
            const auto& monitor = row->monitor;
            bool assume = row->isAssumptionHere || monitor.isAssumption;

            out << "\n  // claim: equivalent -- full transport, round-trip "
                   "checked; route depth "
                << row->routeDepth << "\n"
                << "  // from: " << row->property << "\n";
            if (row->isAssumptionHere && !monitor.isAssumption)
                out << "  // assume, not assert: every signal arrives through "
                       "an input, so this\n"
                    << "  // is the environment the boundary guarantees, not "
                       "an obligation.\n";
            out << "  " << label << ": " << (assume ? "assume" : "assert")
                << " property (@(posedge " << clock << ")\n      "
                << expr2verilog(bare(monitor.sourceProperty, instanceDisplay),
                                ns)
                << ");\n";
            stats.tier1++;
        }

        for (const auto* row : partial) {
            out << "\n  // claim: partial -- " << row->property
                << " certified at monitor\n"
                << "  // level, NOT written out as a property here. Why:\n";
            if (row->result == TransportResult::Partial) {
                out << "  //   some of what it observes did not carry, so the "
                       "sentence would\n"
                    << "  //   name signals this module does not have. The "
                       "uncarried part:\n";
                for (const auto& name : row->unreachable())
                    out << "  //     " << name << "\n";
            }
            if (!row->rebasePrintable) {
                // WHY it could not be printed, and the two answers are not
                // interchangeable. More than one run is the sign-extension
                // shape: the bits themselves are ambiguous. A whole-member
                // concatenation has exactly one run per member, so the bits
                // are not in question and what stopped the printing is the
                // printed tree. Saying the first about the second sends the
                // reader to look for an ambiguity that is not there.
                bool multiRun = false, wholeMember = false;
                for (const auto& rebase : row->claimedRebases) {
                    if (rebase.segments.size() > 1) multiRun = true;
                    if (rebase.wholeSignal) wholeMember = true;
                }

                if (wholeMember && !multiRun)
                    out << "  //   a bit-select rebase the printed form cannot "
                           "express. Each run\n"
                        << "  //   is one contiguous field of the port -- a "
                           "whole member of a\n"
                        << "  //   concatenation -- so the bits are decided; "
                           "what did not rewrite\n"
                        << "  //   is the printed tree. The carried runs:\n";
                else
                    out << "  //   a bit-select rebase the printed form cannot "
                           "express. The port\n"
                        << "  //   carries the signal in more than one run -- a "
                           "sign extension\n"
                        << "  //   carries one bit twice -- so which select the "
                           "property should\n"
                        << "  //   read is not decided by the transport. The "
                           "carried runs:\n";
                for (const auto& rebase : row->claimedRebases) {
                    out << "  //     " << display(rebase.name.get_identifier())
                        << " -> " << lastComponent(
                               display(rebase.port.get_identifier()))
                        << " in " << rebase.segments.size() << " run(s):";
                    for (const auto& segment : rebase.segments)
                        out << " [" << segment.portLo << " +: " << segment.width
                            << "] = signal[" << segment.sigLo << " +: "
                            << segment.width << "]";
                    out << "\n";
                }
            }
            if (row->monitor.sourceProperty.is_nil())
                out << "  //   the frontend kept no printable form of this "
                       "property.\n";
            stats.partial++;
        }

        if (!noticed.empty()) {
            out << "\n  // ------------------------------------------------"
                << "---------------------\n"
                << "  // Tier-2 notices. claim: notice -- nothing below is "
                   "asserted or assumed.\n"
                << "  // ------------------------------------------------"
                << "---------------------\n";
        }
        for (const auto* row : noticed) {
            out << "\n  // NOT carried: " << row->property << "\n";
            for (const auto& fate : row->fates) {
                if (fate.reached) {
                    out << "  //   " << fate.parentSignal << " arrived as "
                        << lastComponent(fate.childPort) << "\n";
                    continue;
                }
                const auto codes = fate.reasons();
                if (codes.empty()) continue;
                out << "  //   " << fate.parentSignal << " refused: "
                    << toString(primaryReason(codes));
                if (!fate.witness.empty())
                    out << "  [" << fate.witnessKind << " " << fate.witness
                        << "]";
                out << "\n";
            }
            stats.notices++;
        }

        out << "\nendmodule\n";
        stats.files++;
    }

    return stats;
}

}  // namespace transport
}  // namespace veval
