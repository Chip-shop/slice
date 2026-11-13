// S1b acceptance uses existing attributed corpora and real adapter Results.
// Synthetic records below exercise refusals only, never a positive verdict.
#include "Reuse.h"
#include "workflow/ProvenAssumptions.h"
#include "workflow/ModelReuse.h"
#include "workflow/ReuseReport.h"
#include "workflow/RunJournal.h"
#include "result_validation/Replay.h"
#include "util/Sha256.h"
#include "bmc/TaskProcess.h"
#include "bmc/TaskIO.h"
#include <algorithm>
#include <csignal>
#include <cmath>
#include <functional>
#include <fcntl.h>
#include <iostream>
#include <set>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

using namespace veval::workflow;
namespace task = veval::bmc::task;
namespace {
unsigned count = 0;
void test(bool ok, const std::string &why) { require(ok, "reuse: " + why); ++count; }
J property(const J &report, const std::string &suffix) {
    for (const auto &p : items(report["properties"]))
        if (text(p["entry"]).substr(text(p["entry"]).find('.') + 1) == suffix) return p;
    throw std::runtime_error("reuse property missing: " + suffix);
}
void refused(const std::function<void()> &run, const std::string &reason) {
    try { run(); } catch (const std::exception &e) {
        test(std::string(e.what()).find(reason) != std::string::npos, "wrong refusal: " + std::string(e.what())); return;
    }
    throw std::runtime_error("reuse failed to refuse: " + reason);
}
J proofDecisions(const J &ledger) {
    J out = object();
    for (const auto &n : items(ledger["proof_nodes"])) put(out, text(n["proof_id"]),
        object({{"eligible", n["d2"]["eligible"]}, {"tier", n["d2"]["tier"]}}));
    return out;
}
}
unsigned reuseChecks(const fs::path &root, const fs::path &binary, const fs::path &out) {
    auto run = [&](const std::vector<std::string> &args, const std::string &name, int expected = 0) {
        const auto log = out / (name + ".log");
        const auto rc = task::command(args, log, 360, false, false, root);
        test(rc == expected, name + " exited " + std::to_string(rc) + "; see " + log.string());
    };
    auto command = [&](const std::string &corpus, const fs::path &destination, const std::string &mode) {
        std::vector<std::string> args{binary.string(), "check", (root / "test/workflow" / (corpus + ".sby")).string()};
        if (corpus == "discharge") args.push_back("prove");
        args.insert(args.end(), {"--out", destination.string(), "--placement", "split"});
        if (!mode.empty()) args.insert(args.end(), {"--reuse", mode});
        return args;
    };
    // Fake bindings exercise the simultaneous lexical substitution, including
    // the digit alphabet inside an SV literal and an internal identifier.
    J fake = object({{"bindings", object({{"a", object({{"usable", boolean(true)}, {"parent", str("b")}})},
        {"b", object({{"usable", boolean(true)}, {"parent", str("a")}})}})}});
    test(renameGuarantee("a != b", fake) == "b != a", "swap was sequential");
    put(fake.make_object()["bindings"].make_object()["b"], "parent", str("c"));
    test(renameGuarantee("a != b", fake) == "b != c", "chain was sequential");
    test(renameGuarantee("$past(a) == 8'hab", fake) == "$past(b) == 8'hab", "literal/function token changed");
    refused([&] { renameGuarantee("a != internal", fake); }, "names-internal-signal");
    refused([&] { renameGuarantee("a.b", fake); }, "qualified/member");
    refused([&] { renameGuarantee("$root.a", fake); }, "names-internal-signal");
    put(fake, "path", str("symeval-c")); refused([&] { renameGuarantee("a", fake); }, "symeval-path-not-ported");
    refused([&] { guaranteeSupport(object({{"support", list()}})); }, "exactly one support");
    const auto fakeCosts = reuseCommandCosts(list({object({{"stage", str("attempt")}, {"directory", str("fake-a")},
        {"argv", list({str("--job"), str("fake.json")})}, {"status", str("interrupted")}}),
        object({{"stage", str("attempt")}, {"directory", str("fake-b")}, {"argv", list({str("--job"), str("fake.json")})},
            {"wall_s", num(2)}, {"status", str("completed")}})}));
    test(fakeCosts["fake"]["incomplete"].is_true() && numeric(fakeCosts["fake"]["measured_wall_s"]) == 2 &&
        items(fakeCosts["fake"]["commands"]).size() == 2, "interrupted cost was silently discarded");
    save(out / "reuse-roundtrip-request.json", object({{"sources", list({str((root / "test/tools/roundtrip_gate_unit.sv").string())})}, {"top", str("top")}}));
    run({binary.string(), "__check-reuse-frontend", (out / "reuse-roundtrip-request.json").string(), (out / "reuse-roundtrip.json").string()}, "reuse-roundtrip");
    const auto typed = jsonFile(out / "reuse-roundtrip.json");
    const auto edge = typed["edges"]["top.u_port"];
    test(text(edge["bindings"]["opcode"]["kind"]) == "whole", "real roundtrip typecast control disappeared");
    refused([&] { renameGuarantee("opcode == 0", edge); }, "binding-not-a-rename");
    save(out / "reuse-generate-request.json", object({{"sources", list({str((root / "test/tools/select_shapes.sv").string())})}, {"top", str("select_shapes")}}));
    run({binary.string(), "__check-reuse-frontend", (out / "reuse-generate-request.json").string(), (out / "reuse-generate.json").string()}, "reuse-generate");
    const auto generatedBindings = jsonFile(out / "reuse-generate.json");
    for (unsigned lane = 0; lane < 4; ++lane) {
        const auto &child = generatedBindings["edges"]["select_shapes.lanes[" + std::to_string(lane) + "].u_2d"];
        test(text(child["parent"]) == "select_shapes" && renameGuarantee("clk", child) == "clk", "generate scope confused with parent module");
    }

    const auto on = out / "reuse-on", compare = out / "reuse-compare", sby = out / "reuse-sby";
    run(command("discharge", on, ""), "reuse-on");
    auto onReport = jsonFile(on / "check.json");
    test(text(onReport["reuse"]["mode"]) == "on", "default reuse is not on");
    test(equal(onReport["counts"], jsonFile(out / "discharge/check.json")["counts"]), "on changed source answers");
    const auto tick = property(onReport, "p_tick_needs_req");
    test(text(tick["status"]) == "verified" && text(tick["tier"]) == "conditional-granted", "guarded P did not qualify");
    test(items(tick["reuse"]["pairs"]).size() == 1, "P pair is missing");
    const auto pair = *items(tick["reuse"]["pairs"]).begin();
    test(text(pair["plain"]["status"]) == "skipped-decided" && pair["plain"]["command_ref"].is_null(), "on launched unnecessary plain engine");
    test(text(pair["guarded"]["verdict"]) == "proved" && !equal(pair["guarded_job_id"], pair["plain_job_id"]), "guarded identity/verdict");
    const auto g = *items(pair["guarantees"]).begin();
    test(text(g["label"]) == "g_u_drv_p_gnt_needs_req", "guarantee label");
    const auto guardedResult = jsonFile(text(pair["guarded"]["result_ref"]));
    bool actual = false;
    for (const auto &p : items(guardedResult["premises"])) if (text(p["kind"]) == "lifted-guarantee") actual = equal(p["evidence_ref"], g["id"]);
    test(actual, "actual Result lacks guarantee identity");
    const auto ledger = jsonFile(text(onReport["qualification_ref"]));
    bool support = false;
    for (const auto &n : items(ledger["proof_nodes"])) if (equal(n["attempt_ref"], pair["guarded"]["attempt"]))
        for (const auto &ref : items(n["d2"]["support"])) support = support || text(ref) == "proof:" + text(g["support_attempt"]);
    test(support, "R2 support edge missing");
    const auto recordPath = on / "reuse/records" / (text(g["id"]) + ".json");
    const auto record = jsonFile(recordPath);
    test(guaranteeId(record) == text(record["id"]), "record content identity");
    test(text(record["to"]["sentence"]) == "always ((gnt_o) implies (req))", "B2 known sentence");
    test(text(record["mapping"]["pairs"]["gnt"]) == "gnt_o", "typed port mapping");
    const auto original = productPath(jsonFile(on / "jobs" / (text(pair["plain_job_id"]) + ".json")));
    const auto variantJob = jsonFile(on / "reuse/variants" / text(pair["variant_id"]) / "selected.json");
    const auto variant = productPath(jsonFile(text(variantJob["file"])));
    test(readText(variant) == guaranteeVariant(readText(original), {record}), "variant differs from frozen record");
    const auto compiled = readText(fs::path(text(guardedResult["attempt_dir"])) / "engine/top.v");
    test(compiled.find(text(g["label"])) != std::string::npos, "SBY did not compile the guarantee");
    // Invoke the existing Python CLI unchanged as an independent positive
    // oracle. Its record is hashed and its variant reproduced by native code;
    // the new record additionally binds typed/context audit evidence.
    const auto oracle = out / "reuse-oracle";
    const auto prepared = jsonFile(on / "task/prepared/prepared.json");
    // The production cache keeps SQLite, not duplicate legacy JSON logs.
    // Generate those only for this independent historical Python oracle.
    std::vector<std::string> legacy{binary.string(),"transport"};
    for(const auto &source:strings(prepared["sources"]))legacy.push_back(source);
    legacy.insert(legacy.end(),{"--top","discharge_unit","--placement","split",
        "--out",(oracle/"legacy-products").string(),"--log",(oracle/"legacy-log").string()});
    run(legacy,"reuse-oracle-legacy-export");
    save(oracle / "manifest.json", object({{"schema", str("consflow-lift-manifest/1")}, {"run_id", str("s1b-positive-oracle")},
        {"inputs", object({{"sources", prepared["sources"]}, {"design", prepared["design"]}, {"out", str((on / "transport/products").string())},
            {"log", str((oracle / "legacy-log").string())}, {"top", str("discharge_unit")}})},
        {"arms", list({object({{"arm_id", str("reuse-control")}, {"role", str("reuse-control")}, {"measurement_scope", str("ready-products")}}),
                        object({{"arm_id", str("reuse-treatment")}, {"role", str("reuse-treatment")}, {"measurement_scope", str("ready-products")}})})},
        {"engine", object({{"name", str("sby")}, {"method", str("smtbmc")}, {"solver", str("z3")},
            {"ladder", list({list({str("prove_d5"), str("prove"), num(5), J()})})}})}}));
    run({"env", "CONSFLOW_BUILD_DIR=" + binary.parent_path().string(), executable("python3"), (root / "scripts/consflow_lift.py").string(),
        "pair", "--manifest", (oracle / "manifest.json").string(), "--source-entry", "discharge_unit.p_gnt_needs_req",
        "--target-entry", "discharge_unit.p_tick_needs_req", "--target-instance", "discharge_unit.u_dut",
        "--work", (oracle / "work").string(), "--out", (oracle / "pair.json").string()}, "reuse-oracle");
    const auto reference = jsonFile(oracle / "pair.json"); auto oldRecord = reference["guarantee"];
    test(reference["guarantee_ready"].is_true(), "existing B2 oracle did not build its guarantee");
    test(guaranteeId(oldRecord) == text(oldRecord["id"]), "native/Python guarantee digests differ");
    test(equal(oldRecord["mapping"]["pairs"], record["mapping"]["pairs"]) && equal(oldRecord["to"], record["to"]), "native/Python B2 content differs");
    put(oldRecord, "label", str("g_p_gnt_needs_req"));
    test(guaranteeVariant(readText(original), {oldRecord}) == readText(text(reference["treatment"]["variant"]["path"])), "native/Python variant bytes differ");
    const auto supportData = jsonFile(text(items(record["support"]).begin()->operator[]("result_ref")));
    const auto supportJob = jsonFile(fs::path(text(supportData["attempt_dir"])) / "request.json");
    const auto plainJob = jsonFile(on / "jobs" / (text(pair["plain_job_id"]) + ".json"));
    Files productFiles; Product targetProduct(original, productFiles);
    auto notProof = supportData; put(notProof, "verdict", str("bounded-clean"));
    refused([&] { buildGuarantee(notProof, {}, supportJob, plainJob, {}, targetProduct, record["mapping"]["typed_edge"], str("unconditional")); }, "support-not-unbounded-proof");
    auto nested = supportData; append(nested.make_object()["premises"], object({{"kind", str("lifted-guarantee")}}));
    refused([&] { buildGuarantee(nested, {}, supportJob, plainJob, {}, targetProduct, record["mapping"]["typed_edge"], str("unconditional")); }, "one-hop");
    const auto fakeGraph = object({{"proof_nodes", list({
        object({{"proof_id", str("proof:fake-Q")}, {"source", str("Q")}, {"d2", object({{"support", list({str("proof:fake-R")})}})}}),
        object({{"proof_id", str("proof:fake-R")}, {"source", str("R")}, {"d2", object({{"support", list({str("proof:fake-P")})}})}}),
        object({{"proof_id", str("proof:fake-P")}, {"source", str("P")}, {"d2", object({{"support", list({str("proof:fake-Q")})}})}})})}});
    test(circularGuarantee(fakeGraph, "fake-Q", "P"), "transitive circular support was not refused");

    // A real guarded Job with controlled metadata corruption must stop before
    // invoking the backend. No solver verdict is fabricated by these tests.
    for (const auto &fault : {"scope", "label", "evidence_ref", "text"}) {
        auto job = jsonFile(text(variantJob["file"]));
        for (auto &p : job.make_object()["premises"].make_array()) if (text(p["kind"]) == "lifted-guarantee") {
            if (std::string(fault) == "scope") put(p, "scope", str("derived-from-design"));
            else if (std::string(fault) == "evidence_ref") put(p, "evidence_ref", str("lift:" + std::string(64, 'f')));
            else put(p, fault, str(text(p[fault]) + "_controlled_mismatch"));
        }
        J body = object(); for (const auto &v : members(job)) if (v.first != "job_id") put(body, v.first, v.second);
        put(job, "job_id", str(veval::sha256(canonical(body))));
        const auto directory = out / (std::string("reuse-metadata-") + fault);
        save(directory / "job.json", job);
        const auto rc = task::command({executable("python3"), (root / "scripts/engine_adapter.py").string(), "run",
            "--job", (directory / "job.json").string(), "--out", (directory / "attempts").string()},
            directory / "adapter.log", 60, false, false, root);
        test(rc == 0, "adapter did not publish its refusal receipt for " + std::string(fault));
        bool found = false;
        for (const auto &path : filesUnder(directory / "attempts")) if (path.filename() == "result.json") {
            const auto r = jsonFile(path); found = true;
            test(text(r["outcome"]) == "error" && text(r["reason"]["code"]) ==
                (std::string(fault) == "scope" ? "contract-violation" : "product-mismatch"), "metadata failure lacks the expected refusal");
            test(!fs::exists(path.parent_path() / "engine"), "metadata mismatch launched an engine");
        }
        test(found, "adapter metadata refusal has no receipt");
    }

    auto resume = command("discharge", on, ""); resume.push_back("--resume");
    run(resume, "reuse-resume");
    auto resumed = jsonFile(on / "check.json");
    test(equal(property(resumed, "p_tick_needs_req")["first_decision"], tick["first_decision"]), "resume changed first decision");
    const auto resumedPairs = property(resumed, "p_tick_needs_req")["reuse"]["pairs"];
    test(items(resumedPairs).size() == 1 && equal(items(resumedPairs).begin()->operator[]("guarded")["attempt"], pair["guarded"]["attempt"]), "resume replaced guarded attempt");
    { Database db(on / "check.sqlite");
      test(db.rows("SELECT * FROM problems WHERE status='running' OR status='pending' OR status='deferred'").empty(), "resume left queued work"); }
    // Changed/deleted support Results must be rejected by the S1 freeze.
    const auto supportResult = fs::path(text(items(record["support"]).begin()->operator[]("result_ref")));
    const auto supportBytes = readText(supportResult);
    writeText(supportResult, supportBytes + "\n"); run(resume, "reuse-changed-support", 2); writeText(supportResult, supportBytes);
    fs::rename(supportResult, supportResult.string() + ".held");
    run(resume, "reuse-missing-support", 2); fs::rename(supportResult.string() + ".held", supportResult);
    J savedGuarantee;
    { Database db(on / "check.sqlite"); savedGuarantee = db.rows("SELECT * FROM guarantees WHERE id=?", {g["id"]}).front();
      db.exec("DELETE FROM guarantees WHERE id=?", {g["id"]}); }
    run(resume, "reuse-missing-database-record", 2);
    { Database db(on / "check.sqlite"); std::vector<J> values;
      for (const auto key : {"id", "from_entry", "from_instance", "from_attempt", "to_instance", "to_entry", "label", "record_path", "built_run_id", "built_s"}) values.push_back(savedGuarantee[key]);
      db.exec("INSERT INTO guarantees VALUES(?,?,?,?,?,?,?,?,?,?)", values); }
    // The native consumer is tested with the same real Result set in reverse
    // order, then with support removed and with its local record missing.
    J paths = list();
    { Database db(on / "check.sqlite"); for (const auto &r : db.rows("SELECT result_path FROM problems WHERE result_path IS NOT NULL ORDER BY job_id DESC")) append(paths, r["result_path"]); }
    auto qualify = [&](const std::string &name, const J &inputs, bool removeRecord) {
        const auto directory = out / name; fs::create_directories(directory);
        { Database db(on / "check.sqlite"); db.exec("VACUUM INTO ?", {str((directory / "check.sqlite").string())}); }
        if (removeRecord) { Database db(directory / "check.sqlite"); db.exec("DELETE FROM guarantees WHERE id=?", {g["id"]}); }
        save(directory / "inputs.json", inputs);
        run({(binary.parent_path() / "consflow_qualify").string(), "--database", (directory / "check.sqlite").string(),
            "--inputs", (directory / "inputs.json").string(), "--arm", "check", "--role", "workflow", "--scope", "full",
            "--out", (directory / "lift.json").string(), "--qualification-budget-s", "0", "--qualification-read-cap-s", "0", "--memory-gb", "0"}, name);
        return jsonFile(directory / "lift.json");
    };
    const auto reverse = qualify("reuse-reversed", paths, false);
    test(equal(proofDecisions(reverse), proofDecisions(ledger)), "input order changed eligibility/tier");
    const auto missing = qualify("reuse-record-missing", paths, true);
    for (const auto &n : items(missing["proof_nodes"])) if (equal(n["attempt_ref"], pair["guarded"]["attempt"]))
        test(!n["d2"]["eligible"].is_true() && text(n["d2"]["tier"]) == "conditional-undecided", "recordless guarantee qualified");
    J withoutSupport = list(); for (const auto &path : items(paths)) if (text(path) != supportResult.string()) append(withoutSupport, path);
    const auto absent = qualify("reuse-proof-missing", withoutSupport, false);
    for (const auto &n : items(absent["proof_nodes"])) if (equal(n["attempt_ref"], pair["guarded"]["attempt"]))
        test(!n["d2"]["eligible"].is_true(), "stale support eligibility survived");

    run(command("discharge", compare, "compare"), "reuse-compare");
    const auto compared = jsonFile(compare / "check.json"), comparison = property(compared, "p_tick_needs_req");
    for (const auto &p : items(comparison["reuse"]["pairs"])) {
        test(p["comparison_complete"].is_true(), "completed diagnostic pair marked incomplete");
        for (auto side : {"plain", "guarded"})
            test(text(p[side]["verdict"]) == "proved" && p[side]["solver_s"].is_number() && p[side]["wall_s"].is_number(), "compare skipped a side or lost costs");
        test(p["build_wall_s"].is_number() && p["support_solver_s"].is_number(), "compare lost build/support costs");
    }
    double unique = 0; std::set<std::string> shared;
    for (const auto &s : items(compared["reuse"]["support_attempts"])) {
        test(shared.insert(text(s["attempt"])).second, "support charged twice"); unique += numeric(s["solver_s"]);
    }
    test(std::abs(unique - numeric(compared["reuse"]["unique_support_solver_s"])) < 1e-8, "unique support total");

    run(command("sby", sby, "on"), "reuse-sby");
    const auto sbyReport = jsonFile(sby / "check.json");
    test(equal(sbyReport["counts"], jsonFile(out / "sby/check.json")["counts"]), "guarded refutation changed source answers");
    test(numeric(sbyReport["reuse"]["refuted_under_guarantee"]) >= 1, "derived reset guarantee was not exercised");
    const auto sbyLedger = jsonFile(text(sbyReport["qualification_ref"]));
    for (const auto &p : items(sbyLedger["properties"])) for (const auto &arm : items(p["arms"]))
        for (const auto &landing : items(arm["source"]["landings"])) {
            const auto result = jsonFile(text(landing["result_ref"]));
            if (!hasGuarantee(result) || text(result["verdict"]) != "refuted") continue;
            test(!landing["root_context"]["confirmed"].is_true() && !replayCandidate(result), "guarded refutation consumed as source/replay");
        }
    const auto replayIndex = jsonFile(fs::path(text(jsonFile(sby / "manifest.json")["replay_ref"])).parent_path() / "jobs/index.json");
    for (const auto &row : items(replayIndex["jobs"])) {
        const auto job = jsonFile(fs::path(text(jsonFile(sby / "manifest.json")["replay_ref"])).parent_path() / "jobs" / text(row["file"]));
        test(!hasGuarantee(job), "guarded Job leaked into replay index");
    }
    bool skipped = false; for (const auto &row : items(replayIndex["skipped"])) skipped = skipped || text(row["kind"]) == "guarded";
    test(skipped, "guarded replay exclusion not disclosed");
    bool sawGuardedOnly = false;
    for (const auto &file : filesUnder(sby / "qualification")) if (file.filename() == "lift.json") {
        const auto fold = jsonFile(file);
        for (const auto &p : items(fold["properties"])) for (const auto &arm : items(p["arms"])) {
            bool guardedBad = false, plainBad = false;
            for (const auto &l : items(arm["source"]["landings"])) if (text(l["verdict"]) == "refuted" && text(l["instance"]) == "sby_unit.u_dut") {
                if (hasGuarantee(jsonFile(text(l["result_ref"])))) guardedBad = true; else plainBad = true;
            }
            if (guardedBad && !plainBad) {
                sawGuardedOnly = true;
                test(text(arm["source"]["status"]) != "refuted", "source refuted before plain confirmation");
            }
        }
    }
    test(sawGuardedOnly, "no intermediate guarded-only fold checked");

    // Two different legal guarantee sets, built from the actual sby proofs.
    // Check both the native variant identity and the actual generator's Job.
    const auto stream = property(sbyReport, "p_stream_sets");
    const auto streamPair = *items(stream["reuse"]["pairs"]).begin();
    std::vector<J> alternatives;
    for (const auto &r : items(streamPair["guarantees"])) alternatives.push_back(jsonFile(sby / "reuse/records" / (text(r["id"]) + ".json")));
    test(alternatives.size() >= 2, "two independent legal sby guarantees unavailable");
    for (const auto &r : alternatives)
        test(text(r["mapping"]["pairs"]["acc_out"]) == "acc_out" &&
            text(r["mapping"]["typed_edge"]["bindings"]["acc_out"]["parent_alias"]["from"]) == "sby_unit.u_dut.acc_internal",
            "original typed parent alias was not audited");
    const auto streamJob = jsonFile(sby / "jobs" / (text(streamPair["plain_job_id"]) + ".json"));
    std::set<std::string> variantIds, jobIds;
    for (size_t size : {1u, 2u}) {
        std::vector<J> chosen(alternatives.begin(), alternatives.begin() + size);
        std::sort(chosen.begin(), chosen.end(), [](const J &a, const J &b) { return text(a["id"]) < text(b["id"]); });
        J ids = list(); for (const auto &r : chosen) append(ids, r["id"]);
        const auto id = veval::sha256(canonical(list({streamPair["plain_job_id"], ids})));
        test(variantIds.insert(id).second, "different sets shared a variant identity");
        const auto dir = out / "reuse-alternatives" / id;
        writeText(dir / "products" / productPath(streamJob).filename(), guaranteeVariant(readText(productPath(streamJob)), chosen));
        std::vector<std::string> args{executable("python3"), (root / "scripts/consflow_jobs.py").string(), "--out", (dir / "products").string(),
            "--log", (sby / "transport/log").string(), "--jobs", (dir / "jobs").string(), "--instance", text(streamJob["target"]["instance"]),
            "--engine", "sby", "--method", "smtbmc", "--solver", "z3", "--no-memory-limit", "--ladder", canonical(streamJob["engine"]["ladder"]), "--binary", binary.string()};
        for (const auto &input : items(streamJob["inputs"])) if (text(input["role"]) == "design") args.insert(args.end(), {"--design", text(input["path"])});
        run(args, "reuse-alternative-" + std::to_string(size));
        const auto generated = jsonFile(dir / "jobs/index.json");
        for (const auto &r : items(generated["jobs"])) if (equal(r["source_entry"], stream["entry"]))
            test(jobIds.insert(text(r["job_id"])).second, "different legal sets shared a Job identity");
    }
    test(jobIds.size() == 2, "alternative guarded Jobs not generated");

    // Pause the real generator after records/variant are durable. The C++
    // dependency shim emits no Job or Result; resume must finish the same pair.
    const auto faultTools = out / "reuse-fault-tools";
    fs::create_directories(faultTools);
    fs::create_symlink(fs::canonical("/proc/self/exe"), faultTools / "consflow_jobs");
    const auto oldJobs = task::env("CONSFLOW_JOBS");
    ::setenv("VEVAL_WORKFLOW_REAL_JOBS", (binary.parent_path() / "consflow_jobs").c_str(), 1);
    ::setenv("CONSFLOW_JOBS", (faultTools / "consflow_jobs").c_str(), 1);
    ::setenv("VEVAL_WORKFLOW_FAULT_MODE", "reuse-generation", 1);
    const auto interruptedDir = out / "reuse-interrupted";
    auto interruptedArgs = command("discharge", interruptedDir, "on");
    const pid_t child = ::fork(); require(child >= 0, "reuse fork failed");
    if (!child) {
        const int fd = ::open((out / "reuse-interrupted.log").c_str(), O_WRONLY | O_CREAT, 0600);
        ::dup2(fd, STDOUT_FILENO); ::dup2(fd, STDERR_FILENO); ::close(fd);
        std::vector<char *> argv; for (auto &arg : interruptedArgs) argv.push_back(arg.data()); argv.push_back(nullptr);
        ::execv(binary.c_str(), argv.data()); _exit(127);
    }
    bool ready = false; const auto deadline = monotonic() + 90;
    while (monotonic() < deadline && !ready) {
        for (const auto &file : filesUnder(interruptedDir / "reuse/variants"))
            ready = ready || file.filename() == "generation-interrupt-ready";
        if (!ready) std::this_thread::sleep_for(std::chrono::milliseconds(50));
    }
    ::kill(child, SIGKILL); int status = 0; ::waitpid(child, &status, 0);
    test(ready, "generation interruption checkpoint not reached");
    J frozen;
    { Database db(interruptedDir / "check.sqlite");
      const auto states = db.rows("SELECT * FROM reuse_state WHERE stage IN ('record-written','variant-written')");
      test(states.size() == 1, "unregistered pair not durable"); frozen = parse(text(states.front()["decision"]));
      test(db.rows("SELECT job_id FROM problems WHERE plain_job_id=?", {frozen["plain_job_id"]}).empty(), "engine Job registered before checkpoint"); }
    ::unsetenv("VEVAL_WORKFLOW_FAULT_MODE");
    interruptedArgs.push_back("--resume"); run(interruptedArgs, "reuse-interrupted-resume");
    { Database db(interruptedDir / "check.sqlite");
      const auto state = db.rows("SELECT * FROM reuse_state WHERE plain_job_id=?", {frozen["plain_job_id"]});
      test(state.size() == 1 && equal(parse(text(state.front()["decision"])), frozen) && text(state.front()["stage"]) == "job-registered", "resume reselected guarantee set");
      test(db.rows("SELECT job_id FROM problems WHERE plain_job_id=?", {frozen["plain_job_id"]}).size() == 1, "resume duplicated a guarded Job"); }
    ::unsetenv("VEVAL_WORKFLOW_REAL_JOBS");
    if (oldJobs.empty()) ::unsetenv("CONSFLOW_JOBS"); else ::setenv("CONSFLOW_JOBS", oldJobs.c_str(), 1);
    for (const auto &name : {"handshake", "relabel"}) {
        const auto dir = out / (std::string("reuse-") + name);
        run(command(name, dir, "on"), std::string("reuse-") + name);
        const auto report = jsonFile(dir / "check.json");
        test(numeric(report["reuse"]["candidates"]) == 0 && equal(report["counts"], jsonFile(out / name / "check.json")["counts"]), "zero-candidate source answers changed");
    }
    auto boundedArgs = command("discharge", out / "reuse-bmc", "on"); boundedArgs[3] = "bmc";
    run(boundedArgs, "reuse-bmc");
    const auto bounded = jsonFile(out / "reuse-bmc/check.json");
    test(numeric(bounded["reuse"]["candidates"]) == 0 && equal(bounded["counts"], jsonFile(out / "bmc/check.json")["counts"]), "bounded evidence became a guarantee");
    return count;
}
