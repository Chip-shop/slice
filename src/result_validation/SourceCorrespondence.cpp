#include "util/Executable.h"
#include "SourceCorrespondence.h"
#include "SourcePaths.h"
#include "LoweringDatabase.h"
#include "util/Sha256.h"
#include <cerrno>
#include <chrono>
#include <fcntl.h>
#include <fstream>
#include <set>
#include <signal.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

namespace veval::result_validation {
static void require(bool b, const std::string &why) {
    if (!b)
        throw std::runtime_error(why);
}
static J run(const std::vector<std::string> &args, const fs::path &folder, double cap,
             double memory) {
    fs::create_directories(folder);
    J argv = list();
    for (auto &a : args)
        append(argv, str(a));
    double started = monotonic();
    pid_t child = fork();
    if (child < 0)
        throw std::runtime_error("frontend fork failed");
    if (child == 0) {
        signal(SIGINT, SIG_DFL);
        signal(SIGTERM, SIG_DFL);
        if (setpgid(0, 0))
            _exit(125);
        int out = open((folder / "stdout.json").c_str(), O_CREAT | O_WRONLY | O_EXCL, 0600),
            err = open((folder / "stderr.log").c_str(), O_CREAT | O_WRONLY | O_EXCL, 0600);
        if (out < 0 || err < 0 || dup2(out, 1) < 0 || dup2(err, 2) < 0)
            _exit(125);
        close(out);
        close(err);
        // Unlimited means inherit any caller-supplied limit unchanged.
        if (memory > 0) {
            struct rlimit lim {};
            if (getrlimit(RLIMIT_AS, &lim)) _exit(125);
            auto wanted = rlim_t(memory * 1024 * 1024 * 1024);
            lim.rlim_cur = std::min(wanted, lim.rlim_max);
            if (setrlimit(RLIMIT_AS, &lim)) _exit(125);
        }
        std::vector<char *> av;
        for (auto &a : args)
            av.push_back(const_cast<char *>(a.c_str()));
        av.push_back(nullptr);
        execv(av[0], av.data());
        _exit(127);
    }
    setpgid(child, child);
    int status = 0;
    bool timed = false;
    while (true) {
        auto r = waitpid(child, &status, WNOHANG);
        if (r == child)
            break;
        if (r < 0 && errno != EINTR)
            throw std::runtime_error("frontend wait failed");
        if (cancelled() || monotonic() - started >= cap) {
            timed = true;
            kill(-child, SIGTERM);
            auto until = monotonic() + 1;
            while (monotonic() < until) {
                if (waitpid(child, &status, WNOHANG) == child)
                    goto reaped;
                std::this_thread::sleep_for(std::chrono::milliseconds(10));
            }
            kill(-child, SIGKILL);
            while (waitpid(child, &status, 0) < 0 && errno == EINTR) {
            }
            break;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
reaped:
    // The frozen frontend is not allowed to leave descendants behind.
    kill(-child, SIGKILL);
    J result =
        object({{"argv", argv},
                {"wall_s", num(monotonic() - started)},
                {"phase_cap_s", finiteOrNull(cap)},
                {"memory_gb", memory == 0 ? J() : num(memory)},
                {"exit_code", num(WIFEXITED(status) ? WEXITSTATUS(status) : -WTERMSIG(status))},
                {"timed_out", boolean(timed)},
                {"stdout", str((folder / "stdout.json").string())},
                {"stderr", str((folder / "stderr.log").string())},
                {"reason", cancelled() ? str("qualification interrupted")
                           : timed     ? str("qualification read deadline exhausted")
                           : WIFEXITED(status) && WEXITSTATUS(status) == 0
                               ? J()
                               : str("original source frontend failed")}});
    save(folder / "command.json", result);
    return result;
}
const SourceView &SourceReader::get(const J &job, const Product &product) {
    budget.check();
    auto ref = job["provenance"]["effective_config"];
    J cfg = files.json(text(ref["path"]));
    const auto &front = cfg["frontend"], &actual = job["frontend"];
    require(text(cfg["schema"]) == "consflow-config/1", "unknown original frontend configuration");
    J defines = object();
    for (auto &v : items(front["defines"])) {
        auto s = text(v);
        auto p = s.find('=');
        put(defines, p == s.npos ? s : s.substr(0, p), str(p == s.npos ? "" : s.substr(p + 1)));
    }
    require(equal(actual["defines"], defines) &&
                equal(actual["include_order"], front["include_paths"]) &&
                equal(actual["systemverilog"], front["system_verilog"]),
            "actual Job frontend differs from original invocation");
    auto binary = executable.empty() ? fs::path(text(cfg["binary"]["path"])) : executable;
    require(equal(product.head["boundary"], front["top"]) && truth(product.head["boundary_spec"]),
            "actual product source boundary differs");
    std::set<std::string> paths;
    for (auto &v : items(front["file_order"]))
        paths.insert(fs::canonical(text(v)).string());
    const SourcePaths sourcePaths(cfg,job,product.head);
    const auto source = fs::canonical(sourcePaths.boundary).string();
    J actualDesign = list(), wantedDesign = list(), ordered = list();
    size_t sources = 0, products = 0;
    for (auto &p : items(front["file_order"]))
        if (fs::canonical(text(p)) == source)
            ++sources;
        else
            append(wantedDesign, p);
    require(sources == 1, "source boundary absent or ambiguous");
    for (auto &p : items(job["inputs"])) {
        auto role = text(p["role"]);
        if (role == "product")
            ++products;
        if (role == "design" || role == "harness") {
            require(paths.count(fs::canonical(text(p["path"]))),
                    "Job RTL not in original frontend inputs");
            if (fs::canonical(text(p["path"])) != source)
                append(actualDesign, p["path"]);
        }
    }
    require(products == 1 && equal(actualDesign, wantedDesign),
            "original frontend and actual design order differ");
    const auto &originalArgs = items(cfg["argv"]);
    std::string originalTop;
    size_t pos = 0;
    for (auto it = originalArgs.begin(); it != originalArgs.end(); ++it, ++pos) {
        auto s = text(*it);
        if ((s == "--top" || s == "--module") && std::next(it) != originalArgs.end())
            originalTop = text(*std::next(it));
        if (pos >= 2) {
            auto p = sourcePaths.resolve(s);
            for (auto &v : items(front["file_order"]))
                if (text(v) == p)
                    append(ordered, str(p));
        }
    }
    require(equal(ordered, front["file_order"]) && originalTop == text(front["top"]),
            "frontend arguments disagree with recorded configuration");
    J configuration = object({{"executable", str(binary.string())}});
    for (auto name : {"top", "file_order", "include_paths", "defines", "system_verilog"})
        put(configuration, name, front[name]);
    auto key = canonical(configuration);
    // The bytes behind the source bindings and the source sentence must be
    // the bytes the run recorded: a design edited in place afterwards was
    // otherwise read back as if it were the one that was solved (Prove H-c).
    if (!verifiedInputs.count(key)) {
        for (auto &identity : items(front["input_identities"])) {
            const auto path = text(identity["path"]);
            if (!fs::is_regular_file(path)) continue;
            require(veval::sha256(files.read(path)) == text(identity["sha256"]),
                    "design input changed since the run that produced this Result: " + path);
        }
        verifiedInputs.insert(key);
    }
    auto loadBindings = [&](SourceView &view) {
        if (!view.stored)
            return;
        auto instance = text(product.head["instance"]);
        if (!view.edges.count(instance))
            view.edges.emplace(instance, database->readBinding(instance));
        view.clocksEqual = [this](const std::string &a, const std::string &b) {
            return database->clocksEqual(a, b);
        };
    };
    auto found = cache.find(key);
    if (found != cache.end()) {
        budget.check();
        auto began = monotonic();
        loadBindings(*found->second);
        append(reads, object({{"cache_hit", boolean(true)},
                              {"cached_failure", boolean(!found->second->good)},
                              {"production_ref", found->second->audit["command_ref"]},
                              {"wall_s", num(monotonic() - began)}}));
        return *found->second;
    }
    auto folder = work / ("sigma-" + std::to_string(cache.size()));
    auto view = std::make_unique<SourceView>();
    auto &result = *view;
    cache.emplace(key, std::move(view));
    J frontendConfiguration = object();
    for (auto name : {"top", "file_order", "include_paths", "defines", "system_verilog"})
        put(frontendConfiguration, name, front[name]);
    if (database && database->meta("source_bindings_complete") == "1" &&
        canonical(relocatedPaths(parse(database->meta("source_frontend")))) == canonical(frontendConfiguration)) {
        auto began = monotonic();
        result.stored = true;
        loadBindings(result);
        result.good = true;
        result.audit = object({{"source", str("lowering database")},
                               {"database", str(database->path.string())},
                               {"cache_hit", boolean(true)},
                               {"wall_s", num(monotonic() - began)},
                               {"reason", J()}});
        append(reads, result.audit);
        return result;
    }
    require(fs::is_regular_file(binary), "original frontend executable unavailable");
    std::vector<std::string> args{binary.string(), "sigma"};
    for (auto &v : items(front["file_order"]))
        args.push_back(text(v));
    args.insert(args.end(), {"--top", text(front["top"]), "--json"});
    for (auto &v : items(front["include_paths"]))
        args.insert(args.end(), {"-I", text(v)});
    for (auto &v : items(front["defines"]))
        args.insert(args.end(), {"-D", text(v)});
    if (front["system_verilog"].is_false())
        args.push_back("--verilog");
    double available = std::min(cap, budget.left());
    require(available > 0, "source read has no remaining budget");
    result.audit = run(args, folder, available, memory);
    put(result.audit, "configuration", configuration);
    put(result.audit, "command_ref", str((folder / "command.json").string()));
    put(result.audit, "cache_hit", boolean(false));
    append(reads, result.audit);
    if (truth(result.audit["reason"]))
        return result;
    auto file = folder / "stdout.json";
    if (database)
        database->begin();
    try {
        if (database) {
            database->exec("DELETE FROM source_bindings");
            database->exec("DELETE FROM source_edges");
        }
        std::set<std::string> instances;
        streamObject(
            file, budget, [](const std::string &, J &&) {},
            [&](const std::string &name, J &&edge) {
                if (name == "edges") {
                    auto instance = text(edge["instance"]);
                    if (instance.empty() || !edge["bindings"].is_array())
                        throw std::runtime_error("invalid original source edge");
                    if (!instances.insert(instance).second)
                        throw std::runtime_error("ambiguous original source instance");
                    // Older sigma producers may still emit computed text.
                    // Neither the stored nor the in-memory reader uses it.
                    for (auto &binding : edge.make_object()["bindings"].make_array())
                        if (text(binding["kind"]) == "computed")
                            put(binding, "parent_expr", str(""));
                    if (database)
                        database->binding(edge);
                    else
                        result.edges.emplace(instance, std::move(edge));
                }
            });
        budget.check();
        if (database) {
            database->meta("source_frontend", canonical(frontendConfiguration));
            database->meta("source_bindings_complete", "1");
            database->commit();
            result.stored = true;
            loadBindings(result);
        }
        result.good = true;
    } catch (...) {
        if (database)
            database->rollback();
        throw;
    }
    return result;
}
bool SourceReader::root(const J &job, const std::string &entry, const J &target,
                        const Product &product, const SourceView &view, std::string &reason) {
    auto cfg = files.json(text(job["provenance"]["effective_config"]["path"]));
    Product resolved = product;
    const auto boundary = SourcePaths(cfg,job,product.head).boundary.string();
    put(resolved.head,"boundary_spec",str(boundary));
    if (legacyRoot(entry, target, resolved, view, files, reason)) return true;
    // A combinational root has no clock port to match through bindings. Its
    // wrapper-only sampling input needs a separate typed check, never a name
    // equality shortcut. All other legacy preconditions remain mandatory.
    const bool wrapperSampling = reason ==
        "original source correspondence unavailable: sampling does not match original source";
    bool expressionFailure = false;
    for (auto marker : {"unsupported expression token:", "unresolved expression name:",
                        "legacy lane supports single-bit atoms only",
                        "actual target does not check original source sentence",
                        "trailing expression tokens", "unbalanced expression"})
        if (reason.find(marker) != std::string::npos) expressionFailure = true;
    if (!expressionFailure && !wrapperSampling) return false;
    const auto helper = veval::util::currentExecutable().parent_path() / "consflow_root_readback";
    if (!fs::is_regular_file(helper)) {
        reason += "; typed root reader unavailable";
        return false;
    }
    // Compare content directly in-process. No file digests or stale persistent
    // answers: a new qualification invocation reads the source and product anew.
    auto key = canonical(cfg["frontend"]) + canonical(job["frontend"]) +
               files.read(boundary) + files.read(product.path) +
               (wrapperSampling ? "\nwrapper-sampling" : "\nport-sampling");
    auto found = rootCache.find(key);
    if (found == rootCache.end()) {
        auto folder = work / ("root-" + std::to_string(rootCache.size()));
        fs::create_directories(folder);
        save(folder / "job.json", job);
        auto out = folder / "readback.sqlite";
        std::vector<std::string> command{helper.string(), "--job", (folder / "job.json").string(),
                                         "--product", product.path.string(), "--out", out.string()};
        if (wrapperSampling) command.insert(command.end(), {"--wrapper-sampling", "check"});
        auto audit = run(command, folder / "process",
                         std::min(cap, budget.left()), memory);
        if (truth(audit["reason"]) && !truth(audit["timed_out"])) {
            std::ifstream diagnostic(folder / "process" / "stderr.log", std::ios::binary);
            diagnostic.seekg(0, std::ios::end);
            auto length = diagnostic.tellg();
            if (length > 0) {
                diagnostic.seekg(std::max<std::streamoff>(0, std::streamoff(length) - 2048));
                std::string tail((std::istreambuf_iterator<char>(diagnostic)), {});
                put(audit, "reason", str("typed root reader failed: " + trim(tail)));
            }
        }
        put(audit, "stage", str("typed-root-readback"));
        put(audit, "cache_hit", boolean(false));
        put(audit, "database", str(out.string()));
        append(reads, audit);
        J answer = object({{"reason", audit["reason"]}, {"rows", object()}});
        if (!truth(audit["reason"])) {
            Database typed(out);
            require(typed.meta("complete") == "1", "incomplete typed root readback");
            for (auto &row : typed.rows("SELECT entry,label,checked,reason,sentence FROM root_readback"))
                put(answer.make_object()["rows"], text(row["entry"]) + "\t" + text(row["label"]), row);
        }
        found = rootCache.emplace(std::move(key), std::move(answer)).first;
    } else {
        append(reads, object({{"stage", str("typed-root-readback")}, {"cache_hit", boolean(true)},
                              {"wall_s", num(0)}}));
    }
    const auto &answer = found->second;
    if (truth(answer["reason"])) {
        reason = "typed root readback unavailable: " + text(answer["reason"]);
        return false;
    }
    const auto &row = answer["rows"][entry + "\t" + text(target["label"])];
    if (row.is_null() || !equal(row["sentence"], target["sentence"])) {
        reason = "typed root readback target absent or changed";
        return false;
    }
    if (text(row["checked"], "0") != "1") {
        reason = "typed root correspondence: " + text(row["reason"]);
        return false;
    }
    reason.clear();
    return true;
}
} // namespace veval::result_validation
