#include "Product.h"
#include <algorithm>
#include <regex>
#include <set>
#include <sstream>

namespace veval::qualify {
static void need(bool ok, const std::string &why) {
    if (!ok)
        throw std::runtime_error("field certificate: " + why);
}
static const J &at(const J &tree, const std::string &path) {
    need(path.rfind("root", 0) == 0, "bad AP path");
    const J *node = &tree;
    std::istringstream in(path.substr(4));
    for (std::string part; std::getline(in, part, '/');) {
        if (part.empty())
            continue;
        size_t used = 0, i = std::stoul(part, &used);
        need(used == part.size() && i < items((*node)["sub"]).size(), "AP path out of bounds");
        node = &*std::next(items((*node)["sub"]).begin(), i);
    }
    return *node;
}
static bool temporal(const J &tree) {
    auto id = text(tree["id"]);
    if (id.rfind("sva_", 0) == 0 || id.rfind("LTL_", 0) == 0)
        return true;
    for (auto &v : items(tree["sub"]))
        if (temporal(v))
            return true;
    return false;
}
static void occurrences(const J &tree, J &out, const std::string &path = "root") {
    if (!temporal(tree) && text(tree["namedSub"]["type"]["id"]) == "bool") {
        append(out, str(path));
        return;
    }
    size_t i = 0;
    for (auto &v : items(tree["sub"])) {
        if (text(v["namedSub"]["type"]["id"]) != "integer")
            occurrences(v, out, path + "/" + std::to_string(i));
        ++i;
    }
}
static J collapse(J tree, size_t &count) {
    if (tree["sub"].is_array()) {
        J children = list();
        for (auto &v : items(tree["sub"]))
            append(children, collapse(v, count));
        put(tree, "sub", children);
    }
    while (text(tree["id"]) == "sva_always" && items(tree["sub"]).size() == 1 &&
           text(items(tree["sub"]).begin()->operator[]("id")) == "sva_always") {
        J child = *items(tree["sub"]).begin();
        tree = std::move(child);
        ++count;
    }
    return tree;
}
static void query(const J &r, const std::string &verdict, Files &files) {
    need(text(r["encoder"]) == "smt2_convt" && text(r["status"]) == verdict &&
             text(r["exit"]) == "0",
         "wrong query verdict/encoder");
    need(files.read(text(r["smt2"])).find("(check-sat)") != std::string::npos,
         "query has no check-sat");
    auto ws = words(files.read(text(r["answer"])));
    need(!ws.empty() && ws.front() == verdict, "saved solver answer disagrees");
}
static std::string stripComments(std::string s) {
    s = std::regex_replace(s, std::regex(R"(/\*[\s\S]*?\*/|//[^\n]*)"), " ");
    return s;
}
static std::string signal(const J &t) {
    if (text(t["id"]) != "symbol")
        return {};
    auto s = named(t, "identifier");
    if (s.rfind("Verilog::$root.", 0) == 0)
        s.erase(0, std::string("Verilog::$root.").size());
    return s;
}
static size_t bitWidth(const J &tree) {
    auto &t = tree["namedSub"]["type"];
    if (text(t["id"]) == "bool")
        return 1;
    if (text(t["id"]) == "signedbv" || text(t["id"]) == "unsignedbv")
        return std::stoul(named(t, "width"));
    return 0;
}
bool validateField(const J &r, const fs::path &log, Files &files, Budget &budget, J &adopted,
                   std::string &why) {
    try {
        budget.check();
        need(text(r["schema"]) == "consflow-symeval/3" && text(r["status"]) == "full" &&
                 text(r["obligation"]["status"]) == "proved",
             "incomplete field relation");
        const auto &f = r["field"], &sample = f["sampling"];
        need(f["relation_complete"].is_true() && f["candidate_layout_is_assumed"].is_false() &&
                 equal(f["conditions"], list()),
             "conditional or incomplete relation");
        need(equal(f["original_source_entry"], r["source_property"]) &&
                 text(f["reverse_function"]) == "not authorized",
             "wrong source/reverse authorization");
        for (auto name : {"source_role", "target_role"})
            need(text(f[name]) == "assert" || text(f[name]) == "assume", "missing field role");
        parse(text(f["original_source_typed_ir"]));
        parse(text(f["candidate_original_typed_ir"]));
        need(text(f["emission_rule"]) == "implicit sampling G is supplied by concurrent assertion; "
                                         "explicit source G is retained at abort head",
             "unknown emission rule");
        J source = parse(text(f["source_typed_ir"])), target = parse(text(f["target_typed_ir"]));
        size_t count = 0;
        J normalized = collapse(parse(text(f["raw_source_typed_ir"])), count);
        need(equal(normalized, source) &&
                 text(f["source_adjacent_G_collapses"]) == std::to_string(count),
             "invalid source normalization");
        need(equal(r["target_text"], f["printed_body"]), "printed body differs");
        J manifest = files.json(log / "symeval-products.json");
        need(text(manifest["schema"]) == "consflow-symeval-products/1" &&
                 fs::weakly_canonical(text(manifest["records_file"])) ==
                     fs::weakly_canonical(log / "symeval.json"),
             "product manifest names another run");
        auto identity = files.json(text(f["frontend_identity_ref"]));
        need(equal(identity["inputs"], f["frontend_inputs"]) &&
                 equal(identity["configuration"], f["frontend_configuration"]),
             "frontend configurations disagree");
        const auto &config = identity["configuration"];
        need(fs::weakly_canonical(text(manifest["effective_config_file"])) ==
                 fs::weakly_canonical(log / "effective_config.json"),
             "effective configuration from another run");
        auto effective = files.json(text(manifest["effective_config_file"]));
        need(text(effective["schema"]) == "consflow-config/1", "unknown effective config");
        for (auto k : {"top", "system_verilog", "file_order", "include_paths", "defines"})
            need(equal(effective["frontend"][k], config[k]),
                 "actual frontend differs: " + std::string(k));
        auto property = text(r["source_property"]);
        auto dot = property.find('.');
        need(text(config["top"]) == property.substr(0, dot) && config["system_verilog"].is_true(),
             "frontend top/language differs");
        need(config["include_paths"].is_array() && config["defines"].is_array() &&
                 config["file_order"].is_array() && truth(config["file_order"]),
             "frontend order missing");
        need(text(config["preprocessor"]) == "verilog_preprocessort, same ordered inputs/include "
                                             "paths/defines; opened-file line directives",
             "unknown preprocessing model");
        J order = list();
        for (auto &s : items(config["expanded_inputs"]))
            append(order, s["file"]);
        need(equal(order, config["file_order"]), "expanded source order differs");
        std::set<std::string> paths;
        need(f["frontend_inputs"].is_array() && truth(f["frontend_inputs"]),
             "frontend inputs missing");
        for (auto &p : items(f["frontend_inputs"])) {
            need(fs::path(text(p["path"])).is_absolute(), "relative frontend input");
            need(paths.insert(fs::weakly_canonical(text(p["path"])).string()).second,
                 "duplicate frontend input");
        }
        need(paths.count(fs::weakly_canonical(text(sample["source_file"])).string()),
             "source absent from frontend inputs");
        for (auto &p : items(config["file_order"]))
            need(paths.count(fs::weakly_canonical(text(p)).string()),
                 "explicit input absent from frontend inputs");
        std::regex directive(R"REGEX((?:^|\n)`line [0-9]+ "([^"]+)" [0-9]+)REGEX");
        for (auto &s : items(config["expanded_inputs"])) {
            auto expanded = text(s["expanded_text"]);
            for (std::sregex_iterator it(expanded.begin(), expanded.end(), directive), end;
                 it != end; ++it)
                need(paths.count(fs::weakly_canonical(relocatedPath((*it)[1].str())).string()),
                     "opened include absent from frontend inputs");
        }
        need(text(sample["source_edge"]) == "posedge" && text(sample["target_edge"]) == "posedge" &&
                 equal(sample["source_disable_skeleton"], f["temporal_skeleton"]) &&
                 equal(sample["target_disable_skeleton"], f["temporal_skeleton"]),
             "sampling skeleton mismatch");
        auto rawSource = files.read(text(sample["source_file"]));
        size_t begin = std::stoull(text(sample["source_begin"])),
               end = std::stoull(text(sample["source_end"]));
        need(begin < end && end <= rawSource.size(), "invalid source byte span");
        auto sva = rawSource.substr(begin, end - begin);
        need(sva == text(f["source_sva"]), "actual source sentence differs");
        auto label = property.substr(property.rfind('.') + 1);
        auto masked = stripComments(sva);
        std::smatch match;
        std::regex event(
            R"(:\s*(assert|assume)\s+property\s*\(\s*@\s*\(\s*posedge\s+([A-Za-z_][A-Za-z_0-9]*)\s*\))");
        need(std::regex_search(masked, match, event) &&
                 std::count(masked.begin(), masked.end(), '@') == 1 &&
                 masked.find('`') == masked.npos,
             "unsupported source sampling event");
        need(property.substr(0, property.rfind('.')) + "." + match[2].str() ==
                     text(sample["source_clock"]) &&
                 match[1].str() == text(f["source_role"]),
             "source role/clock differs");
        auto compact = sva;
        compact.erase(std::remove(compact.begin(), compact.end(), ' '), compact.end());
        need(compact.find(label + ":") != compact.npos, "source label differs");
        const auto &relation = f["relation"];
        need(truth(relation), "empty original relation");
        auto original = files.json(fs::path(text(f["context"]["smt2"])).parent_path() /
                                   "original-relations.json");
        need(equal(original, relation), "original relation content differs");
        std::set<std::string> ordinals;
        std::map<std::string, std::set<std::string>> ties;
        for (auto &e : items(relation)) {
            budget.check();
            need(ordinals.insert(canonical(e["invar_conjunct"])).second,
                 "duplicate relation ordinal");
            J t = parse(text(e["typed_ir"]));
            if (text(t["id"]) == "=" && items(t["sub"]).size() == 2) {
                auto a = items(t["sub"]).begin(), b = std::next(a);
                auto x = signal(*a), y = signal(*b);
                if (!x.empty() && !y.empty() && bitWidth(*a) && bitWidth(*a) == bitWidth(*b)) {
                    ties[x].insert(y);
                    ties[y].insert(x);
                }
            }
        }
        std::set<std::string> reached{text(sample["source_clock"])};
        std::vector<std::string> pending(reached.begin(), reached.end());
        while (!pending.empty()) {
            auto a = pending.back();
            pending.pop_back();
            for (auto &b : ties[a])
                if (reached.insert(b).second)
                    pending.push_back(b);
        }
        need(reached.count(text(sample["target_clock"])),
             "source/target clocks lack original whole tie");
        query(f["context"], "sat", files);
        const auto &pairs = f["ap_pairs"], &coverage = f["coverage"];
        need(truth(pairs) && coverage["complete"].is_true(), "missing AP coverage");
        J ids = list(), srcPaths = list(), dstPaths = list();
        std::set<std::string> seenIds, seenPaths;
        for (auto &p : items(pairs)) {
            budget.check();
            J src = parse(text(p["source_typed_ir"])), printed = parse(text(p["printed_typed_ir"]));
            parse(text(p["candidate_typed_ir"]));
            need(equal(at(source, text(p["source_path"])), src) &&
                     equal(at(target, text(p["target_path"])), printed),
                 "AP path does not select its predicate");
            auto id = property + ":" + text(p["source_path"]) + ":" + text(p["source_sha256"]);
            need(text(p["source_atom_id"]) == id && seenIds.insert(id).second &&
                     seenPaths.insert(text(p["target_path"])).second,
                 "ambiguous AP identity");
            append(ids, str(id));
            append(srcPaths, p["source_path"]);
            append(dstPaths, p["target_path"]);
            query(p["equivalence"], "unsat", files);
        }
        need(equal(coverage["required_source_atom_ids"], ids) &&
                 equal(coverage["covered_source_atom_ids"], ids) &&
                 text(coverage["required_target_occurrences"]) ==
                     std::to_string(items(pairs).size()),
             "AP coverage differs");
        J srcActual = list(), dstActual = list();
        occurrences(source, srcActual);
        occurrences(target, dstActual);
        need(equal(srcActual, srcPaths) && equal(dstActual, dstPaths), "uncovered AP occurrence");
        auto normalization = files.json(text(f["normalization_ref"]));
        need(text(normalization["rule"]) ==
                 "adjacent unbounded G(G(P)) = G(P), same recovered sample",
             "unknown printed normalization");
        count = 0;
        auto collapsed = collapse(files.json(text(f["raw_printed_ir_ref"])), count);
        need(equal(collapsed, target) && text(normalization["count"]) == std::to_string(count),
             "printed normalization changes other syntax");
        std::vector<J> matches, omissions;
        for (auto &v : items(manifest["targets"]))
            if (equal(v["record_id"], r["id"]))
                matches.push_back(v);
        for (auto &v : items(manifest["omitted_targets"]))
            if (equal(v["record_id"], r["id"]))
                omissions.push_back(v);
        need(matches.size() + omissions.size() == 1, "field adoption not unique");
        if (!omissions.empty()) {
            adopted = omissions.front();
            need(text(f["target_role"]) == "assume" && text(adopted["role"]) == "assume" &&
                     text(adopted["disposition"]) == "omitted-environment-assumption",
                 "invalid omitted target");
            need(text(adopted["reason"]) == "actual product writer environment-profile decision" &&
                     (text(adopted["profile"]) == "isolation" ||
                      text(adopted["profile"]) == "allowlist") &&
                     equal(adopted["profile"], effective["effective"]["environment_profile"]),
                 "omission profile differs");
            need(equal(adopted["source_entry"], r["source_property"]) &&
                     equal(adopted["instance"], r["instance"]) &&
                     equal(adopted["label"], f["derived_entry"]),
                 "omission identity differs");
            Product p(text(adopted["product_file"]), files);
            need(equal(p.head["instance"], r["instance"]) &&
                     p.targets[text(adopted["label"])].is_null() &&
                     p.assumes[text(adopted["label"])].is_null(),
                 "omitted target actually exists");
            need(files.read(p.path).find("  // omitted environment assumption from: " +
                                         text(f["derived_entry"]) + "\n") != std::string::npos,
                 "omission marker missing");
            why = "environment-profile omission; no compiled target";
            return false;
        }
        adopted = matches.front();
        need(f["target_parameters"].is_array() && f["target_interface"].is_array() &&
                 equal(adopted["target_parameters"], f["target_parameters"]) &&
                 equal(adopted["target_interface"], f["target_interface"]),
             "instantiated parameters/interface differ");
        need(equal(adopted["source_entry"], r["source_property"]) &&
                 equal(adopted["instance"], r["instance"]) &&
                 equal(adopted["label"], f["derived_entry"]),
             "product identity differs");
        need(equal(adopted["role"], f["target_role"]) &&
                 equal(adopted["body"], f["printed_body"]) &&
                 equal(adopted["edge"], sample["target_edge"]),
             "actual field target differs");
        need(text(r["instance"]) + "." + text(adopted["clock"]) == text(sample["target_clock"]) &&
                 text(sample["actual_target_event"]) ==
                     "@(" + text(adopted["edge"]) + " " + text(adopted["clock"]) + ")",
             "actual target clock differs");
        Product p(text(adopted["product_file"]), files);
        const auto &entry = text(adopted["role"]) == "assume" ? p.assumes[text(adopted["label"])]
                                                              : p.targets[text(adopted["label"])];
        need(!entry.is_null() && equal(entry["clock"], adopted["clock"]) &&
                 equal(entry["clock_edge"], adopted["edge"]) &&
                 equal(text(adopted["role"]) == "assume" ? entry["text"] : entry["sentence"],
                       adopted["body"]),
             "actual product field sentence differs");
        return true;
    } catch (const Expired &) {
        throw;
    } catch (const std::exception &e) {
        why = e.what();
        return false;
    }
}
} // namespace veval::qualify
