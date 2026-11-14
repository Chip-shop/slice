#include "../../util/task/CommandArgumentsAndFiles.h"
#include "AuditJobEnvironment.h"
#include "JobSchema.h"
#include "util/database/LoweringDatabase.h"
#include "check/prepare/ReadLocalSpec.h"
#include "util/MeasureGeneration.h"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <memory>
#include <set>

namespace veval::verification {
static J positive(const Arguments &a, const std::string &name, J fallback = {}) {
    if (!a.has(name)) return fallback;
    const auto s = a.get(name); size_t used = 0;
    const double n = std::stod(s, &used);
    if (used != s.size() || !std::isfinite(n) || n <= 0)
        throw std::runtime_error(name + " must be finite and positive");
    return real(n);
}
static J engine(const Arguments &a, J &defaults) {
    const auto name = a.get("--engine", "sby");
    if (name != "sby" && name != "ebmc" && name != "fake") throw std::runtime_error("unknown engine " + name);
    const auto method = a.get("--method", name == "ebmc" ? "k-induction" : "smtbmc");
    if (!a.has("--method")) append(defaults, str("engine.method=" + method));
    const bool solverless = method == "abc pdr" || method == "aig" || method == "bdd";
    auto solver = a.get("--solver", solverless ? "none" : name == "ebmc" ? "builtin" : "boolector");
    J solverValue = (solver == "none" || solver == "null") ? J() : str(solver);
    if (!a.has("--solver")) append(defaults, str(solverless ? "engine.solver=null (" + method + " takes no solver)" : "engine.solver=" + solver));
    if (a.has("--memory") && a.has("--no-memory-limit")) throw std::runtime_error("conflicting memory options");
    J memory = a.has("--no-memory-limit") ? J() : positive(a, "--memory", real(32));
    if (!a.has("--memory") && !a.has("--no-memory-limit")) append(defaults, str("engine.memory_gb=32.0"));
    if (!a.has("--timeout")) append(defaults, str("engine.timeout_s=null (no total limit was requested)"));
    J ladder = parse(a.get("--ladder", "[[\"prove_d5\",\"prove\",5,null]]"));
    std::set<std::string> names;
    if (!ladder.is_array() || items(ladder).empty()) throw std::runtime_error("ladder must be nonempty");
    for (const auto &rung : items(ladder)) {
        if (!rung.is_array() || items(rung).size() != 4) throw std::runtime_error("ladder rung needs four fields");
        auto it = items(rung).begin(); const auto rungName = text(*it++);
        const auto mode = text(*it++); const auto depth = *it++; const auto cap = *it;
        if (rungName.empty() || rungName.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") != std::string::npos || !names.insert(rungName).second)
            throw std::runtime_error("invalid or repeated rung name");
        if (mode != "prove" && mode != "bmc" && mode != "live") throw std::runtime_error("invalid rung mode");
        // Bounded above too: the adapter converts it to `unsigned'.
        if (!depth.is_number() || std::stod(depth.value) <= 0 || std::floor(std::stod(depth.value)) != std::stod(depth.value) ||
            std::stod(depth.value) > 4294967295.0)
            throw std::runtime_error("depth must be a positive integer below 2^32");
        if (!cap.is_null() && (!cap.is_number() || !std::isfinite(std::stod(cap.value)) || std::stod(cap.value) <= 0))
            throw std::runtime_error("stage cap must be null or finite and positive");
    }
    return object({{"name", str(name)}, {"method", str(method)}, {"solver", solverValue},
                   {"ladder", ladder}, {"timeout_s", positive(a, "--timeout")}, {"memory_gb", memory}});
}
static int jobs(const Arguments &a) {
    veval::profile::Sink profile(a.get("--generation-profile"));
    veval::profile::Phase total("jobs");
    if (a.has("--jobs") && a.has("--store"))
        throw std::runtime_error("choose --jobs DIR or --store DATABASE");
    const fs::path source = absolute(a.required("--out"));
    const fs::path out = absolute(a.has("--store") ? a.get("--store") : a.required("--jobs"));
    if (a.all("--design").empty()) throw std::runtime_error("at least one --design is required");
    if (!a.positional.empty()) throw std::runtime_error("unexpected positional arguments");
    J defaults = list(), engineConfig = engine(a, defaults), include = list(), defines = object();
    std::set<std::string> directories;
    for (const auto &s : a.all("--include")) {
        auto path = absolute(s);
        if (!directories.insert(path).second) throw std::runtime_error("duplicate include directory: " + path);
        append(include, str(path));
    }
    for (const auto &s : a.all("--define")) {
        const auto at = s.find('=');
        put(defines, s.substr(0, at), str(at == s.npos ? "" : s.substr(at + 1)));
    }
    std::map<std::string, std::string> digests;
    auto ref = [&](const std::string &role, const fs::path &path) {
        const auto full = absolute(path.string());
        auto [it, inserted] = digests.emplace(full, "");
        if (inserted) it->second = fileDigest(full);
        J owner;
        if (role == "include") {
            size_t i = 0;
            for (const auto &directory : items(include)) {
                if (full.rfind(text(directory) + "/", 0) == 0) { owner = num(i); break; }
                ++i;
            }
        }
        return object({{"role", str(role)}, {"path", str(full)}, {"sha256", str(it->second)}, {"include_dir_index", owner}});
    };
    J sharedInputs = list();
    for (const auto &[option, role] : std::vector<std::pair<std::string,std::string>>{{"--design","design"},{"--harness","harness"},{"--include-file","include"}})
        for (const auto &path : a.all(option)) append(sharedInputs, ref(role, path));
    J effective = object({{"path", J()}, {"sha256", J()}});
    if (a.has("--log")) {
        fs::path p = fs::path(absolute(a.get("--log"))) / "effective_config.json";
        if (fs::exists(p)) effective = object({{"path", str(p.string())}, {"sha256", str(fileDigest(p))}});
    }
    J everything = list(), skipped = list(), products = list();
    std::vector<fs::path> paths;
    for (auto &e : fs::directory_iterator(source)) {
        const auto name = e.path().filename().string();
        if (name.size() >= 8 && name.substr(name.size() - 8) == "_spec.sv") paths.push_back(e.path());
    }
    std::sort(paths.begin(), paths.end());
    // No module received a Tier-1 sentence: an empty Job set, which the caller
    // reports source by source, rather than a failed run.
    Files files;
    veval::profile::Phase construction("jobs.build");
    for (const auto &path : paths) {
        append(products, str(path.string()));
        Product p(path, files); J inputs = sharedInputs; append(inputs, ref("product", path));
        for (const auto &range : p.propertyRanges) {
            const auto &label = range.label;
            if (!range.assertion) {
                append(skipped, object({{"label", str(label)}, {"source_entry", p.assumes[label]["source_entry"]},
                    {"instance", p.head["instance"]}, {"kind", str("not-an-obligation")},
                    {"reason", str("premise, not an obligation: the product plants it as an assumption at this instance")}}));
                continue;
            }
            const auto &entry = p.targets[label];
            if (!truth(entry["sentence"])) {
                append(skipped, object({{"label", str(label)}, {"source_entry", entry["source_entry"]},
                    {"instance", p.head["instance"]}, {"reason", str("no SystemVerilog sentence in the product")}}));
                continue;
            }
            if (!truth(entry["source_entry"])) throw std::runtime_error("assertion lacks source entry: " + label);
            J job = object({{"schema", str("consflow-job/2")},
                {"target", object({{"source_entry", entry["source_entry"]}, {"instance", p.head["instance"]},
                    {"label", str(label)}, {"module", p.head["module"]}, {"top", p.head["wrapper"]},
                    {"sentence", entry["sentence"]}, {"sentence_sha256", str(digest(text(entry["sentence"])))}})},
                {"inputs", inputs},
                {"frontend", object({{"include_order", include}, {"defines", defines}, {"systemverilog", boolean(!a.has("--verilog"))}})},
                {"premises", jobPremises(p, label)},
                {"setup", object({{"clock", entry["clock"]}, {"clock_edge", entry["clock_edge"]},
                    {"clock_model", entry["clock_model"]}, {"reset", p.reset}})},
                {"engine", engineConfig},
                {"provenance", object({{"effective_config", effective},
                    {"generator", str("consflow_jobs")}, {"defaults_applied", defaults}})}});
            put(job, "job_id", str(identity(job)));
            validateJob(job);
            append(everything, job);
        }
    }
    construction.stop();
    if (a.has("--log"))
        annotateEnvironment(absolute(a.get("--log")), everything, sharedInputs,
                            include, defines, !a.has("--verilog"), a.has("--inherit-process-session"));
    const auto root = a.get("--whole-design"), policy = a.get("--whole-design-policy", "drop-when-below");
    if (policy != "keep" && policy != "drop-when-below") throw std::runtime_error("invalid whole-design policy");
    std::set<std::string> below;
    for (const auto &job : items(everything))
        if (text(job["target"]["instance"]) != root) below.insert(text(job["target"]["source_entry"]));
    veval::profile::Phase exporting("jobs.export");
    J index = list();
    std::unique_ptr<Database> store;
    if (a.has("--store")) {
        fs::create_directories(out.parent_path());
        store = std::make_unique<Database>(out, !fs::exists(out));
        store->exec("CREATE TABLE IF NOT EXISTS check_templates(job_id TEXT PRIMARY KEY,source_entry TEXT NOT NULL,instance TEXT NOT NULL,label TEXT NOT NULL,body TEXT NOT NULL)");
        if (!store->rows("SELECT 1 FROM check_templates LIMIT 1").empty())
            throw std::runtime_error("check templates already exist; use a fresh lowering store");
        store->exec("CREATE INDEX IF NOT EXISTS check_template_source ON check_templates(source_entry,instance)");
        store->begin();
    } else fs::create_directories(out);
    for (const auto &job : items(everything)) {
        const auto &t = job["target"];
        J skip = object({{"label", t["label"]}, {"source_entry", t["source_entry"]}, {"instance", t["instance"]}});
        if (!root.empty() && policy == "drop-when-below" && text(t["instance"]) == root && below.count(text(t["source_entry"]))) {
            put(skip, "kind", str("skipped-by-policy")); put(skip, "policy", str(policy));
            put(skip, "reason", str("whole-design instance; monolithic proof is out of scope, and this property lands below it"));
            append(skipped, skip); continue;
        }
        if (a.has("--instance") && text(t["instance"]) != a.get("--instance")) {
            put(skip, "kind", str("not-requested")); put(skip, "reason", str("not the requested instance"));
            append(skipped, skip); continue;
        }
        const auto id = text(job["job_id"]);
        if (store)
            store->exec("INSERT INTO check_templates VALUES(?,?,?,?,?)",
                        {str(id), t["source_entry"], t["instance"], t["label"], str(canonical(job))});
        else save(out / (id + ".json"), job);
        auto item = object({{"job_id", str(id)}, {"job_id_short", str(id.substr(0,24))},
                            {"source_entry", t["source_entry"]}, {"instance", t["instance"]}, {"label", t["label"]}});
        if (!store) put(item, "file", str(id + ".json"));
        append(index, item);
    }
    auto catalog = object({{"schema", str("consflow-job-index/2")}, {"products", products}, {"jobs", index}, {"skipped", skipped}});
    if (store) {
        put(catalog, "schema", str("consflow-template-index/1"));
        store->meta("check.templates.index", canonical(catalog));
        store->commit();
    } else save(out / "index.json", catalog);
    std::cout << items(index).size() << " jobs, " << items(skipped).size() << " skipped: " << out << '\n';
    return 0;
}
} // namespace veval::verification
int main(int argc, char **argv) {
    using namespace veval::verification;
    try {
        installCancellationHandlers();
        Arguments a(argc, argv, {"--help", "--verilog", "--no-memory-limit", "--inherit-process-session"},
            {"--out","--log","--design","--harness","--include-file","--jobs","--engine","--solver","--method",
             "--timeout","--memory","--ladder","--include","--define","--binary","--instance","--whole-design-policy","--whole-design","--generation-profile","--store"});
        if (a.has("--help")) {
            std::cout << "consflow_jobs --out PRODUCTS --design FILE [--design FILE] --jobs DIR\n"
                         "  --store DATABASE  save templates in SQLite instead of per-Job files\n"
                         "  [--engine sby|ebmc] [--method METHOD] [--solver SOLVER]\n"
                         "  [--timeout SECONDS] [--memory GiB | --no-memory-limit]\n"
                         "  [--ladder JSON] [--whole-design INSTANCE --whole-design-policy keep|drop-when-below]\n"
                         "  [--generation-profile PATH]  separate Jobs/environment phase timings\n";
            return 0;
        }
        return jobs(a);
    } catch (const std::exception &e) { std::cerr << "consflow_jobs: " << e.what() << '\n'; return 2; }
}
