#include "result_validation/LoweringDatabase.h"
#include "result_validation/ProofDependencies.h"
#include "result_validation/ResultLedger.h"
#include "result_validation/Replay.h"
#include "result_validation/SourceCorrespondence.h"
#include <chrono>
#include <fstream>
#include <iostream>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

using namespace veval::result_validation;
#ifdef __APPLE__
static constexpr double testMemoryCap = 0;
#else
static constexpr double testMemoryCap = 1;
#endif

namespace veval::result_validation {
bool validateField(const J &, const fs::path &, Files &, Budget &, J &, std::string &);
}
static size_t checks = 0;
static const J &first(const J &rows) {
    return *items(rows).begin();
}
static const J &last(const J &rows) {
    return *std::prev(items(rows).end());
}
static void check(bool ok, const std::string &why) {
    if (!ok)
        throw std::runtime_error(why);
    ++checks;
}
static void replayRuleTests(const fs::path &fixture) {
    Files files;
    J result = files.json(fixture / "saved-result.json")["result"];
    // Controlled changes to a real Result exercise classification only.
    J eligible = object({{"eligible", boolean(true)}}),
      ineligible = object({{"eligible", boolean(false)}});
    check(replayStop(result, eligible) == "excluded-at", "qualified ancestor proof excludes");
    check(replayStop(result, ineligible) == "conditional-proof-at",
          "unqualified proof is not exclusion");
    put(result, "verdict", str("refuted"));
    put(result, "trace", object({{"normalized", str("CONTROLLED trace reference")}}));
    check(replayCandidate(result) && replayStop(result, ineligible).empty(),
          "audited ancestor refutation continues");
    put(result.make_object()["evidence"], "status_token", str("refuted-unaudited"));
    check(!replayCandidate(result) && replayStop(result, eligible) == "not-decided-at",
          "unaudited refutation refused");
    put(result.make_object()["evidence"], "status_token", str("refuted"));
    put(result, "trace", J());
    check(!replayCandidate(result), "missing trace refused");
    put(result, "trace", object({{"status", str("audited-not-retained")}}));
    check(replayCandidate(result), "audited refutation needs no stored waveform for property replay");
    put(result.make_object()["evidence"], "status_token", str("refuted-unaudited"));
    check(!replayCandidate(result), "compact retention cannot bypass premise audit");
    put(result.make_object()["evidence"], "status_token", str("refuted"));
    for (auto verdict : {"unknown", "bounded-clean"}) {
        put(result, "verdict", str(verdict));
        check(replayStop(result, eligible) == "undecided-at",
              "inconclusive ancestor stops only its chain");
    }
    for (auto outcome : {"timeout", "error", "unsupported"}) {
        put(result, "outcome", str(outcome));
        check(replayStop(result, eligible) == "not-decided-at",
              "noncompleted ancestor cannot confirm");
    }
    check(replayEffect("excluded-at", false) == "verified", "exclusion supports source proof");
    check(replayEffect("root-reached", true) == "refuted",
          "confirmed root supports source refutation");
    check(replayEffect("root-reached", false) == "refuted-below", "unconfirmed root remains below");
    check(replayEffect("no-landing-at", false) == "refuted-below",
          "missing landing cannot decide source");
    check(mergeReplayState("verified", "refuted") == "conflict" &&
              mergeReplayState("refuted", "verified") == "conflict",
          "conflict is order independent");
    check(mergeReplayState("verified", "refuted-below") == "verified",
          "local trace does not erase qualified proof");
    // Controlled process receipts test recovery, not hardware correctness.
    J receipt = object({{"status", str("failed")},
                        {"reason", str("outer command deadline (not a solver verdict)")},
                        {"cleanup_confirmed", boolean(true)}, {"survivors", list()},
                        {"cleanup_error", J()}, {"ownership_error", J()},
                        {"wall_s", num(98.68)}, {"timeout_s", num(98.12)}});
    check(replayDeadlineRetryable(receipt, 600), "cleaned stage cancellation is retryable");
    for (auto &edit : std::vector<std::pair<std::string, J>>{
             {"status", str("running")}, {"reason", str("unrelated failure")},
             {"cleanup_confirmed", boolean(false)}, {"survivors", list({num(123)})},
             {"survivors", J()}, {"cleanup_error", str("failed")},
             {"ownership_error", str("unknown")}, {"wall_s", J()}, {"wall_s", num(-1)},
             {"timeout_s", num(0)}, {"timeout_s", num(630)}}) {
        auto bad = receipt;
        put(bad, edit.first, edit.second);
        check(!replayDeadlineRetryable(bad, 600), "unsafe or full-budget failure is not retried");
    }
}
static Node proof(const std::string &id, std::initializer_list<J> support = {}, bool local = true) {
    Node n;
    n.proof = id;
    n.support = list(support);
    n.local = local;
    n.outcome = "completed";
    n.verdict = "proved";
    return n;
}
static std::vector<Node> recordedProofs() {
    std::vector<Node> nodes{proof("a"), proof("b", {str("a")})};
    for (auto &n : nodes) {
        n.entry = n.proof;
        n.instance = "top.u_" + n.proof;
        n.attempt = "attempt-" + n.proof;
        n.result = object({{"outcome", str(n.outcome)}, {"verdict", str(n.verdict)},
                           {"target", object({{"source_entry", str(n.entry)},
                                               {"instance", str(n.instance)}})}});
    }
    return nodes;
}
static int command(const std::vector<std::string> &args) {
    auto child = fork();
    if (child == 0) {
        std::vector<char *> av;
        for (auto &a : args)
            av.push_back(const_cast<char *>(a.c_str()));
        av.push_back(nullptr);
        execv(av[0], av.data());
        _exit(127);
    }
    if (child < 0)
        throw std::runtime_error("test fork failed");
    int status = 0;
    while (waitpid(child, &status, 0) < 0 && errno == EINTR) {
    }
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
static void graphTests() {
    Budget budget(30);
    std::vector<Node> diamond{proof("a", {str("b"), str("c")}), proof("b", {str("d")}),
                              proof("c", {str("d")}), proof("d")};
    resolve(diamond, budget);
    for (auto &n : diamond)
        check(n.eligible, "shared acyclic support must qualify");
    std::vector<Node> cycle{proof("a", {str("b")}), proof("b", {str("c")}), proof("c", {str("b")}),
                            proof("independent")};
    resolve(cycle, budget);
    check(!cycle[0].eligible && !cycle[1].eligible && !cycle[2].eligible && cycle[3].eligible,
          "reject cycle and its dependants without rejecting independent proof");
    std::vector<Node> missing{proof("a", {str("missing")})};
    resolve(missing, budget);
    check(!missing[0].eligible, "missing owner rejected");
    std::vector<Node> failed{proof("a", {str("b")}), proof("b", {}, false)};
    resolve(failed, budget);
    check(!failed[0].eligible, "failed owner's dependent rejected");
    std::vector<Node> shared;
    // Each layer has two references to the previous layer: path enumeration
    // is exponential even though the actual dependency graph is small.
    for (size_t i = 0; i < 20000; ++i)
        shared.push_back(i == 0 ? proof("0")
                                : proof(std::to_string(i),
                                        {str(std::to_string(i - 1)), str(std::to_string(i - 1))}));
    resolve(shared, budget);
    check(shared.back().eligible, "long shared support graph");
    Budget expired(1);
    expired.deadline = monotonic() - 1;
    bool refused = false;
    try {
        resolve(shared, expired);
    } catch (const Expired &) {
        refused = true;
    }
    check(refused, "graph obeys continuous deadline");
}
// Source history is judged before resolution and reaches the dependants.
static void historyTests(const fs::path &work) {
    Budget budget(30);
    const std::map<std::pair<std::string, std::string>, J> disagreeing{
        {{"a", "top.u_a"}, str("conditional-undecided")}};
    const std::map<std::pair<std::string, std::string>, J> agreeing{
        {{"a", "top.u_a"}, str("unconditional")}};
    auto none = [](const Node &) { return list(); };
    auto some = [](const Node &) { return list({object({{"premise", str("p")}})}); };

    auto refused = recordedProofs();
    qualify(refused, budget, disagreeing, none);
    const J refusedDecision = qualificationDecision(refused[0]);
    check(!refused[0].eligible && !refusedDecision["eligible"].is_true(),
          "a disagreeing history with no new evidence refuses the proof itself");
    check(text(refused[0].history["kind"]) == "metadata-inconsistent",
          "and records the disagreement");
    check(!refused[1].eligible, "the proof that cites it is refused with it");
    bool stated = false;
    for (auto &r : items(refusedDecision["reasons"]))
        stated |= text(r).find("source history differs") != std::string::npos;
    check(stated, "the proof node states the reason the ledger will state");

    auto agreed = recordedProofs();
    qualify(agreed, budget, agreeing, none);
    check(agreed[0].eligible && agreed[1].eligible && text(agreed[0].history["kind"]) == "agrees",
          "an agreeing history changes nothing");

    auto resolved = recordedProofs();
    qualify(resolved, budget, disagreeing, some);
    check(resolved[0].eligible && resolved[1].eligible &&
              text(resolved[0].history["kind"]) == "new-evidence-resolved",
          "a disagreement resolved by new evidence keeps the proof and its dependants");

    // Controlled proof-graph states exercise the actual ledger and SQL sink,
    // including the dependent that formerly survived a history refusal.
    const LedgerContext context{"history-test", "local", "controlled", "top", work, ""};
    auto ledger = makeLedger(refused, context);
    check(equal(ledger, makeLedger(refused, context)) &&
              equal(refusedDecision, qualificationDecision(refused[0])),
          "rendering twice neither changes the decision nor adds reasons");
    for (const auto &p : items(ledger["properties"])) {
        const auto &source = first(p["arms"])["source"];
        check(text(source["status"]) == "unknown", "source and dependent remain unknown");
        const auto &landing = first(source["landings"]);
        for (const auto &proof : items(ledger["proof_nodes"]))
            if (equal(proof["attempt_ref"], landing["attempt"]))
                check(equal(proof["d2"], landing["d2"]),
                      "proof and property views carry the same complete decision");
    }
    Database db(work / "history.sqlite", true);
    db.qualification(ledger, object({{"implementation", str("test")},
                                    {"requested_total_s", num(30)},
                                    {"stages", list({object({{"started_monotonic", num(0)},
                                                              {"wall_s", num(0)}})})}}));
    check(db.rows("SELECT * FROM proof_qualification WHERE eligible != 0").empty(),
          "database retains no eligible proof after history refusal");
    check(db.rows("SELECT * FROM source_status WHERE status != 'unknown'").empty(),
          "database source status agrees with refused proofs");

    auto positive = makeLedger(resolved, context);
    check(text(first(first(positive["properties"])["arms"])["source"]["status"]) == "verified",
          "resolved history still produces a verified source");
    resolved[0].rootReport = object({{"confirmed", boolean(true)}, {"reasons", list()}});
    refuseQualification(resolved, "controlled deadline");
    auto failedContext = context;
    failedContext.failure = "controlled deadline";
    auto failed = makeLedger(resolved, failedContext);
    check(!resolved[0].eligible && !resolved[1].eligible &&
              !resolved[0].rootReport["confirmed"].is_true(),
          "run failure revokes proof and root confirmation before rendering");
    check(equal(failed, makeLedger(resolved, failedContext)),
          "failure rendering is repeatable too");
    check(!first(failed["proof_nodes"])["d2"]["eligible"].is_true() &&
              text(first(first(failed["properties"])["arms"])["source"]["status"]) == "unknown",
          "failure proof and source views agree");
    auto pending = recordedProofs();
    check(!qualificationDecision(pending[0])["eligible"].is_true(),
          "unresolved node cannot claim eligibility");
    Budget expired(0);
    bool stopped = false;
    try { qualify(pending, expired, disagreeing, none); }
    catch (const Expired &) { stopped = true; }
    check(stopped, "history checks obey the qualification deadline");
}
static void failureMetadataTests(const fs::path &work) {
    // Controlled graph states model interruption between nodes without timing
    // races. The production renderer and SQLite writer consume every case.
    auto inspect = [&](const std::string &name, std::vector<Node> nodes,
                       const std::string &failure, const std::vector<J> &tiers,
                       const std::vector<std::string> &historyKinds) {
        std::vector<J> histories;
        for (auto &n : nodes) {
            histories.push_back(n.history);
            n.rootReport = object({{"confirmed", boolean(true)}, {"reasons", list()}});
        }
        refuseQualification(nodes, failure);
        const LedgerContext context{name, "local", "controlled", "top", work, failure};
        auto ledger = makeLedger(nodes, context);
        check(equal(ledger, makeLedger(nodes, context)), name + " rendering is repeatable");
        save(work / (name + ".json"), ledger);
        Files files;
        ledger = files.json(work / (name + ".json"));
        check(items(ledger["proof_nodes"]).size() == nodes.size() &&
                  items(ledger["properties"]).size() == nodes.size(),
              name + " retains every proof and property in serialized JSON");
        const auto &proofs = items(ledger["proof_nodes"]);
        size_t i = 0;
        for (const auto &property : items(ledger["properties"])) {
            const auto &source = first(property["arms"])["source"];
            const auto &landing = first(source["landings"]);
            const auto &decision = (proofs.begin() + i)->operator[]("d2");
            check(equal(decision["tier"], tiers[i]) && equal(landing["d2"], decision),
                  name + " proof and landing retain only completed qualification tiers");
            check(decision["eligible"].is_true() == failure.empty() &&
                      text(source["status"]) == (failure.empty() ? "verified" : "unknown"),
                  name + " failure revokes proof and source eligibility");
            check(landing["root_context"]["confirmed"].is_true() == failure.empty(),
                  name + " failure revokes root confirmation");
            const auto &hist = landing["history"];
            check(text(hist["kind"]) == historyKinds[i], name + " states whether history was checked");
            if (histories[i].is_null())
                check(hist["now"].is_null() && hist["history_tier"].is_null(),
                      name + " unassessed history contains no invented tier");
            else
                check(equal(hist, histories[i]), name + " completed history judgement is preserved");
            ++i;
        }
        Database db(work / (name + ".sqlite"), true);
        db.qualification(ledger, object({{"implementation", str("test")},
                                        {"requested_total_s", num(30)},
                                        {"reason", failure.empty() ? J() : str(failure)},
                                        {"stages", list({object({{"started_monotonic", num(0)},
                                                                  {"wall_s", num(0)}})})}}));
        auto rows = db.rows("SELECT proof_id,eligible,tier FROM proof_qualification ORDER BY proof_id");
        check(rows.size() == nodes.size(), name + " retains every database proof");
        for (size_t j = 0; j < rows.size(); ++j)
            check(text(rows[j]["proof_id"]) == nodes[j].proof && equal(rows[j]["tier"], tiers[j]) &&
                      text(rows[j]["eligible"]) == (failure.empty() ? "1" : "0"),
                  name + " SQL tiers and eligibility agree with JSON");
        rows = db.rows("SELECT status,tier FROM source_status ORDER BY entry");
        check(rows.size() == nodes.size(), name + " retains every database source");
        for (size_t j = 0; j < rows.size(); ++j)
            check(text(rows[j]["status"]) == (failure.empty() ? "verified" : "unknown") &&
                      equal(rows[j]["tier"], failure.empty() ? tiers[j] : J()),
                  name + " SQL source status and tier agree with JSON");
    };
    const std::string timeout = "qualification deadline exhausted";
    inspect("before-timeout", recordedProofs(), timeout, {J(), J()},
            {"not-evaluated", "not-evaluated"});
    inspect("before-input-error", recordedProofs(), "qualification input error: controlled refusal",
            {J(), J()}, {"not-evaluated", "not-evaluated"});

    Budget budget(30);
    const SourceHistory history{{{"a", "top.u_a"}, str("unconditional")}};
    auto partial = recordedProofs();
    partial[1].tier = "conditional-granted";
    qualify(partial, budget, history, {});
    // Resolution can stop before finalizing the last node, after all history
    // comparisons and graph traversal have finished.
    partial.back().resolved = false;
    partial.back().dispositions = list();
    inspect("partial-resolution", partial, timeout, {str("unconditional"), J()},
            {"agrees", "no-history"});

    // Interrupt the real history loop after its first comparison. The next
    // node and dependency resolution must remain explicitly unassessed.
    auto interrupted = recordedProofs();
    Budget interruptedBudget(30);
    bool stopped = false;
    try {
        qualify(interrupted, interruptedBudget,
                {{{"a", "top.u_a"}, str("conditional-undecided")}},
                [&](const Node &) {
                    interruptedBudget.deadline = monotonic() - 1;
                    return list({object({{"premise", str("controlled new evidence")}})});
                });
    } catch (const Expired &) {
        stopped = true;
    }
    check(stopped, "history interruption actually exhausted the production budget");
    inspect("during-history", interrupted, timeout, {J(), J()},
            {"new-evidence-resolved", "not-evaluated"});

    auto complete = recordedProofs();
    complete[1].tier = "conditional-granted";
    qualify(complete, budget, history, {});
    inspect("after-resolution", complete, timeout,
            {str("unconditional"), str("conditional-granted")}, {"agrees", "no-history"});
    inspect("normal-completion", complete, "",
            {str("unconditional"), str("conditional-granted")}, {"agrees", "no-history"});
}
static void inputTests(const fs::path &fixture, const fs::path &work) {
    Files files;
    Budget budget(30);
    files.budget = &budget;
    {
        const auto firstInput = work / "source.sv", secondInput = work / "header.svh";
        const auto expanded = work / "expanded.sv";
        const std::string bytes = "`line 1 \"" + firstInput.string() + "\" 0\n" +
            "module example;\n`line 2 \"" + secondInput.string() + "\" 1\nendmodule\n";
        std::ofstream(expanded) << bytes;
        const auto inlineStream = object({{"expanded_text", str(bytes)}});
        const auto refStream = object({{"expanded_text_ref", str(expanded.string())}});
        const std::set<std::string> expected{fs::weakly_canonical(firstInput).string(),
                                             fs::weakly_canonical(secondInput).string()};
        check(files.openedInputs(inlineStream) == expected && files.openedInputs(refStream) == expected,
              "inline and shared expanded inputs preserve opened-file identities");
        check(files.openedInputs(refStream) == expected, "shared input cache preserves identities");
        for (const auto &bad : {object(),
                 object({{"expanded_text", str(bytes)}, {"expanded_text_ref", str(expanded.string())}}),
                 object({{"expanded_text_ref", str("relative.sv")}}),
                 object({{"expanded_text_ref", str((work / "missing.sv").string())}})}) {
            bool refused = false;
            try { files.openedInputs(bad); } catch (const std::exception &) { refused = true; }
            check(refused, "missing, ambiguous or unreadable expanded input refused");
        }
    }
    const auto fixed = files.json(fixture / "fixed-bindings/records.json");
    {
        // Controlled slice of a real whole-port fixture. The public-path
        // tieoff_sampled_function suite separately constructs it from RTL.
        const auto &seed=first(fixed["cases"]);
        auto premise=seed["premise"], landing=seed["landing"], source=seed["source"];
        auto relation=premise["design_binding"]["relation"];
        auto port=first(relation["sub"]);
        const auto type=[](unsigned w) {
            return object({{"id",str("unsignedbv")},{"namedSub",object({{"width",object({{"id",str(std::to_string(w))}})}})}});
        };
        put(port.make_object()["namedSub"],"type",type(32));
        const auto index=object({{"id",str("constant")},{"namedSub",object({
            {"type",object({{"id",str("integer")}})}, {"value",object({{"id",str("22")}})}})}});
        const auto slice=object({{"id",str("extractbits")},{"sub",list({port,index})},
            {"namedSub",object({{"type",type(10)}})}});
        const auto zero=object({{"id",str("constant")},{"namedSub",object({
            {"type",type(10)}, {"value",object({{"id",str("0")}})}})}});
        put(relation,"sub",list({slice,zero}));
        put(premise.make_object()["design_binding"],"relation",relation);
        const auto name=text(premise["design_binding"]["port"]);
        put(premise,"text",str(name+"[31:22] == 10'b0000000000"));
        put(landing,"fixed_bindings",list({relation}));
        put(source,"kind",str("partial"));
        put(source,"constant_facts",list({relation}));
        std::string why;
        check(designBinding(premise,landing,why),"constant bit range matches emitted text: "+why);
        check(sourceDesignBinding(premise,landing,source,why),"original partial connection supplies exact fact: "+why);
        for (const auto &badText : {name+"[30:21] == 10'b0000000000",name+"[31:22] == 10'b0000000001"}) {
            auto bad=premise; put(bad,"text",str(badText));
            check(!designBinding(bad,landing,why),"wrong range/value rejected");
        }
        auto badSource=source; put(badSource,"constant_facts",list());
        check(!sourceDesignBinding(premise,landing,badSource,why),"missing original range fact rejected");
        put(badSource,"constant_facts",list({relation}));put(badSource,"direction",str("out"));
        check(!sourceDesignBinding(premise,landing,badSource,why),"output range cannot justify input assumption");
    }
    for (const auto &row : items(fixed["cases"])) {
        auto premise = row["premise"], landing = row["landing"], binding = row["source"];
        std::string why;
        auto valid = designBinding(premise, landing, why);
        check(valid, "original Coral fixed premise: " + why);
        valid = sourceDesignBinding(premise, landing, binding, why);
        check(valid, "source Boolean cast: " + why);
        auto opposite = binding;
        put(opposite, "parent_expr", str(text(binding["parent_expr"]) == "cast(0, 𝔹)" ? "cast(1, 𝔹)" : "cast(0, 𝔹)"));
        check(!sourceDesignBinding(premise, landing, opposite, why), "opposite source value rejected");
        for (const auto &value : {"cast(2, 𝔹)", "cast(0, signedbv)", "1'bx", "2'b10"}) {
            auto changed = binding;
            put(changed, "parent_expr", str(value));
            check(!sourceDesignBinding(premise, landing, changed, why), "invalid source value rejected");
        }
        auto wrongPort = binding;
        put(wrongPort, "port", str("another.instance.port"));
        check(!sourceDesignBinding(premise, landing, wrongPort, why), "different port rejected");
        auto wrongDirection = binding;
        put(wrongDirection, "direction", str("out"));
        check(!sourceDesignBinding(premise, landing, wrongDirection, why), "different direction rejected");
    }
    {
        auto nodes = recordedProofs();
        nodes.resize(1);
        auto &node = nodes.front();
        node.entry = "derived";
        put(node.result.make_object()["target"], "source_entry", str(node.entry));
        node.sourceCorrespondence = object({{"checked", boolean(true)}, {"entry", str("derived")},
            {"original_entry", str("authored")}, {"record", str("CONTROLLED existing certificate identity")},
            {"instance", str(node.instance)}});
        // Controlled metadata exercises bookkeeping, not a hardware proof.
        auto ledger = makeLedger(nodes, {"local", "workflow", "test", "top", {}, {}});
        check(text(first(ledger["properties"])["entry"]) == "authored", "derived result counted under original property");
        check(text(first(ledger["proof_nodes"])["source"]) == "derived", "actual proof identity retained");
        check(sourceEntries(ledger).at(node.attempt) == "authored", "replay uses checked original entry");
        auto bad = ledger;
        auto &p = *bad.make_object()["properties"].make_array().begin();
        auto &arm = *p.make_object()["arms"].make_array().begin();
        auto &l = *arm.make_object()["source"].make_object()["landings"].make_array().begin();
        put(l.make_object()["checked_source_correspondence"], "checked", boolean(false));
        bool refused = false;
        try { sourceEntries(bad); } catch (const std::exception &) { refused = true; }
        check(refused, "unchecked entry rename cannot change replay source");
    }
    Product p(fixture / "unified_buffer_spec.sv", files);
    auto saved = files.json(fixture / "saved-result.json")["result"];
    auto label = text(saved["target"]["label"]);
    check(equal(p.targets[label]["sentence"], saved["target"]["sentence"]),
          "real product target readback");
    check(items(p.premises(label)).size() == items(saved["premises"]).size(),
          "all real product premises read back");
    check(text(p.reset["source_entry"]) == "tpu_spec.reset_contract_power_on",
          "real reset source recovered");
    auto json = work / "stream.json";
    J rows = list();
    for (size_t i = 0; i < 1000; ++i)
        append(rows, object({{"n", num(i)}, {"s", str("\\\"[{test}]")}}));
    save(json, object({{"rows", rows}, {"meta", str("done")}}));
    size_t count = 0;
    std::string meta;
    streamObject(
        json, budget, [&](const std::string &, J &&v) { meta = text(v); },
        [&](const std::string &, J &&v) {
            check(text(v["n"]) == std::to_string(count++), "stream row order");
        });
    check(count == 1000 && meta == "done", "stream preserves scalar metadata");
    {
        std::ofstream bad(work / "bad.json");
        bad << "{\"rows\":[{},]}";
    }
    bool refused = false;
    try {
        streamObject(
            work / "bad.json", budget, [](const std::string &, J &&) {},
            [](const std::string &, J &&) {});
    } catch (const std::exception &) {
        refused = true;
    }
    check(refused, "trailing comma refused");
    std::string large(8 * 1024 * 1024, 'a');
    check(text(parse("\"" + large + "\"")) == large,
          "multi-megabyte JSON string decoded in one pass");
    check(text(parse("\"\\u4e2d\\u6587\\ud83d\\ude00\"")) == "中文😀",
          "JSON unicode and surrogate pair");
    for (auto invalid : {"01", "1.", "1e", "true false", "{\"a\":1,\"a\":2}", "\"\\ud800\""}) {
        bool rejected = false;
        try {
            parse(invalid);
        } catch (const std::exception &) {
            rejected = true;
        }
        check(rejected, std::string("malformed JSON rejected: ") + invalid);
    }
}
static void sourceCacheTests(const fs::path &fixture, const fs::path &work, const fs::path &self) {
    Files files;
    Budget budget(10);
    files.budget = &budget;
    Product product(fixture / "unified_buffer_spec.sv", files);
    auto boundary = fixture / "unified_buffer_spec.sv";
    put(product.head, "boundary_spec", str(boundary.string()));
    J front = object({{"top", product.head["boundary"]},
                      {"file_order", list({str(boundary.string())})},
                      {"include_paths", list()},
                      {"defines", list()},
                      {"system_verilog", boolean(true)}});
    auto config = work / "config.json";
    save(config, object({{"schema", str("consflow-config/1")},
                         {"frontend", front},
                         {"argv", list({str(self.string()), str("transport"),
                                        str(boundary.string()), str("--top"), front["top"]})}}));
    J job = object(
        {{"provenance", object({{"effective_config", object({{"path", str(config.string())}})}})},
         {"frontend", object({{"defines", object()},
                              {"include_order", list()},
                              {"systemverilog", boolean(true)}})},
         {"inputs", list({object({{"role", str("product")}, {"path", str(boundary.string())}})})}});
    SourceReader success(files, budget, work / "successful-read", self, 1, testMemoryCap);
    check(success.get(job, product).good && success.get(job, product).good,
          "successful source cache");
    check(items(success.reads).size() == 2 && last(success.reads)["cache_hit"].is_true(),
          "one successful invocation");
    const auto instance = text(product.head["instance"]);
    const auto &bindings = success.get(job, product).edges.at(instance)["bindings"];
    check(items(bindings).size() == 3 && text(first(bindings)["parent_expr"]).empty(),
          "old sigma computed expression omitted by in-memory source reader");
    Database database(work / "source-fallback.sqlite", true);
    SourceReader stored(files, budget, work / "stored-read", self, 1, testMemoryCap);
    stored.database = &database;
    check(stored.get(job, product).good, "sigma fallback populates database");
    auto rows = database.rows("SELECT ordinal,kind,parent_expr FROM source_bindings ORDER BY ordinal");
    check(rows.size() == 3 && text(rows[0]["parent_expr"]).empty() &&
          text(rows[1]["parent_expr"]) == "cast(0, 𝔹)" &&
          text(rows[2]["parent_expr"]) == "tpu_spec.clk",
          "fallback omits only computed text, preserving ordinals, constants and clocks");
    check(database.clocksEqual("tpu_spec.clk", instance + ".clk"),
          "fallback clock relationship still usable");
    SourceReader failure(files, budget, work / "failed-read", fs::exists("/bin/false") ? "/bin/false" : "/usr/bin/false", 1, testMemoryCap);
    check(!failure.get(job, product).good && !failure.get(job, product).good,
          "failed source cache");
    check(items(failure.reads).size() == 2 && last(failure.reads)["cached_failure"].is_true(),
          "one failed invocation");
    setenv("QUALIFICATION_TEST_SLOW", "1", 1);
    SourceReader timeout(files, budget, work / "timed-read", self, 0.05, testMemoryCap);
    check(!timeout.get(job, product).good && !timeout.get(job, product).good,
          "source timeout cached");
    unsetenv("QUALIFICATION_TEST_SLOW");
    check(first(timeout.reads)["timed_out"].is_true() &&
              last(timeout.reads)["cached_failure"].is_true(),
          "one timed invocation");
}
static void foldTests(const fs::path &fixture, const fs::path &work, const fs::path &binary) {
    Files files;
    auto original = files.json(fixture / "saved-result.json")["result"];
    auto job = files.json(fixture / "saved-job.json");
    auto log = work / "log";
    fs::create_directories(log);
    for (auto name : {"graph.json", "discharge.json", "transport.json"})
        fs::copy_file(fixture / name, log / name);
    {
        Budget migration(10);
        Database database(log / "consflow.sqlite", true);
        importLog(database, log, migration);
        auto plan = database.rows("EXPLAIN QUERY PLAN SELECT * FROM routes WHERE entry=? AND "
                                  "instance=? ORDER BY row_id DESC LIMIT 1",
                                  {str("p"), str("i")});
        check(!plan.empty() && text(plan.front()["detail"]).find("INDEX") != std::string::npos,
              "route uses SQLite index");
        database.begin();
        database.meta("rollback-test", "present");
        database.rollback();
        check(database.meta("rollback-test").empty(),
              "failed transaction leaves no partial update");
    }
    // Qualification must now work with no legacy graph/transport/discharge.
    for (auto name : {"graph.json", "discharge.json", "transport.json"})
        fs::rename(log / name, log / (std::string(name) + ".imported"));
    auto run = [&](std::string name, J result, J request, std::string seconds, bool expected) {
        auto dir = work / name;
        fs::create_directories(dir);
        put(result, "attempt_dir", str(dir.string()));
        put(result, "verified_inputs",
            list(
                {object({{"role", str("product")},
                         {"snapshot_path", str((fixture / "unified_buffer_spec.sv").string())}})}));
        save(dir / "request.json", request);
        save(dir / "result.json", result);
        save(dir / "inputs.json", list({str((dir / "result.json").string())}));
        int code = command({binary.string(), "--log", log.string(), "--inputs",
                            (dir / "inputs.json").string(), "--out", (dir / "lift.json").string(),
                            "--qualification-budget-s", seconds, "--memory-gb", std::to_string(testMemoryCap)});
        check(code == 0, name + " emitted a complete or explicitly incomplete ledger");
        auto ledger = files.json(dir / "lift.json");
        check(items(ledger["attempts"]).size() == 1 && items(ledger["proof_nodes"]).size() == 1,
              name + " raw membership retained");
        check(first(ledger["proof_nodes"])["d2"]["eligible"].is_true() == expected,
              name + " eligibility");
        check(text(first(first(ledger["properties"])["arms"])["source"]["status"]) ==
                  (expected ? "verified" : "unknown"),
              name + " source status");
        Database db(log / "consflow.sqlite");
        const auto stored = db.rows("SELECT eligible,tier FROM proof_qualification "
                                    "WHERE run_id=(SELECT MAX(id) FROM qualification_runs)");
        check(stored.size() == 1 && text(stored.front()["eligible"]) == (expected ? "1" : "0") &&
                  equal(stored.front()["tier"], first(ledger["proof_nodes"])["d2"]["tier"]),
              name + " actual CLI writes the same qualification to SQLite and JSON");
        return ledger;
    };
    run("positive", original, job, "10", true);
    auto changed = original;
    put(changed.make_object()["target"], "sentence", str("always (1'b1)"));
    run("wrong-target", changed, job, "10", false);
    changed = original;
    put(changed, "premises", list());
    run("missing-premises", changed, job, "10", false);
    auto request = job;
    put(request.make_object()["setup"], "clock_edge", str("negedge"));
    run("wrong-clock", original, request, "10", false);
    request = job;
    put(request.make_object()["setup"].make_object()["reset"], "initial_state",
        str("unconstrained"));
    run("wrong-reset", original, request, "10", false);
    changed = original;
    put(changed.make_object()["evidence"], "method_token", str("bmc"));
    run("bounded-proof", changed, job, "10", false);
    const auto expired = run("expired", original, job, "0.000001", false);
    check(first(expired["proof_nodes"])["d2"]["tier"].is_null(),
          "actual CLI budget exhaustion leaves the unassessed tier null");
    const auto &history = first(first(first(expired["properties"])["arms"])["source"]["landings"])["history"];
    check(text(history["kind"]) == "not-evaluated" && history["now"].is_null(),
          "actual CLI budget exhaustion does not claim to have checked history");
}
int main(int argc, char **argv) {
    if (argc > 1 && std::string(argv[1]) == "sigma") {
        if (getenv("QUALIFICATION_TEST_SLOW"))
            std::this_thread::sleep_for(std::chrono::seconds(10));
        // Controlled legacy sigma output exercises the fallback without any
        // solver: old producers still include text for computed bindings.
        std::cout << R"JSON({"edges":[{"instance":"tpu_spec.u_dut.ub_inst","module":"unified_buffer$tpu.ub_inst","bindings":[
          {"port":"tpu_spec.u_dut.ub_inst.internal","parent_expr":"large unused computed term","direction":"out","kind":"computed"},
          {"port":"tpu_spec.u_dut.ub_inst.clear","parent_expr":"cast(0, 𝔹)","direction":"in","kind":"constant"},
          {"port":"tpu_spec.u_dut.ub_inst.clk","parent_expr":"tpu_spec.clk","direction":"in","kind":"whole"}]}]})JSON" << '\n';
        return 0;
    }
    try {
        if (argc == 4 && std::string(argv[1]) == "--databases") {
            Database db(argv[2]);
            db.exec("ATTACH DATABASE ? AS imported", {str(argv[3])});
            for (auto &pair : std::vector<std::pair<std::string, std::string>>{
                     {"instances", "*"},
                     {"routes", "*"},
                     {"fixed_bindings", "*"},
                     {"transport_landings", "*"},
                     {"arrival_signals", "*"},
                     {"premise_tiers", "*"},
                     {"node_premises", "instance,ordinal,entry,arrival,coalesce(grade,'')"},
                     {"route_hops", "route_id,ordinal,edge,kind,relation_id,coalesce(composite,0),"
                                    "coalesce(span,0),coalesce(detail,'')"},
                     {"discharge_records",
                      "entry,instance,classification,coalesce(granted_over_driven,0)"},
                     // Legacy JSON omitted the owner property; native DB additionally retains it.
                     {"discharge_sites", "entry,consumer,ordinal,instance,status"}}) {
                auto a = "SELECT " + pair.second + " FROM main." + pair.first;
                auto b = "SELECT " + pair.second + " FROM imported." + pair.first;
                check(db.rows(a + " EXCEPT " + b).empty() && db.rows(b + " EXCEPT " + a).empty(),
                      "producer/import parity: " + pair.first);
            }
            check(db.clocksEqual("sby_unit.clk", "sby_unit.u_dut.u_pe.clk"),
                  "real multihop clock binding");
            check(db.clocksEqual("sby_unit.u_dut.u_pe.clk", "sby_unit.clk"),
                  "clock binding symmetric");
            check(!db.clocksEqual("sby_unit.clk", "sby_unit.clear_accumulator"),
                  "unrelated signal is not same clock");
            check(!db.clocksEqual("sby_unit.clk", "wrong_scope.clk"), "different scope refused");
            check(text(db.readBinding("sby_unit.u_dut")["module"]) == "sby_acc_array",
                  "per-instance binding lookup");
            check(db.readBinding("missing").is_null(), "missing binding lookup");
            auto plan = db.rows("EXPLAIN QUERY PLAN SELECT port FROM source_bindings WHERE "
                                "kind='whole' AND parent_expr=?",
                                {str("sby_unit.clk")});
            check(text(plan.front()["detail"]).find("clock_by_parent") != std::string::npos,
                  "clock traversal uses index");
            std::cout << checks << " native producer/database checks passed\n";
            return 0;
        }
        if (argc == 3 && std::string(argv[1]) == "--fields") {
            Database db(argv[2]);
            Budget budget(180);
            Files files;
            files.budget = &budget;
            size_t count = 0;
            for (auto &r : db.readRelations())
                if (text(r["schema"]) == "consflow-symeval/3" && text(r["status"]) == "full") {
                    put(r, "field", db.field(text(r["id"])));
                    J adopted;
                    std::string why;
                    bool valid = validateField(r, db.meta("log"), files, budget, adopted, why);
                    check(valid, text(r["id"]) + ": " + why);
                    if (count == 0) {
                        for (auto name : {"clock", "coverage", "relation", "body", "conditions"}) {
                            J bad = r;
                            auto &field = bad.make_object()["field"];
                            if (std::string(name) == "clock")
                                put(field.make_object()["sampling"], "target_clock",
                                    str("wrong_scope.clk"));
                            if (std::string(name) == "coverage")
                                put(field.make_object()["coverage"], "complete", boolean(false));
                            if (std::string(name) == "relation")
                                put(field, "relation_complete", boolean(false));
                            if (std::string(name) == "body")
                                put(bad, "target_text", str("always (1'b1)"));
                            if (std::string(name) == "conditions")
                                put(field, "conditions", list({str("extra premise")}));
                            why.clear();
                            check(
                                !validateField(bad, db.meta("log"), files, budget, adopted, why) &&
                                    !why.empty(),
                                std::string("field refuses changed ") + name);
                        }
                    }
                    ++count;
                }
            check(count > 0, "full field certificate positive coverage");
            std::cout << count
                      << " real field certificates accepted; 5 changed-field controls refused\n";
            return 0;
        }
        if (argc != 3)
            throw std::runtime_error("usage: test_qualification FIXTURE_DIR QUALIFIER");
        auto temp = (fs::temp_directory_path() / "consflow-qualification-test-XXXXXX").string();
        if (!mkdtemp(temp.data()))
            throw std::runtime_error("mkdtemp failed");
        fs::path work = temp, fixture = fs::absolute(argv[1]);
        graphTests();
        historyTests(work);
        failureMetadataTests(work);
        replayRuleTests(fixture);
        inputTests(fixture, work);
        sourceCacheTests(fixture, work, fs::canonical(argv[0]));
        foldTests(fixture, work, fs::absolute(argv[2]));
        std::cout << checks << " native qualification checks passed; evidence " << work << '\n';
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
