#include "Workflow.h"
#include "common/Sha256.h"
#include "Report.h"
#include "Reuse.h"
#include "Lowering.h"
#include "fast_refute/TaskIO.h"
#include "fast_refute/TaskProcess.h"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <memory>
#include <set>

namespace veval::check {
void completed(const J &receipt) {
    if (text(receipt["status"]) == "timeout" && text(receipt["timeout_scope"]) == "task")
        throw Expired("task deadline exhausted during " + text(receipt["stage"]));
    require(text(receipt["status"]) == "completed", text(receipt["stage"]) + " " + text(receipt["status"]) +
            "; see " + text(receipt["directory"]));
}
namespace {
fs::path fresh(const fs::path &parent, const std::string &stem) {
    fs::create_directories(parent);
    size_t n = 0; fs::path path;
    do { path = parent / (stem + "-" + std::to_string(n++)); } while (fs::exists(path));
    return path;
}
void retainIncomplete(const fs::path &path, const fs::path &out) {
    if (fs::exists(path)) fs::rename(path, fresh(out / "incomplete", path.filename().string()));
}
J resultPaths(Database &db) {
    J paths = list();
    for (const auto &row : db.rows("SELECT result_path FROM problems WHERE result_path IS NOT NULL ORDER BY job_id"))
        append(paths, row["result_path"]);
    return paths;
}
bool retryInterrupted(const J &result) {
    const auto code = text(result["reason"]["code"]);
    return code == "cancelled" || code == "cancelled-before-launch";
}
std::string resultStatus(const J &result, bool reused) {
    if (hasGuarantee(result) && text(result["outcome"]) == "completed" && text(result["verdict"]) == "refuted")
        return "refuted-under-guarantee";
    const auto outcome = text(result["outcome"]);
    if (outcome == "completed") return reused ? "reused" : "solved";
    if (outcome == "unsupported") return "unsupported";
    if (outcome == "not-run") return "not-run";
    return "adapter-failed";
}
bool sourceDecided(const J &ledger, const std::string &entry) {
    for (const auto &property : items(ledger["properties"])) if (text(property["entry"]) == entry)
        for (const auto &arm : items(property["arms"])) {
            const auto status = text(arm["source"]["status"]);
            if (status == "verified" || status == "refuted") return true;
        }
    return false;
}
J toolInputs(Process &p, const fs::path &binary) {
    J result = list(); std::set<fs::path> files;
    const auto build = binary.parent_path();
    // Sibling executables used by qualification: qualify/Source.cpp; replay
    // subprocesses: qualify/Replay.cpp. Keep their identities in this one list.
    for (const auto &name : {"veval", "consflow_qualify", "consflow_replay", "consflow_sva_monitor",
                             "consflow_root_readback", "consflow_jobs", "consflow_engine", "consflow_sby",
                             "consflow_constants", "consflow_process", "consflow_yosys_identifier", "consflow_live_trace",
                             "consflow_relations.so", "consflow_observation.so", "consflow_live2safety.so", "consflow_environment.so"}) {
        require(fs::is_regular_file(build / name), "incomplete veval build: missing " + (build / name).string() +
            "; run make build with the development headers for your Yosys installation");
        files.insert(build / name);
    }
    for (const auto &name : {"sby", "yosys", "yosys-smtbmc", "python3"}) files.insert(executable(name));
    for (const auto &name : {"CONSFLOW_SVA_MONITOR", "CONSFLOW_YOSYS_IDENTIFIER", "CONSFLOW_OBSERVATION",
                            "CONSFLOW_LIVE2SAFETY", "CONSFLOW_LIVE_TRACE", "CONSFLOW_JOBS", "CONSFLOW_ENGINE"}) {
        const auto path = veval::fast_refute::task::env(name);
        if (!path.empty() && fs::is_regular_file(path)) files.insert(path);
    }
    for (const auto &file : files) append(result, fileIdentity(file, p.out / "integrity"));
    return result;
}
J selectJobs(J index,const std::vector<std::string> &requested,Database &db) {
    if(!requested.empty()) {
        J selected=list();
        const std::set<std::string> wanted(requested.begin(),requested.end());
        std::map<std::string,std::string> original;
        for(const auto &r:db.rows("SELECT DISTINCT derived_entry,source_property FROM symeval_records WHERE derived_entry IS NOT NULL AND derived_entry!=''"))
            original[text(r["derived_entry"])]=text(r["source_property"]);
        for(const auto &row:items(index["jobs"])) {
            auto entry=text(row["source_entry"]);if(original.count(entry))entry=original.at(entry);
            const auto label=entry.substr(entry.rfind('.')+1);
            if(wanted.count(label))append(selected,row);
        }
        put(index,"jobs",selected);
    }
    return index;
}
void checkSnapshot(Database &db, const fs::path &original) {
    db.exec("ATTACH DATABASE ? AS check_snapshot", {str(original.string())});
    try {
        for (const auto &table : {"metadata", "instances", "node_premises", "fixed_bindings", "routes", "route_hops",
            "correspondences", "discharge_records", "discharge_sites", "premise_tiers", "transport_landings",
            "arrival_signals", "symeval_records", "field_certificates", "source_edges", "source_bindings", "environment_dependencies"}) {
            const auto saved = std::string("check_snapshot.") + table, current = std::string("main.") + table;
            for (const auto &pair : {std::make_pair(saved, current), std::make_pair(current, saved)})
                require(db.rows("SELECT 1 AS changed FROM (SELECT * FROM " + pair.first + " EXCEPT SELECT * FROM " + pair.second + ") LIMIT 1").empty(),
                        "database lowering snapshot changed: " + std::string(table));
        }
        db.exec("DETACH DATABASE check_snapshot");
    } catch (...) { db.exec("DETACH DATABASE check_snapshot"); throw; }
}
}
int workflow(Process &p, Journal &journal) {
    const auto config = journal.value["configuration"];
    const auto binary = fs::path(text(config["binary"]["path"])), build = binary.parent_path();
    const auto databasePath = p.out / "check.sqlite", jobs = p.out / "jobs";
    const auto products = p.out / "transport/products", log = p.out / "transport/log";
    J inventory, index, ledger, replay; std::unique_ptr<Database> db; J runId;
    bool snapshotReady = false, reportReady = false;
    auto publish = [&](const std::string &state) {
        // A deadline or validation failure before qualification must not erase
        // previously published evidence. It remains a previous snapshot, not
        // a claim that this invocation validated or recomputed those answers.
        if (!reportReady && fs::exists(p.out / "check.json")) {
            auto previous = jsonFile(p.out / "check.json");
            put(previous, "status", str(state)); put(previous, "reason", journal.value["reason"]);
            put(previous, "active_s", num(journal.elapsed()));
            put(previous, "capped", boolean(state == "capped"));
            put(previous, "previous_snapshot", boolean(true));
            put(previous, "timing_incomplete", journal.value["timing_incomplete"]);
            save(p.out / "check.json", previous);
            writeText(p.out / "check.txt", "veval check: " + state + "\n" + text(journal.value["reason"]) +
                "\nPreviously published answers retained; this invocation did not revalidate them.\n" +
                (fs::exists(p.out / "check.txt") ? readText(p.out / "check.txt") : std::string()));
        } else if (db && snapshotReady) publishReport(p, journal, *db, inventory, index, ledger, replay, state);
        else {
            save(p.out / "check.json", object({{"schema", str("veval-check-report/1")}, {"status", str(state)},
                {"reason", journal.value["reason"]}, {"active_s", num(journal.elapsed())}, {"properties", list()}}));
            writeText(p.out / "check.txt", "veval check: " + state + "\n" + text(journal.value["reason"]) + "\n");
        }
    };
    auto closeRun = [&](const std::string &state, const std::string &reason) {
        journal.status(state, reason);
        if (db && !runId.is_null()) db->exec("UPDATE check_runs SET finished_utc=?,status=?,active_s=?,reason=? WHERE run_id=?",
            {journal.value["finished_utc"], str(state), num(journal.elapsed()), str(reason), runId});
        publish(state);
    };
    try {
        Input input;
        const bool savedTask = journal.done("task");
        if (!journal.done("task")) {
            retainIncomplete(p.out / "task", p.out);
            input = prepareTask(p, text(config["source"]), text(config["task"]));
            auto identities = jsonFile(p.out / "task/input-identities.json");
            const auto tools = toolInputs(p, binary);
            for (const auto &identity : items(tools)) append(identities, identity);
            if (!input.solver.empty()) append(identities, fileIdentity(executable(input.solver == "yices" ? "yices-smt2" : input.solver), p.out / "integrity"));
            else append(identities, fileIdentity(executable("yosys-abc"), p.out / "integrity"));
            journal.freezeInputs(identities);
            journal.finish("task", filesUnder(p.out / "task"));
        } else input = restoreInput(jsonFile(p.out / "task/input.json"), p.out);
        if (input.timeout) p.deadline = std::min(p.deadline, monotonic() + input.timeout - journal.elapsed());
        if (savedTask) verifyTask(p, input, text(config["task"]));
        const auto effective = effectiveConfiguration(input, config);
        require(journal.value["effective"].is_null() || equal(journal.value["effective"], effective),
                "effective configuration changed; choose a new --out directory");
        put(journal.value, "effective", effective);
        put(journal.value, "total_budget_s", std::isfinite(p.deadline) ? num(p.deadline - monotonic() + journal.elapsed()) : J());
        journal.flush();
        if (!journal.done("source")) {
            retainIncomplete(p.out / "task/prepared", p.out);
            completed(p.run("source-preparation", {binary.string(), "__check-source",
                (p.out / "task/source-request.json").string(), (p.out / "task/prepared").string()}));
            journal.finish("source", filesUnder(p.out / "task/prepared"));
        }
        inventory = jsonFile(p.out / "task/prepared/prepared.json");
        const auto requested=strings(config["properties"]);
        if(!requested.empty()) {
            std::set<std::string> known;
            for(const auto &property:items(inventory["properties"])) {
                const auto entry=text(property["entry"]);
                if(text(property["kind"])=="assert")known.insert(entry.substr(entry.rfind('.')+1));
            }
            for(const auto &label:requested)require(known.count(label),"--property "+label+" names no source assertion");
        }
        if (!journal.done("transport")) {
            retainIncomplete(p.out / "transport", p.out);
            if (!config["inprocess_prove"].is_true()) {
                const auto key=loweringKey(input,inventory,effective);
                const auto bundle=truth(config["lowering"])?fs::path(text(config["lowering"])):
                    p.out.parent_path()/".veval-lowering"/key;
                ensureLowering(p,input,inventory,effective,binary,bundle);
                restoreLowering(bundle,p.out/"transport",inventory);
                put(journal.value,"lowering_bundle",str(bundle.string()));
                put(journal.value,"lowering_key",str(key));
            } else {
            std::vector<std::string> command{binary.string(), "transport"};
            auto sources = strings(inventory["sources"]); command.insert(command.end(), sources.begin(), sources.end());
            // A selection narrows the assertions only: every source
            // assumption, including the reset contract, stays in force.
            for (const auto &label : strings(config["properties"])) command.insert(command.end(), {"--assertion", label});
            command.insert(command.end(), {"--top", input.top, "--out", products.string(), "--log", log.string(),
                "--placement", text(effective["placement"])});
            // Clock-event checking needs clock-event products (sampling port
            // from the source clock, platform ties in the connections).
            if (input.multiclock) command.push_back("--multiclock");
            if (config["inprocess_prove"].is_true()) command.insert(command.end(),
                {"--prove", "--prove-timeout", "0", "--prove-memory", "0", "--scout-timeout", "0"});
            completed(p.run("transport", command));
            }
            // The Job preparation step adds advisory environment metadata to
            // these two records. Seal products now, metadata when Jobs finish.
            auto immutable = filesUnder(p.out / "transport");
            immutable.erase(std::remove_if(immutable.begin(),immutable.end(),[&](const fs::path &file){
                return file == log / "consflow.sqlite" || file == log / "consflow.sqlite-wal" ||
                    file == log / "consflow.sqlite-shm" || file == log / "consflow.sqlite-journal" ||
                    file == log / "transport.json";
            }),immutable.end());
            journal.finish("transport", immutable);
        }
        const auto roots = [&] { Database generated(log/"consflow.sqlite"); return generated.rows("SELECT instance FROM instances WHERE depth=(SELECT min(depth) FROM instances) ORDER BY instance"); }();
        require(roots.size() == 1, "S1 requires one design instance directly below the source boundary");
        auto whole = text(config["whole_design"]);
        if (whole.empty()) whole = text(roots.front()["instance"]);
        require(whole == text(roots.front()["instance"]), "whole-design differs from lowering root");
        if (!journal.done("jobs")) {
            retainIncomplete(jobs, p.out);
            std::vector<std::string> command{nativeHelper(binary, "consflow_jobs", "CONSFLOW_JOBS"),
                "--out", products.string(), "--log", log.string(), "--jobs", jobs.string(), "--engine", "sby",
                "--method", input.method, "--solver", input.solver.empty() ? "none" : input.solver,
                "--no-memory-limit", "--ladder", canonical(ladderJson(input)),
                "--whole-design", whole, "--whole-design-policy", "keep", "--binary", binary.string()};
#ifdef __APPLE__
            command.push_back("--inherit-process-session");
#endif
            for (const auto &path : strings(inventory["design"])) command.insert(command.end(), {"--design", path});
            completed(p.run("jobs", command));
            {
                Database generated(log/"consflow.sqlite",false,true);
                const auto all=jsonFile(jobs/"index.json");
                const auto selected=selectJobs(all,strings(config["properties"]),generated);
                std::set<std::string> retained;
                for(const auto &row:items(selected["jobs"]))retained.insert(text(row["file"]));
                for(const auto &row:items(all["jobs"]))if(!retained.count(text(row["file"])))fs::remove(jobs/text(row["file"]));
                save(jobs/"index.json",selected);
            }
            auto artifacts=filesUnder(jobs);
            artifacts.push_back(log/"consflow.sqlite");
            if(fs::exists(log/"transport.json"))artifacts.push_back(log/"transport.json");
            for(const auto &name:{"environment","transport-environment.json","transport-environment.csv"}){
                auto additions=filesUnder(log/name);artifacts.insert(artifacts.end(),additions.begin(),additions.end());
            }
            journal.finish("jobs", artifacts);
        }
        if (!fs::exists(databasePath)) {
            const auto snapshot = p.out / "check.sqlite.pending";
            retainIncomplete(snapshot, p.out);
            Database original(log / "consflow.sqlite"); original.exec("VACUUM INTO ?", {str(snapshot.string())});
            fs::rename(snapshot, databasePath);
        }
        db = std::make_unique<Database>(databasePath); checkSnapshot(*db, log / "consflow.sqlite"); db->checkSchema();
        snapshotReady = true;
        db->exec("UPDATE check_runs SET status='interrupted',reason='recovered by a later invocation' WHERE status='running'");
#ifdef __APPLE__
        const auto revision = p.run("tool-revision", {"git", "-C", p.root.string(), "rev-parse", "HEAD"});
        completed(revision);
        const auto toolCommit = trim(readText(fs::path(text(revision["directory"])) / "stdout.log"));
#else
        const auto toolCommit = trim(veval::fast_refute::task::query(
            {"git", "-C", p.root.string(), "rev-parse", "HEAD"}, p.out / "integrity/git.log", 0, true));
#endif
        db->exec("INSERT INTO check_runs(started_utc,command,inputs_sha256,tool_commit,status,effective_config) VALUES(?,?,?,?,?,?)",
            {std::prev(items(journal.value["epochs"]).end())->operator[]("started_utc"), str(canonical(config)),
             str(hashFile(p.out / "task/input-identities.json", p.out / "integrity")),
             str(toolCommit), str("running"),
             str(canonical(effective))});
        runId = db->rows("SELECT last_insert_rowid() AS id").front()["id"];
        index = jsonFile(jobs / "index.json");
        std::map<std::string, J> jobById;
        std::map<std::string, uintmax_t> productSize;
        std::vector<J> queue(items(index["jobs"]).begin(), items(index["jobs"]).end());
        for (const auto &row : queue) {
            auto job = jsonFile(jobs / text(row["file"])); auto id = text(row["job_id"]);
            require(text(job["job_id"]) == id, "Job/index identity differs"); jobById[id] = job;
            for (const auto &file : items(job["inputs"]))
                if (text(file["role"]) == "product") productSize[id] += fs::file_size(text(file["path"]));
            const auto target = job["target"];
            db->exec("INSERT OR IGNORE INTO problems(job_id,source_entry,instance,module,sentence_sha256,context,engine,budget_s,memory_gb,status,first_run_id) VALUES(?,?,?,?,?,?,?,?,?,'pending',?)",
                {str(id), target["source_entry"], target["instance"], target["module"], target["sentence_sha256"],
                 str("module:" + text(target["instance"])), str(canonical(job["engine"])), J(), J(), runId});
        }
        std::map<std::string, int> depth;
        for (const auto &r : db->rows("SELECT instance,depth FROM instances")) depth[text(r["instance"])] = numeric(r["depth"]);
        auto size = [&](const J &row) { return productSize.at(text(row["job_id"])); };
        std::stable_sort(queue.begin(), queue.end(), [&](const J &a, const J &b) {
            const auto da = depth.at(text(a["instance"])), db = depth.at(text(b["instance"]));
            if (da != db) return da > db;
            if (size(a) != size(b)) return size(a) < size(b);
            return text(a["job_id"]) < text(b["job_id"]);
        });
        // An experiment strategy fixes its landing set from the Job index and
        // the hierarchy before any solver runs; no verdict or cost chooses a
        // landing. Deepest takes one below-top landing per source (deepest,
        // then the lexicographically first instance path), All depth every
        // below-top landing, Top the design-under-study root.
        const auto strategy = text(effective["strategy"]);
        put(journal.value, "design_under_study", str(whole));
        std::set<std::string> chosen;
        if (strategy != "auto") {
            // A symeval-derived entry is its source lowered at one instance.
            std::map<std::string, std::string> original;
            for (const auto &r : db->rows("SELECT DISTINCT derived_entry,source_property FROM symeval_records WHERE derived_entry IS NOT NULL AND derived_entry!=''"))
                original[text(r["derived_entry"])] = text(r["source_property"]);
            std::map<std::string, J> deepest;
            std::set<std::pair<std::string, std::string>> landings;
            for (const auto &row : queue) {
                const auto entry = text(row["source_entry"]), instance = text(row["instance"]);
                if ((instance == whole) != (strategy == "top") || !landings.insert({entry, instance}).second) continue;
                if (strategy != "deepest") { chosen.insert(text(row["job_id"])); continue; }
                auto &best = deepest[original.count(entry) ? original.at(entry) : entry];
                const auto current = best.is_null() ? std::string() : text(best["instance"]);
                if (best.is_null() || depth.at(instance) > depth.at(current) ||
                    (depth.at(instance) == depth.at(current) &&
                     (instance < current || (instance == current && entry < text(best["source_entry"]))))) best = row;
            }
            for (const auto &choice : deepest) chosen.insert(text(choice.second["job_id"]));
            for (const auto &row : queue) if (!chosen.count(text(row["job_id"])))
                db->exec("UPDATE problems SET status='not-selected' WHERE job_id=? AND result_path IS NULL", {row["job_id"]});
        }
        journal.flush();
        Reuse reuse(p, journal, *db, runId, inventory, input, binary);
        const auto reuseMode = text(effective["reuse"]);
        auto registerGuarded = [&](const J &row) {
            const auto id = text(row["job_id"]);
            if (!jobById.count(id)) {
                jobById[id] = jsonFile(text(row["file"]));
                append(index.make_object()["jobs"], row);
            }
        };
        if (reuseMode != "off") for (const auto &row : reuse.restore()) registerGuarded(row);
        // Cancellation is incomplete work. Saved unsupported/error outcomes
        // are terminal; resume does not implicitly retry them.
        for (const auto &row : db->rows("SELECT job_id,result_path FROM problems WHERE result_path IS NOT NULL")) {
            if (retryInterrupted(jsonFile(text(row["result_path"]))))
                db->exec("UPDATE problems SET status='pending',result_path=NULL,attempt_id=NULL WHERE job_id=?", {row["job_id"]});
        }
        auto adopt = [&](const fs::path &directory, bool reused, const std::string &current = "") {
            std::map<std::string, std::pair<fs::path, J>> selected;
            for (const auto &path : filesUnder(directory)) {
                if (path.filename() != "result.json") continue;
                auto result = jsonFile(path); const auto id = text(result["identity"]["job_id"]);
                if (id.empty() && text(result["outcome"]) != "completed") {
                    // Cancellation can arrive before the adapter has bound the
                    // request identity. Keep this receipt, but never import it
                    // as a problem answer or let it prevent a clean retry.
                    // An even earlier cancellation can precede request.json.
                    // Such an unbound receipt has no claim to import; retaining
                    // it is safe even when its intended Job is unavailable.
                    require(text(result["schema"]) == "consflow-result/2", "invalid unbound Result schema");
                    const auto requestPath = path.parent_path() / "request.json";
                    if (fs::exists(requestPath))
                        require(jobById.count(text(jsonFile(requestPath)["job_id"])), "unbound attempt has a foreign request");
                    const auto stage = "unbound-" + text(result["identity"]["attempt_id"]);
                    if (!journal.done(stage)) journal.finish(stage, filesUnder(path.parent_path()));
                    continue;
                }
                require(jobById.count(id), "foreign Job result in attempts: " + path.string());
                if (!current.empty() && id != current) continue;
                if (retryInterrupted(result)) {
                    const auto stage = "cancelled-" + text(result["identity"]["attempt_id"]);
                    if (!journal.done(stage)) journal.finish(stage, filesUnder(path.parent_path()));
                    continue;
                }
                require(text(result["schema"]) == "consflow-result/2" && equal(result["target"], jobById.at(id)["target"]), "Result target differs from Job");
                auto prior = selected.find(id);
                if (prior != selected.end() && text(prior->second.second["outcome"]) == "completed") {
                    require(text(result["outcome"]) != "completed", "duplicate completed attempts for one Job");
                    continue;
                }
                selected[id] = {path, result};
            }
            for (const auto &choice : selected) {
                const auto &id = choice.first; const auto &path = choice.second.first; const auto &result = choice.second.second;
                auto saved = db->rows("SELECT result_path FROM problems WHERE job_id=?", {str(id)}).front();
                const bool same = text(saved["result_path"]) == path.string();
                if (!saved["result_path"].is_null() && !same)
                    require(text(jsonFile(text(saved["result_path"]))["outcome"]) != "completed", "replacing a completed attempt is forbidden");
                if (!same) {
                    if (journal.value["toolchain"].is_null()) put(journal.value, "toolchain", result["toolchain"]);
                    journal.finish("result-" + text(result["identity"]["attempt_id"]), filesUnder(path.parent_path()));
                    db->exec("UPDATE problems SET status=?,result_path=?,attempt_id=?,first_result_s=? WHERE job_id=?",
                        {str(resultStatus(result, reused)),
                         str(path.string()), result["identity"]["attempt_id"],
                         text(result["outcome"]) == "completed" ? num(journal.elapsed()) : J(), str(id)});
                } else if (reused) db->exec("UPDATE problems SET status=? WHERE job_id=?", {str(resultStatus(result, true)), str(id)});
            }
        };
        adopt(p.out / "attempts", true);
        auto qualify = [&] {
            auto paths = resultPaths(*db);
            // Keyed by content as well as path: the same paths with different
            // bytes are different inputs to qualification.
            J identity = list();
            for (const auto &path : items(paths))
                append(identity, object({{"path", path}, {"sha256", str(veval::sha256(readText(text(path))))}}));
            if (equal(identity, journal.value["qualified_inputs"]) && truth(journal.value["qualification_ref"])) {
                ledger = jsonFile(text(journal.value["qualification_ref"])); return;
            }
            if (journal.done("replay")) put(journal.value.make_object()["stages"].make_object()["replay"], "complete", boolean(false));
            const auto directory = fresh(p.out / "qualification", "run");
            fs::create_directories(directory); save(directory / "inputs.json", paths);
            completed(p.run("qualification", {(build / "consflow_qualify").string(), "--database", databasePath.string(),
                "--inputs", (directory / "inputs.json").string(), "--arm", "check", "--role", "workflow", "--scope", "full",
                "--out", (directory / "lift.json").string(), "--qualification-budget-s", "0",
                "--qualification-read-cap-s", "0", "--memory-gb", "0"}));
            ledger = jsonFile(directory / "lift.json");
            put(journal.value, "qualification_ref", str((directory / "lift.json").string()));
            put(journal.value, "qualified_inputs", identity);
            journal.finish("qualification-" + directory.filename().string(), filesUnder(directory));
        };
        qualify(); reportReady = true; publish("running");
        std::set<std::string> scheduled;
        for (size_t position = 0; position < queue.size(); ++position) {
            J row = queue[position]; auto id = text(row["job_id"]);
            if (strategy != "auto" && !chosen.count(id)) continue;
            auto saved = db->rows("SELECT * FROM problems WHERE job_id=?", {str(id)}).front();
            const bool pairedCompare = reuseMode == "compare" && !saved["pair_id"].is_null();
            if (reuseMode != "off" && saved["plain_job_id"].is_null() && !scheduled.count(id) &&
                (pairedCompare || (saved["result_path"].is_null() && text(saved["status"]) != "adapter-failed" &&
                 !sourceDecided(ledger, text(row["source_entry"]))))) {
                scheduled.insert(id);
                auto guarded = reuse.prepare(row, ledger);
                if (!guarded.is_null()) {
                    registerGuarded(guarded);
                    // Plain fallback runs after all originally queued work.
                    // Each pair is inserted once, including after recovery.
                    queue.push_back(row); queue[position] = guarded; row = guarded; id = text(row["job_id"]);
                    saved = db->rows("SELECT * FROM problems WHERE job_id=?", {str(id)}).front();
                }
            }
            if (!saved["result_path"].is_null() || text(saved["status"]) == "adapter-failed") continue;
            // Only the automatic flow stops a source early; an experiment
            // completes every landing it selected.
            if (strategy == "auto" && !(reuseMode == "compare" && !saved["pair_id"].is_null()) &&
                sourceDecided(ledger, text(row["source_entry"]))) {
                db->exec("UPDATE problems SET status='skipped-decided' WHERE job_id=?", {str(id)});
                publish("running"); continue;
            }
            require(!interrupted(), "verification interrupted");
            db->exec("UPDATE problems SET status='running' WHERE job_id=?", {str(id)});
            journal.flush();
            std::cout << "check " << text(row["source_entry"]) << " at " << text(row["instance"]) << std::endl;
            std::vector<std::string> attempt{nativeHelper(binary, "consflow_engine", "CONSFLOW_ENGINE"),
                "run", "--job", (jobs / text(row["file"])).string(), "--out", (p.out / "attempts").string()};
#ifdef __APPLE__
            attempt.push_back("--inherit-process-session");
#endif
            auto receipt = p.run("attempt", attempt);
            db->exec("UPDATE problems SET command_ref=? WHERE job_id=?", {str((fs::path(text(receipt["directory"])) / "command.json").string()), str(id)});
            journal.finish("command-" + fs::path(text(receipt["directory"])).filename().string(),
                           filesUnder(text(receipt["directory"])));
            adopt(p.out / "attempts", false, id);
            if (!saved["plain_job_id"].is_null())
                db->exec("UPDATE problems SET status='pending' WHERE job_id=? AND status='deferred'", {saved["plain_job_id"]});
            if (interrupted() || text(receipt["status"]) == "interrupted") {
                db->exec("UPDATE problems SET status='pending' WHERE job_id=? AND result_path IS NULL", {str(id)});
                throw std::runtime_error("verification interrupted");
            }
            if (text(receipt["status"]) == "timeout" && text(receipt["timeout_scope"]) == "task") {
                db->exec("UPDATE problems SET status='pending' WHERE job_id=? AND result_path IS NULL", {str(id)});
                throw Expired("task deadline exhausted during attempt");
            }
            if (db->rows("SELECT result_path FROM problems WHERE job_id=?", {str(id)}).front()["result_path"].is_null()) {
                db->exec("UPDATE problems SET status='adapter-failed' WHERE job_id=?", {str(id)});
            }
            qualify();
            if (reuseMode == "on" && !saved["plain_job_id"].is_null()) {
                const auto current = db->rows("SELECT result_path FROM problems WHERE job_id=?", {str(id)}).front();
                const auto result = current["result_path"].is_null() ? J() : jsonFile(text(current["result_path"]));
                const auto state = sourceDecided(ledger, text(row["source_entry"])) ? "skipped-decided" :
                    text(result["verdict"]) == "proved" ? "deferred" : "pending";
                db->exec("UPDATE problems SET status=? WHERE job_id=? AND result_path IS NULL", {str(state), saved["plain_job_id"]});
            }
            publish("running");
        }
        // Ancestor Jobs share this queue. Replay audits their saved answers and
        // cannot silently launch a duplicate solver invocation.
        if (!journal.done("replay")) {
            const auto directory = fresh(p.out / "replay", "run");
            // Cached replay must not resurrect intentionally unattempted Jobs
            // or failed commands that produced no Result. Keep their reasons
            // in its index so the native audit can disclose the missing rung.
            const auto replayJobs = directory / "jobs";
            J replayIndex = index; put(replayIndex, "jobs", list());
            for (const auto &row : items(index["jobs"])) {
                const auto id = text(row["job_id"]);
                const auto saved = db->rows("SELECT status,result_path,plain_job_id FROM problems WHERE job_id=?", {str(id)}).front();
                if (!saved["plain_job_id"].is_null()) {
                    J skipped = row; put(skipped, "kind", str("guarded"));
                    put(skipped, "reason", str("S1b replay uses plain evidence only; guarded results are not source counterexamples"));
                    append(replayIndex.make_object()["skipped"], skipped);
                } else if (text(saved["status"]) == "not-selected") {
                    J skipped = row; put(skipped, "kind", str("not-selected"));
                    put(skipped, "reason", str("strategy " + strategy + " does not check this landing"));
                    append(replayIndex.make_object()["skipped"], skipped);
                } else if (!saved["result_path"].is_null()) {
                    append(replayIndex.make_object()["jobs"], row);
                    writeText(replayJobs / text(row["file"]), readText(jobs / text(row["file"])));
                } else {
                    J skipped = row; put(skipped, "kind", str("not-attempted"));
                    put(skipped, "reason", str("check ancestor has no reusable Result: " + text(saved["status"])));
                    append(replayIndex.make_object()["skipped"], skipped);
                }
            }
            save(replayJobs / "index.json", replayIndex);
            J environment = object();
            for (auto key : {"PATH", "PYTHON", "CONSFLOW_SVA_MONITOR", "CONSFLOW_SBY", "CONSFLOW_YOSYS"}) {
                auto value = veval::fast_refute::task::env(key); if (!value.empty()) put(environment, key, str(value));
            }
            put(environment, "PYTHONDONTWRITEBYTECODE", str("1"));
            J engine = object({{"name", str("sby")}, {"method", str(input.method)}, {"solver", input.solver.empty() ? J() : str(input.solver)},
                {"ladder", ladderJson(input)}});
            save(p.out / "replay/runtime.json", object({{"environment", environment}, {"config", object({
                {"reserve_gb", num(0)}, {"cleanup_s", num(5)}, {"engine", engine}, {"budgets", object({
                    {"replay", object({{"timeout_s", num(0)}, {"memory_gb", J()}})},
                    {"qualification", object({{"timeout_s", J()}})}})}})}}));
            completed(p.run("replay", {(build / "consflow_replay").string(), "--database", databasePath.string(),
                "--jobs", replayJobs.string(), "--work", directory.string(), "--initial-ledger", text(journal.value["qualification_ref"]),
                "--runtime", p.root.string(), "--manifest", (p.out / "replay/runtime.json").string(),
                "--qualifier", (build / "consflow_qualify").string(), "--native-supervisor", binary.string(),
                "--arm", "check", "--reuse-only", "true"}));
            replay = jsonFile(directory / "replay.json"); require(replay["complete"].is_true(), "replay incomplete");
            put(journal.value, "replay_ref", str((directory / "replay.json").string()));
            journal.finish("replay", filesUnder(p.out / "replay"));
        } else replay = jsonFile(text(journal.value["replay_ref"]));
        journal.verify(journal.value["inputs"]);
        const auto failures = numeric(db->rows("SELECT count(*) AS count FROM problems WHERE status='adapter-failed'").front()["count"]);
        closeRun(failures ? "finished-with-errors" : "finished", failures ? "adapter failures retained; independent Jobs completed" : "");
        return failures ? 2 : 0;
    } catch (const Expired &e) {
        if (db && snapshotReady) db->exec("UPDATE problems SET status='pending' WHERE status='running' AND result_path IS NULL");
        closeRun("capped", e.what()); std::cerr << "veval check: " << e.what() << '\n'; return 2;
    } catch (const std::exception &e) {
        closeRun(interrupted() ? "interrupted" : "failed", e.what());
        std::cerr << "veval check: " << e.what() << '\n'; return interrupted() ? 130 : 2;
    }
}
}
