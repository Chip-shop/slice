// Reinterpret saved root answers with a newer qualifier. No solver calls.
#include "Replay.h"
#include <iostream>
#include <cmath>
#include <set>
namespace veval::result_validation {
static void need(bool ok, const std::string &why) {
    if (!ok) throw std::runtime_error(why);
}
static int refresh(int argc, char **argv) {
    std::map<std::string, std::string> args;
    for (int i = 1; i < argc; i += 2) {
        need(i + 1 < argc, "missing option value");
        auto key = std::string(argv[i]);
        need(key == "--replay" || key == "--qualification" || key == "--out", "unknown option");
        need(args.emplace(key, argv[i + 1]).second, "duplicate option");
    }
    for (auto key : {"--replay", "--qualification", "--out"}) need(!args[key].empty(), "missing option");
    need(!fs::exists(args["--out"]), "use a fresh output file");
    Files files;
    auto replay = files.json(args["--replay"]), ledger = files.json(args["--qualification"]);
    auto audit = files.json(args["--qualification"] + ".qualification.json");
    need(text(replay["schema"]) == "consflow-lift-replay/1" && replay["complete"].is_true() &&
             replay["reason"].is_null(), "incomplete/unsupported old replay");
    need(text(ledger["schema"]) == "consflow-lift/1" &&
             equal(ledger["run"]["id"], replay["arm_id"]) &&
             equal(ledger["run"]["design_under_study"], replay["design_under_study"]),
         "qualification schema/arm/root differs");
    need(audit.is_object() && audit["reason"].is_null() &&
             audit["stages"].is_array() && !items(audit["stages"]).empty(), "incomplete qualification audit");
    double wall = 0;
    for (const auto &stage : items(audit["stages"])) {
        need(stage["reason"].is_null() && stage["wall_s"].is_number(), "failed qualification stage");
        auto elapsed = std::stod(stage["wall_s"].value);
        need(std::isfinite(elapsed) && elapsed >= 0, "invalid qualification wall time");
        wall += elapsed;
    }
    std::map<std::string, J> landings;
    for (const auto &property : items(ledger["properties"]))
        for (const auto &arm : items(property["arms"])) {
            need(equal(arm["arm_id"], replay["arm_id"]), "mixed qualification arms");
            for (auto landing : items(arm["source"]["landings"])) {
                put(landing, "entry", property["entry"]);
                need(landings.emplace(text(landing["attempt"]), landing).second, "ambiguous attempt");
            }
        }
    size_t checked = 0, upgraded = 0;
    J changes = list();
    auto chains = replay["chains"];
    for (auto &chain : chains.make_array()) {
        if (text(chain["stop_reason"]) != "root-reached" || chain["root_context"]["confirmed"].is_true()) continue;
        need(text(chain["source_effect"]["source_status"]) == "refuted-below" &&
                 equal(chain["stopped_at"], replay["design_under_study"]), "inconsistent root chain");
        auto terminal = chain["candidate"];
        if (!items(chain["ladder"]).empty()) {
            terminal = *std::prev(items(chain["ladder"]).end());
            need(equal(terminal["instance"], replay["design_under_study"]), "terminal rung is not root");
        }
        else need(chain["starting_at_root"].is_true(), "missing terminal root attempt");
        const auto resultPath = text(terminal["result_ref"]);
        need(!resultPath.empty(), "missing root Result");
        auto result = files.json(resultPath);
        auto id = text(result["identity"]["attempt_id"]);
        need(text(terminal["attempt_id"]) == id &&
                 (terminal["job_id"].is_null() || equal(terminal["job_id"], result["identity"]["job_id"])),
             "terminal attempt/Job differs from saved Result");
        need(replayCandidate(result) && text(result["schema"]) == "consflow-result/2" &&
                 equal(result["target"]["instance"], replay["design_under_study"]) &&
                 equal(result["target"]["source_entry"], chain["entry"]), "root Result identity/verdict differs");
        auto found = landings.find(id);
        need(found != landings.end(), "fresh qualification omitted root attempt " + id);
        const auto &l = found->second;
        need(text(l["result_ref"]) == resultPath && equal(l["entry"], chain["entry"]) &&
                 equal(l["instance"], replay["design_under_study"]) &&
                 equal(l["job_id"], result["identity"]["job_id"]) &&
                 text(l["outcome"]) == "completed" && text(l["verdict"]) == "refuted" &&
                 l["root_context"].is_object(), "fresh root landing differs");
        put(chain, "root_context", l["root_context"]);
        put(chain, "root_qualification_ref", str(fs::absolute(args["--qualification"]).string()));
        bool confirmed = l["root_context"]["confirmed"].is_true();
        need(!confirmed || (equal(l["root_context"]["instance"], replay["design_under_study"]) &&
                              l["root_context"]["reasons"].is_array() &&
                              items(l["root_context"]["reasons"]).empty()), "inconsistent root confirmation");
        auto status = replayEffect("root-reached", confirmed);
        put(chain.make_object()["source_effect"], "source_status", str(status));
        if (confirmed) {
            auto entry = text(chain["entry"]);
            auto &state = replay.make_object()["source_states"].make_object()[entry];
            need(state.is_object(), "source state missing");
            put(state, "status", str(mergeReplayState(text(state["status"]), status)));
            ++upgraded;
        }
        ++checked;
        append(changes, object({{"entry", chain["entry"]}, {"attempt", str(id)},
                               {"confirmed", boolean(confirmed)}, {"result_ref", str(resultPath)}}));
    }
    put(replay, "chains", chains);
    put(replay, "root_refresh", object({{"prior_replay", str(fs::absolute(args["--replay"]).string())},
         {"qualification", str(fs::absolute(args["--qualification"]).string())},
         {"checked", num(checked)}, {"upgraded", num(upgraded)}, {"remaining", num(checked - upgraded)},
         {"qualification_wall_s", num(wall)}, {"new_solver_jobs", num(0)}, {"changes", changes}}));
    save(args["--out"], replay);
    std::cout << checked << " saved root chains checked; " << upgraded << " newly confirmed; "
              << checked - upgraded << " still unconfirmed; no new solver jobs\n";
    return 0;
}
}
int main(int argc, char **argv) {
    try { return veval::result_validation::refresh(argc, argv); }
    catch (const std::exception &e) { std::cerr << "refresh: " << e.what() << '\n'; return 2; }
}
