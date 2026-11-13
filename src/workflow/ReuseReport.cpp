#include "ReuseReport.h"
#include "result_validation/ProvenGuarantee.h"
#include <map>
#include <set>

namespace veval::workflow {
J reuseCommandCosts(const J &commands) {
    J costs = object(); std::set<std::string> seen;
    for (const auto &command : items(commands)) {
        if (text(command["stage"]) != "attempt" || !seen.insert(text(command["directory"])).second) continue;
        const auto args = strings(command["argv"]); std::string id;
        for (size_t i = 0; i + 1 < args.size(); ++i) if (args[i] == "--job") id = fs::path(args[i + 1]).stem().string();
        if (id.empty()) continue;
        auto &cost = costs.make_object()[id];
        put(cost, "measured_wall_s", num(numeric(cost["measured_wall_s"]) + numeric(command["wall_s"])));
        put(cost, "incomplete", boolean(cost["incomplete"].is_true() || !command["wall_s"].is_number() || command["timing_incomplete"].is_true()));
        append(cost.make_object()["commands"], object({{"ref", str((fs::path(text(command["directory"])) / "command.json").string())},
            {"status", command["status"]}, {"timeout_scope", command["timeout_scope"]}, {"wall_s", command["wall_s"]}}));
    }
    return costs;
}
namespace {
J solverTime(const J &result) {
    double total = 0; bool found = false;
    for (const auto &stage : items(result["timing"]["stages"])) if (stage["solving_s"].is_number()) {
        total += numeric(stage["solving_s"]); found = true;
    }
    return found ? num(total) : J();
}
J attempt(Database &db, const J &id, const J &costs) {
    if (id.is_null()) return J();
    const auto rows = db.rows("SELECT * FROM problems WHERE job_id=?", {id});
    if (rows.empty()) return J();
    const auto &row = rows.front(); J result, receipt;
    if (truth(row["result_path"])) result = jsonFile(text(row["result_path"]));
    if (truth(row["command_ref"])) receipt = jsonFile(text(row["command_ref"]));
    const auto &cost = costs[text(id)];
    J report = object({{"status", row["status"]}, {"outcome", result["outcome"]}, {"verdict", result["verdict"]},
        {"solver_s", solverTime(result)}, {"wall_s", cost.is_null() ? result["timing"]["elapsed_s"] : cost["incomplete"].is_true() ? J() : cost["measured_wall_s"]},
        {"reason", result["reason"].is_null() ? receipt["reason"] : result["reason"]},
        {"attempt", row["attempt_id"]}, {"result_ref", row["result_path"]}, {"command_ref", row["command_ref"]},
        {"command_status", receipt["status"]}, {"timeout_scope", receipt["timeout_scope"]},
        {"command_costs", cost["commands"]}, {"measured_wall_s", cost["measured_wall_s"]},
        {"timing_incomplete", boolean(cost["incomplete"].is_true() || items(cost["commands"]).size() > 1)}});
    if (text(receipt["status"]) == "timeout") put(report, "stop_reason", str("whole-command deadline exhausted"));
    if (text(receipt["status"]) == "interrupted") put(report, "stop_reason", str("command interrupted; unfinished work remains pending"));
    return report;
}
J guarantees(Database &db, const J &decision) {
    J out = list();
    for (const auto &ref : items(decision["records"])) {
        const auto rows = db.rows("SELECT * FROM guarantees WHERE id=?", {ref["id"]});
        if (rows.empty()) continue;
        const auto &row = rows.front(); const auto record = jsonFile(text(row["record_path"]));
        const auto &support = guaranteeSupport(record);
        append(out, object({{"id", row["id"]}, {"from_entry", row["from_entry"]}, {"from_instance", row["from_instance"]},
            {"label", row["label"]}, {"support_tier", support["tier"]}, {"support_attempt", row["from_attempt"]},
            {"support_solver_s", solverTime(jsonFile(text(support["result_ref"])))}, {"built_s", row["built_s"]}}));
    }
    return out;
}
}
J reuseProperty(Database &db, const std::string &entry, const std::string &mode, const J &costs, std::ostream &out) {
    J pairs = list(), refused = list();
    for (const auto &state : db.rows("SELECT r.* FROM reuse_state r JOIN problems p ON p.job_id=r.plain_job_id WHERE p.source_entry=? ORDER BY p.instance", {str(entry)})) {
        const auto decision = parse(text(state["decision"])); if (items(decision["records"]).empty()) continue;
        const auto guarded = db.rows("SELECT job_id FROM problems WHERE plain_job_id=?", {state["plain_job_id"]});
        const auto guardedId = guarded.empty() ? J() : guarded.front()["job_id"];
        J row = object({{"instance", decision["instance"]}, {"pair_id", state["pair_id"]},
            {"plain_job_id", state["plain_job_id"]}, {"guarded_job_id", guardedId}, {"variant_id", decision["variant_id"]},
            {"generation_stage", state["stage"]}, {"guarantees", guarantees(db, decision)},
            {"plain", attempt(db, state["plain_job_id"], costs)}, {"guarded", attempt(db, guardedId, costs)},
            {"build_wall_s", state["build_wall_s"]}, {"first_guarantee_s", decision["decided_s"]}});
        put(row, "build_timing_incomplete", boolean(numeric(state["build_timing_incomplete"]) != 0 || !state["build_started_s"].is_null()));
        bool complete = mode == "compare" && !row["build_timing_incomplete"].is_true();
        for (auto side : {"plain", "guarded"}) complete = complete && truth(row[side]["outcome"]) &&
            text(row[side]["status"]) != "pending" && !row[side]["timing_incomplete"].is_true();
        put(row, "comparison_complete", boolean(complete));
        out << "  reuse " << text(row["instance"]) << ':';
        double support = 0; std::set<std::string> attempts;
        for (const auto &g : items(row["guarantees"])) {
            out << ' ' << text(g["label"]);
            if (attempts.insert(text(g["support_attempt"])).second) support += numeric(g["support_solver_s"]);
        }
        put(row, "support_solver_s", num(support));
        for (auto key : {"guarded", "plain"}) {
            const auto &a = row[key];
            out << "  " << key << '=' << text(a["verdict"], text(a["status"], "not-registered"));
            if (a["solver_s"].is_number()) out << ' ' << numeric(a["solver_s"]) << "s";
            if (mode == "compare" && a["wall_s"].is_number()) out << " wall=" << numeric(a["wall_s"]) << "s";
        }
        if (mode == "compare") out << "  Q=" << support << "s build=" << numeric(row["build_wall_s"]) << "s";
        out << '\n'; append(pairs, row);
    }
    for (const auto &row : db.rows("SELECT from_entry,from_instance,to_instance,reasons FROM guarantee_candidates WHERE to_entry=? AND status='refused' ORDER BY candidate_id", {str(entry)})) {
        J item = row; put(item, "reasons", parse(text(row["reasons"]))); append(refused, item);
    }
    return object({{"mode", str(mode)}, {"pairs", pairs}, {"candidates_refused", refused},
        {"reason", items(pairs).empty() && items(refused).empty() ? str(mode == "off" ? "reuse disabled" : "no eligible direct-child proof available before this landing was attempted or decided") : J()}});
}
J reuseSummary(Database &db, const std::string &mode, std::ostream &out) {
    auto totals = db.rows("SELECT count(*) AS candidates,sum(status='built') AS built,sum(status='refused') AS refused FROM guarantee_candidates").front();
    J reasons = object();
    for (const auto &row : db.rows("SELECT reasons FROM guarantee_candidates WHERE status='refused'")) {
        const auto why = parse(text(row["reasons"]));
        for (const auto &reason : items(why)) {
            auto key = text(reason); key = key.substr(0, key.find(':'));
            put(reasons, key, num(numeric(reasons[key]) + 1));
        }
    }
    put(totals, "refused_by_reason", reasons);
    auto jobs = db.rows("SELECT count(*) AS guarded_jobs,sum(status='refuted-under-guarantee') AS refuted_under_guarantee FROM problems WHERE plain_job_id IS NOT NULL").front();
    for (const auto &v : members(jobs)) put(totals, v.first, v.second);
    J support = list(); double total = 0;
    for (const auto &row : db.rows("SELECT from_attempt,count(*) AS uses_count,min(record_path) AS record_path FROM guarantees GROUP BY from_attempt ORDER BY from_attempt")) {
        const auto record = jsonFile(text(row["record_path"]));
        const auto &ref = guaranteeSupport(record);
        const auto time = solverTime(jsonFile(text(ref["result_ref"]))); total += numeric(time);
        append(support, object({{"attempt", row["from_attempt"]}, {"references", row["uses_count"]},
            {"shared", boolean(numeric(row["uses_count"]) > 1)}, {"solver_s", time}, {"result_ref", ref["result_ref"]}}));
    }
    put(totals, "support_attempts", support); put(totals, "unique_support_solver_s", num(total));
    put(totals, "mode", str(mode));
    put(totals, "comparison", str("same-run diagnostic; shared support proofs, not independent experimental arms"));
    put(totals, "replay_policy", str("plain evidence only"));
    out << "reuse: candidates=" << numeric(totals["candidates"]) << " built=" << numeric(totals["built"])
        << " refused=" << numeric(totals["refused"]) << " guarded-jobs=" << numeric(totals["guarded_jobs"])
        << " refuted-under-guarantee=" << numeric(totals["refuted_under_guarantee"]) << '\n';
    if (mode == "compare") out << "Comparison is a same-run diagnostic with shared Q proofs; unique Q solving=" << total
        << "s. Per-pair Q costs must not be summed across shared attempts.\n";
    return totals;
}
}
