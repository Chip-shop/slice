#include "Replay.h"
#include "Database.h"
#include <cerrno>
#include <chrono>
#include <fcntl.h>
#include <iostream>
#include <set>
#include <signal.h>
#include <sys/file.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

namespace veval::qualify {
using Key = std::pair<std::string, std::string>;
static void need(bool ok, const std::string &why) {
    if (!ok)
        throw std::runtime_error(why);
}
static double number(const J &j, double fallback = 0) {
    return j.is_number() ? std::stod(j.value) : fallback;
}
static J reread(const fs::path &p) {
    Files files;
    return files.json(p);
}
static int invoke(const std::vector<std::string> &args) {
    pid_t child = fork();
    need(child >= 0, "fork failed");
    if (child == 0) {
        signal(SIGINT, SIG_DFL);
        signal(SIGTERM, SIG_DFL);
        std::vector<char *> argv;
        for (auto &s : args)
            argv.push_back(const_cast<char *>(s.c_str()));
        argv.push_back(nullptr);
        execv(argv[0], argv.data());
        _exit(127);
    }
    bool forwarded = false;
    int status = 0;
    while (true) {
        auto r = waitpid(child, &status, WNOHANG);
        if (r == child)
            break;
        if (r < 0 && errno != EINTR)
            throw std::runtime_error("waitpid failed");
        if (cancelled() && !forwarded) {
            kill(child, SIGTERM);
            forwarded = true;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
    }
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
static J landing(const J &ledger, const std::string &attempt) {
    for (auto &p : items(ledger["properties"]))
        for (auto &a : items(p["arms"]))
            for (auto &l : items(a["source"]["landings"]))
                if (text(l["attempt"]) == attempt)
                    return l;
    throw std::runtime_error("qualification omitted attempt " + attempt);
}
int replayMain(int argc, char **argv) {
    std::map<std::string, std::string> options;
    const std::set<std::string> known{
        "--database",  "--jobs",           "--work", "--initial-ledger", "--runtime", "--manifest",
        "--qualifier", "--process-helper", "--arm",  "--reuse-only"};
    for (int i = 1; i < argc; i += 2) {
        need(known.count(argv[i]), std::string("unknown option: ") + argv[i]);
        need(i + 1 < argc, "missing option value");
        need(!options.count(argv[i]), "duplicate option");
        options[argv[i]] = argv[i + 1];
    }
    for (auto key : {"--database", "--jobs", "--work", "--initial-ledger", "--runtime",
                     "--manifest", "--qualifier", "--process-helper"})
        need(!options[key].empty(), std::string("required: ") + key);
    auto arm = options.count("--arm") ? options["--arm"] : "local";
    bool reuseOnly = options["--reuse-only"] == "true";
    fs::path work = fs::absolute(options["--work"]), database = fs::absolute(options["--database"]),
             jobsDir = fs::absolute(options["--jobs"]);
    fs::create_directories(work);
    int lock = open((work / "lock").c_str(), O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    need(lock >= 0 && flock(lock, LOCK_EX | LOCK_NB) == 0,
         "another replay owns this work directory");
    auto manifest = reread(options["--manifest"]), initial = reread(options["--initial-ledger"]);
    need(text(initial["schema"]) == "consflow-lift/1" && text(initial["run"]["id"]) == arm,
         "initial ledger arm/schema differs");
    double stageCap = number(manifest["config"]["budgets"]["replay"]["stage_timeout_s"]);
    double attemptCap = number(manifest["config"]["budgets"]["replay"]["timeout_s"]);
    double memory = number(manifest["config"]["budgets"]["replay"]["memory_gb"]);
    need(stageCap > 0 && (attemptCap > 0 || (reuseOnly && attemptCap == 0)) && memory > 0,
         "replay budgets unavailable");
    Budget stage(stageCap);
    Database db(database);
    need(db.meta("complete") == "1", "incomplete lowering database");
    auto roots = db.rows("SELECT instance FROM instances ORDER BY depth,instance LIMIT 1");
    need(!roots.empty(), "design root missing");
    auto root = text(roots.front()["instance"]);
    need(root == text(initial["run"]["design_under_study"]),
         "initial ledger belongs to another design");
    db.exec("CREATE TABLE IF NOT EXISTS replay_sessions(name TEXT PRIMARY KEY,arm TEXT NOT "
            "NULL,initial_ledger TEXT NOT NULL,jobs TEXT NOT NULL,status TEXT NOT NULL)");
    db.exec("CREATE TABLE IF NOT EXISTS replay_inputs(session TEXT,ordinal INTEGER,path "
            "TEXT,PRIMARY KEY(session,ordinal))");
    db.exec("CREATE TABLE IF NOT EXISTS replay_jobs(session TEXT,job_id TEXT,status "
            "TEXT,result_path TEXT,command_dir TEXT,wall_s REAL,PRIMARY KEY(session,job_id))");
    db.exec("CREATE TABLE IF NOT EXISTS replay_chains(session TEXT,attempt_id TEXT,entry "
            "TEXT,instance TEXT,stop_reason TEXT,stopped_at TEXT,source_status TEXT,cost_s "
            "REAL,PRIMARY KEY(session,attempt_id))");
    auto session = work.string();
    auto prior = db.rows("SELECT * FROM replay_sessions WHERE name=?", {str(session)});
    if (prior.empty()) {
        db.begin();
        try {
            db.exec("INSERT INTO replay_sessions VALUES(?,?,?,?,?)",
                    {str(session), str(arm),
                     str(fs::absolute(options["--initial-ledger"]).string()), str(jobsDir.string()),
                     str("running")});
            size_t i = 0;
            for (auto &r : items(initial["attempts"]))
                db.exec("INSERT INTO replay_inputs VALUES(?,?,?)",
                        {str(session), num(i++), r["result_ref"]});
            db.commit();
        } catch (...) {
            db.rollback();
            throw;
        }
    } else {
        need(text(prior[0]["arm"]) == arm && text(prior[0]["jobs"]) == jobsDir.string() &&
                 text(prior[0]["initial_ledger"]) ==
                     fs::absolute(options["--initial-ledger"]).string(),
             "replay session inputs changed");
    }
    std::map<Key, J> jobs, skipped;
    auto jobIndex = reread(jobsDir / "index.json");
    for (auto &j : items(jobIndex["jobs"]))
        jobs[{text(j["source_entry"]), text(j["instance"])}] = j;
    for (auto &j : items(jobIndex["skipped"]))
        skipped[{text(j["source_entry"]), text(j["instance"])}] = j;
    std::map<std::string, J> results;
    std::map<std::string, std::string> byJob;
    J inputPaths = list(), candidates = list(), refused = list();
    auto addResult = [&](const std::string &path) {
        auto r = reread(path);
        need(text(r["schema"]) == "consflow-result/2", "invalid Result schema");
        if (!results.count(path)) {
            results[path] = r;
            append(inputPaths, str(path));
            byJob.emplace(text(r["identity"]["job_id"]), path);
        }
        return r;
    };
    for (auto &row : db.rows("SELECT path FROM replay_inputs WHERE session=? ORDER BY ordinal",
                             {str(session)})) {
        auto path = text(row["path"]);
        auto r = addResult(path);
        if (replayCandidate(r))
            append(candidates, str(path));
        else
            append(refused,
                   object({{"entry", r["target"]["source_entry"]},
                           {"instance", r["target"]["instance"]},
                           {"attempt_id", r["identity"]["attempt_id"]},
                           {"verdict", r["verdict"]},
                           {"reason",
                            str("not a completed audited refutation with normalized trace")}}));
    }
    for (auto &row : db.rows("SELECT * FROM replay_jobs WHERE session=?", {str(session)})) {
        if (text(row["status"]) != "complete") {
            fs::path directory = text(row["command_dir"]);
            auto receipt = reread(directory / "command.json");
            need(text(receipt["status"]) == "success" && receipt["cleanup_confirmed"].is_true(),
                 "previous replay command did not finish; inspect " + directory.string());
            Files files;
            auto output = words(files.read(directory / "stdout.log"));
            need(!output.empty(), "completed adapter has no saved Result path");
            auto r = reread(output.back());
            need(equal(r["identity"]["job_id"], row["job_id"]), "recovered Result Job differs");
            put(row, "result_path", str(output.back()));
            db.exec("UPDATE replay_jobs SET status='complete',result_path=?,wall_s=? WHERE "
                    "session=? AND job_id=?",
                    {row["result_path"], receipt["wall_s"], str(session), row["job_id"]});
        }
        addResult(text(row["result_path"]));
    }
    J chains = list(), executed = list(), reused = list();
    std::map<std::string, std::string> states;
    for (auto &p : items(initial["properties"]))
        for (auto &a : items(p["arms"]))
            if (text(a["arm_id"]) == arm)
                states[text(p["entry"])] = text(a["source"]["status"]);
    double qualificationLeft =
        number(manifest["config"]["budgets"]["qualification"]["timeout_s"], 1800);
    std::string failure;
    size_t serial = 0;
    auto fresh = [&](const std::string &name) {
        fs::path path;
        do {
            path = work / (name + "-" + std::to_string(serial++));
        } while (fs::exists(path));
        return path;
    };
    auto supervise = [&](const std::vector<std::string> &command, const fs::path &directory,
                         double cap) {
        stage.check();
        double allowed = std::min(cap, stage.left());
        std::vector<std::string> args{text(manifest["environment"]["PYTHON"], "/usr/bin/python3"),
                                      options["--process-helper"],
                                      "--runtime",
                                      options["--runtime"],
                                      "--manifest",
                                      options["--manifest"],
                                      "--directory",
                                      directory.string(),
                                      "--timeout",
                                      std::to_string(allowed),
                                      "--memory",
                                      std::to_string(memory),
                                      "--"};
        args.insert(args.end(), command.begin(), command.end());
        auto code = invoke(args);
        auto receipt = reread(directory / "command.json");
        need(receipt["cleanup_confirmed"].is_true(),
             "subprocess cleanup incomplete: " + directory.string());
        need(code == 0 && text(receipt["status"]) == "success",
             "replay infrastructure failure: " + text(receipt["reason"]) + "; " +
                 directory.string());
        return receipt;
    };
    auto qualify = [&](const std::string &path) {
        if (qualificationLeft <= 0)
            return object({{"d2", object({{"eligible", boolean(false)}})},
                           {"root_context", object({{"confirmed", boolean(false)}})},
                           {"qualification_reason",
                            str("cumulative replay qualification budget exhausted")}});
        auto output = fresh("qualification");
        fs::create_directories(output);
        save(output / "inputs.json", inputPaths);
        supervise({options["--qualifier"], "--database", database.string(), "--arm", arm,
                   "--inputs", (output / "inputs.json").string(), "--out",
                   (output / "lift.json").string(), "--qualification-budget-s",
                   std::to_string(qualificationLeft), "--qualification-read-cap-s", "180",
                   "--memory-gb", std::to_string(memory)},
                  output / "process", std::min(qualificationLeft + 30, stage.left()));
        auto audit = reread(output / "lift.json.qualification.json");
        for (auto &s : items(audit["stages"]))
            qualificationLeft -= number(s["wall_s"]);
        auto l =
            landing(reread(output / "lift.json"), text(results.at(path)["identity"]["attempt_id"]));
        put(l, "qualification_ref", str((output / "lift.json").string()));
        if (truth(audit["reason"])) {
            put(l.make_object()["d2"], "eligible", boolean(false));
            put(l, "qualification_reason", audit["reason"]);
        }
        return l;
    };
    auto emit = [&](bool complete) {
        J merged = object();
        for (auto &s : states)
            put(merged, s.first, object({{"status", str(s.second)}}));
        auto costs =
            db.rows("SELECT coalesce(sum(wall_s),0) AS total FROM replay_jobs WHERE session=?",
                    {str(session)});
        save(work / "replay.json",
             object({{"schema", str("consflow-lift-replay/1")},
                     {"implementation", str("native-sqlite/1")},
                     {"arm_id", str(arm)},
                     {"design_under_study", str(root)},
                     {"complete", boolean(complete)},
                     {"reason", failure.empty() ? J() : str(failure)},
                     {"cap", object({{"stage_timeout_s", num(stageCap)},
                                     {"ancestor_timeout_s", num(attemptCap)},
                                     {"memory_gb", num(memory)}})},
                     {"budget_scope", str("per invocation/design; qualification cumulative within "
                                          "invocation; prior receipts retained on resume")},
                     {"root_context_source",
                      str("native qualification against original lowering database")},
                     {"candidates", num(items(candidates).size())},
                     {"completed_chains", num(items(chains).size())},
                     {"not_candidates", refused},
                     {"chains", chains},
                     {"source_states", merged},
                     {"executed_jobs", executed},
                     {"reused_jobs", reused},
                     {"wall_s", num(monotonic() - stage.started)},
                     {"cumulative_ancestor_wall_s", costs.front()["total"]},
                     {"qualification_remaining_s", num(std::max(0.0, qualificationLeft))}}));
    };
    emit(false);
    try {
        for (auto &candidate : items(candidates)) {
            stage.check();
            auto path = text(candidate);
            auto r = results.at(path);
            auto entry = text(r["target"]["source_entry"]),
                 instance = text(r["target"]["instance"]),
                 candidateId = text(r["identity"]["attempt_id"]);
            std::cout << "replay " << items(chains).size() + 1 << "/" << items(candidates).size()
                      << " " << entry << " @ " << instance << std::endl;
            J chain = object({{"entry", str(entry)},
                              {"instance", str(instance)},
                              {"candidate", object({{"attempt_id", str(candidateId)},
                                                    {"job_id", r["identity"]["job_id"]},
                                                    {"result_ref", candidate},
                                                    {"trace_ref", r["trace"]["normalized"]}})},
                              {"starting_at_root", boolean(instance == root)},
                              {"ladder", list()},
                              {"highest_refuted", str(instance)},
                              {"stopped_at", J()},
                              {"stop_reason", J()},
                              {"stop_note", J()},
                              {"lifted_trace", J()},
                              {"cost_s", num(0)}});
            auto current = instance, highestPath = path;
            std::set<std::string> visited{instance};
            int depth = 0;
            while (current != root) {
                auto parent =
                    db.rows("SELECT parent FROM instances WHERE instance=?", {str(current)});
                need(!parent.empty() && truth(parent.front()["parent"]),
                     "ancestor path ends before design root");
                current = text(parent.front()["parent"]);
                need(visited.insert(current).second, "cycle in hardware hierarchy");
                ++depth;
                stage.check();
                J rung = object({{"level", num(depth)}, {"instance", str(current)}});
                auto f = jobs.find({entry, current});
                if (f == jobs.end()) {
                    auto why = text(skipped[{entry, current}]["reason"],
                                    "no complete executable ancestor landing");
                    put(rung, "source", str("no-job"));
                    put(rung, "reason", str(why));
                    put(rung, "outcome", J());
                    put(rung, "verdict", J());
                    append(chain.make_object()["ladder"], rung);
                    put(chain, "stopped_at", str(current));
                    put(chain, "stop_reason", str("no-landing-at"));
                    put(chain, "stop_note", str(why));
                    continue;
                }
                auto jobPath = jobsDir / text(f->second["file"]);
                auto job = reread(jobPath);
                auto id = text(job["job_id"]);
                need(id == text(f->second["job_id"]) &&
                         text(job["target"]["source_entry"]) == entry &&
                         text(job["target"]["instance"]) == current,
                     "ancestor Job identity/target mismatch");
                need(number(job["engine"]["timeout_s"]) == attemptCap &&
                         number(job["engine"]["memory_gb"]) == memory,
                     "ancestor Job budget differs from frozen replay protocol");
                for (auto key : {"name", "method", "solver", "ladder"})
                    need(equal(job["engine"][key], manifest["config"]["engine"][key]),
                         std::string("ancestor Job engine differs: ") + key);
                std::string resultPath, kind;
                double wall = 0;
                auto existing = byJob.find(id);
                if (existing != byJob.end()) {
                    resultPath = existing->second;
                    kind = "reused";
                    append(reused, str(id));
                } else {
                    need(!reuseOnly, "reuse-only check would require a new solver attempt");
                    auto command = fresh("attempt");
                    auto adapter = work / "adapter";
                    db.exec(
                        "INSERT INTO replay_jobs VALUES(?,?,?,?,?,?)",
                        {str(session), str(id), str("running"), J(), str(command.string()), J()});
                    std::cout << "  ancestor " << current << " [" << attemptCap << " s, " << memory
                              << " GiB]" << std::endl;
                    auto receipt = supervise(
                        {text(manifest["environment"]["PYTHON"], "/usr/bin/python3"),
                         (fs::path(options["--runtime"]) / "scripts/engine_adapter.py").string(),
                         "run", "--job", jobPath.string(), "--out", adapter.string()},
                        command, attemptCap + 30);
                    Files files;
                    auto output = words(files.read(command / "stdout.log"));
                    need(!output.empty(), "adapter emitted no Result path");
                    resultPath = output.back();
                    auto actual = addResult(resultPath);
                    need(text(actual["identity"]["job_id"]) == id,
                         "adapter Result names another Job");
                    wall = number(receipt["wall_s"]);
                    db.exec("UPDATE replay_jobs SET status='complete',result_path=?,wall_s=? WHERE "
                            "session=? AND job_id=?",
                            {str(resultPath), num(wall), str(session), str(id)});
                    kind = "executed";
                    append(executed, str(id));
                }
                auto answer = results.at(resultPath);
                need(equal(answer["target"]["source_entry"], job["target"]["source_entry"]) &&
                         equal(answer["target"]["instance"], job["target"]["instance"]) &&
                         equal(answer["target"]["label"], job["target"]["label"]),
                     "reused Result target differs from ancestor Job");
                auto judgement = qualify(resultPath);
                auto stop = replayStop(answer, judgement["d2"]);
                if (truth(judgement["qualification_reason"]))
                    stop = "not-decided-at";
                for (auto &field : std::vector<std::pair<std::string, J>>{
                         {"source", str(kind)},
                         {"job_id", str(id)},
                         {"job_file", str(jobPath.string())},
                         {"result_ref", str(resultPath)},
                         {"attempt_id", answer["identity"]["attempt_id"]},
                         {"outcome", answer["outcome"]},
                         {"verdict", answer["verdict"]},
                         {"tier", judgement["d2"]["tier"]},
                         {"d2", judgement["d2"]},
                         {"qualification_ref", judgement["qualification_ref"]},
                         {"elapsed_s", answer["timing"]["elapsed_s"]},
                         {"wall_s", num(wall)}})
                    put(rung, field.first, field.second);
                append(chain.make_object()["ladder"], rung);
                put(chain, "cost_s", num(number(chain["cost_s"]) + wall));
                if (stop.empty()) {
                    put(chain, "highest_refuted", str(current));
                    highestPath = resultPath;
                    put(chain, "stop_reason", J());
                    put(chain, "stopped_at", J());
                    continue;
                }
                put(chain, "stop_reason", str(stop));
                put(chain, "stopped_at", str(current));
                put(chain, "stop_note", str("independent ancestor answer; see qualification_ref"));
                break;
            }
            if (!truth(chain["stop_reason"])) {
                put(chain, "stop_reason", str("root-reached"));
                put(chain, "stopped_at", str(root));
            }
            bool confirmed = false;
            if (text(chain["stop_reason"]) == "root-reached") {
                auto judgement = qualify(highestPath);
                put(chain, "root_context", judgement["root_context"]);
                confirmed = judgement["root_context"]["confirmed"].is_true() &&
                            !truth(judgement["qualification_reason"]);
            }
            auto effect = replayEffect(text(chain["stop_reason"]), confirmed);
            put(chain, "source_effect",
                object({{"source_status", str(effect)},
                        {"diagnosis", effect == "verified" ? str("excluded") : J()},
                        {"excluded_at", effect == "verified" ? chain["stopped_at"] : J()},
                        {"attributed_premise", J()}}));
            states[entry] = mergeReplayState(states[entry], effect);
            db.exec("INSERT OR REPLACE INTO replay_chains VALUES(?,?,?,?,?,?,?,?)",
                    {str(session), str(candidateId), str(entry), str(instance),
                     chain["stop_reason"], chain["stopped_at"], str(effect), chain["cost_s"]});
            append(chains, chain);
            emit(false);
            std::cout << "  " << text(chain["stop_reason"]) << " -> " << effect << std::endl;
        }
    } catch (const std::exception &e) {
        failure = e.what();
        emit(false);
        db.exec("UPDATE replay_sessions SET status='stopped' WHERE name=?", {str(session)});
        throw;
    }
    db.exec("UPDATE replay_sessions SET status='complete' WHERE name=?", {str(session)});
    emit(true);
    std::cout << "replay complete: " << items(chains).size() << " chains; " << work / "replay.json"
              << std::endl;
    close(lock);
    return 0;
}
} // namespace veval::qualify
int main(int argc, char **argv) {
    try {
        veval::qualify::installCancellationHandlers();
        return veval::qualify::replayMain(argc, argv);
    } catch (const std::exception &e) {
        std::cerr << "replay: " << e.what() << std::endl;
        return 2;
    }
}
