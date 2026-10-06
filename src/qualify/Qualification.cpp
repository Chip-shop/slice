#include "Database.h"
#include "Json.h"
#include "Product.h"
#include "ProofGraph.h"
#include "Source.h"
#include <algorithm>
#include <cmath>
#include <deque>
#include <iostream>
#include <memory>
#include <set>
#include <unistd.h>
#include <unordered_map>

namespace veval::qualify {
using Key = std::pair<std::string, std::string>;
static const std::vector<std::string> events{"t_first_local",     "t_first_proof_lift",
                                             "t_first_guarantee", "t_first_replay",
                                             "t_source",          "t_direct"};
static bool usable(const std::string &tier) {
    return tier == "unconditional" || tier == "conditional-granted";
}
static std::string worst(const std::vector<std::string> &tiers) {
    for (auto s :
         {"conditional-refuted", "conditional-undecided", "conditional-granted", "unconditional"})
        if (std::find(tiers.begin(), tiers.end(), s) != tiers.end())
            return s;
    return "unconditional";
}
static void reason(J &errors, const std::string &s) {
    append(errors, str(s));
}
static J emptyEvents() {
    J j = object();
    for (auto &e : events)
        put(j, e, J());
    return j;
}
struct Static {
    J graph = object();
    std::map<std::string, J> nodes;
    std::map<Key, J> routes, ownership, history;
    std::unique_ptr<Database> database;
    std::map<std::string, std::vector<J>> owners;
    std::unordered_map<std::string, J> relations;
    std::map<Key, std::vector<std::string>> fields;
    std::string root;
    size_t transportRows = 0;
    void load(const fs::path &path, Budget &budget) {
        database = std::make_unique<Database>(path);
        database->watch(&budget);
        if (database->meta("complete") != "1")
            throw std::runtime_error("lowering database is incomplete");
        put(graph, "correspondence_workflow",
            boolean(database->meta("correspondence_workflow") == "1"));
        auto roots =
            database->rows("SELECT instance FROM instances ORDER BY depth,instance LIMIT 1");
        if (!roots.empty())
            root = text(roots.front()["instance"]);
        for (auto &v : database->readDischarge()) {
            budget.check();
            ownership[{text(v["property"]), text(v["instance"])}] = std::move(v);
        }
        for (auto &v : database->rows("SELECT entry,instance,tier FROM premise_tiers"))
            history[{text(v["entry"]), text(v["instance"])}] = v["tier"];
        for (auto &v : ownership)
            for (auto &owner : items(v.second["discharge"]))
                owners[v.first.first].push_back(owner);
        transportRows = std::stoull(database->meta("transport_rows"));
        for (auto &v : database->readRelations()) {
            budget.check();
            auto id = text(v["id"]);
            if (text(v["schema"]) == "consflow-symeval/3" && truth(v["field"]["derived_entry"]))
                fields[{text(v["field"]["derived_entry"]), text(v["instance"])}].push_back(id);
            relations[id] = std::move(v);
        }
    }
    const J &route(const std::string &e, const std::string &i) {
        auto key = Key{e, i};
        auto f = routes.find(key);
        if (f == routes.end())
            f = routes.emplace(key, database->readRoute(e, i)).first;
        return f->second;
    }
    const J &node(const std::string &i) {
        auto f = nodes.find(i);
        if (f == nodes.end())
            f = nodes.emplace(i, database->readNode(i)).first;
        return f->second;
    }
};
class Qualifier {
  public:
    Files files;
    Budget &budget;
    Static stat;
    std::vector<Node> nodes;
    SourceReader source;
    fs::path log;
    std::string arm, role, scope;
    std::map<std::string, std::shared_ptr<Product>> products;
    std::map<Key, std::vector<size_t>> byTarget;
    std::map<std::string, J> fieldChecks;
    Qualifier(Budget &b, fs::path l, fs::path out, fs::path exe, double cap, double memory,
              std::string a, std::string r, std::string s)
        : budget(b), source(files, b, out.string() + ".native", exe, cap, memory), log(l), arm(a),
          role(r), scope(s) {
        files.budget = &budget;
    }
    void read(const std::vector<fs::path> &paths) {
        for (auto &p : paths) {
            J r = files.json(p);
            if (text(r["schema"]) != "consflow-result/2")
                throw std::runtime_error("unsupported Result schema: " + p.string());
            Node n;
            n.result = std::move(r);
            n.path = p;
            n.arm = arm;
            n.attempt = text(n.result["identity"]["attempt_id"]);
            n.jobId = text(n.result["identity"]["job_id"]);
            n.proof = "proof:" + n.attempt;
            n.entry = text(n.result["target"]["source_entry"]);
            n.instance = text(n.result["target"]["instance"]);
            n.label = text(n.result["target"]["label"]);
            n.outcome = text(n.result["outcome"]);
            n.verdict = text(n.result["verdict"]);
            n.method = text(n.result["evidence"]["method_token"]);
            if (n.attempt.empty() || n.jobId.empty())
                throw std::runtime_error("Result lacks attempt/Job identity");
            nodes.push_back(std::move(n));
        }
        for (size_t i = 0; i < nodes.size(); ++i)
            byTarget[{nodes[i].entry, nodes[i].instance}].push_back(i);
    }
    Node *owner(const std::string &entry, const std::string &instance) {
        auto f = byTarget.find({entry, instance});
        if (f == byTarget.end())
            return nullptr;
        for (auto v : {"proved", "refuted"})
            for (auto i : f->second)
                if (nodes[i].verdict == v)
                    return &nodes[i];
        return &nodes[f->second.front()];
    }
    bool field(const std::string &id);
    void prepare(Node &n) {
        auto kept = fs::path(text(n.result["attempt_dir"])) / "request.json";
        if (!fs::exists(kept))
            kept = n.path.parent_path() / "request.json";
        n.job = files.json(kept);
        if (text(n.job["job_id"]) != n.jobId)
            reason(n.errors, "saved Job identity differs from Result");
        fs::path p;
        for (auto &r : items(n.result["verified_inputs"]))
            if (text(r["role"]) == "product" && truth(r["snapshot_path"]) &&
                fs::exists(text(r["snapshot_path"]))) {
                p = text(r["snapshot_path"]);
                break;
            }
        if (p.empty())
            p = text(n.result["product"]["path"]);
        if (p.empty())
            throw std::runtime_error("compiled product unavailable");
        auto key = fs::absolute(p).lexically_normal().string();
        if (!products.count(key))
            products[key] = std::make_shared<Product>(p, files);
        n.product = products.at(key);
        const auto &actual = n.product->targets[n.label];
        if (actual.is_null() || text(n.product->head["instance"]) != n.instance ||
            !equal(actual["source_entry"], n.result["target"]["source_entry"]) ||
            !equal(actual["sentence"], n.result["target"]["sentence"]))
            reason(n.errors, "compiled target differs from Result/source entry");
        for (auto f : {"instance", "source_entry", "sentence", "label"})
            if (!equal(n.job["target"][f], n.result["target"][f]))
                reason(n.errors, std::string("Job target differs from Result: ") + f);
        for (auto pair : {std::make_pair("module", "module"), std::make_pair("top", "wrapper")})
            if (!equal(n.job["target"][pair.first], n.product->head[pair.second]) ||
                !equal(n.result["target"][pair.first], n.product->head[pair.second]))
                reason(n.errors, std::string("compiled module/wrapper differs: ") + pair.first);
        if (!n.result["product"]["verified"].is_true())
            reason(n.errors, "attempt did not verify its product");
        const auto &setup = n.job["setup"], &reported = n.result["product"];
        for (auto f : {"clock", "clock_edge", "clock_model"})
            if (!equal(setup[f], reported[f]) || !equal(setup[f], actual[f]))
                reason(n.errors, std::string("actual target/Job/Result sampling differs: ") + f);
        if (text(setup["clock_model"]) != "single-declared-clock")
            reason(n.errors, "unsupported clock model");
        J actualPs = n.product->premises(n.label);
        const J &compiled = reported["verified_premises"].is_null() ? n.result["premises"]
                                                                    : reported["verified_premises"];
        auto normalized = [](const J &rows) {
            std::vector<std::string> out;
            for (auto &r : items(rows)) {
                J p = object();
                for (auto f :
                     {"kind", "label", "text", "scope", "source_entry", "clock", "clock_edge"})
                    put(p, f, r[f]);
                if (text(r["kind"]) != "design-binding")
                    put(p, "evidence_ref", r["evidence_ref"]);
                out.push_back(canonical(p));
            }
            std::sort(out.begin(), out.end());
            return out;
        };
        if (normalized(actualPs) != normalized(compiled) ||
            normalized(compiled) != normalized(n.result["premises"]))
            reason(n.errors, "actual compiled premises differ from Result metadata");
        if (normalized(actualPs) != normalized(n.job["premises"]))
            reason(n.errors, "actual compiled premises differ from Job");
    }
    void correspondence(Node &n, J &errors, bool root) {
        auto &r = stat.route(n.entry, n.instance);
        auto &relation = r["correspondence"];
        if (truth(stat.graph["correspondence_workflow"]) || truth(relation)) {
            if (text(relation["status"]) != "checked")
                reason(errors, "source correspondence was not independently checked");
            else
                for (auto p : std::vector<std::pair<std::string, J>>{
                         {"source_entry", str(n.entry)},
                         {"instance", str(n.instance)},
                         {"target_sentence", n.result["target"]["sentence"]},
                         {"target_clock", n.job["setup"]["clock"]},
                         {"target_edge", n.job["setup"]["clock_edge"]}})
                    if (!equal(relation[p.first], p.second))
                        reason(errors, "checked correspondence differs: " + p.first);
        } else if (root) {
            const auto &view = source.get(n.job, *n.product);
            std::string why;
            if (!view.good ||
                !source.root(n.job, n.entry, n.product->targets[n.label], *n.product, view, why))
                reason(errors,
                       view.good ? why : text(view.audit["reason"], "source relation unavailable"));
        }
    }
    std::pair<std::string, J> tier(Node &n, const J &p) {
        std::string kind = text(p["kind"]), entry = text(p["source_entry"], text(p["label"]));
        J support = list();
        if (kind == "derived" || kind == "design-binding")
            return {"unconditional", support};
        if (kind != "transported-assume")
            return {"conditional-undecided", support};
        auto fi = stat.fields.find({entry, n.instance});
        std::string ownerEntry = entry;
        if (fi != stat.fields.end()) {
            if (fi->second.size() != 1 || !field(fi->second.front()))
                return {"conditional-undecided", support};
            auto &record = stat.relations.at(fi->second.front());
            ownerEntry = text(record["source_property"]);
            if (text(record["field"]["source_role"]) == "assume" &&
                text(record["antecedent"]["role"]) == "authored-root-assume") {
                bool host = false;
                for (auto &v : stat.ownership)
                    if (v.first.first == entry) {
                        if (text(v.second["classification"]) != "host-promise")
                            return {"conditional-undecided", support};
                        host = true;
                    }
                return {host ? "conditional-granted" : "conditional-undecided", support};
            }
        }
        // Ownership names the emitted entry; owner Results retain the source entry.
        auto f = stat.owners.find(entry);
        if (f == stat.owners.end() || f->second.empty())
            return {fi == stat.fields.end() ? "conditional-granted" : "conditional-undecided",
                    support};
        std::vector<std::string> tiers;
        for (auto &o : f->second) {
            budget.check();
            auto proof = owner(ownerEntry, text(o["instance"]));
            if (!proof)
                tiers.push_back("conditional-undecided");
            else if (proof->verdict == "proved" || proof->verdict == "refuted") {
                tiers.push_back(proof->verdict == "proved" ? "unconditional"
                                                           : "conditional-refuted");
                append(support, str(proof->proof));
            } else
                tiers.push_back("conditional-undecided");
        }
        return {worst(tiers), support};
    }
    J environment(Node &n, bool root) {
        J errors = list(), rows = list(), hops = list();
        auto &landing = stat.node(n.instance);
        auto &stated = landing["premises"];
        if (!stated.is_array())
            reason(errors, "lowering environment unavailable");
        std::map<std::string, J> named;
        for (auto &p : items(stated))
            named[text(p["assume"])] = p;
        J compiled = n.product->premises(n.label);
        std::set<std::string> present;
        for (auto &p : items(compiled))
            present.insert(text(p["source_entry"]));
        if (root)
            for (auto &p : items(stated)) {
                if (text(p["arrival"]) != "full" || !present.count(text(p["assume"])))
                    reason(errors,
                           "original source premise not fully compiled: " + text(p["assume"]));
            }
        for (auto &p : items(compiled)) {
            budget.check();
            std::string kind = text(p["kind"]), name = text(p["source_entry"]);
            J row = object({{"premise", p["source_entry"]},
                            {"kind", p["kind"]},
                            {"compiled_by_the_attempt", boolean(true)}});
            if (kind == "transported-assume") {
                auto it = named.find(name);
                J premise = it == named.end() ? J() : it->second;
                put(row, "arrival", premise["arrival"]);
                if (it == named.end())
                    reason(errors, "compiled premise has no source environment record: " + name);
                const auto &r = stat.route(name, n.instance)["correspondence"];
                bool same = truth(r) && equal(r["target_sentence"], p["text"]) &&
                            equal(r["target_clock"], p["clock"]) &&
                            equal(r["target_edge"], p["clock_edge"]);
                if (it != named.end() && text(premise["arrival"]) != "full" &&
                    !(same && text(r["status"]) == "checked-weakening" &&
                      text(r["direction"]) == "source-assumption-implies-consumed-constraint"))
                    reason(errors, "partial premise lacks checked weakening: " + name);
                if (truth(stat.graph["correspondence_workflow"]) &&
                    !(same &&
                      (text(r["status"]) == "checked" || text(r["status"]) == "checked-weakening")))
                    reason(errors,
                           "premise correspondence does not cover actual sentence: " + name);
            } else if (kind == "design-binding") {
                std::string why;
                bool valid = designBinding(p, landing, why);
                if (valid) {
                    auto &view = source.get(n.job, *n.product);
                    put(row, "source_sigma", view.audit);
                    auto e = view.edges.find(n.instance);
                    J binding;
                    size_t count = 0;
                    if (view.good && e != view.edges.end() &&
                        equal(e->second["module"], p["design_binding"]["module"]))
                        for (auto &v : items(e->second["bindings"]))
                            if (text(v["port"]) ==
                                    n.instance + "." + text(p["design_binding"]["port"]) &&
                                text(v["direction"]) == "in" && text(v["kind"]) == "constant") {
                                binding = v;
                                ++count;
                            }
                    if (count != 1) {
                        valid = false;
                        why = "original source has no unique constant input binding";
                    } else {
                        J actual = p;
                        put(actual, "text",
                            str(text(p["design_binding"]["port"]) +
                                " == " + text(binding["parent_expr"])));
                        valid = designBinding(actual, landing, why);
                    }
                }
                put(row, "design_binding_checked", boolean(valid));
                if (!valid)
                    reason(errors, "compiled fixed premise " + text(p["label"]) + ": " + why);
            } else if (kind != "derived" && kind != "lifted-guarantee")
                reason(errors, "premise has no source applicability rule: " + kind);
            auto fi = stat.fields.find({name, n.instance});
            bool fieldHop = false;
            for (auto &h : items(stat.route(name, n.instance)["route"]))
                if (text(h["kind"]) == "symeval" && text(h["relation"]).rfind("field:", 0) == 0)
                    fieldHop = true;
            if (fieldHop && fi == stat.fields.end())
                reason(errors, "field premise has no certificate: " + name);
            if (fi != stat.fields.end()) {
                if (fi->second.size() != 1 || !field(fi->second.front()))
                    reason(errors, "field premise certificate not applicable: " + name);
                else {
                    auto &rec = stat.relations.at(fi->second.front());
                    auto &adopt = fieldChecks.at(fi->second.front())["product"];
                    if (!equal(p["text"], adopt["body"]) || !equal(p["clock"], adopt["clock"]) ||
                        !equal(p["clock_edge"], adopt["edge"]))
                        reason(errors, "field premise differs from checked target");
                    put(row, "original_source_entry", rec["source_property"]);
                    put(row, "field_correspondence_checked", boolean(true));
                }
            }
            append(rows, row);
        }
        const auto &reset = n.product->reset, &setup = n.job["setup"]["reset"];
        J resetErrors = list();
        for (auto f : {"kind", "source_entry", "initial_state", "text"})
            if (!equal(reset[f], setup[f]))
                reason(resetErrors, std::string("Job/product reset differs: ") + f);
        auto initial = text(setup["initial_state"]);
        if (initial != "unconstrained" && initial != "reset-asserted-at-0")
            reason(resetErrors, "unsupported initial state");
        J arrived = list();
        if (text(reset["kind"]) == "reset-contract") {
            auto name = text(reset["source_entry"]);
            if (name.empty() || text(reset["text"]).find(name) == std::string::npos)
                reason(resetErrors, "reset contract does not identify its source");
            for (auto &t : members(n.product->targets))
                if (text(t.second["source_entry"]) == name)
                    reason(resetErrors, "an obligation cannot be its own reset contract");
            if (text(stat.route(name, n.instance)["result"]) != "full")
                reason(resetErrors, "reset contract has no full landing");
            arrived = stat.database->readArrivals(name, n.instance);
            if (!truth(arrived))
                reason(resetErrors, "reset contract has no arrival signals");
        } else if (initial != "unconstrained")
            reason(resetErrors, "constrained initial state has no reset contract");
        for (auto &r : items(resetErrors))
            append(errors, r);
        for (auto &hop : items(stat.route(n.entry, n.instance)["route"])) {
            if (text(hop["kind"]) != "symeval")
                continue;
            auto id = text(hop["relation"]);
            auto f = stat.relations.find(id);
            J row = object(
                {{"relation", hop["relation"]}, {"record", boolean(f != stat.relations.end())}});
            if (f == stat.relations.end())
                reason(errors, "symeval record missing: " + id);
            else {
                auto &r = f->second;
                if (text(r["obligation"]["status"]) != "proved")
                    reason(errors, "symeval obligation not proved: " + id);
                if (truth(r["antecedent"]) && !usable(text(r["antecedent"]["tier"])))
                    reason(errors, "symeval antecedent unresolved: " + id);
                if (text(r["schema"]) == "consflow-symeval/3" && !field(id))
                    reason(errors, "field relation is not applicable: " + id);
            }
            append(hops, row);
        }
        return object({{"instance", str(n.instance)},
                       {"premises", rows},
                       {"reset", object({{"attempt", setup},
                                         {"product", reset},
                                         {"arrived_over", arrived},
                                         {"recognised", boolean(items(resetErrors).empty())},
                                         {"reasons", resetErrors}})},
                       {"symeval_hops", hops},
                       {"clock", n.job["setup"]},
                       {"confirmed", boolean(items(errors).empty())},
                       {"reasons", errors}});
    }
    void evaluate(Node &n) {
        budget.check();
        try {
            prepare(n);
            const auto &route = stat.route(n.entry, n.instance);
            if (route.is_null())
                reason(n.errors, "no route record");
            else if (text(route["result"]) != "full" || !truth(route["route"]))
                reason(n.errors, "incomplete source correspondence route");
            correspondence(n, n.errors, false);
            if (n.outcome != "completed" || n.verdict != "proved")
                reason(n.errors, "attempt is " + n.outcome + "/" + n.verdict + ", not a proof");
            else if (!std::set<std::string>{"temporal-induction", "pdr", "k-induction", "bdd"}
                          .count(n.method))
                reason(n.errors, "bounded or unsupported proof method");
            std::vector<std::string> tiers;
            for (auto &p : items(n.result["premises"])) {
                auto t = tier(n, p);
                tiers.push_back(t.first);
                for (auto &ref : items(t.second))
                    append(n.support, ref);
            }
            n.tier = worst(tiers);
            if (!usable(n.tier))
                reason(n.errors, "premises leave proof at tier " + n.tier);
            n.environment = environment(n, false);
            for (auto &r : items(n.environment["reasons"]))
                append(n.errors, r);
            n.local = items(n.errors).empty();
            if (n.verdict == "refuted" && n.instance == stat.root) {
                n.rootReport = environment(n, true);
                J e = n.rootReport["reasons"];
                if (n.outcome != "completed" ||
                    text(n.result["evidence"]["status_token"]) == "refuted-unaudited" ||
                    !truth(n.result["trace"]["normalized"]))
                    reason(e, "counterexample is not audited");
                correspondence(n, e, true);
                if (!items(n.errors).empty()) {
                    for (auto &r : items(n.errors)) {
                        auto s = text(r);
                        if (s.find("not a proof") == std::string::npos &&
                            s.find("premises leave proof at tier") == std::string::npos)
                            append(e, r);
                    }
                }
                put(n.rootReport, "reasons", e);
                put(n.rootReport, "confirmed", boolean(items(e).empty()));
            }
            n.checked = true;
        } catch (const Expired &) {
            throw;
        } catch (const std::exception &e) {
            reason(n.errors, e.what());
            n.local = false;
            n.checked = true;
        }
    }
    J ledger(const std::string &failure) {
        J attempts = list(), proofs = list(), properties = list();
        std::map<std::string, std::vector<Node *>> groups;
        for (auto &n : nodes) {
            if (!n.entry.empty())
                groups[n.entry].push_back(&n);
            J hashes = list(), ps = list();
            std::set<std::string> unique;
            for (auto &v : items(n.result["verified_inputs"]))
                unique.insert(text(v["role"]) + ":" + text(v["sha256"]));
            for (auto &v : unique)
                append(hashes, str(v));
            for (auto &v : items(n.result["premises"]))
                append(ps,
                       object({{"label", v["label"]}, {"kind", v["kind"]}, {"scope", v["scope"]}}));
            append(attempts, object({{"attempt_id", str(n.attempt)},
                                     {"arm_id", str(arm)},
                                     {"job_id", str(n.jobId)},
                                     {"result_ref", str(n.path.string())},
                                     {"outcome", n.result["outcome"]},
                                     {"verdict", n.result["verdict"]},
                                     {"method", n.result["evidence"]["method_token"]},
                                     {"engine", n.result["config"]["requested"]["name"]},
                                     {"input_hashes", hashes},
                                     {"premises", ps},
                                     {"work_id", J()},
                                     {"elapsed_s", J()},
                                     {"wall_s", J()},
                                     {"epoch", J()}}));
            if (!failure.empty()) {
                n.eligible = false;
                put(n.d2, "eligible", boolean(false));
                J es = n.d2["reasons"];
                append(es, str(failure));
                put(n.d2, "reasons", es);
                if (truth(n.rootReport)) {
                    put(n.rootReport, "confirmed", boolean(false));
                    J rs = n.rootReport["reasons"];
                    append(rs, str(failure));
                    put(n.rootReport, "reasons", rs);
                }
            }
            append(proofs, object({{"proof_id", str(n.proof)},
                                   {"arm_id", str(arm)},
                                   {"attempt_ref", str(n.attempt)},
                                   {"source", n.result["target"]["source_entry"]},
                                   {"instance", n.result["target"]["instance"]},
                                   {"d2", n.d2}}));
        }
        for (auto &group : groups) {
            auto sorted = group.second;
            std::stable_sort(sorted.begin(), sorted.end(),
                             [](auto a, auto b) { return a->attempt < b->attempt; });
            J landings = list();
            std::vector<Node *> good;
            bool refuted = false, below = false;
            for (auto n : sorted) {
                J judgement = n->d2;
                J hist = object(
                    {{"history_tier", J()}, {"now", str(n->tier)}, {"kind", str("no-history")}});
                auto h = stat.history.find({n->entry, n->instance});
                if (h != stat.history.end()) {
                    put(hist, "history_tier", h->second);
                    put(hist, "kind",
                        str(equal(h->second, str(n->tier)) ? "agrees" : "metadata-inconsistent"));
                    if (!equal(h->second, str(n->tier))) {
                        J resolved = list();
                        for (auto &p : items(n->result["premises"]))
                            if (text(p["kind"]) == "transported-assume") {
                                auto name = text(p["source_entry"], text(p["label"]));
                                for (auto &o : stat.owners[name]) {
                                    auto proof = owner(name, text(o["instance"]));
                                    auto was = text(o["status"]);
                                    if (proof &&
                                        (proof->verdict == "proved" ||
                                         proof->verdict == "refuted") &&
                                        was != "proved" && was != "refuted")
                                        append(resolved,
                                               object({{"premise", str(name)},
                                                       {"owner", o["instance"]},
                                                       {"was", o["status"]},
                                                       {"now", str(proof->verdict)},
                                                       {"attempt", str(proof->attempt)}}));
                                }
                            }
                        if (truth(resolved)) {
                            put(hist, "kind", str("new-evidence-resolved"));
                            put(hist, "resolved_by", resolved);
                        } else if (n->eligible) {
                            put(judgement, "eligible", boolean(false));
                            put(judgement, "reasons",
                                list({str(
                                    "source history differs without resolving proof evidence")}));
                        }
                    }
                }
                if (judgement["eligible"].is_true())
                    good.push_back(n);
                if (n->verdict == "refuted") {
                    below = true;
                    if (n->rootReport["confirmed"].is_true())
                        refuted = true;
                }
                append(landings, object({{"instance", str(n->instance)},
                                         {"attempt", str(n->attempt)},
                                         {"job_id", str(n->jobId)},
                                         {"outcome", n->result["outcome"]},
                                         {"verdict", n->result["verdict"]},
                                         {"method", n->result["evidence"]["method_token"]},
                                         {"result_ref", str(n->path.string())},
                                         {"d2", judgement},
                                         {"history", hist},
                                         {"root_context", n->rootReport}}));
            }
            std::string status = !failure.empty()           ? "unknown"
                                 : !good.empty() && refuted ? "conflict"
                                 : !good.empty()            ? "verified"
                                 : refuted                  ? "refuted"
                                 : below                    ? "refuted-below"
                                                            : "unknown";
            J why =
                status == "unknown"
                    ? str(failure.empty() ? "generated, and nothing qualifying came back" : failure)
                : status == "refuted-below"
                    ? str("a local counterexample, with no qualifying source proof yet")
                : status == "conflict" ? str("a qualifying proof and a source-level counterexample "
                                             "in the same context")
                                       : J();
            auto landing = [](Node *n) {
                return object({{"instance", str(n->instance)}, {"attempt", str(n->attempt)}});
            };
            Node *representative = nullptr;
            for (auto n : good)
                if (!representative || std::count(n->instance.begin(), n->instance.end(), '.') <
                                           std::count(representative->instance.begin(),
                                                      representative->instance.end(), '.'))
                    representative = n;
            J extra = list();
            for (size_t i = 1; i < good.size(); ++i)
                append(extra, str(good[i]->instance));
            J sourceRow =
                object({{"status", str(status)},
                        {"reason", why},
                        {"tier", good.empty() ? J() : str(good.front()->tier)},
                        {"landings", landings},
                        {"used_landing", good.empty() ? J() : landing(good.front())},
                        {"representative_landing", representative ? landing(representative) : J()},
                        {"extra_contracts", extra}});
            append(properties, object({{"entry", str(group.first)},
                                       {"origin", object({{"kind", str("authored")}})},
                                       {"arms", list({object({{"arm_id", str(arm)},
                                                              {"source", sourceRow},
                                                              {"events", emptyEvents()}})})}}));
        }
        J armRow = object({{"arm_id", str(arm)},
                           {"role", str(role)},
                           {"measurement_scope", str(scope)},
                           {"epochs", list()},
                           {"totals", object()},
                           {"input_ready", J()},
                           {"input_ready_monotonic", J()},
                           {"policy", object()},
                           {"stages", object()},
                           {"guarantees", list()},
                           {"replay", J()},
                           {"events", emptyEvents()}});
        return object(
            {{"schema", str("consflow-lift/1")},
             {"run", object({{"id", str(arm)},
                             {"manifest", J()},
                             {"design_under_study", str(stat.root)},
                             {"output_root", J()},
                             {"versions", object({{"qualification", str("native-sqlite/1")},
                                                  {"hash_validation", boolean(false)}})},
                             {"log", str(log.string())}})},
             {"arms", list({armRow})},
             {"attempts", attempts},
             {"proof_nodes", proofs},
             {"guarantee_records", list()},
             {"work_items", list()},
             {"events", object()},
             {"properties", properties},
             {"history", object({{"recount_view", J()},
                                 {"recovered_evidence", list()},
                                 {"missing_evidence", list()}})},
             {"totals",
              object({{"attempts", num(nodes.size())}, {"properties", num(groups.size())}})}});
    }
};

// Field and legacy consumers are native semantic readers, not solver calls.
bool validateField(const J &, const fs::path &, Files &, Budget &, J &, std::string &);
bool Qualifier::field(const std::string &id) {
    auto f = fieldChecks.find(id);
    if (f != fieldChecks.end())
        return f->second["checked"].is_true();
    budget.check();
    J adopted;
    std::string why;
    J record = stat.relations.at(id);
    put(record, "field", stat.database->field(id));
    bool checked = validateField(record, log, files, budget, adopted, why);
    fieldChecks[id] =
        object({{"checked", boolean(checked)}, {"product", adopted}, {"reason", str(why)}});
    return checked;
}

static double positive(const std::string &s) {
    size_t n = 0;
    double v = std::stod(s, &n);
    if (n != s.size() || !std::isfinite(v) || v <= 0)
        throw std::runtime_error("budget must be finite and positive");
    return v;
}
int mainNative(int argc, char **argv) {
    fs::path log, out, inputs, exe, databasePath, auditPath;
    bool importing = false;
    std::vector<fs::path> roots;
    std::string arm = "workflow", role = "workflow", scope = "ready-products";
    double total = 1800, cap = 60, memory = 128;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--help") {
            std::cout << "consflow_qualify [import] --database DB [--log LEGACY_DIR] [--inputs "
                         "JSON | --attempts ROOT...] [--out JSON] "
                         "[--arm NAME] [--qualification-budget-s N] [--qualification-read-cap-s N] "
                         "[--source-frontend PATH] [--memory-gb N]\n";
            return 0;
        }
        if (a == "fold")
            continue;
        if (a == "import") {
            importing = true;
            continue;
        }
        if (i + 1 == argc)
            throw std::runtime_error("missing value: " + a);
        std::string v = argv[++i];
        if (a == "--log")
            log = v;
        else if (a == "--database")
            databasePath = v;
        else if (a == "--qualification-audit")
            auditPath = v;
        else if (a == "--out")
            out = v;
        else if (a == "--inputs")
            inputs = v;
        else if (a == "--attempts")
            roots.emplace_back(v);
        else if (a == "--arm")
            arm = v;
        else if (a == "--role")
            role = v;
        else if (a == "--scope")
            scope = v;
        else if (a == "--source-frontend")
            exe = v;
        else if (a == "--qualification-budget-s")
            total = positive(v);
        else if (a == "--qualification-read-cap-s")
            cap = positive(v);
        else if (a == "--memory-gb")
            memory = positive(v);
        else
            throw std::runtime_error("unknown argument: " + a);
    }
    if (!std::set<std::string>{"workflow", "direct", "reuse-control", "reuse-treatment"}.count(
            role) ||
        !std::set<std::string>{"full", "ready-products"}.count(scope) || arm.empty())
        throw std::runtime_error("invalid arm, role or measurement scope");
    if (databasePath.empty()) {
        if (log.empty())
            throw std::runtime_error("--database or --log is required");
        databasePath = log / "consflow.sqlite";
    }
    if (importing) {
        if (log.empty())
            throw std::runtime_error("legacy import requires --log");
        Budget migration(total);
        Database database(databasePath, true);
        importLog(database, log, migration);
        if (!inputs.empty()) {
            Files files;
            files.budget = &migration;
            J refs = files.json(inputs);
            database.begin();
            try {
                for (auto &ref : items(refs)) {
                    auto p = ref.is_string() ? text(ref) : text(ref["path"]);
                    database.attempt(files.json(p), p, arm);
                }
                database.commit();
            } catch (...) {
                database.rollback();
                throw;
            }
        }
        std::cout << "SQLite import complete: " << databasePath << " ("
                  << monotonic() - migration.started << " s)\n";
        return 0;
    }
    if (log.empty()) {
        Database database(databasePath);
        log = database.meta("log");
    }
    const bool exportJson = !out.empty();
    if (out.empty())
        out = databasePath.string() + ".qualification-" + std::to_string(getpid());
    if (fs::exists(out) || fs::exists(out.string() + ".native"))
        throw std::runtime_error("use a fresh output path");
    Budget budget(total);
    Qualifier q(budget, fs::absolute(log), fs::absolute(out), exe, cap, memory, arm, role, scope);
    q.files.budget = nullptr;
    std::vector<fs::path> paths;
    std::set<std::string> seen;
    if (!inputs.empty()) {
        J inputList = q.files.json(inputs);
        for (auto &r : items(inputList)) {
            fs::path p = r.is_string() ? text(r) : text(r["path"]);
            auto abs = fs::absolute(p).lexically_normal().string();
            if (!seen.insert(abs).second)
                throw std::runtime_error("duplicate Result input");
            paths.emplace_back(abs);
        }
    }
    for (auto &root : roots) {
        if (fs::is_regular_file(root)) {
            auto abs = fs::absolute(root).lexically_normal().string();
            if (seen.insert(abs).second)
                paths.emplace_back(abs);
        } else
            for (auto &entry : fs::recursive_directory_iterator(root))
                if (entry.is_regular_file() && entry.path().filename() == "result.json") {
                    auto abs = fs::absolute(entry.path()).lexically_normal().string();
                    if (seen.insert(abs).second)
                        paths.emplace_back(abs);
                }
    }
    if (paths.empty() && inputs.empty() && roots.empty()) {
        Database database(databasePath);
        for (auto &row : database.rows(
                 "SELECT result_path FROM attempts WHERE arm=? ORDER BY attempt_id", {str(arm)}))
            paths.emplace_back(text(row["result_path"]));
    }
    std::string failure;
    double readEnd = 0, staticEnd = 0, localEnd = 0, graphEnd = 0;
    // Discover raw membership before semantic work, so budget refusal retains it.
    q.files.budget = nullptr;
    q.read(paths);
    q.files.budget = &budget;
    readEnd = monotonic();
    try {
        budget.check();
        q.stat.load(databasePath, budget);
        q.source.database = q.stat.database.get();
        q.stat.database->begin();
        try {
            for (auto &n : q.nodes)
                q.stat.database->attempt(n.result, n.path, arm);
            q.stat.database->commit();
        } catch (...) {
            q.stat.database->rollback();
            throw;
        }
        staticEnd = monotonic();
        std::cerr << "native qualification: " << q.nodes.size() << " attempts; "
                  << q.stat.transportRows << " transport rows indexed\n";
        for (auto &n : q.nodes)
            q.evaluate(n);
        localEnd = monotonic();
        resolve(q.nodes, budget);
        graphEnd = monotonic();
    } catch (const Expired &e) {
        failure = e.what();
    } catch (const std::exception &e) {
        failure = "qualification input error: " + std::string(e.what());
    }
    if (budget.left() == 0 && failure.empty())
        failure = "qualification deadline exhausted";
    J ledger = q.ledger(failure);
    J stages = list({object({{"name", str("fold.build")},
                             {"started_monotonic", num(budget.started)},
                             {"ended_monotonic", num(monotonic())},
                             {"wall_s", num(monotonic() - budget.started)},
                             {"remaining_before_s", num(total)},
                             {"remaining_after_s", num(budget.left())},
                             {"reason", failure.empty() ? J() : str(failure)},
                             {"reads", q.source.reads}})});
    J audit = object(
        {{"source", str("explicit")},
         {"requested_total_s", num(total)},
         {"read_cap_s", num(cap)},
         {"remaining_s", num(budget.left())},
         {"reason", failure.empty() ? J() : str(failure)},
         {"requested_invalid_value", J()},
         {"stages", stages},
         {"cost_basis", str("continuous native qualification wall; no property solver calls")},
         {"implementation", str("native-sqlite/1")},
         {"database", str(fs::absolute(databasePath).string())},
         {"hash_validation", boolean(false)},
         {"input_paths", q.files.identities()},
         {"field_checks", object()},
         {"phase_ends", object({{"raw_read", num(readEnd)},
                                {"static_index", num(staticEnd)},
                                {"local_checks", num(localEnd)},
                                {"dependency_graph", num(graphEnd)}})}});
    for (auto &f : q.fieldChecks)
        put(audit.make_object()["field_checks"], f.first, f.second);
    if (q.stat.database) {
        q.stat.database->watch(nullptr);
        q.stat.database->qualification(ledger, audit);
    } else if (fs::exists(databasePath)) {
        Database db(databasePath);
        if (db.meta("complete") == "1")
            db.qualification(ledger, audit);
    }
    if (exportJson) {
        save(out, ledger);
        save(auditPath.empty() ? fs::path(out.string() + ".qualification.json") : auditPath, audit);
    }
    std::cout << q.nodes.size() << " attempts -> " << databasePath << " ("
              << (failure.empty() ? "complete" : failure) << ")\n";
    return failure.rfind("qualification input error:", 0) == 0 ? 2 : 0;
}
} // namespace veval::qualify
int main(int argc, char **argv) {
    try {
        veval::qualify::installCancellationHandlers();
        return veval::qualify::mainNative(argc, argv);
    } catch (const std::exception &e) {
        std::cerr << "qualification: " << e.what() << '\n';
        return 2;
    }
}
