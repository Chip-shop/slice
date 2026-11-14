#include "util/Executable.h"
#include "Replay.h"
#include "LoweringDatabase.h"
#ifdef __APPLE__
#include "util/yosys/verification/ProcessRunner.h"
#endif
#include <cerrno>
#include <chrono>
#include <cmath>
#include <fcntl.h>
#include <iostream>
#include <limits>
#include <set>
#include <signal.h>
#include <sys/file.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

namespace veval::result_validation {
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
int replayMain(int argc, char **argv) {
    std::map<std::string, std::string> options;
    const std::set<std::string> known{
        "--database",  "--jobs",           "--work", "--initial-ledger", "--runtime", "--manifest",
        "--qualifier", "--process-helper", "--native-supervisor", "--arm",  "--reuse-only",
        "--measured"};
    for (int i = 1; i < argc; i += 2) {
        need(known.count(argv[i]), std::string("unknown option: ") + argv[i]);
        need(i + 1 < argc, "missing option value");
        need(!options.count(argv[i]), "duplicate option");
        options[argv[i]] = argv[i + 1];
    }
    for (auto key : {"--database", "--jobs", "--work", "--initial-ledger", "--runtime",
                     "--manifest", "--qualifier"})
        need(!options[key].empty(), std::string("required: ") + key);
    const bool nativeSupervisor = !options["--native-supervisor"].empty();
    if(options["--process-helper"].empty())
        options["--process-helper"]=(veval::util::currentExecutable().parent_path()/"consflow_process").string();
    auto arm = options.count("--arm") ? options["--arm"] : "local";
    bool reuseOnly = options["--reuse-only"] == "true";
    // Ancestor Results an external per-Job runner measured (the HWMCC matrix).
    // They answer ancestor rungs; they are never replay candidates.
    const bool measuredMode = !options["--measured"].empty();
    need(!measuredMode || reuseOnly, "--measured requires --reuse-only true");
    fs::path work = fs::absolute(options["--work"]), database = fs::absolute(options["--database"]),
             jobsDir = fs::absolute(options["--jobs"]);
    fs::create_directories(work);
    int lock = open((work / "lock").c_str(), O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    need(lock >= 0 && flock(lock, LOCK_EX | LOCK_NB) == 0,
         "another replay owns this work directory");
    auto manifest = reread(options["--manifest"]), initial = reread(options["--initial-ledger"]);
    need(text(initial["schema"]) == "consflow-lift/1" && text(initial["run"]["id"]) == arm,
         "initial ledger arm/schema differs");
    double attemptCap = number(manifest["config"]["budgets"]["replay"]["timeout_s"]);
    double memory = number(manifest["config"]["budgets"]["replay"]["memory_gb"]);
#ifdef __APPLE__
    const bool validMemory = memory == 0;
#else
    const bool validMemory = memory > 0 || (reuseOnly && memory == 0);
#endif
    need(std::isfinite(attemptCap) && std::isfinite(memory) &&
             (attemptCap > 0 || (reuseOnly && attemptCap == 0)) &&
             validMemory,
         "replay budgets unavailable");
    // Reuse-only replay never starts an ancestor, so the ancestor deadline is
    // only the frozen Job budget it is compared with; measured replay keeps it.
    if (nativeSupervisor) need(reuseOnly && memory == 0 && (attemptCap == 0 || measuredMode),
                               "native supervision requires unlimited reuse-only replay");
    J measuredSet = measuredMode ? reread(options["--measured"]) : J();
    std::map<std::string, J> measured;
    if (measuredMode) {
        need(text(measuredSet["schema"]) == "veval-measured-ancestors/1", "invalid measured ancestor file");
        for (auto &row : items(measuredSet["jobs"]))
            need(measured.emplace(text(row["job_id"]), row).second, "duplicate measured Job");
    }
    const double started = monotonic();
    auto checkCancellation = [] { need(!cancelled(), "replay interrupted"); };
    if (measuredMode)
        std::cout << "Replay starts no solver; ancestor answers are the measured Results in "
                  << options["--measured"] << std::endl;
    else
        std::cout << "Replay has no overall time limit; ancestor budget " << attemptCap
                  << " s / " << memory << " GiB" << std::endl;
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
    db.exec("CREATE TABLE IF NOT EXISTS replay_interruptions(session TEXT,command_dir TEXT,"
            "job_id TEXT,reason TEXT,wall_s REAL,PRIMARY KEY(session,command_dir))");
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
                            str("not a completed refutation with a saved trace or counterexample audit marker")}}));
    }
    for (auto &row : db.rows("SELECT * FROM replay_jobs WHERE session=?", {str(session)})) {
        if (text(row["status"]) == "pending")
            continue;
        if (text(row["status"]) != "complete") {
            need(text(row["status"]) == "running", "unknown saved replay Job status");
            fs::path directory = text(row["command_dir"]);
            auto receipt = reread(directory / "command.json");
            if (replayDeadlineRetryable(receipt, attemptCap)) {
                db.begin();
                try {
                    db.exec("INSERT OR IGNORE INTO replay_interruptions VALUES(?,?,?,?,?)",
                            {str(session), row["command_dir"], row["job_id"], receipt["reason"],
                             receipt["wall_s"]});
                    db.exec("UPDATE replay_jobs SET status='pending',result_path=NULL,wall_s=NULL "
                            "WHERE session=? AND job_id=?", {str(session), row["job_id"]});
                    db.commit();
                } catch (...) {
                    db.rollback();
                    throw;
                }
                std::cout << "Retained interrupted command " << directory << " ("
                          << number(receipt["wall_s"]) << " s); Job queued for full-budget retry"
                          << std::endl;
                continue;
            }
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
    J chains = list(), executed = list(), reused = list(), measuredJobs = list();
    std::set<std::string> measuredSeen;
    std::map<std::string, std::string> states;
    const auto originalEntries = sourceEntries(initial);
    auto originalEntry = [&](const std::string &attempt, const std::string &entry) {
        auto found = originalEntries.find(attempt);
        return found == originalEntries.end() ? entry : found->second;
    };
    for (auto &p : items(initial["properties"]))
        for (auto &a : items(p["arms"]))
            if (text(a["arm_id"]) == arm)
                states[text(p["entry"])] = text(a["source"]["status"]);
    // Resume complete chains without re-running either the solver or the qualifier.
    // The small compatibility export holds their evidence; SQLite owns completion.
    std::map<std::string, J> savedChains;
    if (fs::exists(work / "replay.json")) {
        auto saved = reread(work / "replay.json");
        need(text(saved["arm_id"]) == arm && text(saved["design_under_study"]) == root,
             "saved replay belongs to another arm/design");
        std::map<std::string, J> recorded;
        for (auto &row : db.rows("SELECT * FROM replay_chains WHERE session=?", {str(session)}))
            recorded.emplace(text(row["attempt_id"]), row);
        for (auto &chain : items(saved["chains"])) {
            auto id = text(chain["candidate"]["attempt_id"]);
            auto found = recorded.find(id);
            need(found != recorded.end(), "saved chain has no completion record");
            const auto &row = found->second;
            for (auto key : {"entry", "instance", "stop_reason", "stopped_at"})
                need(equal(chain[key], row[key]), std::string("saved chain differs: ") + key);
            need(chain["cost_s"].is_number() && row["cost_s"].is_number() &&
                     number(chain["cost_s"]) == number(row["cost_s"]), "saved chain cost differs");
            need(equal(chain["source_effect"]["source_status"], row["source_status"]),
                 "saved chain source conclusion differs");
            auto resultPath = text(chain["candidate"]["result_ref"]);
            auto original = results.find(resultPath);
            need(original != results.end() && replayCandidate(original->second) &&
                     text(original->second["identity"]["attempt_id"]) == id &&
                     equal(original->second["target"]["source_entry"], chain["entry"]) &&
                     equal(original->second["target"]["instance"], chain["instance"]),
                 "saved chain candidate differs");
            need(savedChains.emplace(id, chain).second, "duplicate saved chain");
        }
        // Existing checkpoints contain a prefix, so preserve that order and reject gaps.
        auto candidate = items(candidates).begin();
        for (auto &chain : items(saved["chains"])) {
            need(candidate != items(candidates).end() &&
                     equal(chain["candidate"]["result_ref"], *candidate),
                 "saved chains are not the original candidate prefix");
            ++candidate;
            for (auto &rung : items(chain["ladder"]))
                if (text(rung["source"]) == "measured" && measuredSeen.insert(text(rung["job_id"])).second)
                    append(measuredJobs, rung["job_id"]);
            append(chains, chain);
            auto entry = originalEntry(text(chain["candidate"]["attempt_id"]), text(chain["entry"]));
            states[entry] = mergeReplayState(states[entry], text(chain["source_effect"]["source_status"]));
        }
    }
    const size_t resumedChains = savedChains.size();
    if (resumedChains)
        std::cout << "Resuming after " << resumedChains << " completed chains" << std::endl;
    const auto qualificationBudget = manifest["config"]["budgets"]["qualification"];
    // Preserve the legacy helper's omitted-budget default. Explicit null/zero
    // and the new native supervision path request unlimited qualification.
    bool specifiedQualification = false;
    for (const auto &field : members(qualificationBudget))
        if (field.first == "timeout_s") specifiedQualification = true;
    double qualificationLeft = specifiedQualification
        ? number(qualificationBudget["timeout_s"]) : nativeSupervisor ? 0 : 1800;
    need(std::isfinite(qualificationLeft) && qualificationLeft >= 0, "invalid qualification budget");
    if (qualificationLeft == 0) qualificationLeft = std::numeric_limits<double>::infinity();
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
        checkCancellation();
        std::vector<std::string> args;
        if (nativeSupervisor) {
            need(cap == 0, "native reuse-only supervision cannot add an internal deadline");
#ifdef __APPLE__
            need(fs::create_directory(directory), "replay command directory already exists");
            auto result = veval::verification::execute(command, directory / "stdout.log", fs::current_path(),
                std::numeric_limits<double>::infinity(), 0, 5, true, directory / "stderr.log", cancelled);
            const bool success = result.cleanupComplete && result.exitCode == 0 && !result.stopped;
            auto receipt = object({{"status", str(success ? "success" : "failed")},
                {"cleanup_confirmed", boolean(result.cleanupComplete)}, {"wall_s", num(result.elapsed)},
                {"exit_code", num(result.exitCode)}, {"reason", str(result.error)}});
            save(directory / "command.json", receipt);
            need(success, "replay qualification failed; see " + directory.string());
            return receipt;
#endif
            args = {options["--native-supervisor"], "__check-command", directory.string(), options["--runtime"], "--"};
        } else {
            need(cap >= 0 && validMemory, "invalid replay subprocess limits");
            args = {options["--process-helper"],
                                      "--runtime",
                                      options["--runtime"],
                                      "--manifest",
                                      options["--manifest"],
                                      "--directory",
                                      directory.string(),
                                      "--timeout",
                                      std::to_string(cap),
                                      "--memory",
                                      std::to_string(memory),
                                      "--"};
        }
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
    // Measured replay already has the ancestor answers. Gather only the paths
    // a remaining candidate can visit, stopping after any non-refutation.
    // These Results never become candidates or change traversal provenance.
    auto measuredInputs = [&] {
        J paths = inputPaths;
        std::set<std::string> seen;
        for (const auto &p : items(paths)) seen.insert(text(p));
        for (const auto &candidate : items(candidates)) {
            const auto &r = results.at(text(candidate));
            const auto candidateId = text(r["identity"]["attempt_id"]);
            if (savedChains.count(candidateId)) continue;
            const auto entry = text(r["target"]["source_entry"]);
            const auto authored = originalEntry(candidateId, entry);
            auto current = text(r["target"]["instance"]);
            std::set<std::string> visited{current};
            while (current != root) {
                checkCancellation();
                const auto parent = db.rows("SELECT parent FROM instances WHERE instance=?", {str(current)});
                need(!parent.empty() && truth(parent.front()["parent"]),
                     "ancestor path ends before design root");
                current = text(parent.front()["parent"]);
                need(visited.insert(current).second, "cycle in hardware hierarchy");
                auto f = jobs.find({entry, current});
                if (f == jobs.end() && authored != entry) f = jobs.find({authored, current});
                if (f == jobs.end()) continue;
                const auto id = text(f->second["job_id"]);
                std::string path;
                const auto existing = byJob.find(id);
                if (existing != byJob.end()) path = existing->second;
                else {
                    const auto found = measured.find(id);
                    // The traversal retains the existing missing/pending-Job
                    // diagnostics, and stops at a terminal Job with no Result.
                    if (found == measured.end() || !truth(found->second["result_path"]) ||
                        text(found->second["status"]) == "pending" ||
                        text(found->second["status"]) == "running") break;
                    path = text(found->second["result_path"]);
                }
                const auto answer = reread(path);
                need(text(answer["schema"]) == "consflow-result/2" &&
                         text(answer["identity"]["job_id"]) == id,
                     "measured Result names another Job");
                if (seen.insert(path).second) append(paths, str(path));
                if (!replayCandidate(answer)) break;
            }
        }
        return paths;
    };
    auto runQualification = [&](const J &paths) {
        auto output = fresh("qualification");
        fs::create_directories(output);
        save(output / "inputs.json", paths);
        supervise({options["--qualifier"], "--database", database.string(), "--arm", arm,
                   "--inputs", (output / "inputs.json").string(), "--out",
                   (output / "lift.json").string(), "--qualification-budget-s",
                   std::isfinite(qualificationLeft) ? std::to_string(qualificationLeft) : "0",
                   "--qualification-read-cap-s", std::isfinite(qualificationLeft) ? "180" : "0",
                   "--memory-gb", std::to_string(memory)},
                  output / "process", std::isfinite(qualificationLeft) ? qualificationLeft + 30 : 0);
        auto audit = reread(output / "lift.json.qualification.json");
        for (auto &s : items(audit["stages"]))
            qualificationLeft -= number(s["wall_s"]);
        const auto ledger = reread(output / "lift.json");
        std::map<std::string, J> judgements;
        for (const auto &p : items(ledger["properties"]))
            for (const auto &a : items(p["arms"]))
                for (auto l : items(a["source"]["landings"])) {
                    put(l, "qualification_ref", str((output / "lift.json").string()));
                    if (truth(audit["reason"])) {
                        put(l.make_object()["d2"], "eligible", boolean(false));
                        put(l, "qualification_reason", audit["reason"]);
                    }
                    need(judgements.emplace(text(l["attempt"]), std::move(l)).second,
                         "qualification contains duplicate attempt");
                }
        return judgements;
    };
    std::map<std::string, J> measuredJudgements;
    bool measuredQualified = false;
    auto qualify = [&](const std::string &path) {
        const auto attempt = text(results.at(path)["identity"]["attempt_id"]);
        if (measuredQualified) {
            const auto found = measuredJudgements.find(attempt);
            need(found != measuredJudgements.end(), "qualification omitted attempt " + attempt);
            return found->second;
        }
        if (qualificationLeft <= 0)
            return object({{"d2", object({{"eligible", boolean(false)}})},
                           {"root_context", object({{"confirmed", boolean(false)}})},
                           {"qualification_reason",
                            str("cumulative replay qualification budget exhausted")}});
        const auto paths = measuredMode ? measuredInputs() : inputPaths;
        if (measuredMode)
            std::cout << "Qualifying " << items(paths).size()
                      << " saved Results in one batch" << std::endl;
        auto judgements = runQualification(paths);
        const auto found = judgements.find(attempt);
        need(found != judgements.end(), "qualification omitted attempt " + attempt);
        J judgement = found->second;
        if (measuredMode) {
            measuredJudgements = std::move(judgements);
            measuredQualified = true;
        }
        return judgement;
    };
    auto emit = [&](bool complete) {
        J merged = object();
        for (auto &s : states)
            put(merged, s.first, object({{"status", str(s.second)}}));
        auto costs =
            db.rows("SELECT coalesce(sum(wall_s),0) AS total FROM replay_jobs "
                    "WHERE session=? AND status='complete'",
                    {str(session)});
        auto interruptions = db.rows("SELECT command_dir,job_id,reason,wall_s FROM "
                                     "replay_interruptions WHERE session=? ORDER BY command_dir",
                                     {str(session)});
        J interrupted = list();
        double interruptedWall = 0;
        for (auto &row : interruptions) {
            append(interrupted, row);
            interruptedWall += number(row["wall_s"]);
        }
        save(work / "replay.json",
             object({{"schema", str("consflow-lift-replay/1")},
                     {"implementation", str("native-sqlite/1")},
                     {"arm_id", str(arm)},
                     {"design_under_study", str(root)},
                     {"complete", boolean(complete)},
                     {"reason", failure.empty() ? J() : str(failure)},
                     {"cap", object({{"stage_timeout_s", J()},
                                     {"ancestor_timeout_s", attemptCap == 0 ? J() : num(attemptCap)},
                                     {"memory_gb", memory == 0 ? J() : num(memory)}})},
                     {"budget_scope", str(measuredMode ? "reuse only; ancestor answers are Results measured under the "
                                                         "external runner's per-Job limits; unlimited qualification" :
                                          nativeSupervisor ? "reuse only; caller owns the task deadline and resource limits" :
                                          "no overall replay deadline; per-ancestor solver budget; "
                                          "qualification cumulative within invocation; prior "
                                          "receipts and interrupted costs retained on resume")},
                     {"root_context_source",
                      str("native qualification against original lowering database")},
                     {"candidates", num(items(candidates).size())},
                     {"completed_chains", num(items(chains).size())},
                     {"resumed_chains", num(resumedChains)},
                     {"not_candidates", refused},
                     {"chains", chains},
                     {"source_states", merged},
                     {"executed_jobs", executed},
                     {"reused_jobs", reused},
                     {"measured_jobs", measuredJobs},
                     {"measured_ancestors", measuredMode ? object({{"file", str(fs::absolute(options["--measured"]).string())},
                                                                   {"resource_policy", measuredSet["resource_policy"]},
                                                                   {"timeout_s", measuredSet["timeout_s"]},
                                                                   {"job_memory_bytes", measuredSet["job_memory_bytes"]},
                                                                   {"job_physical_cores", measuredSet["job_physical_cores"]},
                                                                   {"matrix", measuredSet["matrix"]}}) : J()},
                     {"wall_s", num(monotonic() - started)},
                     {"completed_ancestor_wall_s", costs.front()["total"]},
                     {"interrupted_ancestor_wall_s", num(interruptedWall)},
                     {"interrupted_commands", interrupted},
                     {"cumulative_ancestor_wall_s", num(number(costs.front()["total"]) + interruptedWall)},
                     {"qualification_remaining_s", finiteOrNull(std::max(0.0, qualificationLeft))}}));
    };
    db.exec("UPDATE replay_sessions SET status='running' WHERE name=?", {str(session)});
    emit(false);
    try {
        for (auto &candidate : items(candidates)) {
            checkCancellation();
            auto path = text(candidate);
            auto r = results.at(path);
            auto entry = text(r["target"]["source_entry"]),
                 instance = text(r["target"]["instance"]),
                 candidateId = text(r["identity"]["attempt_id"]);
            if (savedChains.count(candidateId))
                continue;
            std::cout << "replay " << items(chains).size() + 1 << "/" << items(candidates).size()
                      << " " << entry << " @ " << instance << std::endl;
            const auto authored = originalEntry(candidateId, entry);
            J chain = object({{"entry", str(entry)}, {"source_entry", str(authored)},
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
                checkCancellation();
                J rung = object({{"level", num(depth)}, {"instance", str(current)}});
                // A symeval-derived entry is its authored source lowered at
                // one instance; above it the source property itself lands.
                auto ancestorEntry = entry;
                auto f = jobs.find({entry, current});
                if (f == jobs.end() && authored != entry && jobs.count({authored, current})) {
                    ancestorEntry = authored; f = jobs.find({authored, current});
                    put(rung, "entry", str(authored));
                }
                if (f == jobs.end()) {
                    auto why = text(skipped[{entry, current}]["reason"],
                                    text(skipped[{authored, current}]["reason"],
                                         "no complete executable ancestor landing"));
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
                         text(job["target"]["source_entry"]) == ancestorEntry &&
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
                auto found = measuredMode ? measured.find(id) : measured.end();
                if (measuredMode && existing == byJob.end()) {
                    need(found != measured.end(),
                         "ancestor Job " + id + " at " + current + " is not in the measured matrix");
                    auto status = text(found->second["status"]);
                    need(status != "pending" && status != "running",
                         "ancestor Job " + id + " at " + current + " is " + status +
                             " in the matrix; finish `measure' first");
                }
                if (existing == byJob.end() && found != measured.end() && !truth(found->second["result_path"])) {
                    // The runner ended this Job without a Result (its own cgroup
                    // limit or an infrastructure failure): no answer at this rung.
                    const auto &row = found->second;
                    for (auto &field : std::vector<std::pair<std::string, J>>{
                             {"source", str("measured")}, {"job_id", str(id)},
                             {"job_file", str(jobPath.string())}, {"measured_status", row["status"]},
                             {"outcome", row["outcome"]}, {"verdict", row["verdict"]},
                             {"reason", row["reason"]}, {"wall_s", num(0)}})
                        put(rung, field.first, field.second);
                    append(chain.make_object()["ladder"], rung);
                    if (measuredSeen.insert(id).second) append(measuredJobs, str(id));
                    put(chain, "stop_reason", str(text(row["verdict"]) == "unknown" ? "undecided-at" : "not-decided-at"));
                    put(chain, "stopped_at", str(current));
                    put(chain, "stop_note", str("the measured ancestor Job has no Result: " + text(row["reason"], text(row["status"]))));
                    break;
                }
                if (existing == byJob.end() && found != measured.end()) {
                    resultPath = text(found->second["result_path"]);
                    auto actual = addResult(resultPath);
                    need(text(actual["identity"]["job_id"]) == id, "measured Result names another Job");
                }
                if (found != measured.end() && byJob.at(id) == text(found->second["result_path"])) {
                    // Also when an earlier chain already read it: the answer's
                    // provenance is the matrix measurement.
                    resultPath = byJob.at(id);
                    kind = "measured";
                    if (measuredSeen.insert(id).second) append(measuredJobs, str(id));
                } else if (existing != byJob.end()) {
                    resultPath = existing->second;
                    kind = "reused";
                    append(reused, str(id));
                } else {
                    need(!reuseOnly, "reuse-only check would require a new solver attempt");
                    auto command = fresh("attempt");
                    auto adapter = work / "adapter";
                    db.exec(
                        "INSERT OR REPLACE INTO replay_jobs VALUES(?,?,?,?,?,?)",
                        {str(session), str(id), str("running"), J(), str(command.string()), J()});
                    std::cout << "  ancestor " << current << " [" << attemptCap << " s, " << memory
                              << " GiB]" << std::endl;
                    std::vector<std::string> adapterArgs{
                        (veval::util::currentExecutable().parent_path() / "consflow_engine").string(),
                        "run", "--job", jobPath.string(), "--out", adapter.string()};
#ifdef __APPLE__
                    adapterArgs.emplace_back("--inherit-process-session");
#endif
                    auto receipt = supervise(adapterArgs, command, attemptCap + 30);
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
            states[authored] = mergeReplayState(states[authored], effect);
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
} // namespace veval::result_validation
int main(int argc, char **argv) {
    try {
        veval::result_validation::installCancellationHandlers();
        return veval::result_validation::replayMain(argc, argv);
    } catch (const std::exception &e) {
        std::cerr << "replay: " << e.what() << std::endl;
        return 2;
    }
}
