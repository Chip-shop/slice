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
#include <optional>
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

std::string properties(std::size_t count) {
    return std::to_string(count) + (count == 1 ? " property" : " properties");
}

std::string arrive(std::size_t count) {
    return std::to_string(count) + (count == 1 ? " arrives" : " arrive");
}

// Is this Blocked row worth a Tier-2 entry? The manifest's rule: something
// arrived, or a real refusal code fired. A pair where nothing arrived and no
// premise failed is the ordinary "unrelated" answer and stays out of both
// files -- it is counted in the notes ledger and not listed.
bool concerned(const Transport& transport) {
    for (const auto& fate : transport.fates)
        if (fate.reached || !fate.reasons().empty()) return true;
    return false;
}

// --- printing a carried property as SVA -------------------------------------
//
// The monitor keeps the property in the temporal-logic form the frontend
// normalised it to, and expr2verilog prints that form back. Two shapes of it
// are not SystemVerilog, and a file containing either does not parse -- which
// makes the whole product unusable for the one purpose it has:
//
//   `||' and `&&' between PROPERTIES. SVA spells those `or' and `and'; the
//   symbols are boolean operators and the grammar does not accept a property
//   under them. `a || (always [1:1] b)' -- the normal form of `a |=> b' seen
//   from one level up -- is a syntax error.
//   ID_implies. expr2verilog has no case for it at all and falls back to
//   dumping the irep tree into the file. 379 entries in the frozen products
//   are that dump.
//
// So: print through expr2verilog wherever it is already right, and rewrite
// exactly those connectives where it is not. Everything else -- sequences,
// `throughout', `##1', the implication operators -- expr2verilog prints
// correctly and is left alone, which keeps every entry that used to be
// printable byte-identical to what it printed before.
//
// A shape neither route can express is NOT printed as a property. It becomes
// a Tier-2 pointer instead, and the file still parses. A product that does
// not parse claims nothing, however many properties it contains.

bool temporal(const exprt& expr) {
    if (id2string(expr.id()).compare(0, 4, "sva_") == 0) return true;
    for (const auto& op : expr.operands())
        if (temporal(op)) return true;
    return false;
}

// Would expr2verilog already print this subtree as valid SVA?
bool printsDirectly(const exprt& expr) {
    if (expr.id() == ID_implies) return false;  // no case: dumps the irep
    if (expr.id() == ID_or || expr.id() == ID_and || expr.id() == ID_not ||
        expr.id() == ID_xor || expr.id() == ID_xnor)
        for (const auto& op : expr.operands())
            if (temporal(op)) return false;  // `||' over a property
    for (const auto& op : expr.operands())
        if (!printsDirectly(op)) return false;
    return true;
}

// The property as SVA, or nothing when this shape cannot be written.
//
// `ns' may be null, and then the answer says only WHETHER the shape can be
// written -- which is how isTier1 asks, from places that have no namespace.
// One function rather than two so the question and the answer cannot drift.
std::optional<std::string> propertyText(const exprt& expr,
                                        const namespacet* ns) {
    if (printsDirectly(expr))
        return ns ? expr2verilog(expr, *ns) : std::string("<boolean>");

    auto sub = [&](const exprt& op) { return propertyText(op, ns); };

    auto join = [&](const char* keyword) -> std::optional<std::string> {
        std::string out;
        for (const auto& op : expr.operands()) {
            auto piece = sub(op);
            if (!piece) return std::nullopt;
            if (!out.empty()) out += std::string(" ") + keyword + " ";
            out += "(" + *piece + ")";
        }
        return out;
    };

    const auto& id = expr.id();

    if (id == ID_or) return join("or");
    if (id == ID_and) return join("and");
    if (id == ID_not) {
        auto piece = sub(to_unary_expr(expr).op());
        if (!piece) return std::nullopt;
        return "not (" + *piece + ")";
    }
    if (id == ID_implies) {
        auto lhs = sub(to_binary_expr(expr).lhs());
        auto rhs = sub(to_binary_expr(expr).rhs());
        if (!lhs || !rhs) return std::nullopt;
        return "(" + *lhs + ") implies (" + *rhs + ")";
    }
    if (id == ID_sva_always) {
        auto piece = sub(to_unary_expr(expr).op());
        if (!piece) return std::nullopt;
        return "always (" + *piece + ")";
    }
    if (id == ID_sva_s_eventually) {
        auto piece = sub(to_unary_expr(expr).op());
        if (!piece) return std::nullopt;
        return "s_eventually (" + *piece + ")";
    }
    if (id == ID_sva_ranged_always && expr.operands().size() == 3) {
        auto piece = sub(expr.operands()[2]);
        if (!piece) return std::nullopt;
        if (ns == nullptr) return std::string("<ranged>");
        return "always [" + expr2verilog(expr.operands()[0], *ns) + ":" +
               expr2verilog(expr.operands()[1], *ns) + "] (" + *piece + ")";
    }
    if (id == ID_sva_overlapped_implication ||
        id == ID_sva_non_overlapped_implication) {
        // The antecedent is a SEQUENCE and expr2verilog prints sequences; only
        // the consequent can be a property that needs rewriting.
        const auto& binary = to_binary_expr(expr);
        if (!printsDirectly(binary.lhs())) return std::nullopt;
        auto rhs = sub(binary.rhs());
        if (!rhs) return std::nullopt;
        std::string arrow =
            id == ID_sva_overlapped_implication ? " |-> " : " |=> ";
        return (ns ? expr2verilog(binary.lhs(), *ns) : std::string("<seq>")) +
               arrow + "(" + *rhs + ")";
    }

    return std::nullopt;
}

