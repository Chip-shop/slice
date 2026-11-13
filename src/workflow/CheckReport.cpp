#include "CheckReport.h"
#include "ReuseReport.h"
#include "result_validation/Replay.h"
#include <algorithm>
#include <iostream>
#include <map>
#include <sstream>

namespace veval::workflow {
namespace {
bool decidedStatus(const std::string &status) {
    return status == "verified" || status == "refuted" || status == "conflict";
}
J decision(const J &source, const J &replay, const std::string &entry,
           const std::string &status, double active, const J &qualification) {
    if (status == "conflict") {
        // A conflict is attributable to both sides, not to one chosen winner.
        return object({{"active_s", num(active)}, {"status", str(status)},
            {"landings", source["landings"]}, {"replay_chains", replay["chains"]},
            {"qualification_ref", qualification}});
    }
    auto chosen = source["used_landing"];
    auto tier = source["tier"], reference = qualification;
    if (status == "refuted") {
        chosen = J(); tier = J();
        for (const auto &landing : items(source["landings"]))
            if (text(landing["verdict"]) == "refuted" && landing["root_context"]["confirmed"].is_true()) {
                chosen = landing; tier = landing["d2"]["tier"]; break;
            }
    }
    // A replay may supply newly qualified ancestor evidence. Keep the exact
    // qualification that made that rung usable, not the previous queue fold.
    if (chosen.is_null()) for (const auto &chain : items(replay["chains"]))
        if (text(chain["entry"]) == entry && text(chain["source_effect"]["source_status"]) == status)
            for (const auto &rung : items(chain["ladder"]))
                if ((status == "verified" && rung["d2"]["eligible"].is_true()) ||
                    (status == "refuted" && text(rung["instance"]) == text(replay["design_under_study"]))) {
                    chosen = object({{"instance", rung["instance"]}, {"attempt", rung["attempt_id"]}});
                    tier = rung["tier"]; reference = rung["qualification_ref"];
                }
    require(truth(chosen["instance"]) && truth(chosen["attempt"]), "decided source has no attributable evidence: " + entry);
    return object({{"active_s", num(active)}, {"status", str(status)},
        {"instance", chosen["instance"]}, {"tier", tier}, {"attempt", chosen["attempt"]},
        {"qualification_ref", reference}});
}
}
void publishReport(Process &process, Journal &journal, Database &db, const J &inventory,
                   const J &index, const J &ledger, const J &replay, const std::string &runStatus) {
    std::map<std::pair<std::string,std::string>,J> environments;
    if(!db.rows("SELECT 1 FROM sqlite_master WHERE name='environment_dependencies'").empty())
        for(const auto &r:db.rows("SELECT * FROM environment_dependencies"))
            environments[{text(r["entry"]),text(r["instance"])}]=r;
    std::map<std::string, J> qualified;
    std::map<std::pair<std::string, std::string>, J> ownership;
    for (const auto &row : db.readDischarge()) ownership[{text(row["property"]), text(row["instance"])}] = row;
    for (const auto &p : items(ledger["properties"]))
        if (!items(p["arms"]).empty()) qualified[text(p["entry"])] = (*items(p["arms"]).begin())["source"];
    std::map<std::string, std::vector<J>> jobs, skips;
    for (const auto &row : items(index["jobs"])) jobs[text(row["source_entry"])].push_back(row);
    for (const auto &row : items(index["skipped"])) skips[text(row["source_entry"])].push_back(row);
    J previous;
    if (fs::exists(process.out / "check.json")) previous = jsonFile(process.out / "check.json");
    std::map<std::string, J> prior;
    for (const auto &p : items(previous["properties"])) prior[text(p["entry"])] = p;
    J rows = list(), counts = object(); std::ostringstream readable;
    // Entries refused before transport, with the frontend's reason.
    const bool refusalsKnown = !db.rows("SELECT 1 FROM sqlite_master WHERE name='source_properties'").empty();
    const auto reuseCosts = reuseCommandCosts(journal.value["commands"]);
    double backendWall = 0, attemptWall = 0;
    readable << "veval check: " << runStatus << '\n';
    const auto &effective = journal.value["effective"];
    const auto strategy = text(effective["strategy"], "auto"), root = text(journal.value["design_under_study"]);
    if (!effective.is_null())
        readable << "strategy=" << strategy << "  placement=" << text(effective["placement"]) << "  reuse="
                 << text(effective["reuse"]) << "  method=" << text(effective["method"]) << '\n';
    for (const auto &property : items(inventory["properties"])) {
        auto entry = text(property["entry"]), kind = text(property["kind"]);
        J source = qualified.count(entry) ? qualified.at(entry) : object();
        auto status = kind == "assume" ? "assume-only" : index.is_null() ? "unknown" : jobs[entry].empty() ? "not-generated" : text(source["status"], "unknown");
        auto effect = text(replay["source_states"][entry]["status"]);
        if (kind == "assert" && !effect.empty()) status = mergeReplayState(status, effect);
        put(source, "entry", str(entry)); put(source, "kind", str(kind)); put(source, "status", str(status));
        J skipped = list(), progress = list(), premises = list();
        for (const auto &s : skips[entry]) append(skipped, s);
        auto problems = db.rows("SELECT job_id,instance,status,result_path,command_ref,first_result_s FROM problems WHERE source_entry=? ORDER BY instance,job_id", {str(entry)});
        // The landings generated for this source and how many the strategy
        // checks; a source with none selected was not checked by this run.
        size_t belowTop = 0, selected = 0; bool atTop = false;
        for (const auto &row : jobs[entry]) { if (text(row["instance"]) == root) atTop = true; else ++belowTop; }
        for (const auto &problem : problems) if (text(problem["status"]) != "not-selected") ++selected;
        put(source, "candidates", object({{"below_top", num(belowTop)}, {"top", boolean(atTop)}, {"selected", num(selected)}}));
        const auto chosen = strings(journal.value["configuration"]["properties"]);
        if (kind == "assert" && !chosen.empty() &&
            std::find(chosen.begin(), chosen.end(), entry.substr(entry.rfind('.') + 1)) == chosen.end()) {
            status = "not-selected"; put(source, "status", str(status));
            put(source, "reason", str("not in this run's --property selection"));
        } else if (kind == "assert" && strategy != "auto" && !jobs[entry].empty() && !selected) {
            status = "not-selected"; put(source, "status", str(status));
            put(source, "reason", str(strategy == "top" ? "no Top landing was generated for this source"
                : "no complete below-top landing was generated; this source is checked only at Top"));
        }
        J first;
        for (const auto &problem : problems) {
            append(progress, problem);
            auto time = problem["first_result_s"];
            if (time.is_number() && (first.is_null() || numeric(time) < numeric(first))) first = time;
            if (text(problem["result_path"]).empty()) continue;
            auto result = jsonFile(text(problem["result_path"]));
            backendWall += numeric(result["timing"]["phases"]["backend"]);
            attemptWall += numeric(result["timing"]["elapsed_s"]);
            J assumptions = list();
            for (const auto &p : items(result["premises"])) {
                J actual = p;
                const auto found = ownership.find({text(p["source_entry"]), text(problem["instance"])});
                if (found != ownership.end()) put(actual, "lowering_discharge", found->second);
                append(assumptions, actual);
            }
            append(premises, object({{"instance", problem["instance"]}, {"job_id", problem["job_id"]},
                {"outcome", result["outcome"]}, {"verdict", result["verdict"]}, {"bound", result["evidence"]["bound"]},
                {"reason", result["reason"]}, {"verdict_reason", result["verdict_reason"]}, {"engine", result["config"]["effective"]},
                {"premises", assumptions}, {"result_ref", problem["result_path"]}}));
        }
        put(source, "skipped", skipped); put(source, "problems", progress); put(source, "attempts", premises);
        put(source, "first_result_s", prior.count(entry) && !prior[entry]["first_result_s"].is_null() ? prior[entry]["first_result_s"] : first);
        const auto published = journal.elapsed();
        J currentDecision = decidedStatus(status)
            ? decision(source, replay, entry, status, published, journal.value["qualification_ref"]) : J();
        J firstDecision = prior.count(entry) ? prior[entry]["first_decision"] : J();
        if (firstDecision.is_null()) firstDecision = currentDecision;
        put(source, "first_decision", firstDecision);
        put(source, "decided_s", firstDecision["active_s"]);
        if (status == "unknown" && source["reason"].is_null()) put(source, "reason", str("awaiting usable evidence; see problems and landings"));
        if (status == "not-generated") {
            put(source, "reason", str("source assertion not checked: no executable obligation generated; see skipped reasons"));
            if (refusalsKnown)
                for (const auto &row : db.rows("SELECT reason FROM source_properties WHERE entry=? AND status='refused'", {str(entry)}))
                    put(source, "reason", str("refused before transport: " + text(row["reason"])));
        }
        if (index.is_null() && kind != "assume") put(source, "reason", str("job generation incomplete: " + text(journal.value["reason"])));
        if (!prior.count(entry) || text(prior[entry]["status"]) != status) {
            J event = currentDecision.is_null() ? object({{"status", str(status)},
                {"active_s", num(published)}, {"qualification_ref", journal.value["qualification_ref"]}}) : currentDecision;
            put(event, "entry", str(entry));
            append(journal.value.make_object()["events"], event);
            std::cout << entry << "  " << status << std::endl;
        }
        put(counts, status, num(numeric(counts[status]) + 1));
        readable << entry << "  " << status;
        if (truth(source["reason"])) readable << "  " << text(source["reason"]);
        if (source["first_result_s"].is_number()) readable << "  first=" << numeric(source["first_result_s"]) << "s";
        if (!firstDecision.is_null()) {
            readable << "  decided=" << numeric(firstDecision["active_s"]) << "s";
            if (truth(firstDecision["instance"])) readable << " by " << text(firstDecision["instance"]);
            if (truth(firstDecision["tier"])) readable << "  tier=" << text(firstDecision["tier"]);
            if (truth(source["used_landing"]) && (!equal(firstDecision["instance"], source["used_landing"]["instance"]) ||
                !equal(firstDecision["tier"], source["tier"]))) {
                readable << "  now by " << text(source["used_landing"]["instance"]);
                if (truth(source["tier"])) readable << "  tier=" << text(source["tier"]);
            }
        } else {
            if (truth(source["used_landing"])) readable << "  by " << text(source["used_landing"]["instance"]);
            if (truth(source["tier"])) readable << "  tier=" << text(source["tier"]);
        }
        if (status == "not-generated") for (const auto &s : skips[entry]) readable << "  " << text(s["reason"]);
        readable << '\n';
        for (const auto &landing : items(source["landings"])) {
            readable << "  " << text(landing["instance"]) << ": " << text(landing["verdict"], text(landing["outcome"]))
                     << "  tier=" << text(landing["d2"]["tier"], "not-evaluated");
            for (const auto &reason : items(landing["d2"]["reasons"])) readable << "  " << text(reason);
            readable << '\n';
        }
        for (const auto &problem : problems) if (problem["result_path"].is_null())
            readable << "  " << text(problem["instance"]) << ": " << text(problem["status"])
                     << "  no backend Result" << (truth(problem["command_ref"]) ? "; see " + text(problem["command_ref"]) : "") << '\n';
        for (const auto &attempt : items(premises)) {
            if (text(attempt["instance"]) != text(source["used_landing"]["instance"])) continue;
            readable << "  premises:";
            for (const auto &p : items(attempt["premises"])) {
                readable << ' ' << text(p["label"], text(p["kind"]));
                if (truth(p["lowering_discharge"])) {
                    readable << "(lowering=" << text(p["lowering_discharge"]["classification"]);
                    if (numeric(p["lowering_discharge"]["granted_over_driven"])) readable << ", granted-over-driven";
                    readable << ')';
                }
            }
            readable << '\n';
        }
        for (const auto &chain : items(replay["chains"])) if (text(chain["entry"]) == entry)
            readable << "  replay: " << text(chain["stop_reason"]) << ' ' << text(chain["stopped_at"]) << '\n';
        auto annotatedLandings=source["landings"];
        for(auto &landing:annotatedLandings.make_array()) {
            auto it=environments.find({entry,text(landing["instance"])});
            if(it==environments.end())continue;
            const auto &e=it->second;
            put(landing,"environment_missing",e["missing"].is_null()?J():boolean(numeric(e["missing"])!=0));
            put(landing,"environment_status",e["status"]);
            put(landing,"environment_ports",parse(text(e["ports"],"[]")));
        }
        put(source,"landings",annotatedLandings);
        put(source, "reuse", reuseProperty(db, entry, text(journal.value["effective"]["reuse"], "off"), reuseCosts, readable));
        append(rows, source);
    }
    auto totals = db.rows("SELECT count(*) AS total,sum(status='reused') AS reused,"
        "sum(status='skipped-decided') AS skipped_decided,sum(status='unsupported') AS unsupported,"
        "sum(status='adapter-failed') AS adapter_failed,sum(status='not-selected') AS not_selected FROM problems").front();
    J report = object({{"schema", str("veval-check-report/1")}, {"status", str(runStatus)},
        {"properties", rows}, {"counts", counts}, {"problems", totals}, {"active_s", num(journal.elapsed())},
        {"reason", journal.value["reason"]}, {"source_total", num(items(rows).size())},
        {"backend_wall_s", num(backendWall)}, {"attempt_wall_s", num(attemptWall)}, {"capped", boolean(runStatus == "capped")},
        {"timing_incomplete", journal.value["timing_incomplete"]}, {"qualification_ref", journal.value["qualification_ref"]},
        {"replay", replay}, {"events", journal.value["events"]}, {"configuration", effective}});
    put(report, "reuse", reuseSummary(db, text(journal.value["effective"]["reuse"], "off"), readable));
    save(process.out / "check.json", report);
    readable << "sources=" << items(rows).size() << "  problems=" << numeric(totals["total"])
             << "  reused=" << numeric(totals["reused"]) << "  skipped-decided=" << numeric(totals["skipped_decided"])
             << "  adapter-failed=" << numeric(totals["adapter_failed"])
             << (strategy != "auto" ? "  not-selected=" + std::to_string(static_cast<long>(numeric(totals["not_selected"]))) : std::string())
             << "  backend=" << backendWall << "s\n";
    writeText(process.out / "check.txt", readable.str());
    journal.flush();
}
}
