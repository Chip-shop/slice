// Compare original and compiled root properties through the existing SV frontend.
// This program only elaborates and normalizes expressions; it never solves RTL.
#include "Database.h"
#include "Product.h"
#include "automaton/BuechiMonitor.h"
#include "frontend/ElaboratedDesign.h"
#include "transport/ConnectionMap.h"
#include <ebmc/ebmc_properties.h>
#include <temporal-logic/normalize_property.h>
#include <verilog/sva_expr.h>
#include <verilog/verilog_types.h>
#include <util/simplify_expr.h>
#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/bitvector_expr.h>
#include <util/std_expr.h>
#include <iostream>
#include <fstream>
#include <set>
#include <functional>

namespace veval::qualify {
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
    need(automaton::xzConstruct(original).empty(), "X/Z-sensitive source or product");
    exprt e = original;
    need(e.id() != ID_sva_assume, "target/source is not an assertion");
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
static void checkSymbols(const exprt &e, const symbol_tablet &source, const symbol_tablet &target) {
    if (e.id() == ID_symbol || e.id() == ID_next_symbol) {
        auto id = e.get(ID_identifier);
        const auto *a = source.lookup(id), *b = target.lookup(id);
        need(a && b && a->type == b->type && e.type() == a->type,
             "scoped symbol absent or type differs: " + id2string(id));
    }
    for (const auto &op : e.operands()) checkSymbols(op, source, target);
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
static std::map<std::string, exprt> externalPorts(const transition_systemt &system,
                                                const transport::InstanceEdge &edge) {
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
    for (const auto &name : declared) if (!result.count(name)) missing += " " + name;
    need(missing.empty(), "unconnected/unsupported external root ports in " + edge.instance + ":" + missing);
    return result;
}
static int run(int argc, char **argv) {
    std::map<std::string, std::string> args;
    for (int i = 1; i < argc; i += 2) {
        need(i + 1 < argc, "missing option value");
        auto key = std::string(argv[i]);
        need(key == "--job" || key == "--product" || key == "--out", "unknown option");
        need(args.emplace(key, argv[i + 1]).second, "duplicate option");
    }
    for (auto key : {"--job", "--product", "--out"}) need(!args[key].empty(), "missing option");
    Files files;
    auto job = files.json(args["--job"]);
    Product product(args["--product"], files);
    auto cfg = files.json(text(job["provenance"]["effective_config"]["path"]));
    auto input = options(cfg["frontend"]);
    need(input.top == text(product.head["boundary"]) &&
             input.top == text(product.head["wrapper"]) && input.top == text(job["target"]["top"]),
         "typed readback requires the original root wrapper scope");
    need(text(product.head["instance"]) == text(job["target"]["instance"]), "root instance differs");
    std::cerr << "Read original root: " << input.top << '\n';
    auto source = frontend::ElaboratedDesign::elaborate(input);
    auto sourceProps = properties(source);
    auto actualInput = input;
    // Read only assertion expressions here. Assumptions are checked separately
    // by qualification and are never evidence for syntactic correspondence.
    // Do not inject source includes/macros to make a generated file compile.
    // Targets requiring a backend $unit-constant bridge stay unsupported.
    std::set<std::string> skipped;
    auto productText = files.read(product.path);
    for (auto it = product.propertyRanges.rbegin(); it != product.propertyRanges.rend(); ++it) {
        bool unit = it->assertion && text(product.targets[it->label]["sentence"]).find("$unit::") != std::string::npos;
        if (unit) skipped.insert(it->label);
        if (!it->assertion || unit) productText.erase(it->begin, it->end - it->begin);
    }
    auto readbackPath = fs::absolute(args["--out"]).parent_path() /
                        (fs::path(args["--out"]).filename().string() + ".product.sv");
    std::ofstream readback(readbackPath);
    need(bool(readback), "cannot create readback product");
    readback << productText;
    readback.close();
    size_t replaced = 0;
    for (auto &path : actualInput.files)
        if (fs::canonical(path) == fs::canonical(text(product.head["boundary_spec"]))) {
            path = readbackPath.string();
            ++replaced;
        }
    need(replaced == 1, "source boundary absent or ambiguous");
    std::cerr << "Read compiled root product: " << product.path << '\n';
    auto target = frontend::ElaboratedDesign::elaborate(actualInput);
    auto targetProps = properties(target);
    const auto &src = source.transitionSystem(), &dst = target.transitionSystem();
    auto srcEdges = transport::connectionMap(src), dstEdges = transport::connectionMap(dst);
    const transport::InstanceEdge *aRoot = nullptr, *bRoot = nullptr;
    for (const auto &e : srcEdges)
        if (e.instance == text(product.head["instance"])) aRoot = &e;
    for (const auto &e : dstEdges)
        if (e.instance == input.top + ".u_dut") bRoot = &e;
    need(aRoot && bRoot && aRoot->module == bRoot->module && aRoot->parameters == bRoot->parameters,
         "root module or elaborated parameters differ");
    need(transport::elaborationMismatch(src, *aRoot, dst, bRoot->instance).empty(),
         "root instance signal types differ");
    auto sourcePorts = externalPorts(src, *aRoot), targetPorts = externalPorts(dst, *bRoot);
    for (const auto &binding : targetPorts) {
        auto found = sourcePorts.find(binding.first);
        need(found != sourcePorts.end() && found->second == binding.second,
             "root port connection differs: " + binding.first + "\nsource: " +
                 (found == sourcePorts.end() ? "missing" : found->second.pretty()) +
                 "\ntarget: " + binding.second.pretty());
    }
    need(sourcePorts.size() == targetPorts.size(), "root port set differs");
    namespacet srcNS(src.symbol_table), dstNS(dst.symbol_table);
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
            auto a = sourceProps.find(entry), b = targetProps.find(input.top + "." + label);
            need(a != sourceProps.end() && b != targetProps.end(), "exact property identifier absent");
            checkSymbols(a->second, src.symbol_table, dst.symbol_table);
            checkSymbols(b->second, src.symbol_table, dst.symbol_table);
            auto left = normalized(a->second, srcNS), right = normalized(b->second, dstNS);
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
} // namespace veval::qualify
int main(int argc, char **argv) {
    try { return veval::qualify::run(argc, argv); }
    catch (const std::exception &e) { std::cerr << "root readback: " << e.what() << '\n'; return 2; }
}