// Can this landing be written out as SVA over the wrapper's ports?
//
// Four things have to hold, and each of them has cost a wrong file:
//
//   every signal reached   a Partial landing still names, in the printed
//                          tree, a signal the module does not have. The
//                          monitor is certified over the carried bits; the
//                          SENTENCE is not a sentence about this module.
//   the round trip held    substituting sigma back recovers the property.
//   the rebase printed     the bit selects were rewritten in the printed
//                          form too, and in a shape a select can express.
//                          See Transport::rebasePrintable.
//   the form is SVA        the normalised temporal form has a SystemVerilog
//                          spelling -- see propertyText.
//
// Anything else becomes a Tier-2 pointer that says which of the four failed.
// A pointer claims nothing; a Tier-1 property claims everything, and the two
// must never be decided by the same test.
bool tier1(const Transport& transport) {
    return transport.result == TransportResult::Full && transport.roundTrips &&
           transport.rebasePrintable &&
           transport.monitor.sourceProperty.is_not_nil() &&
           propertyText(transport.monitor.sourceProperty, nullptr).has_value();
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

// Where a reader goes to read the property in full. The boundary's own
// specification, by path when the invocation made it discoverable and by top
// module name otherwise -- never nothing, because "it did not carry" without
// a place to read it is not a usable answer.
std::string specPointer(const ModuleSpecOptions& options,
                        const std::string& property) {
    const auto& where = options.boundarySpecPath.empty()
                            ? options.boundary
                            : options.boundarySpecPath;
    return "Should read spec from " + where + " (" + lastComponent(property) +
           ")";
}

// The `proof:' line body for one landing.
std::string proofBody(const ModuleSpecOptions& options,
                      const Transport& transport, bool assumedHere) {
    auto found = options.proofs.find(
        proofKey(transport.instance, transport.property));
    if (found != options.proofs.end()) {
        const auto& proof = found->second;
        if (proof.status == "refuted")
            return proof.detail.empty() ? "refuted"
                                        : "refuted -- " + proof.detail;
        if (proof.detail.empty()) return proof.status;
        return proof.status + " (" + proof.detail + ")";
    }
    if (assumedHere)
        return "unknown (not attempted: assumed here, discharged where it is "
               "asserted)";
    return "unknown (not attempted: no engine has been asked; run with "
           "--prove)";
}

// The Tier-2 entry for a landing that arrived but not whole, or whose printed
// form could not be written. The reasons are the ones the old single file
// printed under `claim: partial', reworded and moved, not dropped.
void writePartialNote(std::ostream& out, const ModuleSpecOptions& options,
                      const Transport& row) {
    out << "\n## " << lastComponent(row.property)
        << " -- arrived, but not as a property of this module\n\n"
        << specPointer(options, row.property) << "\n\n";

    if (row.result == TransportResult::Partial) {
        out << "Stopped by: some of what it observes did not carry, so a\n"
               "property written here would name signals this module does not\n"
               "have. The uncarried part:\n\n";
        for (const auto& name : row.unreachable())
            out << "  - " << name << "\n";
    }

    if (!row.rebasePrintable) {
        // WHY it could not be printed, and the two answers are not
        // interchangeable. More than one run is the sign-extension shape: the
        // bits themselves are ambiguous. A whole-member concatenation has
        // exactly one run per member, so the bits are not in question and what
        // stopped the printing is the printed tree. Saying the first about the
        // second sends the reader to look for an ambiguity that is not there.
        bool multiRun = false, wholeMember = false;
        for (const auto& rebase : row.claimedRebases) {
            if (rebase.segments.size() > 1) multiRun = true;
            if (rebase.wholeSignal) wholeMember = true;
        }

        if (wholeMember && !multiRun)
            out << "Stopped by: a bit-select rebase the printed form cannot\n"
                   "express. Each run is one contiguous field of the port -- a\n"
                   "whole member of a concatenation -- so the bits are decided;\n"
                   "what did not rewrite is the printed tree. The carried "
                   "runs:\n\n";
        else
            out << "Stopped by: a bit-select rebase the printed form cannot\n"
                   "express. The port carries the signal in more than one run\n"
                   "-- a sign extension carries one bit twice -- so which "
                   "select\n"
                   "the property should read is not decided by the transport.\n"
                   "The carried runs:\n\n";

        for (const auto& rebase : row.claimedRebases) {
            out << "  - " << display(rebase.name.get_identifier()) << " -> "
                << lastComponent(display(rebase.port.get_identifier()))
                << " in " << rebase.segments.size() << " run(s):";
            for (const auto& segment : rebase.segments)
                out << " [" << segment.portLo << " +: " << segment.width
                    << "] = signal[" << segment.sigLo << " +: "
                    << segment.width << "]";
            out << "\n";
        }
    }

    if (row.monitor.sourceProperty.is_nil())
        out << "Stopped by: the frontend kept no printable form of this "
               "property.\n";
    else if (row.result == TransportResult::Full && row.roundTrips &&
             row.rebasePrintable)
        // Everything carried; only the SPELLING defeated us. Said plainly,
        // because a reader who sees nothing else here would otherwise assume
        // the transport failed.
        out << "Stopped by: the carried form has no SystemVerilog spelling --\n"
               "the property is normalised to a temporal shape this printer\n"
               "cannot write out. The transport itself carried whole.\n";
}

// The Tier-2 entry for a landing that did not arrive at all.
void writeBlockedNote(std::ostream& out, const ModuleSpecOptions& options,
                      const Transport& row) {
    out << "\n## " << lastComponent(row.property) << " -- did not arrive\n\n"
        << specPointer(options, row.property) << "\n\n"
        << "Stopped by:\n\n";
    for (const auto& fate : row.fates) {
        if (fate.reached) {
            out << "  - " << fate.parentSignal << " arrived as "
                << lastComponent(fate.childPort) << "\n";
            continue;
        }
        const auto codes = fate.reasons();
        if (codes.empty()) continue;
        out << "  - " << fate.parentSignal << " refused: "
            << toString(primaryReason(codes));
        if (!fate.witness.empty())
            out << "  [" << fate.witnessKind << " " << fate.witness << "]";
        out << "\n";
    }
}

}  // namespace

