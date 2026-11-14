#include "ProvenAssumptions.h"
#include "frontend/ElaboratedDesign.h"
#include "core/connectivity/ConnectionMap.h"
#include "util/Sha256.h"
#include <ebmc/transition_system.h>
#include <verilog/verilog_types.h>
#include <util/expr_util.h>
#include <cctype>
#include <cstring>
#include <set>
#include <functional>
#include <sstream>
#include <regex>

namespace veval::workflow {
namespace {
std::string leaf(const std::string &s) { return s.substr(s.rfind('.') + 1); }
std::set<std::string> ports(const transition_systemt &system, const std::string &instance) {
    const auto &inst = system.symbol_table.lookup_ref("Verilog::$root." + instance);
    const auto &module = system.symbol_table.lookup_ref(inst.value.get(ID_module));
    std::set<std::string> result;
    for (const auto &p : to_module_type(module.type).ports()) result.insert(leaf(id2string(p.identifier())));
    return result;
}
bool identifierChar(char c) { return std::isalnum(static_cast<unsigned char>(c)) || c == '_' || c == '$'; }
const std::set<std::string> keywords{
    "always", "s_always", "eventually", "s_eventually", "nexttime", "s_nexttime", "implies",
    "iff", "and", "or", "not", "until", "until_with", "s_until", "s_until_with", "throughout",
    "within", "intersect", "first_match", "strong", "weak", "disable", "accept_on", "reject_on",
    "sync_accept_on", "sync_reject_on", "posedge", "negedge"};
// `true' and `false' are not reserved words: a port may carry either name.
bool booleanWord(const std::string &name) { return name == "true" || name == "false"; }
// The printer numbers every select from bit 0, which matches a product port
// (always declared [W-1:0]) but not an internal object read as u_dut.<name>,
// whose declared range is kept: `[8:1]' or `[0:7]' would move every bit.
bool zeroBased(const typet &type) {
    const auto offset = id2string(type.get(ID_C_offset));
    return (offset.empty() || offset == "0") && !type.get_bool(ID_C_increasing);
}
}
int reuseFrontend(int argc, char **argv) {
    require(argc == 4, "internal reuse frontend requires request and output");
    const auto request = jsonFile(argv[2]);
    frontend::ElaborateOptions options;
    options.files = strings(request["sources"]); options.top = text(request["top"]);
    auto design = frontend::ElaboratedDesign::elaborate(options);
    J result = object({{"top", str(options.top)}, {"edges", object()}, {"validated", boolean(true)}});
    if (text(request["action"]) != "validate") {
        const auto &system = design.transitionSystem();
        const auto edges = lowering::connectionMap(system);
        std::map<std::string, std::set<std::string>> declared;
        const auto rootInstance = frontend::displayName(design.topInstance());
        declared[rootInstance] = ports(system, rootInstance);
        for (const auto &edge : edges) declared[edge.instance] = ports(system, edge.instance);
        // Resolve parent-local wire aliases to exposed ports. This is stricter
        // than lowering::signalAliases: no casts, slices, aggregates or state
        // equations are traversed, only same-type symbol equalities in invar.
        std::map<irep_idt, irep_idt> representatives;
        auto find = [&](irep_idt id) {
            auto current = id;
            while (representatives.count(current) && representatives.at(current) != current)
                current = representatives.at(current);
            while (representatives.count(id) && representatives.at(id) != current) {
                auto next = representatives.at(id); representatives[id] = current; id = next;
            }
            return current;
        };
        std::function<void(const exprt &)> aliases = [&](const exprt &e) {
            if (e.id() == ID_and) { for (const auto &op : e.operands()) aliases(op); return; }
            if (e.id() != ID_equal || e.operands().size() != 2) return;
            const auto &a = e.operands()[0], &b = e.operands()[1];
            if (a.id() != ID_symbol || b.id() != ID_symbol || a.type() != b.type()) return;
            auto ra = find(a.get(ID_identifier)), rb = find(b.get(ID_identifier));
            if (id2string(rb) < id2string(ra)) std::swap(ra, rb);
            representatives[rb] = ra; representatives.emplace(ra, ra);
        };
        aliases(system.trans_expr.invar());
        std::map<std::pair<std::string, irep_idt>, std::string> exposed;
        for (const auto &instance : declared) for (const auto &port : instance.second)
            exposed.emplace(std::make_pair(instance.first, find("Verilog::$root." + instance.first + "." + port)), port);
        for (const auto &edge : edges) {
            // Generate scopes are not modules. Match GraphExport's nearest
            // actual-instance ancestry without dropping any part of J's path.
            auto at = edge.instance.rfind('.'); std::string parent;
            while (at != std::string::npos) {
                auto candidate = edge.instance.substr(0, at);
                if (declared.count(candidate)) { parent = candidate; break; }
                at = candidate.rfind('.');
            }
            if (parent.empty()) continue;
            J bindings = object();
            const auto &inst = system.symbol_table.lookup_ref("Verilog::$root." + edge.instance);
            const auto &module = system.symbol_table.lookup_ref(inst.value.get(ID_module));
            std::map<std::string, irep_idt> directions;
            for (const auto &port : to_module_type(module.type).ports()) directions[leaf(id2string(port.identifier()))] = port.direction();
            for (const auto &name : declared.at(edge.instance))
                put(bindings, name, object({{"usable", boolean(false)}, {"reason", str("binding-not-a-rename: missing binding for " + name)}}));
            std::set<std::string> bound;
            for (const auto &b : edge.bindings) {
                const auto name = leaf(id2string(b.port.get_identifier()));
                if (!declared.at(edge.instance).count(name)) continue;
                // Internal output equations are also present in invar().
                // Select the declared port's instantiation direction only.
                if ((directions.at(name) == ID_output) != b.isOutput || directions.at(name) == ID_inout) continue;
                const auto expression = frontend::displayName(b.parentExpr.pretty());
                std::string mapped, why; J alias;
                bool ok = b.kind == lowering::BindingKind::Whole && b.parentExpr.id() == ID_symbol && b.port.type() == b.parentExpr.type();
                if (ok) {
                    const auto symbol = frontend::displayName(id2string(to_symbol_expr(b.parentExpr).get_identifier()));
                    ok = symbol.rfind(parent + ".", 0) == 0;
                    if (ok) {
                        mapped = symbol.substr(parent.size() + 1);
                        // Products instantiate the concrete design as u_dut;
                        // public ports are also exposed by the wrapper.
                        if (!declared.at(parent).count(mapped)) {
                            const auto publicName = exposed.find({parent, find(b.parentExpr.get(ID_identifier))});
                            if (publicName == exposed.end()) {
                                mapped = "u_dut." + mapped;
                                ok = zeroBased(b.parentExpr.type());
                                if (!ok) why = "binding-range-not-zero-based: " + name + " <- " + expression;
                            } else {
                                alias = object({{"from", str(symbol)}, {"to", str(parent + "." + publicName->second)},
                                    {"rule", str("same-type bare-symbol equalities in original invar")}});
                                mapped = publicName->second;
                            }
                        }
                    }
                }
                if (!bound.insert(name).second) ok = false;
                put(bindings, name, object({{"usable", boolean(ok)}, {"parent", str(mapped)},
                    {"kind", str(lowering::toString(b.kind))}, {"parent_expression", str(expression)},
                    {"parent_alias", alias},
                    {"child_type", str(b.port.type().pretty())}, {"parent_type", str(b.parentExpr.type().pretty())},
                    {"reason", str(ok ? "" : !why.empty() ? why : "binding-not-a-rename: " + name + " <- " + expression)}}));
            }
            put(result.make_object()["edges"], edge.instance, object({{"instance", str(edge.instance)},
                {"parent", str(parent)}, {"module", str(edge.module)}, {"bindings", bindings}}));
        }
    }
    save(argv[3], result); return 0;
}
std::string renameGuarantee(const std::string &sentence, const J &edge) {
    require(text(edge["path"], "binding-b2") == "binding-b2", "symeval-path-not-ported");
    std::string output;
    for (size_t i = 0; i < sentence.size();) {
        const auto start = i;
        const char c = sentence[i];
        // A member token can share the name of an unrelated child port. Do
        // not rewrite p.a into parent_p.parent_a; S1b admits bare port names.
        require(c != '.' && !(c == ':' && i + 1 < sentence.size() && sentence[i + 1] == ':'),
                "names-internal-signal: qualified/member expression is not a bare port");
        // Sized/unsized SV literals are atomic, including hexadecimal letters.
        if (std::isdigit(static_cast<unsigned char>(c)) || c == '\'') {
            ++i;
            while (i < sentence.size()) {
                if (sentence[i] == '\'') {
                    // A based literal may put spaces between its base and its
                    // digits (`8'h ab'); those digits are still the literal's,
                    // never a name to rename.
                    ++i;
                    if (i < sentence.size() && (sentence[i] == 's' || sentence[i] == 'S')) ++i;
                    if (i < sentence.size() && std::strchr("bBoOdDhH", sentence[i]) && sentence[i] != '\0') {
                        ++i;
                        while (i < sentence.size() && std::isspace(static_cast<unsigned char>(sentence[i]))) ++i;
                    }
                } else if (identifierChar(sentence[i]) || sentence[i] == '?') ++i;
                else break;
            }
            output += sentence.substr(start, i - start); continue;
        }
        if (std::isalpha(static_cast<unsigned char>(c)) || c == '_' || c == '$' || c == '\\') {
            ++i;
            if (c == '\\') while (i < sentence.size() && !std::isspace(static_cast<unsigned char>(sentence[i]))) ++i;
            else while (i < sentence.size() && identifierChar(sentence[i])) ++i;
            auto name = sentence.substr(start, i - start);
            if (keywords.count(name) || (booleanWord(name) && edge["bindings"][name].is_null())) {
                output += name; continue;
            }
            if (name[0] == '$') {
                auto after = i;
                while (after < sentence.size() && std::isspace(static_cast<unsigned char>(sentence[after]))) ++after;
                require(after < sentence.size() && sentence[after] == '(', "names-internal-signal: " + name);
                output += name; continue;
            }
            const auto &binding = edge["bindings"][name];
            require(!binding.is_null(), "names-internal-signal: " + name);
            require(binding["usable"].is_true(), text(binding["reason"], "binding-not-a-rename: " + name));
            output += text(binding["parent"]);
        } else { output += c; ++i; }
    }
    return output;
}
fs::path productPath(const J &job) {
    for (const auto &input : items(job["inputs"])) if (text(input["role"]) == "product") return text(input["path"]);
    throw std::runtime_error("Job has no product");
}
J buildGuarantee(const J &result, const fs::path &resultPath, const J &sourceJob,
                 const J &targetJob, const fs::path &targetJobPath,
                 const Product &product, const J &edge, const J &supportTier) {
    require(!hasGuarantee(result), "one-hop: support itself uses a lifted-guarantee");
    require(equal(designIdentities(sourceJob), designIdentities(targetJob)), "source-target-design-inputs-differ");
    require(text(result["verdict"]) == "proved" &&
        std::set<std::string>{"temporal-induction", "pdr", "k-induction", "bdd"}.count(text(result["evidence"]["method_token"])),
        "support-not-unbounded-proof");
    const auto &src = sourceJob["setup"], &dst = targetJob["setup"];
    require(text(src["clock_model"]) == "single-declared-clock" && text(dst["clock_model"]) == "single-declared-clock", "clock-model-mismatch");
    const auto mappedClock = renameGuarantee(text(src["clock"]), edge);
    require(mappedClock == text(dst["clock"]) && equal(src["clock_edge"], dst["clock_edge"]), "clock-mismatch");
    require(equal(dst["reset"], product.reset), "target-reset-job-product-mismatch");
    for (auto key : {"kind", "source_entry", "initial_state", "text"})
        require(equal(src["reset"][key], dst["reset"][key]), std::string("reset-mismatch: ") + key);
    require(text(dst["reset"]["initial_state"]) == "unconstrained" ||
        text(dst["reset"]["initial_state"]) == "reset-asserted-at-0", "unsupported-initial-state");
    require(premiseIdentities(result["premises"]) == premiseIdentities(result["product"]["verified_premises"]), "source-compiled-premises-mismatch");
    J contextRows = list();
    for (const auto &premise : items(result["premises"])) {
        const auto kind = text(premise["kind"]);
        bool match = false; std::string mapped, matched;
        if (kind == "transported-assume" || kind == "design-binding") {
            mapped = renameGuarantee(text(premise["text"]), edge);
            const auto clock = renameGuarantee(text(premise["clock"]), edge);
            for (const auto &p : items(targetJob["premises"]))
                if (text(p["kind"]) == kind && text(p["text"]) == mapped &&
                    text(p["clock"]) == clock && equal(p["clock_edge"], premise["clock_edge"])) {
                    match = true; matched = text(p["label"]); break;
                }
        } else if (kind == "derived") {
            mapped = text(premise["text"]);
            for (const auto &p : items(product.derived)) if (equal(p, premise["text"])) match = true;
        } else throw std::runtime_error("unsupported-premise-kind: " + kind);
        require(match, "context-premise-unavailable: " + kind + " " + text(premise["label"]) + " " + mapped);
        append(contextRows, object({{"premise", premise["source_entry"]}, {"label", premise["label"]},
            {"kind", premise["kind"]}, {"child_text", premise["text"]}, {"expected_at_target", str(mapped)},
            {"matched_label", matched.empty() ? J() : str(matched)}, {"available_at_target", boolean(true)}}));
    }
    J pairs = object();
    for (const auto &binding : members(edge["bindings"]))
        if (binding.second["usable"].is_true()) put(pairs, binding.first, binding.second["parent"]);
    J context = object({{"ok", boolean(true)}, {"reasons", list()}, {"path", str("binding-b2")},
        {"target_job", str(targetJobPath.string())}, {"premises", contextRows},
        {"clock", object({{"child", src}, {"parent", dst}, {"mapped_child_clock", str(mappedClock)}, {"ok", boolean(true)}})},
        {"reset", object({{"child", src["reset"]}, {"parent", dst["reset"]}, {"ok", boolean(true)}})},
        {"native", object({{"source_target", result["target"]}, {"source_setup", src},
            {"design_inputs", designIdentities(sourceJob)},
            {"source_premises", result["premises"]}, {"source_result_sha256", str(sha256(readText(resultPath)))},
            {"target_target", targetJob["target"]}, {"target_setup", dst}, {"target_premises", targetJob["premises"]}})}});
    const auto &target = result["target"];
    J record = object({{"arm_id", str("check")},
        {"from", object({{"entry", target["source_entry"]}, {"instance", target["instance"]},
            {"label", target["label"]}, {"sentence", target["sentence"]}})},
        {"to", object({{"instance", targetJob["target"]["instance"]}, {"module", targetJob["target"]["module"]},
            {"top", product.head["wrapper"]}, {"clock", dst["clock"]}, {"clock_edge", dst["clock_edge"]},
            {"sentence", str(renameGuarantee(text(target["sentence"]), edge))}})},
        {"mapping", object({{"kind", str("binding-b2")}, {"source", str("original-top typed connectionMap")},
            {"pairs", pairs}, {"typed_edge", edge},
            {"direction", str("a whole-port binding: the child's port IS the parent's signal, so the rename is an equality the design states")}})},
        {"support", list({object({{"proof_id", str("proof:" + text(result["identity"]["attempt_id"]))},
            {"attempt", result["identity"]["attempt_id"]}, {"method", result["evidence"]["method_token"]},
            {"tier", supportTier}, {"result_ref", str(resultPath.string())}, {"job_ref", result["request"]["path"]}})})},
        {"context_checks", context}});
    put(record, "label", str("g_" + leaf(text(target["instance"])) + "_" + text(target["label"])));
    put(record, "id", str(guaranteeId(record))); return record;
}
std::string guaranteeBlock(const J &record, const std::string &label) {
    const auto &support = guaranteeSupport(record);
    return "\n  // Tier-1 -- LIFTED GUARANTEE, proved at a child and carried here.\n  // from: " + text(record["from"]["entry"]) +
        "\n  // route: lifted(" + text(record["mapping"]["kind"]) + ", " + text(record["from"]["instance"]) + " -> " + text(record["to"]["instance"]) +
        ")\n  // arrival: full\n  // guarantee: " + text(record["id"]) + "\n  // proof: proved (" + text(support["method"]) + "; attempt " + text(support["attempt"]) +
        ")\n  " + label + ": assume property (@(" + text(record["to"]["clock_edge"]) + " " + text(record["to"]["clock"]) + ")\n      " + text(record["to"]["sentence"]) + ");\n";
}
std::string guaranteeVariant(const std::string &original, const std::vector<J> &records) {
    require(!records.empty(), "empty guarantee variant");
    std::istringstream input(original); std::string row, output, module; bool inserted = false;
    const std::regex start(R"(^\s*module\s+(\w+)\s*\()"); std::smatch m;
    while (std::getline(input, row)) {
        if (std::regex_search(row, m, start)) module = m[1];
        if (trim(row) == "endmodule" && module == text(records.front()["to"]["top"])) {
            require(!inserted, "duplicate target wrapper");
            for (const auto &record : records) output += guaranteeBlock(record, text(record["label"]));
            inserted = true;
        }
        output += row + "\n";
    }
    require(inserted, "target wrapper endmodule unavailable");
    if (!original.empty() && original.back() != '\n') output.pop_back();
    return output;
}
}
