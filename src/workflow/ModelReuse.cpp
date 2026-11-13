#include "ModelReuse.h"
#include "VerificationWorkflow.h"
#include "util/Sha256.h"
#include <algorithm>
#include <map>
#include <regex>
#include <set>

namespace veval::workflow {
namespace {
std::string pairId(const std::string &plain) { return "pair:" + sha256(plain); }
std::string candidateId(const J &landing, const J &target) {
    return sha256(canonical(list({landing["attempt"], target["instance"], target["source_entry"]})));
}
}
bool circularGuarantee(const J &ledger, const std::string &attempt, const std::string &entry) {
    std::map<std::string, J> nodes;
    for (const auto &n : items(ledger["proof_nodes"])) nodes[text(n["proof_id"])] = n;
    std::vector<std::string> queue{"proof:" + attempt}; std::set<std::string> visited;
    for (size_t i = 0; i < queue.size(); ++i) {
        const auto id = queue[i]; if (!visited.insert(id).second) continue;
        auto found = nodes.find(id); if (found == nodes.end()) continue;
        if (text(found->second["source"]) == entry) return true;
        for (const auto &ref : items(found->second["d2"]["support"])) queue.push_back(text(ref));
    }
    return false;
}
Reuse::Reuse(Process &process, Journal &j, Database &d, J run, J inv, Input task, fs::path exe)
    : p(process), journal(j), db(d), runId(std::move(run)), inventory(std::move(inv)), input(std::move(task)), binary(std::move(exe)) {}
void Reuse::importDecision(const fs::path &path) {
    const auto decision = jsonFile(path);
    const auto plain = text(decision["plain_job_id"]), pair = text(decision["pair_id"]);
    require(pair == pairId(plain), "reuse decision identity mismatch");
    const auto prior = db.rows("SELECT decision FROM reuse_state WHERE pair_id=?", {str(pair)});
    if (!prior.empty()) {
        require(equal(parse(text(prior.front()["decision"])), decision), "frozen reuse decision changed");
        // Dynamic evidence is not part of the immutable lowering snapshot.
        // Check its database binding before allowing a cached qualification.
        for (const auto &ref : items(decision["records"])) {
            const auto record = jsonFile(text(ref["path"]));
            const auto saved = db.rows("SELECT * FROM guarantees WHERE id=?", {ref["id"]});
            require(saved.size() == 1 && guaranteeId(record) == text(ref["id"]), "frozen guarantee missing or changed");
            const auto &row = saved.front();
            for (const auto &field : std::vector<std::pair<std::string, J>>{
                {"id", ref["id"]}, {"record_path", ref["path"]}, {"from_entry", record["from"]["entry"]},
                {"from_instance", record["from"]["instance"]}, {"from_attempt", guaranteeSupport(record)["attempt"]},
                {"to_entry", decision["entry"]}, {"to_instance", decision["instance"]}, {"label", record["label"]}})
                require(equal(row[field.first], field.second), "frozen guarantee database binding changed: " + field.first);
        }
        return;
    }
    // The immutable file is the commit point. Re-importing after a crash
    // between file publication and SQLite commit must recover the same set.
    db.begin();
    try {
        for (const auto &candidate : items(decision["candidates"]))
            db.exec("INSERT OR IGNORE INTO guarantee_candidates VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                {candidate["candidate_id"], candidate["from_entry"], candidate["from_instance"], candidate["from_attempt"],
                 decision["instance"], decision["entry"], candidate["status"], candidate["guarantee_id"],
                 str(canonical(candidate["reasons"])), decision["run_id"], decision["decided_s"]});
        for (const auto &ref : items(decision["records"])) {
            const auto record = jsonFile(text(ref["path"]));
            require(guaranteeId(record) == text(ref["id"]) && equal(record["id"], ref["id"]), "frozen guarantee digest mismatch");
            db.exec("INSERT OR IGNORE INTO guarantees VALUES(?,?,?,?,?,?,?,?,?,?)",
                {record["id"], record["from"]["entry"], record["from"]["instance"],
                 guaranteeSupport(record)["attempt"], record["to"]["instance"], decision["entry"],
                 record["label"], ref["path"], decision["run_id"], decision["decided_s"]});
        }
        db.exec("INSERT INTO reuse_state(pair_id,stage,plain_job_id,decision,build_wall_s) VALUES(?,?,?,?,?)",
            {str(pair), str(items(decision["records"]).empty() ? "no-guarantees" : "record-written"), str(plain), str(canonical(decision)), decision["build_wall_s"]});
        if (!items(decision["records"]).empty()) db.exec("UPDATE problems SET pair_id=?,status=? WHERE job_id=?",
            {str(pair), str(text(journal.value["effective"]["reuse"]) == "on" ? "deferred" : "pending"), str(plain)});
        db.commit();
    } catch (...) { db.rollback(); throw; }
}
std::vector<J> Reuse::restore() {
    std::vector<J> rows;
    for (const auto &state : db.rows("SELECT pair_id,build_started_s FROM reuse_state WHERE build_started_s IS NOT NULL"))
        db.exec("UPDATE reuse_state SET build_wall_s=build_wall_s+?,build_started_s=NULL,build_timing_incomplete=1 WHERE pair_id=?",
            {num(std::max(0.0, journal.elapsed() - numeric(state["build_started_s"]))), state["pair_id"]});
    for (const auto &file : filesUnder(p.out / "reuse/decisions")) if (file.extension() == ".json") {
        importDecision(file);
        const auto d = jsonFile(file); const auto stage = "reuse-records-" + text(d["plain_job_id"]);
        if (!journal.done(stage)) {
            std::vector<fs::path> files{file};
            for (const auto &ref : items(d["records"])) files.emplace_back(text(ref["path"]));
            journal.finish(stage, files);
        }
    }
    for (const auto &saved : db.rows("SELECT decision FROM reuse_state WHERE stage='job-registered' ORDER BY pair_id")) {
        auto decision = parse(text(saved["decision"]));
        rows.push_back(jsonFile(p.out / "reuse/variants" / text(decision["variant_id"]) / "selected.json"));
    }
    return rows;
}
J Reuse::freezeDecision(const J &plainRow, const J &ledger) {
    const auto started = monotonic();
    const auto plain = text(plainRow["job_id"]);
    const auto jobPath = p.out / "jobs" / text(plainRow["file"]);
    const auto job = jsonFile(jobPath); const auto &target = job["target"];
    const auto instance = text(target["instance"]), entry = text(target["source_entry"]);
    std::set<std::string> children;
    for (const auto &row : db.rows("SELECT instance FROM instances WHERE parent=?", {str(instance)})) children.insert(text(row["instance"]));
    J candidates = list(); std::vector<J> records;
    Files files; Product product(productPath(job), files); std::set<std::string> labels;
    for (const auto &a : members(product.assumes)) labels.insert(a.first);
    for (const auto &a : members(product.targets)) labels.insert(a.first);
    for (const auto &property : items(ledger["properties"])) {
        if (text(property["entry"]) == entry) continue;
        for (const auto &arm : items(property["arms"])) for (const auto &landing : items(arm["source"]["landings"])) {
            if (!children.count(text(landing["instance"])) || !landing["d2"]["eligible"].is_true() || text(landing["verdict"]) != "proved") continue;
            J candidate = object({{"candidate_id", str(candidateId(landing, target))},
                {"from_entry", property["entry"]}, {"from_instance", landing["instance"]}, {"from_attempt", landing["attempt"]},
                {"status", str("refused")}, {"guarantee_id", J()}, {"reasons", list()}});
            try {
                require(!circularGuarantee(ledger, text(landing["attempt"]), entry), "would-be-circular");
                const auto resultPath = fs::path(text(landing["result_ref"])), requestPath = resultPath.parent_path() / "request.json";
                const auto result = jsonFile(resultPath), sourceJob = jsonFile(requestPath);
                require(!hasGuarantee(result), "one-hop: support itself uses a lifted-guarantee");
                if (bindings.is_null()) {
                    const auto request = p.out / "reuse/bindings-request.json", output = p.out / "reuse/bindings.json";
                    if (!journal.done("reuse-bindings")) {
                        save(request, object({{"sources", inventory["sources"]}, {"top", str(input.top)}}));
                        completed(p.run("reuse-bindings", {binary.string(), "__check-reuse-frontend", request.string(), output.string()}));
                        journal.finish("reuse-bindings", {request, output});
                    }
                    bindings = jsonFile(output);
                }
                const auto edge = bindings["edges"][text(landing["instance"])];
                require(!edge.is_null() && text(edge["parent"]) == instance, "binding-not-a-rename: no original-instance edge");
                auto record = buildGuarantee(result, resultPath, sourceJob, job, jobPath, product, edge, landing["d2"]["tier"]);
                const auto label = text(record["label"]);
                require(std::regex_match(label, std::regex("[A-Za-z_][A-Za-z0-9_]*")) && !labels.count(label), "guarantee-label-collision-or-unsupported-name: " + label);
                // Parse and elaborate the real generated wrapper before making
                // a usable decision. This checks hierarchical parent names too.
                const auto probe = p.out / "reuse/validation" / text(candidate["candidate_id"]);
                const auto variant = probe / productPath(job).filename();
                writeText(variant, guaranteeVariant(readText(productPath(job)), {record}));
                J sources = inventory["design"]; append(sources, str(variant.string()));
                save(probe / "request.json", object({{"action", str("validate")}, {"sources", sources}, {"top", target["top"]}}));
                const auto receipt = p.run("reuse-validate", {binary.string(), "__check-reuse-frontend", (probe / "request.json").string(), (probe / "validated.json").string()});
                if (text(receipt["status"]) == "timeout" || interrupted()) completed(receipt);
                require(text(receipt["status"]) == "completed", "mapped-sentence-frontend-rejected: " + text(receipt["directory"]));
                journal.finish("reuse-validation-" + text(candidate["candidate_id"]), filesUnder(probe));
                labels.insert(label);
                put(candidate, "status", str("built")); put(candidate, "guarantee_id", record["id"]);
                records.push_back(std::move(record));
            } catch (const Expired &) { throw; }
              catch (const std::exception &e) {
                if (interrupted()) throw;
                append(candidate.make_object()["reasons"], str(e.what()));
            }
            append(candidates, candidate);
        }
    }
    std::sort(records.begin(), records.end(), [](const J &a, const J &b) { return text(a["id"]) < text(b["id"]); });
    J references = list(), ids = list();
    for (const auto &record : records) {
        const auto path = p.out / "reuse/records" / (text(record["id"]) + ".json");
        save(path, record); append(references, object({{"id", record["id"]}, {"path", str(path.string())}})); append(ids, record["id"]);
    }
    J decision = object({{"pair_id", str(pairId(plain))}, {"plain_job_id", str(plain)}, {"plain_row", plainRow},
        {"instance", target["instance"]}, {"entry", target["source_entry"]}, {"records", references}, {"candidates", candidates},
        {"variant_id", records.empty() ? J() : str(sha256(canonical(list({str(plain), ids}))))},
        {"run_id", runId}, {"decided_s", num(journal.elapsed())}, {"build_wall_s", num(monotonic() - started)}});
    const auto path = p.out / "reuse/decisions" / (plain + ".json"); save(path, decision);
    std::vector<fs::path> outputs{path}; for (const auto &ref : items(references)) outputs.emplace_back(text(ref["path"]));
    journal.finish("reuse-records-" + plain, outputs); importDecision(path);
    db.exec("UPDATE reuse_state SET build_wall_s=? WHERE plain_job_id=?", {num(monotonic() - started), str(plain)});
    return decision;
}
J Reuse::finish(const J &decision) {
    if (items(decision["records"]).empty()) return J();
    const auto variantId = text(decision["variant_id"]), pair = text(decision["pair_id"]);
    const auto directory = p.out / "reuse/variants" / variantId;
    auto state = db.rows("SELECT * FROM reuse_state WHERE pair_id=?", {str(pair)}).front();
    if (text(state["stage"]) == "job-registered") return jsonFile(directory / "selected.json");
    if (!state["build_started_s"].is_null()) {
        db.exec("UPDATE reuse_state SET build_wall_s=build_wall_s+?,build_timing_incomplete=1 WHERE pair_id=?",
            {num(std::max(0.0, journal.elapsed() - numeric(state["build_started_s"]))), str(pair)});
    }
    const auto started = journal.elapsed();
    db.exec("UPDATE reuse_state SET build_started_s=? WHERE pair_id=?", {num(started), str(pair)});
    struct Cost {
        Database &db; Journal &journal; std::string pair; double started;
        ~Cost() {
            try { db.exec("UPDATE reuse_state SET build_wall_s=build_wall_s+?,build_started_s=NULL WHERE pair_id=?",
                    {num(std::max(0.0, journal.elapsed() - started)), str(pair)}); }
            catch (...) {} // Preserve the original failure; recovery retains the open clock.
        }
    } cost{db, journal, pair, started};
    const auto job = jsonFile(p.out / "jobs" / text(decision["plain_row"]["file"]));
    if (!journal.done("reuse-variant-" + variantId)) {
        std::vector<J> records;
        for (const auto &ref : items(decision["records"])) records.push_back(jsonFile(text(ref["path"])));
        writeText(directory / "products" / productPath(job).filename(), guaranteeVariant(readText(productPath(job)), records));
        journal.finish("reuse-variant-" + variantId, filesUnder(directory / "products"));
    }
    db.exec("UPDATE reuse_state SET stage='variant-written' WHERE pair_id=?", {str(pair)});
    if (!journal.done("reuse-jobs-" + variantId)) {
        std::vector<std::string> command{nativeHelper(binary, "consflow_jobs", "CONSFLOW_JOBS"),
            "--out", (directory / "products").string(), "--log", (p.out / "transport/log").string(),
            "--jobs", (directory / "jobs").string(), "--engine", "sby", "--method", input.method,
            "--solver", input.solver.empty() ? "none" : input.solver, "--no-memory-limit", "--instance", text(decision["instance"]),
            "--ladder", canonical(ladderJson(input)), "--binary", binary.string()};
        for (const auto &file : strings(inventory["design"])) command.insert(command.end(), {"--design", file});
#ifdef __APPLE__
        command.push_back("--inherit-process-session");
#endif
        completed(p.run("reuse-jobs", command));
        J selected;
        const auto generated = jsonFile(directory / "jobs/index.json");
        for (auto row : items(generated["jobs"]))
            if (equal(row["source_entry"], decision["entry"])) {
                require(selected.is_null(), "ambiguous guarded Job");
                put(row, "file", str((directory / "jobs" / text(row["file"])).string())); selected = row;
            }
        require(!selected.is_null() && text(selected["job_id"]) != text(decision["plain_job_id"]), "guarded Job identity unavailable");
        save(directory / "selected.json", selected);
        auto outputs = filesUnder(directory / "jobs"); outputs.push_back(directory / "selected.json");
        journal.finish("reuse-jobs-" + variantId, outputs);
    }
    const auto selected = jsonFile(directory / "selected.json"), guarded = jsonFile(text(selected["file"]));
    J guarantees = list(); for (const auto &ref : items(decision["records"])) append(guarantees, ref["id"]);
    db.begin();
    try {
        const auto &t = guarded["target"];
        db.exec("INSERT OR IGNORE INTO problems(job_id,source_entry,instance,module,sentence_sha256,context,engine,status,first_run_id,guarantees,variant_id,plain_job_id,pair_id) VALUES(?,?,?,?,?,?,?,'pending',?,?,?,?,?)",
            {guarded["job_id"], t["source_entry"], t["instance"], t["module"], t["sentence_sha256"], str("module:" + text(t["instance"])),
             str(canonical(guarded["engine"])), runId, str(canonical(guarantees)), str(variantId), decision["plain_job_id"], str(pair)});
        db.exec("UPDATE reuse_state SET stage='job-registered' WHERE pair_id=?", {str(pair)});
        db.commit();
    } catch (...) { db.rollback(); throw; }
    return selected;
}
J Reuse::prepare(const J &plainRow, const J &ledger) {
    const auto rows = db.rows("SELECT decision FROM reuse_state WHERE plain_job_id=?", {plainRow["job_id"]});
    const auto decision = rows.empty() ? freezeDecision(plainRow, ledger) : parse(text(rows.front()["decision"]));
    return finish(decision);
}
}