std::string proofKey(const std::string& instance,
                     const std::string& property) {
    return instance + '\t' + property;
}

bool isTier1(const Transport& transport) { return tier1(transport); }

ModuleSpecStats writeModuleSpecs(const std::vector<Transport>& transports,
                                 const std::map<irep_idt, irep_idt>&,
                                 const namespacet& ns,
                                 const ModuleSpecOptions& options) {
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
    std::set<std::string> boundaryProperties;
    for (const auto& transport : transports) {
        byInstance[transport.instance].push_back(&transport);
        instancesOf[transport.module].insert(transport.instance);
        boundaryProperties.insert(transport.property);
    }

    // How many properties the boundary states. Supplied by the caller, which
    // knows the monitor set; falling back to what this run saw keeps the
    // ledger honest when it is not.
    const std::size_t stated = options.boundaryProperties != 0
                                   ? options.boundaryProperties
                                   : boundaryProperties.size();

    std::filesystem::create_directories(options.outDir);

    // Every file this run writes, so the ones an earlier run left can be
    // swept afterwards. Only this writer's own two suffixes are ever touched.
    std::set<std::string> written;

    for (const auto& [instanceKey, rows] : byInstance) {
        const auto& module = rows.front()->module;
        bool shared = instancesOf.at(module).size() > 1;
        std::vector<const Transport*> carried, partial, blocked;
        std::size_t unrelated = 0;
        for (const auto* row : rows) {
            if (tier1(*row))
                carried.push_back(row);
            else if (row->result != TransportResult::Blocked && row->roundTrips)
                // Certified as a monitor, not writable as a sentence about
                // this module: a Partial landing, a rebase the printed form
                // could not express, or a temporal shape with no SVA
                // spelling. Tier-2, and the entry says which.
                partial.push_back(row);
            else if (row->result == TransportResult::Blocked && concerned(*row))
                blocked.push_back(row);
            else
                unrelated++;
        }
        const auto& edge = rows.front()->edge;
        auto contracts = designContracts(edge, ns);
        if (carried.empty() && partial.empty() && blocked.empty() &&
            contracts.empty())
            continue;

        const auto stem =
            sanitize(shared ? module + "__" + instanceKey : module);
        const auto wrapper = stem + "_spec";
        const auto notesName = stem + "_notes.md";
        const std::size_t tier2 = partial.size() + blocked.size();

        // ------------------------------------------------------------------
        // <module>_notes.md -- every Tier-2 entry, and nothing else.
        // ------------------------------------------------------------------
        if (tier2 != 0) {
            auto notesPath = std::filesystem::path(options.outDir) / notesName;
            std::ofstream notes(notesPath);
            if (!notes)
                throw std::runtime_error("cannot write " + notesPath.string());

            notes << "# " << module << " -- transport notes\n"
                  << "\n"
                  << "    module:   " << module << "\n"
                  << "    instance: " << edge.instance << "\n"
                  << "    boundary: " << options.boundary;
            if (!options.boundarySpecPath.empty())
                notes << " (" << options.boundarySpecPath << ")";
            notes << "\n"
                  << "\n"
                  << "GENERATED by veval transport. Do not edit; regenerate.\n"
                  << "\n"
                  << "Ledger: the boundary states " << properties(stated)
                  << ". "
                  << (!carried.empty()
                          ? arrive(carried.size()) + " here, written out in `" +
                                wrapper + ".sv'"
                      : contracts.empty()
                          ? std::string("None arrives at this module, so "
                                        "there is no `") +
                                wrapper + ".sv'"
                          : std::string("None arrives at this module; `") +
                                wrapper +
                                ".sv' holds the design's own constants and "
                                "nothing carried")
                  << "; " << tier2 << (tier2 == 1 ? " is" : " are")
                  << " below; " << unrelated
                  << (unrelated == 1 ? " has" : " have")
                  << " no relation to this module and "
                  << (unrelated == 1 ? "is" : "are") << " not listed.\n"
                  << "\n"
                  << "NOTHING IN THIS FILE IS ASSERTED OR ASSUMED. Each entry\n"
                     "says what stopped the property here and where to read it\n"
                     "in full: the boundary specification remains the only\n"
                     "statement of it.\n";

            for (const auto* row : partial) {
                writePartialNote(notes, options, *row);
                stats.tier2Partial++;
            }
            for (const auto* row : blocked) {
                writeBlockedNote(notes, options, *row);
                stats.tier2Blocked++;
            }
            written.insert(notesName);
            stats.notes++;
        }

        // ------------------------------------------------------------------
        // <module>_spec.sv -- Tier-1 and the design's own constants, so the
        // file can go to a prover as it stands. A file with neither would
        // state nothing; the notes carry that module by themselves.
        // ------------------------------------------------------------------
        if (carried.empty() && contracts.empty()) continue;

        auto clock = clockPort(edge);
        bool virtualClock = clock.empty();
        if (virtualClock) clock = "clk";

        auto path = std::filesystem::path(options.outDir) / (wrapper + ".sv");
        std::ofstream out(path);
        if (!out) throw std::runtime_error("cannot write " + path.string());

        out << "// " << wrapper << ".sv -- GENERATED by veval transport."
            << " Do not edit; regenerate.\n"
            << "//\n"
            << "// module:   " << module << "\n"
            << "// instance: " << edge.instance << "\n"
            << "// boundary: " << options.boundary;
        if (!options.boundarySpecPath.empty())
            out << " (" << options.boundarySpecPath << ")";
        out << "\n"
            << "//\n"
            << "// ledger: boundary states " << properties(stated) << "; "
            << arrive(carried.size()) << " here; the rest: "
            << (tier2 == 0 ? "none traced" : "see " + notesName) << "\n"
            << "//\n"
            << "// Tier-1 entries: stated at the boundary and carried here\n"
               "// whole, round-trip checked. Proving one of them of this "
               "module alone\n"
               "// proves the boundary property on this edge. Each carries a\n"
               "// `proof:' line: what an engine said, or `unknown' when none "
               "has\n"
               "// been asked.\n"
               "// Tier-2 entries are NOT in this file. Nothing is asserted or\n"
               "// assumed about them";
        out << (tier2 == 0 ? ", and this module has none.\n"
                           : "; each is one pointer line in " + notesName +
                                 ".\n");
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
                << "  // The design's own constants.\n"
                << "  // The design itself ties this input to a constant; "
                   "stated so the\n"
                << "  // module can be verified alone. Not carried intent.\n"
                << "  // ------------------------------------------------"
                << "---------------------\n";
        }
        for (std::size_t i = 0; i < contracts.size(); i++) {
            const auto label = "sigma_tie_" + std::to_string(i);
            usedLabels.insert(label);
            out << "\n  " << label << ": assume property (@(posedge " << clock
                << ")\n      " << contracts[i].port << " == "
                << contracts[i].value << ");\n";
            stats.designStated++;
        }

        if (!contracts.empty() && !carried.empty()) {
            out << "\n  // ------------------------------------------------"
                << "---------------------\n"
                << "  // Tier-1: carried from the boundary.\n"
                << "  // ------------------------------------------------"
                << "---------------------\n";
        }

        for (const auto* row : carried) {
            auto label = lastComponent(row->property);
            while (!usedLabels.insert(label).second) label += "_";
            const auto& monitor = row->monitor;
            bool assume = row->isAssumptionHere || monitor.isAssumption;

            out << "\n  // Tier-1 -- carried whole, round-trip checked; route "
                   "depth "
                << row->routeDepth << "\n"
                << "  // from: " << row->property << "\n";
            if (row->isAssumptionHere && !monitor.isAssumption)
                out << "  // assume, not assert: every signal arrives through "
                       "an input, so this\n"
                    << "  // is the environment the boundary guarantees, not "
                       "an obligation.\n";
            out << "  // proof: " << proofBody(options, *row, assume) << "\n";
            auto text =
                propertyText(bare(monitor.sourceProperty, instanceDisplay), &ns);
            // tier1() asked the same question before this landing was put in
            // this bucket, so a failure here means the two have drifted --
            // and the file must not be written half-formed either way.
            if (!text)
                throw std::runtime_error(
                    "no SystemVerilog spelling for " + row->property +
                    " at " + row->instance + ", yet it was sorted Tier-1");
            out << "  " << label << ": " << (assume ? "assume" : "assert")
                << " property (@(posedge " << clock << ")\n      " << *text
                << ");\n";
            stats.tier1++;
        }

        out << "\nendmodule\n";
        written.insert(wrapper + ".sv");
        stats.files++;
    }

    // The sweep. A module that received something yesterday and receives
    // nothing today must not keep yesterday's file: the product directory is
    // regenerated whole, and a leftover reads exactly like a current entry.
    // Only the two suffixes this writer owns are considered.
    for (const auto& entry : std::filesystem::directory_iterator(
             options.outDir)) {
        if (!entry.is_regular_file()) continue;
        const auto name = entry.path().filename().string();
        auto ends = [&name](const std::string& suffix) {
            return name.size() > suffix.size() &&
                   name.compare(name.size() - suffix.size(), suffix.size(),
                                suffix) == 0;
        };
        if (!ends("_spec.sv") && !ends("_notes.md")) continue;
        if (written.count(name) != 0) continue;
        std::filesystem::remove(entry.path());
        stats.stale++;
    }

    return stats;
}

}  // namespace transport
}  // namespace veval
