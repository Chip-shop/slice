#include "Task.h"
#include "util/AtomicOutput.h"
#include "util/ChildProcess.h"
#include "util/JsonEscape.h"
#include "util/ProcessGroup.h"

#include <algorithm>
#include <chrono>
#include <csignal>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <regex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <sys/file.h>
#include <thread>
#include <unistd.h>
#include <vector>

namespace veval::fast_refute {
namespace {
namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
const fs::path repo = FAST_REFUTE_ROOT;
volatile sig_atomic_t stopSignal = 0;
void stop(int value) { stopSignal = value; }
std::string json(const std::string& value) { return "\"" + util::jsonEscape(value) + "\""; }
void need(bool okay, const std::string& why) { if (!okay) throw std::runtime_error(why); }
std::string read(const fs::path& path) {
    std::ifstream in(path); need(bool(in), "Cannot read " + path.string());
    return {(std::istreambuf_iterator<char>(in)), {}};
}
void save(const fs::path& path, const std::string& text) {
    util::writeAtomic(path.string(), [&](std::ostream& out) { out << text; });
}
std::string env(const char* key, const std::string& fallback = {}) {
    const auto* value = std::getenv(key); return value && *value ? value : fallback;
}
double elapsed(Clock::time_point start) { return std::chrono::duration<double>(Clock::now() - start).count(); }
std::string trim(std::string value) {
    const auto first = value.find_first_not_of(" \t\r\n");
    return first == value.npos ? "" : value.substr(first, value.find_last_not_of(" \t\r\n") - first + 1);
}
std::string array(const std::vector<std::string>& values) {
    std::string text = "[";
    for (const auto& value : values) { if (text.size() > 1) text += ','; text += json(value); }
    return text + ']';
}
std::string yosysString(const std::string& value) {
    need(value.find_first_of("\r\n") == value.npos, "Newline in Yosys argument");
    std::string result = "\"";
    for (char c : value) { if (c == '\\' || c == '"') result += '\\'; result += c; }
    return result + '"';
}
std::map<std::string, std::string> fields(const std::string& text) {
    std::map<std::string, std::string> result;
    std::istringstream input(text); std::string line;
    while (std::getline(input, line)) {
        const auto split = line.find('=');
        if (split != line.npos) result[line.substr(0, split)] = line.substr(split + 1);
    }
    return result;
}
unsigned durationSeconds(const std::string& text) {
    unsigned total = 0; std::istringstream input(text); std::string part;
    const std::regex component("([0-9]+)(min|s)");
    while (input >> part) {
        std::smatch match; need(std::regex_match(part, match, component), "Unexpected resource duration: " + text);
        total += static_cast<unsigned>(std::stoul(match[1])) * (match[2] == "min" ? 60 : 1);
    }
    return total;
}

// Commands are argv vectors, never shell text. Workers live in a cgroup, so
// cleanup also covers descendants that create their own process sessions.
int command(const std::vector<std::string>& arguments, const fs::path& log,
            double seconds = 10, bool progress = false, bool cancellable = false,
            const fs::path& directory = {}) {
    need(!arguments.empty(), "Empty command");
    std::vector<char*> argv;
    for (const auto& arg : arguments) argv.push_back(const_cast<char*>(arg.c_str()));
    argv.push_back(nullptr);
    int fd = ::open(log.c_str(), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    need(fd >= 0, "Cannot open command log: " + log.string());
    std::string descriptorError;
    if (!util::moveAboveStandardDescriptors(fd, descriptorError, "task log")) {
        ::close(fd); throw std::runtime_error(descriptorError);
    }
    const auto child = ::fork();
    if (child == 0) {
        if (!directory.empty() && ::chdir(directory.c_str())) ::_exit(127);
        if (::setpgid(0, 0) || ::dup2(fd, STDOUT_FILENO) < 0 || ::dup2(fd, STDERR_FILENO) < 0) ::_exit(127);
        if (fd > STDERR_FILENO) ::close(fd);
        ::execvp(argv[0], argv.data()); ::_exit(127);
    }
    ::close(fd); need(child > 0, "Cannot fork command");
    std::ifstream tail; std::string pending;
    if (progress) tail.open(log);
    auto forward = [&] {
        if (cancellable && stopSignal) throw std::runtime_error("Task interrupted");
        if (!progress) return;
        tail.clear(); char block[4096];
        while (tail.read(block, sizeof block) || tail.gcount()) pending.append(block, static_cast<size_t>(tail.gcount()));
        size_t end;
        while ((end = pending.find('\n')) != pending.npos) {
            const auto line = pending.substr(0, end); pending.erase(0, end + 1);
            if (line.rfind("FR ", 0) == 0) std::cout << line << '\n' << std::flush;
            const auto engine = line.find("engine_0."), message = line.find("## ");
            if (engine != line.npos && message != line.npos)
                std::cout << "PROOF " << line.substr(engine + 9) << '\n' << std::flush;
        }
    };
    const auto status = util::waitForProcessGroup(child,
        Clock::now() + std::chrono::milliseconds(static_cast<long long>(seconds * 1000)),
        std::chrono::milliseconds(25), forward);
    forward();
    need(status.error.empty(), status.error);
    if (status.timedOut) return 124;
    return WIFEXITED(status.status) ? WEXITSTATUS(status.status) : 128 + WTERMSIG(status.status);
}
std::string query(const std::vector<std::string>& args, const fs::path& log) {
    const auto code = command(args, log);
    need(code == 0, "Command failed (" + std::to_string(code) + "): " + read(log));
    return read(log);
}
std::string jq(const std::string& expression, const fs::path& source, const fs::path& log) {
    return query({"jq", "-er", expression, source.string()}, log);
}

struct Task {
    fs::path source, spec;
    std::vector<std::string> design, includeDirs, defines;
    std::string top, property, instance, mode, solver;
    unsigned depth = 20, seconds = 1190;
    unsigned long long memory = 64000000000ULL;
    std::string normalized() const {
        return "{\"schema\":\"veval-task/1\",\"design\":" + array(design) +
            ",\"spec\":" + json(spec.string()) + ",\"property\":" + json(property) +
            (top.empty() ? "" : ",\"top\":" + json(top)) +
            (instance.empty() ? "" : ",\"instance\":" + json(instance)) +
            ",\"mode\":" + json(mode) + ",\"depth\":" + std::to_string(depth) +
            ",\"solver\":" + json(solver) + ",\"include_dirs\":" + array(includeDirs) +
            ",\"defines\":" + array(defines) + ",\"limits\":{\"time_s\":" + std::to_string(seconds) +
            ",\"memory_bytes\":" + std::to_string(memory) + "}}\n";
    }
};
Task loadTask(const fs::path& source, const fs::path& log) {
    Task task; task.source = fs::canonical(source);
    need(fs::file_size(task.source) <= 1024 * 1024, "Task file exceeds 1 MiB");
    const auto text = query({"jq", "-ej", "-f", (repo / "src/fast_refute/TaskSchema.jq").string(), task.source.string()}, log);
    std::map<std::string, std::vector<std::string>> values;
    size_t pos = 0;
    while (pos < text.size()) {
        const auto keyEnd = text.find('\0', pos), valueEnd = keyEnd == text.npos ? text.npos : text.find('\0', keyEnd + 1);
        need(valueEnd != text.npos, "Malformed task parser output");
        values[text.substr(pos, keyEnd - pos)].push_back(text.substr(keyEnd + 1, valueEnd - keyEnd - 1));
        pos = valueEnd + 1;
    }
    auto scalar = [&](const std::string& name) { need(values[name].size() == 1, "Invalid task field " + name); return values[name][0]; };
    auto path = [&](const std::string& name) { return fs::canonical(task.source.parent_path() / fs::path(name)); };
    task.spec = path(scalar("spec")); need(fs::is_regular_file(task.spec), "spec must be a regular file");
    for (const auto& name : values["design"]) {
        auto resolved = path(name); need(fs::is_regular_file(resolved), "design must be a regular file");
        task.design.push_back(resolved.string());
    }
    for (const auto& name : values["include_dirs"]) {
        auto resolved = path(name); need(fs::is_directory(resolved), "include_dirs must be directories");
        task.includeDirs.push_back(resolved.string());
    }
    task.defines = values["defines"]; task.top = scalar("top"); task.property = scalar("property");
    task.instance = scalar("instance"); task.mode = scalar("mode"); task.solver = scalar("solver");
    task.depth = static_cast<unsigned>(std::stoul(scalar("depth")));
    task.seconds = static_cast<unsigned>(std::stoul(scalar("time_s")));
    task.memory = std::stoull(scalar("memory_bytes"));
    return task;
}

struct Product { fs::path path; std::string module, instance; bool matches = false; int depth = -1; };
struct TaskTimeout : std::runtime_error { using std::runtime_error::runtime_error; };
Product product(const fs::path& path, const std::string& label) {
    Product result; result.path = path;
    std::ifstream input(path); need(bool(input), "Cannot read product " + path.string());
    const std::regex assertion("^  " + label + "\\s*:\\s*assert\\s+property\\s*\\(");
    const std::regex depth("^// depth:\\s*([0-9]+) below the boundary\\s*$");
    std::string line;
    while (std::getline(input, line)) {
        if (line.rfind("// module:", 0) == 0) result.module = trim(line.substr(10));
        if (line.rfind("// instance:", 0) == 0) result.instance = trim(line.substr(12));
        std::smatch match;
        if (std::regex_match(line, match, depth)) result.depth = std::stoi(match[1]);
        if (std::regex_search(line, assertion)) result.matches = true;
    }
    return result;
}
std::string helper(const std::string& name) {
    const auto directory = env("CONSFLOW_BUILD_DIR", (repo / "build").string());
    const auto path = fs::absolute(fs::path(directory) / name);
    need(::access(path.c_str(), X_OK) == 0,
         "Missing " + name + ": " + path.string() + "; set CONSFLOW_BUILD_DIR to the existing veval build directory");
    return path.string();
}
void phase(const fs::path& out, const std::string& name, const std::string& state, double seconds = 0) {
    const auto record = "{\"phase\":" + json(name) + ",\"state\":" + json(state) +
        ",\"elapsed_s\":" + std::to_string(seconds) + "}\n";
    save(out / "progress.json", record);
    std::ofstream events(out / "events.jsonl", std::ios::app); events << record;
    need(bool(events), "Cannot write task progress");
    std::cout << "TASK " << name << ' ' << state;
    if (state == "done") std::cout << " (" << seconds << " s)";
    std::cout << '\n' << std::flush;
}

int worker(const fs::path& out) {
    const auto start = Clock::now();
    try {
        // Internal worker entry is accepted only inside its named resource unit.
        const auto token = env("VEVAL_TASK_UNIT");
        need(!token.empty() && read("/proc/self/cgroup").find(token) != std::string::npos,
             "Task worker requires the run command's resource cgroup");
        const auto task = loadTask(out / "effective.json", out / "parse.log");
        auto stage = [&](const std::string& name, const std::vector<std::string>& args, bool forward = false,
                         const fs::path& directory = fs::path{}) {
            phase(out, name, "start"); const auto begin = Clock::now();
            const auto remaining = std::max(0.0, static_cast<double>(task.seconds) - elapsed(start));
            const auto code = command(args, out / (name + ".log"), remaining, forward, true, directory);
            phase(out, name, "done", elapsed(begin)); return code;
        };
        std::vector<std::string> hashArgs{"sha256sum", task.spec.string()};
        hashArgs.insert(hashArgs.end(), task.design.begin(), task.design.end());
        need(command(hashArgs, out / "inputs.sha256", task.seconds) == 0, "Cannot fingerprint task inputs");
        Product selected = product(task.spec, task.property);
        if (selected.module.empty() || selected.instance.empty()) {
            need(!task.top.empty(), "Original spec requires top; generated ConsFlow products carry their own instance");
            std::vector<std::string> args{helper("veval"), "transport", task.spec.string()};
            args.insert(args.end(), task.design.begin(), task.design.end());
            args.insert(args.end(), {"--top", task.top, "--out", (out / "products").string(), "--log", (out / "transport").string()});
            for (const auto& item : task.includeDirs) args.insert(args.end(), {"-I", item});
            for (const auto& item : task.defines) args.insert(args.end(), {"-D", item});
            const auto code = stage("transport", args);
            if (code == 124) throw TaskTimeout("Task budget exhausted during transport");
            need(code == 0, "Transport failed; see transport.log");
            std::vector<Product> candidates;
            for (const auto& entry : fs::recursive_directory_iterator(out / "products")) {
                if (!entry.is_regular_file() || entry.path().extension() != ".sv") continue;
                auto candidate = product(entry.path(), task.property);
                if (candidate.matches && !candidate.module.empty() && !candidate.instance.empty() &&
                    (task.instance.empty() || candidate.instance == task.instance)) candidates.push_back(std::move(candidate));
            }
            need(!candidates.empty(), "No asserted landing for property " + task.property +
                (task.instance.empty() ? "" : " at " + task.instance) + "; see products/ and transport/");
            for (const auto& candidate : candidates) need(candidate.depth >= 0, "Product lacks hierarchy-depth metadata");
            std::sort(candidates.begin(), candidates.end(), [&](const Product& a, const Product& b) {
                return a.depth == b.depth ? a.instance < b.instance : a.depth < b.depth;
            });
            need(candidates.size() == 1 || candidates[0].depth != candidates[1].depth,
                 "Ambiguous outermost landings; specify instance in the task");
            selected = candidates.front();
        }
        need(selected.matches, "Property is not an assertion in this product: " + task.property);
        need(task.instance.empty() || selected.instance == task.instance, "Product instance does not match task instance");
        save(out / "selection.json", "{\"property\":" + json(task.property) + ",\"instance\":" + json(selected.instance) +
             ",\"module\":" + json(selected.module) + ",\"product\":" + json(selected.path.string()) +
             ",\"scope\":\"selected-module\",\"source_verdict\":null}\n");
        std::cout << "TASK property=" << task.property << " instance=" << selected.instance << '\n' << std::flush;
        for (const auto& item : std::vector<std::pair<const char*, const char*>>{
                 {"CONSFLOW_SVA_MONITOR", "consflow_sva_monitor"},
                 {"CONSFLOW_YOSYS_IDENTIFIER", "consflow_yosys_identifier"}})
            if (env(item.first).empty()) ::setenv(item.first, helper(item.second).c_str(), 1);
        if (env("CONSFLOW_OBSERVATION").empty()) {
            const auto plugin = fs::path(env("CONSFLOW_BUILD_DIR", (repo / "build").string())) / "consflow_observation.so";
            ::setenv("CONSFLOW_OBSERVATION", fs::absolute(plugin).c_str(), 1);
        }
        const auto wrapper = out / "wrapper";
        save(out / "wrapper-request.json", "{\"product\":" + json(selected.path.string()) +
            ",\"instance\":" + json(selected.instance) + ",\"property\":" + json(task.property) +
            ",\"label\":" + json(task.property) + ",\"module\":" + json(selected.module) +
            ",\"work_dir\":" + json(wrapper.string()) + ",\"design_files\":" + array(task.design) +
            ",\"include_paths\":" + array(task.includeDirs) + ",\"defines\":" + array(task.defines) +
            ",\"systemverilog\":true,\"stages\":[],\"prepare_only\":true}\n");
        const auto wrapperCode = stage("wrapper", {"python3", (repo / "scripts/sby_engine.py").string(), "cell", "--request", (out / "wrapper-request.json").string()});
        if (wrapperCode == 124) throw TaskTimeout("Task budget exhausted during wrapper preparation");
        need(wrapperCode == 0,
             "Wrapper preparation failed; see wrapper.log");
        const auto cell = wrapper / "cell.json";
        (void)jq("if (.wrapper.asserts == [" + json(task.property) + "]) and (.wrapper.liveness == []) "
                 "then \"prepared\" else error(.sby_detail // \"Selected safety property was not prepared; see wrapper/cell.json\") end",
                 cell, out / "wrapper-check.log");
        save(out / "environment.json", jq(".wrapper | {assumes,assume_count,reset_contract,derived_premises}", cell, out / "environment.log"));
        const auto top = trim(jq(".product.module", cell, out / "top.log"));
        need(std::regex_match(top, std::regex("[A-Za-z_][A-Za-z0-9_]*")), "Unsupported wrapper top identifier");
        const auto observed = trim(jq(".observations.design // \"\"", cell, out / "observation.log"));
        const auto design = observed.empty() ? task.design : std::vector<std::string>{observed};
        std::string script = "read_verilog -sv -formal -noautowire";
        for (const auto& item : task.includeDirs) script += ' ' + yosysString("-I" + item);
        for (const auto& item : task.defines) script += ' ' + yosysString("-D" + item);
        for (const auto& item : design) script += ' ' + yosysString(item);
        script += "\nread_verilog -sv -formal -noautowire " + yosysString((wrapper / "top.v").string()) + "\nprep -top " + top + '\n';
        const std::string options = task.mode == "bmc" ? "mode prep\nmake_model smt2_nomem\n" :
            "mode prove\ndepth " + std::to_string(task.depth) + '\n';
        const std::string engine = task.mode == "bmc" ? "" : "smtbmc --nomem " + task.solver;
        save(out / "task.sby", "[options]\n" + options + "\n[engines]\n" + engine + "\n\n[script]\n" + script);
        const auto sbyDir = out / "sby";
        // SBY builds shell commands from its workdir without quoting it. Use a
        // fixed relative directory and an argv-level chdir, including when the
        // user's output path has spaces or shell metacharacters.
        const auto sbyCode = stage(task.mode == "bmc" ? "model" : "proof",
            {"bash", (repo / "scripts/sby_dev.sh").string(), "-d", "sby", (out / "task.sby").string()}, true, out);
        if (sbyCode == 124) throw TaskTimeout("Task budget exhausted during SBY preparation/proof");
        std::string verdict, reason;
        auto boundedCheck = [&] {
            const auto code = stage("search", {fs::canonical("/proc/self/exe").string(),
                (sbyDir / "model/design_smt2_nomem.smt2").string(), "--seed", ".", "--strategy", "direct",
                "--depth", std::to_string(task.depth), "--solver", task.solver, "--query-timeout", "120000",
                "--output", (out / "native-result.json").string()}, true);
            if (code == 124) throw TaskTimeout("Task budget exhausted during bounded checking");
            need(code == 0, "Native checker failed; see native-result.json and search.log");
            verdict = trim(jq(".verdict", out / "native-result.json", out / "verdict.log"));
            need(verdict == "refuted" || verdict == "bounded-clean" || verdict == "unknown", "Unexpected native verdict");
            if (verdict == "refuted") (void)jq(".witness_checked == true", out / "native-result.json", out / "witness-check.log");
            reason = "Native BMC at the selected module; source-boundary attribution is not automatic";
        };
        if (task.mode == "bmc") {
            need(sbyCode == 0, "Yosys model preparation failed; see model.log");
            boundedCheck();
        } else {
            const auto status = fs::exists(sbyDir / "status") ? trim(read(sbyDir / "status")) : "";
            verdict = "unknown"; reason = "SBY did not complete an unbounded proof; inspect proof.log";
            if (sbyCode == 0 && status.rfind("PASS", 0) == 0) {
                const auto base = read(sbyDir / "engine_0/logfile_basecase.txt");
                const auto induction = read(sbyDir / "engine_0/logfile_induction.txt");
                need(base.find("Status: passed") != base.npos && induction.find("Status: passed") != induction.npos &&
                     induction.find("Temporal induction successful") != induction.npos, "Incomplete induction proof receipts");
                verdict = "proved"; reason = "SBY basecase and induction passed at the selected module";
            } else {
                need(status.rfind("FAIL", 0) == 0 || status.rfind("UNKNOWN", 0) == 0,
                     "SBY execution failed; see proof.log");
                const auto baseLog = sbyDir / "engine_0/logfile_basecase.txt";
                if (status.rfind("FAIL", 0) == 0 && fs::exists(baseLog) && read(baseLog).find("BMC failed") != std::string::npos) {
                    boundedCheck();
                    if (verdict != "refuted") {
                        verdict = "unknown";
                        reason = "SBY basecase failure was not reproduced and checked by the native checker";
                    }
                }
            }
        }
        need(command({"sha256sum", "-c", (out / "inputs.sha256").string()}, out / "input-check.log", task.seconds) == 0,
             "Input files changed during the run; result withheld");
        save(out / "worker-result.json", "{\"status\":\"completed\",\"verdict\":" + json(verdict) +
            ",\"reason\":" + json(reason) + ",\"elapsed_s\":" + std::to_string(elapsed(start)) + "}\n");
        phase(out, "complete", "done", elapsed(start)); return 0;
    } catch (const TaskTimeout& error) {
        save(out / "worker-result.json", "{\"status\":\"timeout\",\"verdict\":null,\"reason\":" + json(error.what()) + "}\n");
        std::cerr << "TASK timeout: " << error.what() << '\n'; return 124;
    } catch (const std::exception& error) {
        save(out / "worker-result.json", "{\"status\":\"error\",\"verdict\":null,\"reason\":" + json(error.what()) + "}\n");
        std::cerr << "TASK error: " << error.what() << '\n'; return 1;
    }
}

std::vector<std::string> showCommand(const std::string& unit) {
    return {"systemctl", "--user", "show", unit, "-p", "SubState", "-p", "Result", "-p", "ExecMainStatus",
        "-p", "MemoryCurrent", "-p", "MemoryPeak", "-p", "MemoryMax", "-p", "MemorySwapMax", "-p", "ControlGroup",
        "-p", "RuntimeMaxUSec", "-p", "TimeoutStopUSec"};
}
int render(const fs::path& out) {
    if (!fs::exists(out / "result.json")) {
        need(fs::exists(out / "progress.json"), "No result or progress found in " + out.string());
        std::cout << read(out / "progress.json"); return 0;
    }
    const auto text = jq(R"jq("Result: \(.verdict // .status)\nProperty: \(.task.property)\nMode: \(.task.mode), depth \(.task.depth)\nScope: \(if .selection == null then "not selected" else .selection.instance + " (selected module)" end)\nReason: \(.reason)\nElapsed: \(.resources.elapsed_s) s; aggregate peak: \(.resources.peak_bytes // "unavailable") bytes\nEvidence: \(.directory)")jq", out / "result.json", out / "show.log");
    std::cout << text; return 0;
}

int supervise(const Task& task, const fs::path& out) {
    const auto start = Clock::now();
    const auto unit = "veval-task-" + std::to_string(::getpid()) + '-' +
        std::to_string(Clock::now().time_since_epoch().count()) + ".service";
    bool launched = false, cleaned = false;
    std::string group, failure, result = "error";
    std::map<std::string, std::string> receipt;
    auto cleanup = [&] {
        if (!launched) return;
        need(command({"systemctl", "--user", "stop", unit}, out / "stop.log", 8) == 0, "Could not stop task resource unit");
        if (!group.empty() && fs::exists(fs::path("/sys/fs/cgroup" + group) / "cgroup.events")) {
            need(read(fs::path("/sys/fs/cgroup" + group) / "cgroup.events").find("populated 0") != std::string::npos,
                 "Task descendants remain in resource cgroup");
        }
        cleaned = true;
    };
    try {
        std::vector<std::string> args{"systemd-run", "--user", "--unit=" + unit, "--property=Type=exec",
            "--property=RemainAfterExit=yes", "--property=MemoryMax=" + std::to_string(task.memory),
            "--property=MemorySwapMax=0", "--property=RuntimeMaxSec=" + std::to_string(task.seconds) + "s",
            "--property=TimeoutStopSec=5s", "--property=KillMode=control-group", "--property=OOMPolicy=kill", "--property=LimitCORE=0",
            "--property=WorkingDirectory=" + repo.string(), "--property=StandardOutput=append:" + (out / "task.log").string(),
            "--property=StandardError=append:" + (out / "task.log").string(), "--setenv=VEVAL_TASK_UNIT=" + unit,
            "--setenv=PATH=" + env("OSS_CAD_BIN", env("HOME") + "/.local/oss-cad-suite/bin") + ':' + env("PATH"),
            "--setenv=PYTHONDONTWRITEBYTECODE=1"};
        for (const char* key : {"CONSFLOW_BUILD_DIR", "CONSFLOW_SVA_MONITOR", "CONSFLOW_YOSYS_IDENTIFIER", "CONSFLOW_OBSERVATION", "OSS_CAD_BIN", "SBY_DEV_PYTHON"})
            if (!env(key).empty()) args.push_back(std::string("--setenv=") + key + '=' + env(key));
        args.insert(args.end(), {fs::canonical("/proc/self/exe").string(), "__task-worker", out.string()});
        // Remember the unit even on launcher timeout, so exception cleanup can
        // stop a job that systemd accepted before its client failed.
        launched = true;
        need(command(args, out / "launch.log") == 0, "Resource unit did not start; see launch.log");
        receipt = fields(query(showCommand(unit), out / "resource-start.txt"));
        group = receipt["ControlGroup"];
        need(receipt["MemoryMax"] == std::to_string(task.memory) && receipt["MemorySwapMax"] == "0",
             "Effective aggregate memory limits differ from the task");
        need(durationSeconds(receipt["RuntimeMaxUSec"]) == task.seconds && durationSeconds(receipt["TimeoutStopUSec"]) == 5,
             "Effective runtime limits differ from the task");
        save(out / "resource-unit.txt", unit + '\n');
        std::ifstream tail(out / "task.log"); double nextHeartbeat = 0;
        for (;;) {
            if (tail.is_open()) {
                tail.clear(); std::string line;
                while (std::getline(tail, line)) std::cout << line << '\n' << std::flush;
            } else tail.open(out / "task.log");
            receipt = fields(query(showCommand(unit), out / "resource-receipt.txt"));
            const auto state = receipt["SubState"];
            if (stopSignal || elapsed(start) > task.seconds + 8) break;
            if (state == "exited" || state == "failed" || state == "dead") break;
            need(!state.empty(), "Resource unit disappeared before result collection");
            if (elapsed(start) >= nextHeartbeat) {
                std::cout << "TASK running elapsed=" << elapsed(start) << " s memory=" << receipt["MemoryCurrent"] << " bytes\n" << std::flush;
                nextHeartbeat = elapsed(start) + 5;
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(200));
        }
        if (tail.is_open()) { tail.clear(); std::string line; while (std::getline(tail, line)) std::cout << line << '\n'; }
        result = stopSignal ? "cancelled" : receipt["Result"];
        if (!stopSignal && receipt["ExecMainStatus"] == "124") result = "timeout";
        if (elapsed(start) > task.seconds + 8 && result == "success") result = "timeout";
        cleanup();
    } catch (const std::exception& error) {
        failure = error.what(); result = "error";
        try { cleanup(); } catch (const std::exception& e) { failure += "; " + std::string(e.what()); }
    }
    const bool success = result == "success" && receipt["ExecMainStatus"] == "0" && cleaned;
    std::string payload;
    if (success && fs::exists(out / "worker-result.json")) payload = read(out / "worker-result.json");
    else {
        const auto state = result == "timeout" || result == "cancelled" || result == "oom-kill" ? result : "error";
        if (failure.empty() && fs::exists(out / "worker-result.json"))
            failure = trim(jq(".reason", out / "worker-result.json", out / "failure.log"));
        if (failure.empty()) failure = "Task stopped: " + result + "; see task.log and resource-receipt.txt";
        payload = "{\"status\":" + json(state) + ",\"verdict\":null,\"reason\":" + json(failure) + '}';
    }
    save(out / "execution.json", payload);
    const auto peak = receipt["MemoryPeak"];
    const auto numericPeak = !peak.empty() && peak.find_first_not_of("0123456789") == peak.npos ? peak : "null";
    save(out / "resources.json", "{\"unit\":" + json(unit) + ",\"result\":" + json(result) +
        ",\"elapsed_s\":" + std::to_string(elapsed(start)) + ",\"peak_bytes\":" + numericPeak +
        ",\"memory_max_bytes\":" + std::to_string(task.memory) + ",\"swap_max_bytes\":0,\"time_limit_s\":" +
        std::to_string(task.seconds) + ",\"cleanup_grace_s\":5,\"cleanup_confirmed\":" + (cleaned ? "true" : "false") + "}\n");
    if (!fs::exists(out / "selection.json")) save(out / "selection.json", "null\n");
    if (!fs::exists(out / "environment.json")) save(out / "environment.json", "null\n");
    const auto combined = query({"jq", "-n", "--slurpfile", "execution", (out / "execution.json").string(),
        "--slurpfile", "task", (out / "effective.json").string(), "--slurpfile", "selection", (out / "selection.json").string(),
        "--slurpfile", "environment", (out / "environment.json").string(),
        "--slurpfile", "resources", (out / "resources.json").string(), "--arg", "directory", out.string(),
        "$execution[0] + {schema:\"veval-task-result/1\",task:$task[0],selection:$selection[0],environment:$environment[0],"
        "assumption_consistency:(if $task[0].mode == \"bmc\" then \"unchecked\" else \"see SBY presat logs\" end),"
        "resources:$resources[0],directory:$directory}"}, out / "result-compose.log");
    save(out / "result.json", combined); render(out);
    return stopSignal ? 128 + stopSignal : success ? 0 : result == "timeout" ? 124 : 1;
}
} // namespace

int taskMain(int argc, char** argv) {
    try {
        std::string error; need(util::ensureWaitableChildren(error), error);
        struct sigaction action{}; action.sa_handler = stop; ::sigemptyset(&action.sa_mask);
        for (int signal : {SIGINT, SIGTERM, SIGHUP}) need(::sigaction(signal, &action, nullptr) == 0, "Cannot install task cancellation handler");
        need(argc >= 3, "Usage: veval-fast-refute run|check TASK.json [--out DIRECTORY], or show DIRECTORY");
        const std::string verb = argv[1];
        if (argc == 3 && std::string(argv[2]) == "--help") {
            std::cout << "veval-fast-refute run TASK.json [--out DIRECTORY]\n"
                         "veval-fast-refute check TASK.json\n"
                         "veval-fast-refute show DIRECTORY\n\n"
                         "Task JSON: schema=veval-task/1, design=[file,...], spec=file, property=exact_label.\n"
                         "Original specs require top; generated ConsFlow products identify their own module.\n"
                         "Optional: instance, mode=bmc|prove, depth=20, solver=z3|cvc5, include_dirs, defines.\n"
                         "Limits: time_s<=1190 (+5 s cleanup), memory_bytes<=64000000000; swap is disabled.\n"
                         "Input paths are relative to the task file; output must be new and under experiment/.\n"
                         "Results describe the selected module and preserve its original assumptions.\n"
                         "Example: test/fast_refute/tasks/accumulator-bmc.json\n";
            return 0;
        }
        if (verb == "__task-worker") { need(argc == 3, "Invalid worker invocation"); return worker(fs::canonical(argv[2])); }
        if (verb == "show") { need(argc == 3, "show takes one result directory"); return render(fs::canonical(argv[2])); }
        fs::create_directories(repo / "experiment/task-interface");
        const auto parseLog = repo / "experiment/task-interface" / ("parse-" + std::to_string(::getpid()) + ".log");
        const auto task = loadTask(argv[2], parseLog);
        if (verb == "check") {
            need(argc == 3, "check takes one task file");
            const auto item = product(task.spec, task.property);
            need(!task.top.empty() || (!item.module.empty() && !item.instance.empty()), "Original spec requires top");
            std::cout << "Task input valid (syntax and paths; property encoding is checked during run).\n" << task.normalized(); return 0;
        }
        need(verb == "run", "Unknown task command");
        fs::path out;
        if (argc == 5 && std::string(argv[3]) == "--out") out = fs::weakly_canonical(fs::absolute(argv[4]));
        else {
            need(argc == 3, "run takes TASK.json and optional --out DIRECTORY");
            out = repo / "experiment/task-interface" / ("run-" + std::to_string(::getpid()) + '-' + std::to_string(Clock::now().time_since_epoch().count()));
        }
        const auto relative = out.lexically_relative(fs::canonical(repo / "experiment"));
        need(!relative.empty() && relative != "." && *relative.begin() != "..", "Output must be a new directory under experiment/");
        const int lock = ::open((repo / "experiment/.fast-refute-fm.lock").c_str(), O_WRONLY | O_CREAT | O_CLOEXEC, 0600);
        need(lock >= 0, "Cannot open experiment lock");
        struct Lock { int fd; ~Lock() { ::close(fd); } } owner{lock};
        need(::flock(lock, LOCK_EX | LOCK_NB) == 0, "Another bounded FM task is running");
        fs::create_directories(out.parent_path()); need(fs::create_directory(out), "Refusing to overwrite an existing task directory");
        save(out / "task.json", read(task.source)); save(out / "effective.json", task.normalized());
        std::cout << "Task: " << task.property << " (" << task.mode << ", depth " << task.depth << ")\n"
                  << "Budget: " << task.seconds << " s + 5 s cleanup, " << task.memory << " aggregate bytes, no swap\n"
                  << "Output: " << out << '\n' << std::flush;
        return supervise(task, out);
    } catch (const std::exception& error) { std::cerr << "Task error: " << error.what() << '\n'; return stopSignal ? 128 + stopSignal : 1; }
}
} // namespace veval::fast_refute
