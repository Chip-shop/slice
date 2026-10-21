// Task-interface acceptance on the existing sourced accumulator/path corpora.
// No new hardware or property is invented here. Fault tools exercise resource
// ownership; actual proof/refutation cases use the unchanged design and spec.
#include "util/JsonEscape.h"
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <sys/stat.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <vector>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
namespace {
unsigned checks = 0;
void need(bool okay, const std::string& message) { if (!okay) throw std::runtime_error(message); }
std::string read(const fs::path& path) {
    std::ifstream input(path); need(bool(input), "Cannot read " + path.string());
    return {(std::istreambuf_iterator<char>(input)), {}};
}
void write(const fs::path& path, const std::string& text) {
    std::ofstream out(path); out << text; need(bool(out), "Cannot write " + path.string());
}
std::string json(const std::string& text) { return '"' + veval::util::jsonEscape(text) + '"'; }
pid_t spawn(const std::vector<std::string>& args, const fs::path& cwd, const fs::path& log) {
    std::vector<char*> argv;
    for (const auto& arg : args) argv.push_back(const_cast<char*>(arg.c_str()));
    argv.push_back(nullptr);
    const auto pid = ::fork(); need(pid >= 0, "Cannot fork test child");
    if (pid == 0) {
        if (::chdir(cwd.c_str()) || !std::freopen(log.c_str(), "w", stdout) || ::dup2(1, 2) < 0) ::_exit(127);
        ::execvp(argv[0], argv.data()); ::_exit(127);
    }
    return pid;
}
int finish(pid_t pid) {
    int status = 0; pid_t result;
    do { result = ::waitpid(pid, &status, 0); } while (result < 0 && errno == EINTR);
    need(result == pid, "Cannot wait for test child");
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
int run(const std::vector<std::string>& args, const fs::path& cwd, const fs::path& log) {
    return finish(spawn(args, cwd, log));
}
void okay(const std::string& name) { ++checks; std::cout << "ok " << name << '\n' << std::flush; }
}

int main(int argc, char** argv) {
    try {
        need(argc == 4, "test_fast_refute_task REPO NATIVE OUTPUT_PREFIX");
        const auto root = fs::canonical(argv[1]), native = fs::canonical(argv[2]);
        const auto out = fs::weakly_canonical(std::string(argv[3]) + '-' + std::to_string(::getpid()));
        need(out.string().rfind((root / "experiment").string() + '/', 0) == 0, "Test output must be under experiment/");
        need(fs::create_directories(out), "Test output already exists");
        auto verify = [&](const fs::path& file, const std::string& expression) {
            const auto status = run({"jq", "-e", expression, file.string()}, out, out / "assert.log");
            need(status == 0,
                 "JSON assertion failed for " + file.string() + ": " + expression + "; " + read(out / "assert.log"));
        };
        auto task = [&](const std::string& name, const std::string& property, const std::string& mode,
                        const std::string& instance = "", unsigned seconds = 30,
                        const std::string& corpus = "sby_unit") {
            const auto path = out / (name + ".json");
            const auto designFile = corpus == "sby_paths_unit" ? "sby_paths_design.v" : "sby_unit_design.v";
            write(path, "{\"schema\":\"veval-task/1\",\"design\":[" + json((root / "test/tools" / designFile).string()) +
                "],\"spec\":" + json((root / ("test/tools/" + corpus + ".sv")).string()) +
                ",\"top\":" + json(corpus) + ",\"property\":" + json(property) + ",\"mode\":" + json(mode) +
                ",\"depth\":5,\"limits\":{\"time_s\":" + std::to_string(seconds) + ",\"memory_bytes\":1000000000}" +
                (instance.empty() ? "" : ",\"instance\":" + json(instance)) + '}');
            return path;
        };
        auto invoke = [&](const std::string& name, const fs::path& config, int code, const std::string& expression) {
            const auto directory = out / name;
            const auto status = run({native.string(), "run", config.string(), "--out", directory.string()}, out, out / (name + ".log"));
            need(status == code,
                 "Unexpected task exit: " + name + "; " + read(out / (name + ".log")));
            verify(directory / "result.json", expression +
                " and .resources.cleanup_confirmed and .resources.memory_max_bytes == 1000000000 and .resources.swap_max_bytes == 0"
                " and .resources.peak_bytes <= .resources.memory_max_bytes");
            const auto unit = read(directory / "resource-unit.txt");
            const auto trimmedUnit = unit.substr(0, unit.find('\n'));
            need(run({"systemctl", "--user", "is-active", "--quiet", trimmedUnit}, out, out / "inactive.log") != 0,
                 "Resource unit is still active");
            okay(name); return directory;
        };
        const auto example = root / "test/fast_refute/tasks/accumulator-bmc.json";
        need(run({native.string(), "check", example.string()}, out, out / "check.log") == 0, "Task-relative paths fail outside repository cwd");
        okay("task-relative-paths");
        const auto refuted = invoke("refuted", task("stream", "p_stream_sets", "bmc"), 0,
            ".verdict == \"refuted\" and .selection.instance == \"sby_unit.u_dut\" and .selection.source_verdict == null"
            " and .environment.assume_count == 1 and .environment.reset_contract.polarity == \"active-high\"");
        verify(refuted / "native-result.json", ".witness_checked == true");
        invoke("bounded", task("clear", "p_clear_zeroes", "bmc"), 0, ".verdict == \"bounded-clean\"");
        invoke("proved", task("proof", "p_clear_zeroes", "prove", "sby_unit.u_dut.u_pe"), 0,
            ".verdict == \"proved\" and .selection.instance == \"sby_unit.u_dut.u_pe\"");
        const auto proofFailure = invoke("proof-refuted", task("bad-proof", "p_stream_sets", "prove"), 0,
            ".verdict == \"refuted\"");
        verify(proofFailure / "native-result.json", ".witness_checked == true");
        invoke("instance-b", task("path-b", "p_stream_sets_b", "bmc", "sby_paths_unit.u_dut.u_pe_b", 30, "sby_paths_unit"),
            0, ".verdict == \"refuted\" and .selection.instance == \"sby_paths_unit.u_dut.u_pe_b\"");
        invoke("unknown-property", task("bad-label", "p_missing", "bmc"), 1, ".status == \"error\" and .verdict == null");
        invoke("wrong-instance", task("bad-instance", "p_stream_sets", "bmc", "sby_unit.u_dut.missing"),
            1, ".status == \"error\" and .verdict == null");
        invoke("liveness", task("live", "p_stream_eventually", "bmc"), 1, ".status == \"error\" and .verdict == null");
        need(run({native.string(), "show", refuted.string()}, out, out / "show.log") == 0 &&
             read(out / "show.log").find("Result: refuted") != std::string::npos, "Saved result rendering failed");
        okay("show-result");
        const auto before = read(refuted / "result.json");
        need(run({native.string(), "run", example.string(), "--out", refuted.string()}, out, out / "collision.log") == 1 &&
             read(refuted / "result.json") == before, "Existing result was overwritten");
        okay("output-collision");

        const auto spaces = out / "sources with spaces"; fs::create_directory(spaces);
        fs::copy_file(root / "test/tools/sby_unit_design.v", spaces / "design.v");
        fs::copy_file(root / "test/tools/sby_unit.sv", spaces / "spec.sv");
        const auto relative = spaces / "task.json";
        write(relative, "{\"schema\":\"veval-task/1\",\"design\":[\"design.v\"],\"spec\":\"spec.sv\",\"top\":\"sby_unit\","
            "\"property\":\"p_stream_sets\",\"depth\":5,\"limits\":{\"time_s\":30,\"memory_bytes\":1000000000}}");
        invoke("spaces in output", relative, 0, ".verdict == \"refuted\"");
        const auto productTask = out / "product.json";
        write(productTask, "{\"schema\":\"veval-task/1\",\"design\":[" + json((root / "test/tools/sby_unit_design.v").string()) +
            "],\"spec\":" + json((refuted / "products/sby_acc_pe_spec.sv").string()) +
            ",\"property\":\"p_clear_zeroes\",\"depth\":5,\"limits\":{\"time_s\":30,\"memory_bytes\":1000000000}}");
        const auto reused = invoke("existing-product", productTask, 0, ".verdict == \"bounded-clean\" and .selection.instance == \"sby_unit.u_dut.u_pe\"");
        need(!fs::exists(reused / "transport.log"), "Existing product unexpectedly regenerated");
        for (const auto& mutation : std::vector<std::string>{".depth=false", ".typo=1", ".limits.memory_bytes=64000000001", ".limits.time_s=1200"}) {
            const auto bad = out / "invalid.json";
            need(run({"jq", mutation, (out / "stream.json").string()}, out, bad) == 0, "Cannot create malformed configuration");
            need(run({native.string(), "check", bad.string()}, out, out / "invalid.log") == 1, "Invalid task accepted: " + mutation);
            okay("reject " + mutation);
        }

        const auto* build = std::getenv("CONSFLOW_BUILD_DIR");
        const std::string previousBuild = build ? build : "";
        const auto fake = out / "fault-tools"; fs::create_directory(fake);
        write(fake / "veval", "#!/bin/sh\ntrap '' TERM\nsetsid sh -c 'trap \"\" TERM; sleep 30' &\nwait\n");
        need(::chmod((fake / "veval").c_str(), 0700) == 0, "Cannot make fault tool executable");
        ::setenv("CONSFLOW_BUILD_DIR", fake.c_str(), 1);
        invoke("timeout", task("short", "p_stream_sets", "bmc", "", 1), 124,
            ".status == \"timeout\" and .verdict == null and .resources.time_limit_s == 1");
        const auto cancelDir = out / "cancelled";
        const auto cancelConfig = task("cancel", "p_stream_sets", "bmc");
        const auto child = spawn({native.string(), "run", cancelConfig.string(), "--out", cancelDir.string()}, out, out / "cancel.log");
        const auto until = Clock::now() + std::chrono::seconds(10);
        while (!fs::exists(cancelDir / "transport.log") && Clock::now() < until)
            std::this_thread::sleep_for(std::chrono::milliseconds(25));
        need(::kill(child, SIGINT) == 0, "Cannot cancel task");
        need(finish(child) == 130, "Cancelled task did not return signal exit status");
        verify(cancelDir / "result.json", ".status == \"cancelled\" and .verdict == null and .resources.cleanup_confirmed");
        okay("cancelled-cleanup");
        write(fake / "veval", "#!/bin/sh\nexit 42\n");
        invoke("tool-error", task("tool-fail", "p_stream_sets", "bmc"), 1, ".status == \"error\" and .verdict == null");
        if (previousBuild.empty()) ::unsetenv("CONSFLOW_BUILD_DIR"); else ::setenv("CONSFLOW_BUILD_DIR", previousBuild.c_str(), 1);
        write(out / "summary.json", "{\"checks_passed\":" + std::to_string(checks) + ",\"status\":\"passed\"}\n");
        std::cout << checks << " task-interface checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception& error) { std::cerr << "FAIL: " << error.what() << '\n'; return 1; }
}
