// End-to-end native CLI fault checks. A C++ relay forwards a real sourced
// model to real Z3 and interrupts a selected query at the protocol boundary.
#include <cerrno>
#include <csignal>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

namespace fs = std::filesystem;
namespace {
void need(bool value, const std::string& message) { if (!value) throw std::runtime_error(message); }
std::string read(const fs::path& path) {
    std::ifstream stream(path); need(bool(stream), "Cannot open " + path.string());
    return {(std::istreambuf_iterator<char>(stream)), {}};
}
void write(const fs::path& path, const std::string& text) {
    std::ofstream stream(path); stream << text; need(bool(stream), "Cannot write " + path.string());
}
std::string quote(const std::string& text) {
    std::string result = "'";
    for (auto ch : text) result += ch == '\'' ? "'\\''" : std::string(1, ch);
    return result + '\'';
}
int command(const std::vector<std::string>& args, const fs::path& directory, const fs::path& log) {
    std::string text = "cd " + quote(directory.string()) + " && timeout --kill-after=2s 20s";
    for (const auto& arg : args) text += ' ' + quote(arg);
    text += " >" + quote(log.string()) + " 2>&1";
    const auto status = std::system(text.c_str());
    need(status >= 0, "Cannot start test command");
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
std::string environment(const char* name) {
    const auto* value = std::getenv(name); return value ? value : "";
}
fs::path executable(const std::string& name) {
    const auto path = environment("PATH");
    std::size_t begin = 0;
    while (begin <= path.size()) {
        const auto end = path.find(':', begin);
        const auto candidate = fs::path(path.substr(begin, end == path.npos ? end : end - begin)) / name;
        if (::access(candidate.c_str(), X_OK) == 0) return fs::absolute(candidate);
        if (end == path.npos) break;
        begin = end + 1;
    }
    throw std::runtime_error("Missing executable: " + name);
}
void noSurvivors(const fs::path& records) {
    if (!fs::exists(records)) return;
    std::ifstream stream(records);
    pid_t pid;
    while (stream >> pid) {
        need(pid > 0, "Invalid recorded process ID");
        int status = 0;
        const auto reaped = ::waitpid(pid, &status, WNOHANG);
        if (reaped == 0) {
            // This is still our adopted child; clean up before failing the test.
            ::kill(pid, SIGKILL); ::waitpid(pid, &status, 0);
            throw std::runtime_error("Native CLI left a live solver descendant");
        }
        need(::kill(pid, 0) < 0 && errno == ESRCH, "A solver process survived or was not reaped");
    }
}
}

int main(int argc, char** argv) {
    try {
        need(argc == 5, "Usage: test_fast_refute_cli REPO OUTPUT_PREFIX NATIVE PEER");
        const auto root = fs::canonical(argv[1]);
        const auto out = fs::weakly_canonical(std::string(argv[2]) + "-" + std::to_string(::getpid()));
        need(out.string().rfind((root / "experiment").string() + '/', 0) == 0, "Output must be under experiment/");
        need(fs::create_directories(out), "Output already exists");
        need(::prctl(PR_SET_CHILD_SUBREAPER, 1) == 0, "Cannot adopt test descendants");
        const auto realSolver = executable("z3");
        const auto path = environment("PATH");
        const auto bin = out / "bin"; fs::create_directory(bin);
        fs::create_symlink(fs::canonical(argv[4]), bin / "z3");
        const auto config = out / "model.sby";
        write(config, "[options]\nmode prep\nmake_model smt2\n\n[script]\n"
                      "read_verilog -formal sby_unit_design.v\n"
                      "read_verilog -formal -sv -D STREAM fast_refute_unit.sv\n"
                      "prep -top fast_refute_unit\n\n[files]\n"
                      "test/tools/sby_unit_design.v\ntest/tools/fast_refute_unit.sv\n");
        need(command({"bash", (root / "scripts/sby_dev.sh").string(), "-d", (out / "prep").string(), config.string()},
                     root, out / "prep.log") == 0, "SBY model preparation failed");
        const auto model = out / "prep/model/design_smt2.smt2";
        unsigned checks = 0;
        std::string activation, validation, fullQuery;
        const auto run = [&](const std::string& name, const std::string& mode, const std::string& strategy,
                             unsigned query, const std::string& action, int expectedCode,
                             const std::string& verdict, bool cancel = false, bool missing = false,
                             bool invalidSeed = false, unsigned targetSession = 1) {
            const auto work = out / fullQuery / validation / activation / name; fs::create_directory(work);
            const auto result = work / "result.json", pids = work / "pids.txt";
            std::vector<std::string> args;
            if (cancel) args = {"timeout", "--preserve-status", "--signal=TERM", "--kill-after=3s",
                                targetSession == 2 ? "0.5s" : "0.2s"};
            args.insert(args.end(), {"env", "PATH=" + (missing ? work.string() : bin.string() + ':' + path),
                "FR_TEST_MODE=" + mode, "FR_TEST_REAL_SOLVER=" + realSolver.string(),
                "FR_TEST_QUERY=" + std::to_string(query), "FR_TEST_ACTION=" + action,
                "FR_TEST_SESSION=" + std::to_string(targetSession), "FR_TEST_SESSIONS=" + (work / "sessions.txt").string(),
                "FR_TEST_PIDS=" + pids.string(), fs::canonical(argv[3]).string(), model.string(),
                "--seed", invalidSeed ? "missing/instance" : "dut/u_pe", "--strategy", strategy,
                "--activation", activation, "--validation-session", validation,
                "--full-query", fullQuery,
                "--query-timeout", cancel ? "5000" : "300", "--depth", "8", "--output", result.string()});
            const auto code = command(args, root, work / "log.txt");
            noSurvivors(pids);
            need(code == expectedCode, "Wrong exit code for " + name + "; see " + (work / "log.txt").string());
            const auto text = read(result);
            need(text.find("\"verdict\": \"" + verdict + "\"") != text.npos, "Wrong verdict for " + name);
            need(text.find("\"trace\": null") != text.npos && text.find("\"witness_checked\": false") != text.npos,
                 "Fault path published a witness: " + name);
            if (invalidSeed || missing) need(!fs::exists(pids), "Preflight failure started a solver");
            if (name.rfind("validate-", 0) == 0)
                need(read(work / "log.txt").find("FR refine") == std::string::npos, "Uncertain query triggered refinement");
            if (name.rfind("validate-", 0) == 0 || name.rfind("confirm-", 0) == 0) {
                need(text.find("\"bounded_clean_frames\": 2") != text.npos,
                     "Interrupted query lost or overstated already-checked frames");
                need(text.find("\"cleanup_confirmed\": true") != text.npos,
                     "Interrupted search did not report its confirmed cleanup");
            }
            if (targetSession == 2) {
                std::ifstream sessions(work / "sessions.txt");
                pid_t first = 0, second = 0;
                need(bool(sessions >> first >> second) && first != second,
                     "Fault did not exercise two live solver sessions");
                need(read(work / "log.txt").find("FR query-start phase=validate") != std::string::npos,
                     "Fault happened before separate validation began");
            }
            ++checks; std::cout << "PASS " << fullQuery << '/' << validation << '/' << activation << '/' << name << '\n' << std::flush;
        };
        for (const std::string queryMode : {"incremental", "qfufbv"}) {
            fullQuery = queryMode; fs::create_directory(out / queryMode);
            for (const std::string session : {"shared", "separate"}) {
                validation = session; fs::create_directory(out / queryMode / session);
                for (const std::string mode : {"scoped", "assumptions"}) {
                    if (queryMode == "qfufbv" && mode == "assumptions") continue;
                    activation = mode; fs::create_directory(out / queryMode / session / mode);
                    for (const auto& action : {std::string("unknown"), std::string("stall")}) {
                        run("local-" + action, "proxy", "core", 1, action, 0, "unknown");
                        run("validate-" + action, "proxy", "core", session == "shared" ? 4 : 1, action, 0, "unknown",
                            false, false, false, session == "shared" ? 1 : 2);
                        run("confirm-" + action, "proxy", session == "shared" ? "direct" : "core",
                            session == "shared" ? 4 : 2, action, 0, "unknown", false, false, false, session == "shared" ? 1 : 2);
                    }
                    run("protocol-error", "proxy", "core", 1, "error", 1, "error");
                    run("early-exit", "exit", "core", 1, "", 1, "error");
                    run("abnormal-final-exit", "unknown-late", "core", 1, "", 1, "error");
                    run("cancel", "proxy", "core", 1, "stall", 143, "unknown", true);
                    run("missing-executable", "proxy", "core", 1, "", 1, "error", false, true);
                    run("invalid-seed", "proxy", "core", 1, "", 1, "error", false, false, true);
                    if (session == "separate")
                        run("validate-cancel", "proxy", "core", 1, "stall", 143, "unknown", true, false, false, 2);
                }
            }
        }
        // OSS CAD's executable launchers can add descendants beyond the two
        // relay receipts. As the test subreaper, reap already-dead adopted
        // children too; a live child still returns zero and fails this check.
        std::ofstream adopted(out / "adopted-exits.txt");
        while (true) {
            int status = 0;
            const auto child = ::waitpid(-1, &status, WNOHANG);
            if (child < 0 && errno == EINTR) continue;
            if (child < 0 && errno == ECHILD) break;
            need(child > 0, "CLI suite left a live child process");
            adopted << child << ' ' << status << '\n';
        }
        std::cout << "PASS " << checks << " native CLI fault paths; no live/retained solver children\nEvidence: " << out << '\n';
        return 0;
    } catch (const std::exception& error) { std::cerr << "FAIL: " << error.what() << '\n'; return 1; }
}
