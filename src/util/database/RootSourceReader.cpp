// Compare original and compiled root properties through the existing SV frontend.
// This program only elaborates and normalizes expressions; it never solves RTL.
#include "LoweringDatabase.h"
#include "GeneratedProperty.h"
#include "SourcePaths.h"
#include "frontend/sva/PropertyMonitor.h"
#include "frontend/sva/LocalVariableMonitor.h"
#include "frontend/sva/ClockSampling.h"
#include "frontend/ElaboratedDesign.h"
#include "frontend/ExpressionPrinter.h"
#include "core/connectivity/ConnectionMap.h"
#include <ebmc/ebmc_properties.h>
#include <temporal-logic/normalize_property.h>
#include <verilog/sva_expr.h>
#include <verilog/verilog_types.h>
#include <util/simplify_expr.h>
#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/bitvector_expr.h>
#include <util/std_expr.h>
#include <util/find_symbols.h>
#include <iostream>
#include <fstream>
#include <set>
#include <functional>
#include <sstream>
#include <cctype>

namespace veval::result_validation {
static void need(bool ok, const std::string &reason) {
    if (!ok) throw std::runtime_error(reason);
}
static bool abortIn(const exprt &e) {
    if (e.id() == ID_sva_disable_iff || e.id() == ID_sva_sequence_disable_iff) return true;
    for (const auto &op : e.operands()) if (abortIn(op)) return true;
    return false;
}
static exprt collapse(exprt e) {
    for (auto &op : e.operands()) op = collapse(std::move(op));
    if (e.id() == ID_verilog_past && e.operands().size() == 2 && e.operands()[1].is_constant()) {
        // $stable expands to $past(x, integer(1)); explicit $past(x, 1)
        // carries an SV sized integer. Only the elaborated tick count matters.
        auto ticks = numeric_cast<mp_integer>(e.operands()[1]);
        if (ticks && *ticks >= 0) e.operands()[1] = from_integer(*ticks, integer_typet{});
    }
    while (e.id() == ID_sva_always && e.operands().size() == 1 &&
           e.operands()[0].id() == ID_sva_always) {
        exprt inner = e.operands()[0];
        e = std::move(inner);
    }
    return e;
}
static exprt narrowUnsignedComparison(exprt e) {
    for (auto &op : e.operands()) op = narrowUnsignedComparison(std::move(op));
    if ((e.id() != ID_equal && e.id() != ID_notequal && e.id() != ID_ge && e.id() != ID_gt &&
         e.id() != ID_le && e.id() != ID_lt) || e.operands().size() != 2) return e;
    for (size_t i = 0; i < 2; ++i) {
        const auto &cast = e.operands()[i], &constant = e.operands()[1 - i];
        if (cast.id() != ID_typecast || cast.operands().size() != 1 ||
            cast.type().id() != ID_unsignedbv || constant.id() != ID_constant ||
            constant.type() != cast.type() || cast.operands()[0].type().id() != ID_unsignedbv) continue;
        const auto &value = cast.operands()[0];
        auto n = to_unsignedbv_type(value.type()).get_width();
        if (to_unsignedbv_type(cast.type()).get_width() <= n) continue;
        auto k = numeric_cast<mp_integer>(constant);
        if (!k || *k < 0 || *k >= (mp_integer(1) << n)) continue;
        // Zero extension preserves unsigned ordering/equality against an in-range
        // constant. Signed casts, truncation and out-of-range constants remain.
        auto replacement = value;
        e.operands()[1 - i] = from_integer(*k, value.type());
        e.operands()[i] = replacement;
    }
    return e;
}
static exprt constantSlice(exprt e) {
    for (auto &op : e.operands()) op = constantSlice(std::move(op));
    if (e.id() == ID_typecast && e.operands().size() == 1 &&
        e.type().id() == ID_unsignedbv && e.operands()[0].type().id() == ID_unsignedbv &&
        e.operands()[0].id() == ID_lshr &&
        to_unsignedbv_type(e.type()).get_width() < to_unsignedbv_type(e.operands()[0].type()).get_width()) {
        auto low = extractbits_exprt{e.operands()[0], from_integer(0, integer_typet{}), e.type()};
        e = std::move(low);
    }
    if (e.id() != ID_extractbits || e.operands().size() != 2 ||
        e.type().id() != ID_unsignedbv) return e;
    const auto &shift = e.operands()[0];
    if (shift.id() != ID_lshr || shift.operands().size() != 2 ||
        shift.type().id() != ID_unsignedbv || shift.operands()[0].type() != shift.type()) return e;
    auto amount = numeric_cast<mp_integer>(shift.operands()[1]),
         offset = numeric_cast<mp_integer>(e.operands()[1]);
    if (!amount || !offset || *amount < 0 || *offset < 0 ||
        *amount + *offset + to_unsignedbv_type(e.type()).get_width() >
            to_unsignedbv_type(shift.type()).get_width()) return e;
    // The indexed part-select frontend uses lowbits(x >> k, n), whereas
    // a constant range uses extractbits(x, k, n). Only wholly in-range,
    // constant unsigned selections have this canonical form.
    return extractbits_exprt{shift.operands()[0], from_integer(*amount + *offset, integer_typet{}), e.type()};
}
static exprt normalized(const exprt &original, const namespacet &ns) {
    need(sva::xzConstruct(original).empty(), "X/Z-sensitive source or product");
    exprt e = sva::canonicalLocalVariables(original);
    need(e.id() != ID_sva_assume, "target/source is not an assertion");
    auto locals = sva::localDeclarations(e);
    e = sva::withoutLocalDeclarations(std::move(e));
    exprt guard = nil_exprt{};
    if (abortIn(e)) {
        // Preserve the supported head abort as an operator, not a Boolean disjunct.
        need(e.id() == ID_sva_always && e.operands().size() == 1 &&
                 e.operands()[0].id() == ID_sva_disable_iff && e.operands()[0].operands().size() == 2,
             "unsupported disable-iff position");
        guard = e.operands()[0].operands()[0];
        auto body = e.operands()[0].operands()[1];
        need(!abortIn(body) && !abortIn(guard) && !has_temporal_operator(guard) &&
                 guard.type().id() == ID_bool, "unsupported nested/temporal abort");
        e = sva_always_exprt{body};
    }
    e = narrowUnsignedComparison(constantSlice(collapse(simplify_expr(normalize_property(e), ns))));
    if (guard.is_not_nil()) e = sva_disable_iff_exprt{simplify_expr(guard, ns), e};
    if (!locals.empty()) {
        exprt declarations{"#veval_sva_declarations",typet{},std::move(locals)};
        auto type = e.type();
        e = exprt{"#veval_sva_locals",type,{e,declarations}};
    }
    return e;
}
static std::map<std::string, exprt> properties(frontend::ElaboratedDesign &design) {
    std::map<std::string, exprt> out;
    auto all = ebmc_propertiest::from_transition_system(design.transitionSystem(), design.messageHandler());
    for (const auto &p : all.properties)
        out.emplace(frontend::displayName(id2string(p.identifier)), p.original_expr);
    return out;
}
static frontend::ElaborateOptions options(const J &front) {
    frontend::ElaborateOptions out;
    out.top = text(front["top"]);
    out.systemVerilog = front["system_verilog"].is_true();
    for (const auto &s : items(front["file_order"])) out.files.push_back(text(s));
    for (const auto &s : items(front["include_paths"])) out.includePaths.push_back(text(s));
    for (const auto &s : items(front["defines"])) out.defines.push_back(text(s));
    return out;
}
static std::string scopedReference(const symbol_tablet &symbols, std::string id,
                                   const std::string &boundary) {
    const auto stop = "Verilog::$root." + boundary;
    std::vector<std::string> names;
    while (id != stop) {
        const auto *symbol = symbols.lookup(id);
        need(symbol && id.rfind(stop + ".", 0) == 0, "observation scope absent: " + id);
        const auto base = id2string(symbol->base_name), suffix = "." + base;
        need(!base.empty() && id.size() > suffix.size() &&
                 id.compare(id.size() - suffix.size(), suffix.size(), suffix) == 0,
             "observation basename differs: " + id);
        bool simple = std::isalpha(static_cast<unsigned char>(base[0])) || base[0] == '_';
        for (unsigned char c : base) simple &= std::isalnum(c) || c == '_' || c == '$';
        need(base.find_first_of(" \t\r\n\\") == base.npos, "unsupported observation identifier: " + base);
        names.push_back(simple ? base : "\\" + base + " ");
        id.resize(id.size() - suffix.size());
    }
    std::string out;
    for (auto it = names.rbegin(); it != names.rend(); ++it) {
        if (!out.empty()) out += '.';
        out += *it;
    }
    return out;
}
static std::map<std::string, std::string> observationSpellings(
    const std::string &content, const Product &product, const symbol_tablet &symbols) {
    std::map<std::string, std::string> out;
    std::istringstream in(content);
    const std::string prefix = "// observation: ";
    for (std::string line; std::getline(in, line);) {
        if (line.rfind(prefix, 0) != 0) continue;
        auto row = parse(line.substr(prefix.size()));
        const bool arrayElement = text(row["schema"]) == "consflow-observation/2";
        need(arrayElement || text(row["schema"]) == "consflow-observation/1",
             "unsupported root observation schema");
        const auto instance = text(product.head["instance"]), relative = text(row["relative"]);
        const auto base = arrayElement ? text(row["base_relative"]) : relative;
        need(text(row["instance"]) == instance &&
                 text(row["reference"]) == "u_dut." + relative &&
                 text(row["symbol"]) == "Verilog::$root." + instance + "." + base,
             "root observation identity differs");
        std::string elementSuffix;
        if (arrayElement) {
            const auto *symbol = symbols.lookup(text(row["symbol"]));
            need(symbol && symbol->type.id() == ID_array &&
                     to_verilog_array_type(symbol->type).is_unpacked(),
                 "root observation is not an unpacked array");
            const auto integer = [](const J &value) {
                const auto s = text(value);
                const auto first = !s.empty() && s.front() == '-' ? 1u : 0u;
                need(value.is_number() && first < s.size() &&
                         s.find_first_not_of("0123456789", first) == s.npos,
                     "non-integral root array metadata");
                return string2integer(s);
            };
            const auto &array = to_verilog_array_type(symbol->type);
            const auto &layout = row["array"];
            const index_exprt selected{symbol_exprt{symbol->name, symbol->type},
                from_integer(integer(layout["internal_index"]), integer_typet{}), array.element_type()};
            const auto element = frontend::staticArrayElement(selected);
            need(element && element->offset == integer(layout["offset"]) &&
                     element->size == integer(layout["size"]) &&
                     layout["increasing"].is_boolean() &&
                     element->increasing == layout["increasing"].is_true() &&
                     element->declaredIndex == integer(layout["declared_index"]),
                 "root array layout/index differs from original RTL");
            const auto &type = array.element_type();
            const auto width = type.id() == ID_bool ? 1u :
                can_cast_type<bitvector_typet>(type) ? to_bitvector_type(type).get_width() : 0u;
            const auto offset = id2string(type.get(ID_C_offset));
            need(width && integer(row["width"]) == width &&
                     integer(row["offset"]) == (offset.empty() ? mp_integer(0) : string2integer(offset)) &&
                     row["signed"].is_boolean() && row["signed"].is_true() == (type.id() == ID_signedbv) &&
                     row["increasing"].is_boolean() && row["increasing"].is_true() == type.get_bool(ID_C_increasing),
                 "root array element type differs from original RTL");
            elementSuffix = "[" + integer2string(element->declaredIndex) + "]";
            need(relative == base + elementSuffix, "root array reference differs from typed element");
        }
        // Use actual elaborated basenames, not dots guessed from the flattened
        // display name. A Yosys escaped instance may contain both dots and [].
        auto spelling = scopedReference(symbols, text(row["symbol"]), text(product.head["boundary"])) + elementSuffix;
        const auto root = scopedReference(symbols, "Verilog::$root." + instance, text(product.head["boundary"]));
        need(spelling.rfind(root + ".", 0) == 0, "observation outside root instance");
        spelling = "u_dut." + spelling.substr(root.size() + 1);
        auto inserted = out.emplace(text(row["reference"]), spelling);
        need(inserted.second || inserted.first->second == spelling, "ambiguous observation spelling");
    }
    return out;
}
static std::string spellObservations(std::string body, const std::map<std::string, std::string> &names) {
    auto identifier = [](unsigned char c) { return std::isalnum(c) || c == '_' || c == '$' || c == '.'; };
    for (const auto &name : names) {
        if (name.first == name.second) continue;
        size_t pos = 0;
        while ((pos = body.find(name.first, pos)) != body.npos) {
            const auto end = pos + name.first.size();
            if ((pos == 0 || !identifier(body[pos - 1])) && (end == body.size() || !identifier(body[end]))) {
                body.replace(pos, name.first.size(), name.second);
                pos += name.second.size();
            } else pos = end;
        }
    }
    return body;
}
struct RootNames {
    std::string boundary, instance, otherBoundary, otherInstance;
    // Boundary nets read as the root port they drive (see rootPortNets),
    // after boundaryPairing; every other name keeps the scope mapping.
    std::map<irep_idt, irep_idt> renamed = {};
    irep_idt map(const irep_idt &id) const {
        if (auto found = renamed.find(id); found != renamed.end()) return found->second;
        const auto name = id2string(id);
        for (const auto &pair : {std::make_pair(instance, otherInstance),
                                std::make_pair(boundary, otherBoundary)}) {
            const auto prefix = "Verilog::$root." + pair.first + ".";
            if (name.rfind(prefix, 0) == 0)
                return "Verilog::$root." + pair.second + "." + name.substr(prefix.size());
        }
        return id;
    }
    exprt apply(exprt e) const {
        if (e.id() == ID_symbol || e.id() == ID_next_symbol)
            e.set(ID_identifier, map(e.get(ID_identifier)));
        for (auto &op : e.operands()) op = apply(std::move(op));
        return e;
    }
};
static void checkSymbols(const exprt &e, const symbol_tablet &source, const symbol_tablet &target,
                         const RootNames &names) {
    // Locals are fresh per named-property instance, not design symbols.
    // Their complete declarations and uses are alpha-compared by normalized().
    if (e.id() == ID_symbol && (e.get_bool("#veval_sva_local") ||
        e.get_bool("#veval_sva_function_local"))) return;
    if (e.id() == ID_symbol || e.id() == ID_next_symbol) {
        auto id = e.get(ID_identifier);
        const auto *a = source.lookup(id), *b = target.lookup(names.map(id));
        need(a && b && a->type == b->type && e.type() == a->type,
             "scoped symbol absent or type differs: " + id2string(id));
    }
    for (const auto &op : e.operands()) checkSymbols(op, source, target, names);
}
static bool inside(const exprt &e, const std::string &prefix) {
    if (e.id() == ID_symbol && id2string(e.get(ID_identifier)).rfind(prefix, 0) == 0) return true;
    for (const auto &op : e.operands()) if (inside(op, prefix)) return true;
    return false;
}
static bool oneBit(const typet &type) {
    return type.id() == ID_bool ||
           (type.id() == ID_unsignedbv && to_unsignedbv_type(type).get_width() == 1);
}
static exprt wireValue(exprt e) {
    // Scalar logic and unsigned [0:0] carry exactly the same one-bit wire.
    // This is only a connection check, never expression arithmetic rewriting.
    if (e.id() == ID_typecast && e.operands().size() == 1 &&
        oneBit(e.type()) && oneBit(e.operands()[0].type())) return wireValue(e.operands()[0]);
    if (e.id() == ID_symbol && oneBit(e.type())) return symbol_exprt{e.get(ID_identifier), bool_typet{}};
    return e;
}
static bool boundaryNet(const exprt &e, const std::string &top) {
    if (e.id() != ID_symbol) return false;
    const auto name = id2string(e.get(ID_identifier)), prefix = "Verilog::$root." + top + ".";
    return name.rfind(prefix, 0) == 0 && name.find('.', prefix.size()) == name.npos;
}
// A wrapper-only sampling input is a clock for observing a combinational DUT,
// not a missing DUT port. It can be paired only when neither elaborated model
// advances state or has any hardware equation involving that clock. Initialized
// ROM arrays are state variables in this frontend, but their sole transition is
// next(array) == array. A tied, gated, data-dependent or sequential clock must
// still use an actual port relation.
class WrapperSampling {
    const transition_systemt &system;
    std::string top;
    find_symbols_sett used;
    sva::SamplingCheck sampling;
  public:
    WrapperSampling(const transition_systemt &s, std::string t)
        : system(s), top(std::move(t)), sampling(s) {
        std::set<irep_idt> retained;
        std::function<void(const exprt &)> inspect = [&](const exprt &e) {
            if (e.is_true()) return;
            if (e.id() == ID_and) {
                for (const auto &op : e.operands()) inspect(op);
                return;
            }
            need(e.id() == ID_equal && e.operands().size() == 2,
                 "wrapper-only sampling requires no changing state");
            for (size_t side = 0; side != 2; ++side) {
                const auto &next = e.operands()[side], &now = e.operands()[1 - side];
                if (next.id() == ID_next_symbol && now.id() == ID_symbol &&
                    next.get(ID_identifier) == now.get(ID_identifier) && next.type() == now.type()) {
                    retained.insert(now.get(ID_identifier));
                    return;
                }
            }
            throw std::runtime_error("wrapper-only sampling requires no changing state");
        };
        inspect(s.trans_expr.trans());
        const auto prefix = "Verilog::$root." + top + ".";
        for (const auto &[id, symbol] : s.symbol_table.symbols)
            need(!symbol.is_state_var || id2string(id).rfind(prefix, 0) != 0 || retained.count(id),
                 "wrapper-only sampling has state without an identity transition: " + id2string(id));
        find_symbols(s.trans_expr, used);
    }
    irep_idt clock(const std::string &entry, const exprt &property) {
        const auto net = sampling.clock("Verilog::$root." + entry, property);
        need(!net.empty(), "wrapper sampling requires one explicit posedge event");
        const irep_idt id = "Verilog::$root." + net;
        const auto *symbol = system.symbol_table.lookup(id);
        need(symbol && symbol->is_input && !symbol->is_output && oneBit(symbol->type) &&
                 boundaryNet(symbol_exprt{id, symbol->type}, top) && !used.count(id),
             "wrapper sampling clock is not an independent one-bit boundary input");
        return id;
    }
};
// The boundary nets the two roots' connections pair up: a root port bound to
// net `a' in the source and to net `b' in the compiled wrapper pairs a with b.
// Each source net must pair with one wrapper net and no wrapper net with two
// source nets, or two different signals would be read as one; a platform tie
// (`.core_clk(clk), .csb_clk(clk)') holds only if the wrapper drives both
// ports from one net as well. Checked before any property is compared.
static void boundaryPairing(const std::map<std::string, exprt> &source, const std::map<std::string, exprt> &target,
                            const std::string &sourceTop, const std::string &targetTop) {
    std::map<irep_idt, irep_idt> forward, backward;
    for (const auto &[port, value] : target) {
        auto found = source.find(port);
        if (found == source.end() || !boundaryNet(found->second, sourceTop) || !boundaryNet(value, targetTop)) continue;
        const auto a = found->second.get(ID_identifier), b = value.get(ID_identifier);
        need(forward.emplace(a, b).first->second == b && backward.emplace(b, a).first->second == a,
             "root port connections do not pair the boundary nets one to one at " + port);
    }
}
// Is this boundary net nothing but the root port's own value? An input port
// may read only a free input of the top module; an output port drives the
// net, which must not also be a top input. A wire the boundary drives itself
// (`wire mode = 1'b0;') is neither: renaming it to the port would drop that
// driver, so such a connection is compared as written.
static bool rootNet(const symbol_tablet &table, const irep_idt &net, const std::string &instance,
                    const std::string &port) {
    const auto *symbol = table.lookup(net), *root = table.lookup("Verilog::$root." + instance + "." + port);
    if (!symbol || !root) return false;
    return root->is_input ? symbol->is_input : !symbol->is_input;
}
// A boundary net that is only its root ports' value is the net of those
// ports; it is read as the first of them, `instance.P', so that `clk' in the
// source and the wrapper's `dla_core_clk' -- or a property's `u_dut.P' and the
// product's bare `P' -- name the same root net. After boundaryPairing both
// sides choose the same port for each paired net.
static std::map<irep_idt, irep_idt> rootPortNets(const std::map<std::string, exprt> &ports, const symbol_tablet &table,
                                                 const std::string &top, const std::string &instance) {
    std::map<irep_idt, irep_idt> nets;
    for (const auto &[port, value] : ports)
        if (boundaryNet(value, top) && rootNet(table, value.get(ID_identifier), instance, port))
            nets.emplace(value.get(ID_identifier), "Verilog::$root." + instance + "." + port);
    return nets;
}
// Declared root ports with no external binding: in the elaborated model
// such an input is unconstrained, as a fresh wrapper input is.
static std::map<std::string, exprt> externalPorts(const transition_systemt &system,
                                                const lowering::InstanceEdge &edge,
                                                std::set<std::string> *unconnected = nullptr) {
    const auto prefix = "Verilog::$root." + edge.instance + ".";
    const auto &inst = system.symbol_table.lookup_ref("Verilog::$root." + edge.instance);
    const auto &module = system.symbol_table.lookup_ref(inst.value.get(ID_module));
    std::set<std::string> declared;
    for (const auto &port : to_module_type(module.type).ports()) {
        auto id = id2string(port.identifier());
        declared.insert(id.substr(id.rfind('.') + 1));
    }
    std::map<std::string, exprt> result;
    auto record = [&](exprt port, const exprt &parent) {
        if (port.id() == ID_typecast && port.operands().size() == 1 &&
            oneBit(port.type()) && oneBit(port.operands()[0].type())) {
            auto inner = port.operands()[0];
            port = std::move(inner);
        }
        if (port.id() != ID_symbol) return;
        auto id = id2string(port.get(ID_identifier));
        if (id.rfind(prefix, 0) != 0 || id.find('.', prefix.size()) != id.npos) return;
        auto name = id.substr(id.rfind('.') + 1);
        // The transport relation also contains internal equalities. Only
        // declared ports driven from/to the wrapper are connections here.
        if (!declared.count(name) || inside(parent, prefix)) return;
        auto value = wireValue(parent);
        auto inserted = result.emplace(name, value);
        need(inserted.second || inserted.first->second == value,
             "ambiguous external root binding: " + name);
    };
    std::function<void(const exprt &)> visit = [&](const exprt &e) {
        if (e.id() == ID_and) for (const auto &op : e.operands()) visit(op);
        else if (e.id() == ID_equal && e.operands().size() == 2) {
            record(e.operands()[0], e.operands()[1]);
            record(e.operands()[1], e.operands()[0]);
        }
    };
    visit(system.trans_expr.invar());
    std::string missing;
    for (const auto &name : declared) if (!result.count(name)) {
        if (unconnected) unconnected->insert(name); else missing += " " + name;
    }
    need(missing.empty(), "unconnected/unsupported external root ports in " + edge.instance + ":" + missing);
    return result;
}
static int run(int argc, char **argv) {
    std::map<std::string, std::string> args;
    for (int i = 1; i < argc; i += 2) {
        need(i + 1 < argc, "missing option value");
        auto key = std::string(argv[i]);
        need(key == "--job" || key == "--product" || key == "--out" ||
                 key == "--wrapper-sampling", "unknown option");
        need(args.emplace(key, argv[i + 1]).second, "duplicate option");
    }
    for (auto key : {"--job", "--product", "--out"}) need(!args[key].empty(), "missing option");
    const bool wrapperSampling = args.count("--wrapper-sampling");
    need(!wrapperSampling || args.at("--wrapper-sampling") == "check", "invalid sampling mode");
    Files files;
    auto job = files.json(args["--job"]);
    Product product(args["--product"], files);
    auto cfg = files.json(text(job["provenance"]["effective_config"]["path"]));
    const auto sourceBoundary = SourcePaths(cfg,job,product.head).boundary;
    auto input = options(cfg["frontend"]);
    const auto targetTop = text(product.head["wrapper"]);
    need(input.top == text(product.head["boundary"]) && targetTop == text(job["target"]["top"]),
         "typed readback boundary or compiled wrapper differs from Job");
    need(text(product.head["instance"]) == text(job["target"]["instance"]), "root instance differs");
    std::cerr << "Read original root: " << input.top << '\n';
    auto source = frontend::ElaboratedDesign::elaborate(input);
    auto sourceProps = properties(source);
    auto actualInput = input;
    actualInput.top = targetTop;
    // Read only assertion expressions here. Assumptions are checked separately
    // by qualification and are never evidence for syntactic correspondence.
    // Do not inject source includes/macros to make a generated file compile.
    // Targets requiring a backend $unit-constant bridge stay unsupported.
    std::set<std::string> skipped;
    auto productText = files.read(product.path);
    const auto spellings = observationSpellings(productText, product, source.transitionSystem().symbol_table);
    for (auto it = product.propertyRanges.rbegin(); it != product.propertyRanges.rend(); ++it) {
        bool unit = it->assertion && text(product.targets[it->label]["sentence"]).find("$unit::") != std::string::npos;
        if (unit) skipped.insert(it->label);
        if (!it->assertion || unit) productText.erase(it->begin, it->end - it->begin);
        else productText.replace(it->begin, it->end - it->begin,
                                 spellObservations(productText.substr(it->begin, it->end - it->begin), spellings));
    }
    auto readbackPath = fs::absolute(args["--out"]).parent_path() /
                        (fs::path(args["--out"]).filename().string() + ".product.sv");
    std::ofstream readback(readbackPath);
    need(bool(readback), "cannot create readback product");
    readback << productText;
    readback.close();
    size_t replaced = 0;
    for (auto &path : actualInput.files)
        if (fs::canonical(path) == fs::canonical(sourceBoundary)) {
            path = readbackPath.string();
            ++replaced;
        }
    need(replaced == 1, "source boundary absent or ambiguous");
    std::cerr << "Read compiled root product: " << product.path << '\n';
    auto target = frontend::ElaboratedDesign::elaborate(actualInput);
    auto targetProps = properties(target);
    const auto &src = source.transitionSystem(), &dst = target.transitionSystem();
    auto srcEdges = lowering::connectionMap(src), dstEdges = lowering::connectionMap(dst);
    const lowering::InstanceEdge *aRoot = nullptr, *bRoot = nullptr;
    for (const auto &e : srcEdges)
        if (e.instance == text(product.head["instance"])) aRoot = &e;
    for (const auto &e : dstEdges)
        if (e.instance == targetTop + ".u_dut") bRoot = &e;
    need(aRoot && bRoot && aRoot->module == bRoot->module && aRoot->parameters == bRoot->parameters,
         "root module or elaborated parameters differ");
    need(lowering::elaborationMismatch(src, *aRoot, dst, bRoot->instance).empty(),
         "root instance signal types differ");
    // Names are changed only between these two concrete wrapper/root scopes.
    // Module identity, parameters, types and every external port are checked
    // before any property can use the renaming.
    RootNames forward{input.top, aRoot->instance, targetTop, bRoot->instance};
    RootNames backward{targetTop, bRoot->instance, input.top, aRoot->instance};
    // The product's own sentences, with its boundary nets read as root ports.
    RootNames local{targetTop, bRoot->instance, targetTop, bRoot->instance};
    std::set<std::string> open, targetOpen;
    auto sourcePorts = externalPorts(src, *aRoot, &open), targetPorts = externalPorts(dst, *bRoot, &targetOpen);
    // Unconnected on both sides: free in both models, nothing to pair.
    for (const auto &name : targetOpen) {
        need(open.count(name), "root port " + name + " is unconnected in the product but connected in the source");
        std::cerr << "Root port " << name << " is unconnected in both source and product\n";
        open.erase(name);
    }
    // A port the source leaves unconnected is free there. The product may
    // bind it only to a wrapper net of its own that is equally free: an
    // input of the wrapper for an input port, serving no other root port. A
    // wrapper wire tied to a value (`wire test_mode = 1'b0;') is not.
    std::map<irep_idt, size_t> uses;
    for (const auto &binding : targetPorts) if (binding.second.id() == ID_symbol) ++uses[binding.second.get(ID_identifier)];
    for (const auto &name : open) {
        const auto found = targetPorts.find(name);
        need(found != targetPorts.end() && boundaryNet(found->second, targetTop) &&
                 uses[found->second.get(ID_identifier)] == 1 &&
                 rootNet(dst.symbol_table, found->second.get(ID_identifier), bRoot->instance, name),
             "root port " + name + " is unconnected in the source but not the product's own free net");
        std::cerr << "Source leaves root port " << name << " unconnected; checked as the product's own net\n";
    }
    boundaryPairing(sourcePorts, targetPorts, input.top, targetTop);
    for (const auto &[net, port] : rootPortNets(sourcePorts, src.symbol_table, input.top, aRoot->instance))
        forward.renamed.emplace(net, forward.map(port));
    for (const auto &[net, port] : rootPortNets(targetPorts, dst.symbol_table, targetTop, bRoot->instance)) {
        backward.renamed.emplace(net, backward.map(port)); local.renamed.emplace(net, port);
    }
    for (const auto &binding : targetPorts) {
        if (open.count(binding.first)) continue;  // checked above
        auto found = sourcePorts.find(binding.first);
        need(found != sourcePorts.end() && forward.apply(found->second) == local.apply(binding.second),
             "root port connection differs: " + binding.first + "\nsource: " +
                 (found == sourcePorts.end() ? "missing" : found->second.pretty()) +
                 "\ntarget: " + binding.second.pretty());
    }
    need(sourcePorts.size() + open.size() == targetPorts.size(), "root port set differs");
    namespacet srcNS(src.symbol_table), dstNS(dst.symbol_table);
    std::unique_ptr<WrapperSampling> sourceSampling, targetSampling;
    if (wrapperSampling) {
        sourceSampling = std::make_unique<WrapperSampling>(src, input.top);
        targetSampling = std::make_unique<WrapperSampling>(dst, targetTop);
    }
    Database db(args["--out"], true);
    db.exec("CREATE TABLE root_readback(entry TEXT,label TEXT,checked INTEGER,reason TEXT,"
            "sentence TEXT,source_ast TEXT,target_ast TEXT,PRIMARY KEY(entry,label))");
    db.begin();
    for (const auto &row : members(product.targets)) {
        auto entry = text(row.second["source_entry"]), label = row.first;
        bool checked = false;
        std::string why, aText, bText;
        try {
            need(!skipped.count(label), "compilation-unit target requires backend constant evidence");
            need(entry.rfind(input.top + ".", 0) == 0, "source entry outside boundary");
            auto a = sourceProps.find(entry), b = targetProps.find(targetTop + "." + label);
            need(a != sourceProps.end() && b != targetProps.end(), "exact property identifier absent");
            auto toTarget = forward, toSource = backward;
            if (wrapperSampling) {
                const auto aClock = sourceSampling->clock(entry, a->second);
                const auto bClock = targetSampling->clock(targetTop + "." + label, b->second);
                toTarget.renamed.emplace(aClock, bClock);
                toSource.renamed.emplace(bClock, aClock);
            }
            checkSymbols(a->second, src.symbol_table, dst.symbol_table, toTarget);
            checkSymbols(b->second, dst.symbol_table, src.symbol_table, toSource);
            auto left = toTarget.apply(normalized(a->second, srcNS)), right = local.apply(normalized(b->second, dstNS));
            aText = left.pretty(); bText = right.pretty();
            need(left == right, "normalized typed source and product differ");
            checked = true;
        } catch (const std::exception &e) { why = e.what(); }
        db.exec("INSERT INTO root_readback VALUES(?,?,?,?,?,?,?)",
                {str(entry), str(label), num(checked ? 1 : 0), str(why), row.second["sentence"],
                 str(aText), str(bText)});
        std::cout << entry << ": " << (checked ? "matched" : why) << '\n';
    }
    db.meta("complete", "1");
    db.commit();
    return 0;
}
} // namespace veval::result_validation
int main(int argc, char **argv) {
    try { return veval::result_validation::run(argc, argv); }
    catch (const std::exception &e) { std::cerr << "root readback: " << e.what() << '\n'; return 2; }
}
