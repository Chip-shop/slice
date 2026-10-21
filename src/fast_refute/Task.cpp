#include "Task.h"
#include "Context.h"
#include "util/AtomicOutput.h"
#include "util/ChildProcess.h"
#include "util/JsonEscape.h"
#include "util/ProcessGroup.h"

#include <algorithm>
#include <chrono>
#include <cctype>
#include <csignal>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <regex>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <sys/file.h>
#include <thread>
#include <unistd.h>
#include <vector>

extern char** environ;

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
            const auto message = line.find("## ");
            if (line.find("engine_") != line.npos && message != line.npos)
                std::cout << "SBY " << line.substr(message) << '\n' << std::flush;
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
std::string jq(const std::string& expression, const fs::path& source, const fs::path& log,
               const std::vector<std::string>& extra = {}) {
    std::vector<std::string> args{"jq", "-er"};
    args.insert(args.end(), extra.begin(), extra.end());
    args.insert(args.end(), {expression, source.string()});
    return query(args, log);
}

struct Task {
    fs::path source, directory;
    std::string name, action = "run";
    unsigned seconds = 1190;
    unsigned long long memory = 64000000000ULL;
    std::string context;
    // The ConsFlow scheme, read from the .sby [options] section: `consflow on',
    // `consflow_context INSTANCE/PATH' and an optional `consflow_plugin FILE'.
    bool consflow = false;
    std::string consflowContext, consflowPlugin;
    std::string normalized() const {
        return "{\"source\":" + json(source.string()) + ",\"cwd\":" + json(directory.string()) +
            ",\"name\":" + json(name) + ",\"action\":" + json(action) +
            ",\"time_limit_s\":" + std::to_string(seconds) + ",\"memory_limit_bytes\":" + std::to_string(memory) +
            ",\"context\":" + json(context) + ",\"consflow\":" + (consflow ? "true" : "false") +
            ",\"consflow_context\":" + json(consflowContext) + ",\"consflow_plugin\":" + json(consflowPlugin) + "}\n";
    }
};
unsigned long long number(const std::string& text, unsigned long long minimum, unsigned long long maximum) {
    need(!text.empty() && text.find_first_not_of("0123456789") == text.npos, "Expected an integer: " + text);
    const auto value = std::stoull(text);
    need(value >= minimum && value <= maximum, "Integer outside supported limits: " + text);
    return value;
}
Task loadTask(const fs::path& source, const fs::path& log) {
    const auto text = query({"jq", "-jr", "[.source,.cwd,.name,.action,(.time_limit_s|tostring),"
        "(.memory_limit_bytes|tostring),(.context // \"\"),((.consflow // false)|tostring),"
        "(.consflow_context // \"\"),(.consflow_plugin // \"\")] | .[] + \"\\u0000\"", source.string()}, log);
    std::vector<std::string> values;
    for (size_t pos = 0; pos < text.size();) {
        const auto end = text.find('\0', pos); need(end != text.npos, "Invalid internal task receipt");
        values.push_back(text.substr(pos, end - pos)); pos = end + 1;
    }
    need(values.size() == 10, "Invalid internal task receipt");
    Task task;
    task.source = values[0]; task.directory = values[1]; task.name = values[2]; task.action = values[3];
    task.seconds = static_cast<unsigned>(number(values[4], 1, 1190)); task.memory = number(values[5], 67108864, 64000000000ULL);
    task.context = values[6];
    task.consflow = values[7] == "true"; task.consflowContext = values[8]; task.consflowPlugin = values[9];
    return task;
}
struct TaskTimeout : std::runtime_error { using std::runtime_error::runtime_error; };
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

// SBY has already expanded tasks/tags and validated/staged this configuration.
// Inspect only its resolved options; scripts, file lists and embedded files are
// never interpreted or regenerated here. SBY remains the input parser.
struct Config {
    std::map<std::string, std::string> options;
    std::vector<std::string> engines;
    std::string mode;
    unsigned depth = 20;
    bool native = false;
};
std::string section(const std::string& line) {
    std::smatch match;
    static const std::regex header("^\\s*\\[(.*)\\]\\s*$");
    if (!std::regex_match(line, match, header)) return "";
    std::istringstream words(match[1]); std::string word, name;
    while (words >> word) { if (!name.empty()) name += ' '; name += word; }
    return name;
}
std::string optionLine(std::string line) {
    // Match SBY's whitespace-prefixed inline comments, leaving '#' in tokens.
    for (size_t i = 0; i < line.size(); ++i)
        if (line[i] == '#' && (i == 0 || std::isspace(static_cast<unsigned char>(line[i - 1])))) {
            line.resize(i); break;
        }
    return trim(line);
}
std::string sectionInput(const std::string& line, const std::string& current) {
    const auto base = current.substr(0, current.find(' '));
    // SBY strips inline comments only in metadata sections, never in scripts
    // or verbatim [file] bodies, where '#' may be part of the source itself.
    return base == "options" || base == "engines" || base == "files" || base == "autotune" ||
           base == "setup" || base == "stage" ? optionLine(line) : line;
}
Config configuration(const fs::path& path, const fs::path& info, const fs::path& log, bool consflow = false) {
    Config cfg; std::istringstream input(read(path)); std::string line, current;
    while (std::getline(input, line)) {
        const auto header = section(sectionInput(line, current));
        if (!header.empty()) { current = header; continue; }
        if (current != "options") continue;
        line = optionLine(line); if (line.empty()) continue;
        const auto split = line.find_first_of(" \t");
        need(split != line.npos, "Malformed resolved SBY option");
        cfg.options[line.substr(0, split)] = trim(line.substr(split));
    }
    cfg.mode = cfg.options["mode"];
    need(cfg.mode == "bmc" || cfg.mode == "prove", "This interface currently supports SBY mode bmc or prove");
    if (cfg.options.count("depth")) cfg.depth = static_cast<unsigned>(number(cfg.options.at("depth"), 1, 1000000));
    const auto engines = jq(".[\"\"] | ((.engines.null // []) + (.engines[.mode] // [])) | .[] | join(\" \")", info, log);
    std::istringstream rows(engines);
    while (std::getline(rows, line)) if (!trim(line).empty()) cfg.engines.push_back(trim(line));
    need(!cfg.engines.empty(), "No engine selected by SBY");
    for (const auto& engine : cfg.engines) {
        const auto name = engine.substr(0, engine.find(' '));
        need(name == "fast_refute" || name == "smtbmc" || (consflow && name == "abc"),
             "Unsupported engine in this interface: " + name);
        cfg.native |= name == "fast_refute";
    }
    need(!(consflow && cfg.native), "consflow on does not route the native fast_refute engine; select smtbmc or abc");
    if (cfg.native) {
        need(cfg.engines.size() == 1 && cfg.mode == "bmc", "Native fast_refute requires one engine and mode bmc");
        const std::set<std::string> allowed{"mode", "depth", "timeout", "expect", "multiclock", "wait", "vcd", "fst",
            "vcd_sim", "witrename", "skip", "append", "append_assume", "skip_prep", "assume_early"};
        for (const auto& [key, value] : cfg.options)
            need(allowed.count(key), "Native fast_refute does not support SBY option: " + key);
        for (const auto* key : {"multiclock", "fst", "vcd_sim"})
            need(!cfg.options.count(key) || cfg.options.at(key) == "off", "Native fast_refute requires " + std::string(key) + " off");
        for (const auto* key : {"skip", "append"})
            need(!cfg.options.count(key) || cfg.options.at(key) == "0", "Native fast_refute requires " + std::string(key) + " 0");
        need(!cfg.options.count("vcd") || cfg.options.at("vcd") == "off",
             "Native traces currently use JSON; omit vcd or set vcd off (smtbmc supports VCD)");
    }
    return cfg;
}
std::vector<std::string> nativeArguments(const Config& cfg, const fs::path& out) {
    std::istringstream words(cfg.engines.front()); std::string token; words >> token;
    std::vector<std::string> result;
    bool solver = false, seed = false;
    const std::set<std::string> options{"--seed", "--strategy", "--query-timeout", "--projection", "--encoding",
        "--activation", "--validation-session", "--full-query"};
    while (words >> token) {
        if (token == "z3" || token == "cvc5") {
            need(!solver, "fast_refute accepts one solver"); solver = true;
            result.insert(result.end(), {"--solver", token}); continue;
        }
        if (token == "--dumpsmt2") {
            result.insert(result.end(), {"--dump-smt2", (out / "queries.smt2").string()}); continue;
        }
        const auto equal = token.find('=');
        std::string key = token.substr(0, equal), value;
        need(options.count(key), "Unknown native engine option: " + key);
        if (equal != token.npos) value = token.substr(equal + 1);
        else need(bool(words >> value), "Missing engine option value: " + key);
        need(!value.empty() && value.rfind("--", 0) != 0, "Missing engine option value: " + key);
        if (key == "--seed") seed = true;
        result.insert(result.end(), {key, value});
    }
    if (!seed) result.insert(result.end(), {"--seed", "."});
    if (!solver) result.insert(result.end(), {"--solver", "z3"});
    result.insert(result.end(), {"--depth", std::to_string(cfg.depth), "--output", (out / "native-result.json").string()});
    return result;
}
std::string preparationConfig(const std::string& resolved) {
    std::istringstream input(resolved); std::string line, current, result;
    while (std::getline(input, line)) {
        const auto header = section(sectionInput(line, current));
        if (!header.empty()) {
            current = header;
            if (current == "options") {
                result += line + "\nmode prep\nmake_model smt2_nomem\nexpect pass\n"; continue;
            }
        }
        if (current == "engines" || current.rfind("engines ", 0) == 0) continue;
        if (current == "options") {
            const auto option = optionLine(line); const auto key = option.substr(0, option.find_first_of(" \t"));
            if (key == "mode" || key == "make_model" || key == "expect") continue;
        }
        result += line + '\n';
    }
    return result;
}

void contextConfiguration(const Config& cfg) {
    need(!cfg.native && cfg.engines.size() == 1, "--context currently requires one smtbmc engine (bmc or prove)");
    const std::set<std::string> allowed{"mode", "depth", "timeout", "expect", "wait", "vcd", "fst", "vcd_sim",
        "witrename", "skip", "append", "append_assume", "skip_prep", "assume_early", "multiclock"};
    for (const auto& [key, value] : cfg.options) {
        (void)value; need(allowed.count(key), "Module contexts do not yet support SBY option: " + key);
    }
    for (const auto* key : {"skip", "append"})
        need(!cfg.options.count(key) || cfg.options.at(key) == "0", "Module contexts require " + std::string(key) + " 0");
    need(!cfg.options.count("multiclock") || cfg.options.at("multiclock") == "off", "Module contexts require multiclock off");
    // SBY's simulation trace converter uses the unrelaxed RTL. Abstract
    // candidates must go through our confirmation step before such replay.
    for (const auto* key : {"fst", "vcd_sim"})
        need(!cfg.options.count(key) || cfg.options.at(key) == "off", "Module contexts require " + std::string(key) + " off");
    need(!cfg.options.count("vcd") || cfg.options.at("vcd") == "on", "Module contexts currently require SMTBMC VCD traces (vcd on)");
    const std::set<std::string> flags{"--nomem", "--presat", "--nopresat", "--unroll", "--nounroll",
        "--dumpsmt2", "--progress", "--basecase", "--induction", "--keep-going"};
    std::istringstream words(cfg.engines.front()); std::string token; words >> token;
    bool solver = false, extra = false;
    while (words >> token) {
        if (token == "--" && solver && !extra) { extra = true; continue; }
        if (extra) need(token == "--noincr", "Unsupported SMTBMC context extra option: " + token);
        else if (token == "z3" || token == "cvc5") { need(!solver, "Select one context solver"); solver = true; }
        else need(!solver && flags.count(token), "Unsupported SMTBMC context engine option: " + token);
    }
    need(solver, "Module contexts currently require an explicit z3 or cvc5 solver");
}

// The ConsFlow scheme is written in the .sby [options] section beside `mode'.
// SBY expands task and tag prefixes (`sby --dumpcfg TASK'); the driver reads
// the consflow keys from that expansion, so a prefix means exactly what it
// means to SBY, and hands SBY a copy of the file without any consflow line.
// Later lines override earlier ones, as SBY's own options do.
void consflowOptions(const std::string& expanded, Task& task) {
    std::istringstream input(expanded); std::string line, current;
    while (std::getline(input, line)) {
        const auto header = section(sectionInput(line, current));
        if (!header.empty()) { current = header; continue; }
        if (current != "options") continue;
        const auto option = optionLine(line); if (option.empty()) continue;
        std::istringstream words(option); std::string key, value; words >> key;
        std::getline(words, value); value = trim(value);
        if (key.rfind("consflow", 0) != 0) continue;
        if (key == "consflow") {
            need(value == "on" || value == "off", "consflow expects on or off, got: " + value);
            task.consflow = value == "on";
        } else if (key == "consflow_context") {
            need(!value.empty(), "consflow_context needs an instance path (`.' keeps the whole design)");
            (void)contextPath(value); task.consflowContext = value;
        } else if (key == "consflow_plugin") {
            need(!value.empty(), "consflow_plugin needs a file path");
            task.consflowPlugin = value;
        } else throw std::runtime_error("Unknown consflow option: " + key);
    }
    need(!task.consflow || !task.consflowContext.empty(),
         "consflow on needs consflow_context INSTANCE/PATH (`.' keeps the whole design)");
}
std::string withoutConsflow(const std::string& text) {
    std::istringstream input(text); std::string line, current, result;
    while (std::getline(input, line)) {
        const auto header = section(sectionInput(line, current));
        if (!header.empty()) current = header;
        else if (current == "options") {
            const auto option = optionLine(line);
            const auto colon = option.find(':');
            if ((colon != option.npos ? trim(option.substr(colon + 1)) : option).rfind("consflow", 0) == 0) continue;
        }
        result += line + '\n';
    }
    return result;
}
// The cut is appended to the resolved [script], after the user's own commands
// and before SBY's model generation, so every backend model is built from the
// cut design. SBY runs Yosys from <workdir>/src, hence the relative paths.
std::string contextScript(const std::string& resolved, const std::string& plugin, const std::string& keep,
                          const std::string& report) {
    std::istringstream input(resolved); std::string line, current, result;
    bool inserted = false;
    const auto cut = "plugin -i " + plugin + "\nconsflow_context -keep " + keep + " -report " + report + "\n";
    while (std::getline(input, line)) {
        const auto header = section(sectionInput(line, current));
        if (!header.empty()) {
            if (current == "script" && !inserted) { result += cut; inserted = true; }
            current = header;
        }
        result += line + '\n';
    }
    if (current == "script" && !inserted) { result += cut; inserted = true; }
    need(inserted, "Resolved SBY configuration has no [script] section");
    return result;
}
void consflowConfiguration(const Config& cfg) {
    need(!cfg.native && cfg.engines.size() == 1, "consflow on requires exactly one SBY engine (smtbmc or abc)");
    const std::set<std::string> allowed{"mode", "depth", "timeout", "expect", "wait", "vcd", "fst", "vcd_sim",
        "witrename", "skip", "append", "append_assume", "skip_prep", "assume_early", "multiclock"};
    for (const auto& [key, value] : cfg.options) {
        (void)value; need(allowed.count(key), "consflow does not yet support SBY option: " + key);
    }
    for (const auto* key : {"skip", "append"})
        need(!cfg.options.count(key) || cfg.options.at(key) == "0", "consflow requires " + std::string(key) + " 0");
    need(!cfg.options.count("multiclock") || cfg.options.at("multiclock") == "off", "consflow requires multiclock off");
    // Engine arguments that add constraints or change what is checked are
    // refused: the original-model confirmation would not see them. Only
    // options that steer the solver survive.
    std::istringstream words(cfg.engines.front()); std::string name, token; words >> name;
    if (name == "abc") {
        words >> token;
        need((cfg.mode == "prove" && token == "pdr") || (cfg.mode == "bmc" && token == "bmc3"),
             "consflow supports abc pdr in mode prove and abc bmc3 in mode bmc");
        need(!(words >> token), "consflow does not forward extra abc arguments: " + token);
        return;
    }
    const std::set<std::string> flags{"--nomem", "--presat", "--nopresat", "--unroll", "--nounroll",
        "--dumpsmt2", "--progress", "--basecase", "--induction", "--keep-going"};
    const std::set<std::string> solvers{"yices", "boolector", "bitwuzla", "z3", "cvc4", "cvc5", "mathsat"};
    bool solver = false, extra = false;
    while (words >> token) {
        if (token == "--" && solver && !extra) { extra = true; continue; }
        if (extra) need(token == "--noincr", "consflow does not forward smtbmc constraint or trace arguments: " + token);
        else if (solvers.count(token)) { need(!solver, "Select one smtbmc solver"); solver = true; }
        else need(!solver && flags.count(token), "Unsupported smtbmc engine option under consflow: " + token);
    }
}
// Length of the counterexample SBY wrote on the cut design; the original-model
// check searches at least that deep.
unsigned traceSteps(const fs::path& engine, const fs::path& log) {
    unsigned steps = 0;
    if (!fs::is_directory(engine)) return steps;
    for (const auto& entry : fs::directory_iterator(engine))
        if (entry.is_regular_file() && std::regex_match(entry.path().filename().string(), std::regex("trace[0-9]*(_aiw)?\\.yw")))
            steps = std::max(steps, static_cast<unsigned>(number(trim(jq(".steps | length", entry.path(), log)), 0, 1000000)));
    return steps;
}

struct Outcome { std::string verdict = "unknown", status, reason; int code = 0; };
Outcome stockOutcome(const Config& cfg, const fs::path& directory, int code) {
    Outcome result; result.code = code;
    const auto receipt = directory / "status";
    need(fs::exists(receipt), "SBY produced no status; see verification log");
    std::istringstream row(read(receipt)); int recorded = -1; row >> result.status >> recorded;
    need(recorded == code, "SBY process/status receipt mismatch");
    if (result.status == "TIMEOUT") throw TaskTimeout("SBY task timed out");
    need(result.status == "PASS" || result.status == "FAIL" || result.status == "UNKNOWN", "SBY execution failed; see verification log");
    if (result.status == "PASS" && cfg.mode == "bmc") result.verdict = "bounded-clean";
    for (size_t i = 0; i < cfg.engines.size(); ++i) {
        const auto engine = directory / ("engine_" + std::to_string(i));
        if (cfg.engines[i].rfind("abc", 0) == 0) {
            // SBY reports PASS for `abc pdr' only on a completed unbounded proof,
            // and writes its counterexample as trace.aiw plus the converted .yw.
            if (result.status == "PASS" && cfg.mode == "prove" && cfg.engines[i].rfind("abc pdr", 0) == 0) result.verdict = "proved";
            if (result.status == "FAIL" && fs::is_directory(engine))
                for (const auto& trace : fs::directory_iterator(engine))
                    if (trace.is_regular_file() && std::regex_match(trace.path().filename().string(), std::regex("trace[0-9]*(_aiw)?\\.(yw|aiw)")))
                        result.verdict = "refuted";
            continue;
        }
        if (result.status == "PASS" && cfg.mode == "prove" && fs::exists(engine / "logfile_basecase.txt") &&
                fs::exists(engine / "logfile_induction.txt")) {
            const auto base = read(engine / "logfile_basecase.txt"), induction = read(engine / "logfile_induction.txt");
            if (base.find("Status: passed") != base.npos && induction.find("Status: passed") != induction.npos &&
                    induction.find("Temporal induction successful") != induction.npos) result.verdict = "proved";
        }
        if (result.status == "FAIL") {
            const auto log = engine / (cfg.mode == "prove" ? "logfile_basecase.txt" : "logfile.txt");
            if (!fs::exists(log) || read(log).find("BMC failed") == std::string::npos) continue;
            for (const auto& trace : fs::directory_iterator(engine))
                if (trace.is_regular_file() && std::regex_match(trace.path().filename().string(), std::regex("trace[0-9]*\\.yw")))
                    result.verdict = "refuted";
        }
    }
    result.reason = "Original SBY engine configuration; see SBY logs and traces";
    if (result.status == "PASS" && cfg.mode == "prove" && result.verdict != "proved")
        result.reason = "SBY returned PASS, but both basecase and induction receipts are required for proved";
    return result;
}
int expectedExit(const Config& cfg, const std::string& status) {
    std::string expected = cfg.options.count("expect") ? cfg.options.at("expect") : "pass";
    std::transform(expected.begin(), expected.end(), expected.begin(), [](unsigned char c) { return std::toupper(c); });
    std::istringstream input(expected); std::string item;
    while (std::getline(input, item, ',')) if (item == status) return 0;
    return status == "PASS" ? 1 : status == "FAIL" ? 2 : 4;
}
std::string shellQuote(const std::string& value) {
    std::string result = "'";
    for (const auto ch : value) result += ch == '\'' ? "'\\''" : std::string(1, ch);
    return result + '\'';
}

int worker(const fs::path& out) {
    const auto start = Clock::now();
    try {
        const auto token = env("VEVAL_TASK_UNIT");
        need(!token.empty() && read("/proc/self/cgroup").find(token) != std::string::npos,
             "Task worker requires the run command's resource cgroup");
        auto task = loadTask(out / "effective.json", out / "parse.log");
        fs::copy_file(task.source, out / "input.sby");
        // SBY sees the task without the consflow keys; the original file is
        // what gets fingerprinted and recorded. The keys themselves are read
        // below, once the task name is settled.
        const auto input = out / "input-for-sby.sby";
        save(input, withoutConsflow(read(task.source)));
        double budget = task.seconds;
        auto stage = [&](const std::string& name, const std::vector<std::string>& args,
                         bool forward = false, const fs::path& directory = fs::path{}) {
            phase(out, name, "start"); const auto begin = Clock::now();
            const auto code = command(args, out / (name + ".log"), std::max(0.0, budget - elapsed(start)), forward, true, directory);
            phase(out, name, "done", elapsed(begin));
            if (code == 124) throw TaskTimeout("Task budget exhausted during " + name);
            return code;
        };
        const std::vector<std::string> sby{"bash", (repo / "scripts/sby_dev.sh").string()};
        auto sbyArgs = [&](std::vector<std::string> tail) {
            std::vector<std::string> args = sby; args.insert(args.end(), tail.begin(), tail.end()); return args;
        };
        if (task.action == "tasks") {
            need(stage("tasks", sbyArgs({"--dumptasks", input.string()}), false, task.directory) == 0,
                 "SBY could not list tasks; see tasks.log");
            save(out / "worker-result.json", "{\"status\":\"listed\",\"verdict\":null,\"exit_code\":0,\"reason\":\"SBY task list saved in tasks.log\"}\n");
            std::cout << read(out / "tasks.log"); return 0;
        }
        if (task.name.empty()) {
            need(stage("defaults", sbyArgs({"--dumpdefaults", input.string()}), false, task.directory) == 0,
                 "SBY could not expand default tasks; see defaults.log");
            std::istringstream names(read(out / "defaults.log")); std::vector<std::string> defaults; std::string name;
            while (std::getline(names, name)) if (!trim(name).empty()) defaults.push_back(trim(name));
            need(defaults.size() <= 1, "Several default tasks: select one after the .sby filename (use tasks to list them)");
            if (!defaults.empty()) task.name = defaults.front();
        }
        {
            // SBY's own task and tag expansion of the original file decides
            // which consflow lines apply to this task.
            auto expand = sbyArgs({"--dumpcfg", task.source.string()});
            if (!task.name.empty()) expand.push_back(task.name);
            need(stage("expand", expand, false, task.directory) == 0, "SBY could not expand the task configuration; see expand.log");
            consflowOptions(read(out / "expand.log"), task);
        }
        need(!(task.consflow && !task.context.empty()), "Use either `consflow on' in [options] or --context, not both");
        save(out / "effective.json", task.normalized());
        need(stage("input-hash", {"sha256sum", task.source.string()}) == 0, "Cannot fingerprint SBY input");
        fs::copy_file(out / "input-hash.log", out / "inputs.sha256");
        auto setup = sbyArgs({"--setup", "-d", (out / "sby").string(), input.string()});
        if (!task.name.empty()) setup.push_back(task.name);
        need(stage("setup", setup, false, task.directory) == 0, "SBY setup failed; see setup.log");
        const auto resolved = out / "sby/config.sby";
        fs::copy_file(resolved, out / "resolved.sby");
        need(stage("task-info", sbyArgs({"--dumptaskinfo", resolved.string()}), false, task.directory) == 0,
             "SBY could not inspect its resolved task; see task-info.log");
        const auto cfg = configuration(resolved, out / "task-info.log", out / "engines.log", task.consflow);
        if (!task.context.empty()) contextConfiguration(cfg);
        if (task.consflow) consflowConfiguration(cfg);
        const auto engineName = cfg.engines.front().substr(0, cfg.engines.front().find(' '));
        if (cfg.options.count("timeout")) budget = std::min(budget, static_cast<double>(number(cfg.options.at("timeout"), 1, 2147483647)));
        if (elapsed(start) >= budget) throw TaskTimeout("SBY task timeout was exhausted during setup");
        auto args = cfg.native ? nativeArguments(cfg, out) : std::vector<std::string>{};
        const auto effective = query({"jq", "--arg", "mode", cfg.mode, "--argjson", "depth", std::to_string(cfg.depth),
            "--argjson", "engines", array(cfg.engines), "--argjson", "budget", std::to_string(budget),
            ". + {mode:$mode,depth:$depth,engines:$engines,effective_time_limit_s:$budget}", (out / "effective.json").string()}, out / "effective.log");
        save(out / "effective.json", effective);
        save(out / "selection.json", "{\"scope\":\"sby-task\",\"task\":" + json(task.name) + ",\"source_verdict\":null}\n");
        std::cout << "TASK " << (task.name.empty() ? "default" : task.name) << " mode=" << cfg.mode << " depth=" << cfg.depth
                  << " engine=" << (cfg.native ? "native C++ fast_refute" : "SBY " + engineName)
                  << (task.consflow ? " consflow=on" : "") << '\n' << std::flush;
        // Fingerprint staged inputs, including [file] bodies and copied includes.
        std::vector<std::string> hashes{"sha256sum"};
        for (const auto& entry : fs::recursive_directory_iterator(out / "sby/src"))
            if (entry.is_regular_file()) hashes.push_back(entry.path().string());
        if (hashes.size() > 1) {
            need(stage("staged-hash", hashes) == 0, "Cannot fingerprint staged sources");
            std::ofstream manifest(out / "inputs.sha256", std::ios::app); manifest << read(out / "staged-hash.log");
            need(bool(manifest), "Cannot save staged-source hashes");
        }
        if (task.action == "check") {
            save(out / "worker-result.json", "{\"status\":\"checked\",\"verdict\":null,\"exit_code\":0,"
                "\"reason\":\"SBY configuration and source staging accepted; RTL and property checks run during verification\"}\n");
            phase(out, "checked", "done", elapsed(start)); return 0;
        }
        std::string verdict, reason, status;
        int exitCode = 0;
        if (cfg.native) {
            save(resolved, preparationConfig(read(resolved)));
            // Reuse SBY's staged directory from a safe relative path. Absolute
            // workdirs containing spaces break upstream shell command assembly.
            need(stage("model", sbyArgs({"sby"}), true, out) == 0, "SBY model preparation failed; see model.log");
            args.insert(args.begin(), {fs::canonical("/proc/self/exe").string(), (out / "sby/model/design_smt2_nomem.smt2").string()});
            const auto code = stage("search", args, true);
            need(code == 0, "Native checker failed; see native-result.json and search.log");
            verdict = trim(jq(".verdict", out / "native-result.json", out / "verdict.log"));
            need(verdict == "refuted" || verdict == "bounded-clean" || verdict == "unknown", "Unexpected native verdict");
            if (verdict == "refuted") (void)jq(".witness_checked == true", out / "native-result.json", out / "witness-check.log");
            save(out / "selection.json", jq("{scope:\"sby-task\",property,property_instance,source_verdict:null}",
                out / "native-result.json", out / "selection.log"));
            status = verdict == "refuted" ? "FAIL" : verdict == "bounded-clean" ? "PASS" : "UNKNOWN";
            reason = "Native C++ bounded check of the SBY task; refutations require a fresh original-model witness check";
            exitCode = expectedExit(cfg, status);
            save(out / "native-status.txt", status + ' ' + std::to_string(exitCode) + '\n');
        } else if (task.consflow) {
            // The ConsFlow scheme at the RTLIL level. The consflow_context pass
            // cuts the design around the chosen module, the user's engine checks
            // the unchanged property on the cut design, and the driver reads the
            // outcome. The cut only frees inputs and drops assumptions, so a
            // proof or a bounded-clean result stands for the original by
            // construction; a counterexample is confirmed on the untouched
            // original model with a fresh witness check before it is reported.
            auto scope = contextPath(task.consflowContext);
            const auto self = fs::canonical("/proc/self/exe").string();
            const fs::path plugin = !task.consflowPlugin.empty() ? task.consflowPlugin
                : env("CONSFLOW_CONTEXT_PLUGIN", (repo / "build/consflow_context.so").string());
            need(fs::is_regular_file(plugin), "consflow_context plugin is missing: " + plugin.string() + " (CMake target consflow_context)");
            std::string roundRecords = "[";
            bool confirmed = false, transferred = false, originalPrepared = false;
            unsigned round = 0;
            for (;;) {
                const auto name = "context-" + std::to_string(round);
                const auto directory = round == 0 ? out : out / name;
                if (round != 0) {
                    fs::create_directories(directory / "sby");
                    fs::copy(out / "sby/src", directory / "sby/src", fs::copy_options::recursive);
                    std::vector<std::string> roundHashes{"sha256sum"};
                    for (const auto& entry : fs::recursive_directory_iterator(directory / "sby/src"))
                        if (entry.is_regular_file() && entry.path().filename() != "consflow_context.so")
                            roundHashes.push_back(entry.path().string());
                    if (roundHashes.size() > 1) {
                        need(stage(name + "-staged-hash", roundHashes) == 0, "Cannot fingerprint context sources");
                        std::ofstream manifest(out / "inputs.sha256", std::ios::app);
                        manifest << read(out / (name + "-staged-hash.log")); need(bool(manifest), "Cannot save context-source hashes");
                    }
                }
                const auto keep = scope.empty() ? std::string(".") : pathName(scope);
                // SBY runs Yosys from <workdir>/src, so the plugin is placed there
                // and the report lands in <workdir>/model; no path needs quoting.
                fs::copy_file(plugin, directory / "sby/src/consflow_context.so", fs::copy_options::overwrite_existing);
                save(directory / "sby/config.sby", scope.empty() ? read(out / "resolved.sby")
                    : contextScript(read(out / "resolved.sby"), "./consflow_context.so", keep, "../model/consflow-context.json"));
                std::cout << "TASK consflow context=" << keep << " round=" << round << " mode=" << cfg.mode
                          << " engine=" << engineName << '\n' << std::flush;
                const auto code = stage(name, sbyArgs({"sby"}), true, directory);
                {
                    // A refusal by the pass ends the task with its own reason,
                    // not with SBY's generic model-preparation failure.
                    std::istringstream log(read(out / (name + ".log"))); std::string line;
                    while (std::getline(log, line))
                        if (line.find("ERROR: consflow_context:") != std::string::npos)
                            throw std::runtime_error("consflow_context refused the cut: " + trim(line.substr(line.find("consflow_context:") + 17)));
                }
                auto outcome = stockOutcome(cfg, directory / "sby", code);
                const auto report = directory / "sby/model/consflow-context.json";
                std::string cutRecord = "null";
                if (!scope.empty()) {
                    need(fs::exists(report), "consflow_context wrote no report; see the SBY log");
                    // The report must describe this round's cut: the kept path
                    // is the one requested, and the property sits either in a
                    // module above it or inside it, by instance path.
                    (void)jq(".changed == true and .target != null and .keep == $keep and "
                             "(.target.instance as $ti | .keep as $k | "
                             "(.target.location == \"above\" and ($ti == \".\" or ($k | startswith($ti + \"/\")))) or "
                             "(.target.location == \"inside-kept\" and ($ti == $k or ($ti | startswith($k + \"/\")))))",
                             report, directory / "context-check.log", {"--arg", "keep", keep});
                    cutRecord = json(report.string());
                    // The property is named by its instance path, never by the
                    // module type: one module may be used at several paths.
                    save(out / "selection.json", jq("{scope:\"sby-task\",property:.target.cell,property_instance:.target.instance,"
                        "property_module:.target.module,source_verdict:null}", report, directory / "selection.log"));
                }
                std::string validation = "not-needed";
                if (outcome.verdict == "proved" || outcome.verdict == "bounded-clean") {
                    transferred = true;
                    outcome.reason = scope.empty() ? "Whole design checked by the selected SBY engine"
                        : std::string("The cut only frees inputs and drops assumptions, so the ") +
                          (outcome.verdict == "proved" ? "unbounded proof on the cut design stands for the original SBY property"
                                                       : "bounded check on the cut design covers the original SBY property to the requested depth");
                } else if (outcome.verdict == "refuted") {
                    // Every counterexample, including one found at `.' by the
                    // stock engine, goes through the independent original-model
                    // check with a fresh witness check. At `.' the engine's own
                    // trace already describes the original design, so when the
                    // native check cannot run the refutation stands on the
                    // engine's evidence alone and is reported as such.
                    if (!originalPrepared) {
                        // The untouched original model, prepared once from the same staged sources.
                        fs::create_directories(out / "original/sby");
                        fs::copy(out / "sby/src", out / "original/sby/src", fs::copy_options::recursive);
                        save(out / "original/sby/config.sby", preparationConfig(read(out / "resolved.sby")));
                        need(stage("original-model", sbyArgs({"sby"}), true, out / "original") == 0,
                             "Original model preparation failed; see original-model.log");
                        originalPrepared = true;
                    }
                    const auto result = directory / "original-result.json";
                    const auto depth = std::max(cfg.depth, traceSteps(directory / "sby/engine_0", directory / "trace-steps.log"));
                    const bool ran = stage(name + "-validate", {self, (out / "original/sby/model/design_smt2_nomem.smt2").string(),
                        "--seed", ".", "--strategy", "direct", "--depth", std::to_string(depth), "--solver", "z3",
                        "--output", result.string()}, true) == 0 && fs::exists(result);
                    validation = ran ? trim(jq(".verdict", result, directory / "validation-verdict.log")) : "native-unavailable";
                    if (ran && scope.empty())
                        save(out / "selection.json", jq("{scope:\"sby-task\",property,property_instance,source_verdict:null}",
                            result, directory / "selection.log"));
                    if (validation == "refuted") {
                        (void)jq(".witness_checked == true", result, directory / "witness-check.log");
                        confirmed = true;
                        outcome.reason = "Original SBY property refuted with a fresh original-model witness check";
                    } else if (scope.empty()) {
                        need(validation == "native-unavailable" || validation == "bounded-clean" || validation == "unknown",
                             "Unexpected original-model validation result");
                        outcome.reason = "Original SBY property refuted on the whole design by the selected engine; "
                            "the independent witness check " + std::string(ran ? "did not confirm it (" + validation + ")" :
                            "could not run (see " + name + "-validate.log)");
                    } else {
                        need(validation == "native-unavailable" || validation == "bounded-clean" || validation == "unknown",
                             "Unexpected original-model validation result");
                        outcome.verdict = "unknown";
                        outcome.reason = ran ? "Counterexample on the cut design did not establish an original-model refutation"
                                             : "Counterexample on the cut design could not be checked on the original model (see " + name + "-validate.log)";
                    }
                } else outcome.reason = "Checking was inconclusive on this context";
                if (round) roundRecords += ',';
                roundRecords += "{\"scope\":" + json(keep) + ",\"directory\":" + json(directory.string()) +
                    ",\"cut_report\":" + cutRecord + ",\"sby_status\":" + json(outcome.status) + ",\"verdict\":" + json(outcome.verdict) +
                    ",\"original_validation\":" + json(validation) + '}';
                save(out / "method.json", "{\"method\":\"module-context-rtlil\",\"initial_context\":" + json(task.consflowContext) +
                    ",\"final_context\":" + json(keep) + ",\"abstraction\":\"cut-by-construction\",\"backend\":" + json(cfg.engines.front()) +
                    ",\"proof_transfer_checked\":" + (transferred && outcome.verdict == "proved" ? "true" : "false") +
                    ",\"original_witness_checked\":" + (confirmed ? "true" : "false") +
                    ",\"refutation_evidence\":" + (outcome.verdict != "refuted" ? std::string("null") :
                        json(confirmed ? "original-model-native-witness" : "stock-engine-trace")) +
                    ",\"rounds\":" + roundRecords + "]}\n");
                verdict = outcome.verdict; reason = outcome.reason;
                if (verdict != "unknown" || scope.empty()) break;
                scope.pop_back(); ++round;
            }
            status = verdict == "refuted" ? "FAIL" : verdict == "unknown" ? "UNKNOWN" : "PASS";
            exitCode = expectedExit(cfg, status);
        } else if (!task.context.empty()) {
            auto scope = contextPath(task.context);
            const auto self = fs::canonical("/proc/self/exe").string();
            // SBY executes its executable override as shell text. Quote only
            // this required boundary; every outer subprocess still uses argv.
            const auto realSmtbmc = env("SMTBMC", "yosys-smtbmc");
            std::string roundRecords = "[";
            bool confirmed = false, transferred = false;
            unsigned round = 0;
            for (;;) {
                const auto name = "context-" + std::to_string(round);
                const auto directory = round == 0 ? out : out / name;
                if (round != 0) {
                    fs::create_directories(directory / "sby");
                    fs::copy(out / "sby/src", directory / "sby/src", fs::copy_options::recursive);
                    fs::copy_file(out / "resolved.sby", directory / "sby/config.sby");
                    std::vector<std::string> roundHashes{"sha256sum"};
                    for (const auto& entry : fs::recursive_directory_iterator(directory / "sby/src"))
                        if (entry.is_regular_file()) roundHashes.push_back(entry.path().string());
                    if (roundHashes.size() > 1) {
                        need(stage(name + "-staged-hash", roundHashes) == 0, "Cannot fingerprint context sources");
                        std::ofstream manifest(out / "inputs.sha256", std::ios::app);
                        manifest << read(out / (name + "-staged-hash.log")); need(bool(manifest), "Cannot save context-source hashes");
                    }
                }
                const auto context = directory / "context";
                const auto shim = shellQuote(self) + " __smtbmc-context " + shellQuote(pathName(scope)) + ' ' +
                    shellQuote(context.string()) + ' ' + shellQuote(realSmtbmc);
                std::cout << "TASK context=" << pathName(scope) << " round=" << round << " mode=" << cfg.mode << '\n' << std::flush;
                const auto code = stage(name, sbyArgs({"--smtbmc", shim, "sby"}), true, directory);
                auto outcome = stockOutcome(cfg, directory / "sby", code);
                const auto relation = context / "basecase/relation.json";
                const auto availableRelation = fs::exists(relation) ? relation : context / "induction/relation.json";
                need(fs::exists(availableRelation), "No checked context relation receipt");
                (void)jq(".checked and .unsat_checks == 8", availableRelation, directory / "relation-check.log");
                const auto original = trim(jq(".original_model", availableRelation, directory / "original-model.log"));
                std::string validation = "not-needed";
                if (outcome.verdict == "proved" || outcome.verdict == "bounded-clean") {
                    (void)jq(".checked and .unsat_checks == 8", relation, directory / "basecase-check.log");
                    if (outcome.verdict == "proved")
                        (void)jq(".checked and .unsat_checks == 8", context / "induction/relation.json", directory / "induction-check.log");
                    transferred = true;
                    outcome.reason = "Checked original-to-context inclusion; SMTBMC " + std::string(outcome.verdict == "proved" ?
                        "basecase and unbounded induction prove the original SBY property" : "bounded check covers the original SBY property to the requested depth");
                } else if (outcome.verdict == "refuted") {
                    // Solve the original obligation independently. A fresh
                    // witness check is mandatory; this need not reproduce the
                    // same abstract trace and is not an exact-trace replay.
                    const auto result = directory / "original-result.json";
                    need(stage(name + "-validate", {self, original, "--seed", ".", "--strategy", "direct",
                        "--depth", std::to_string(cfg.depth), "--solver", "z3", "--output", result.string()}, true) == 0,
                        "Original-model validation failed; see original-result.json");
                    validation = trim(jq(".verdict", result, directory / "validation-verdict.log"));
                    if (validation == "refuted") {
                        (void)jq(".witness_checked == true", result, directory / "witness-check.log");
                        confirmed = true;
                        outcome.reason = "Original SBY property refuted with a fresh original-model witness check";
                    } else {
                        need(validation == "bounded-clean" || validation == "unknown", "Unexpected original-model validation result");
                        outcome.verdict = "unknown";
                        outcome.reason = "Abstract counterexample did not establish an original-model refutation";
                    }
                } else outcome.reason = "Context checking was inconclusive; an induction-step failure is not a reachable counterexample";
                if (round) roundRecords += ',';
                roundRecords += "{\"scope\":" + json(pathName(scope)) + ",\"directory\":" + json(directory.string()) +
                    ",\"sby_status\":" + json(outcome.status) + ",\"verdict\":" + json(outcome.verdict) +
                    ",\"original_validation\":" + json(validation) + '}';
                const auto record = "{\"method\":\"module-context\",\"initial_context\":" + json(task.context) +
                    ",\"final_context\":" + json(pathName(scope)) + ",\"proof_transfer_checked\":" +
                    (transferred && outcome.verdict == "proved" ? "true" : "false") + ",\"original_witness_checked\":" +
                    (confirmed ? "true" : "false") + ",\"rounds\":" + roundRecords + "]}\n";
                save(out / "method.json", record);
                save(out / "selection.json", jq("{scope:\"sby-task\",property,property_instance,source_verdict:null}",
                    availableRelation, directory / "selection.log"));
                verdict = outcome.verdict; reason = outcome.reason;
                if (verdict != "unknown" || scope.empty()) break;
                scope.pop_back(); ++round;
            }
            status = verdict == "refuted" ? "FAIL" : verdict == "unknown" ? "UNKNOWN" : "PASS";
            exitCode = expectedExit(cfg, status);
        } else {
            const auto outcome = stockOutcome(cfg, out / "sby", stage("verify", sbyArgs({"sby"}), true, out));
            verdict = outcome.verdict; reason = outcome.reason; status = outcome.status; exitCode = outcome.code;
        }
        need(stage("input-check", {"sha256sum", "-c", (out / "inputs.sha256").string()}) == 0,
             "Input files changed during the run; result withheld");
        save(out / "worker-result.json", "{\"status\":\"completed\",\"verdict\":" + json(verdict) +
            ",\"sby_status\":" + json(status) + ",\"exit_code\":" + std::to_string(exitCode) +
            ",\"backend\":" + json(cfg.native ? "native-fast-refute" : "sby-" + engineName) +
            ",\"method\":" + json(task.consflow ? "module-context-rtlil" :
                task.context.empty() ? (cfg.native ? "native-bounded-context" : "direct") : "module-context") +
            ",\"assumption_consistency\":" + json(cfg.native ? "unchecked" : "see SBY logs") +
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
        std::cout << jq(R"jq("Phase: \(.phase) \(.state)\nEvidence: " + input_filename)jq",
                        out / "progress.json", out / "show.log"); return 0;
    }
    // The plain-text report is what a person reads; result.json keeps the same
    // facts for programs. The report is derived from result.json every time,
    // so the two cannot disagree.
    const auto text = jq(R"jq(
def mb: ((. // 0) / 1048576 * 10 | round / 10);
def line(prefix; value): if value == null or value == "" then "" else "\(prefix)\(value)\n" end;
"ConsFlow verification report\n" +
"============================\n\n" +
"Result:     \(.verdict // .status)\n" +
line("            "; .reason) + "\n" +
"Task:       \(.task.source)" + (if (.task.name // "") != "" then "  (task \(.task.name))" else "" end) + "\n" +
"Mode:       \(.task.mode // "not selected"), depth \(.task.depth // "not selected")\n" +
"Engine:     \((.task.engines // []) | join("; "))\n" +
(if .selection.property then
   "Property:   \(.selection.property) in instance \(.selection.property_instance // "?")" +
   (if .selection.property_module then " (module \(.selection.property_module))" else "" end) + "\n"
 else "" end) +
"Method:     " +
(if .method == "module-context-rtlil" then "ConsFlow module context, cut at the RTLIL level; proofs transfer by construction"
 elif .method == "module-context" then "module context by SMT relaxation with checked inclusion"
 elif .method == "native-bounded-context" then "native bounded check"
 elif .method == "direct" then "direct SBY run on the whole design"
 else (.method // "none") end) + "\n" +
(if .method_evidence then
   "            started at \(.method_evidence.initial_context), finished at \(.method_evidence.final_context)\n" +
   ([.method_evidence.rounds[]? |
      "            kept \(.scope): SBY \(.sby_status) -> \(.verdict)" +
      (if (.original_validation // "not-needed") != "not-needed" then " (original-model check: \(.original_validation))" else "" end)]
    | join("\n")) + "\n" +
   "            proof transfer checked: \(.method_evidence.proof_transfer_checked)\n" +
   "            independent witness check: \(.method_evidence.original_witness_checked)" +
   (if .method_evidence.refutation_evidence then " (\(.method_evidence.refutation_evidence))" else "" end) + "\n"
 else "" end) +
"\nSBY status: \(.sby_status // "none"), exit code \(.exit_code // 0)\n" +
"Resources:  \(.resources.elapsed_s // "?") s elapsed, peak \(.resources.peak_bytes | mb) MB; limits \(.resources.time_limit_s // "?") s and \(.resources.memory_max_bytes | mb) MB; cleanup confirmed: \(.resources.cleanup_confirmed // false)\n" +
"Evidence:   \(.directory)\n" +
(if .method_evidence then
   ([.method_evidence.rounds[]? | "            \(.scope): \(.directory)/sby" + (if .cut_report then "\n              cut report: \(.cut_report)" else "" end)]
    | join("\n")) + "\n"
 else "            sby/ (SBY work directory), result.json\n" end)
)jq", out / "result.json", out / "show.log");
    save(out / "report.txt", text);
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
        // SBY expands environment variables in file paths and configuration.
        // Forward names only: systemd-run reads their values from its own
        // inherited environment, without placing secrets in the argv text.
        for (char** entry = environ; *entry; ++entry) {
            const std::string variable = *entry;
            const auto key = variable.substr(0, variable.find('='));
            if (std::regex_match(key, std::regex("[A-Za-z_][A-Za-z0-9_]*")) &&
                key != "PATH" && key != "VEVAL_TASK_UNIT" && key != "PYTHONDONTWRITEBYTECODE")
                args.push_back("--setenv=" + key);
        }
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
        // The process exit code, decided here once and written into the
        // result so that the report shows what the caller will see.
        const int code = stopSignal ? 128 + stopSignal : result == "timeout" ? 124 : 1;
        payload = "{\"status\":" + json(state) + ",\"verdict\":null,\"exit_code\":" + std::to_string(code) +
            ",\"reason\":" + json(failure) + '}';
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
    if (!fs::exists(out / "method.json")) save(out / "method.json", "null\n");
    const auto combined = query({"jq", "-n", "--slurpfile", "execution", (out / "execution.json").string(),
        "--slurpfile", "task", (out / "effective.json").string(), "--slurpfile", "selection", (out / "selection.json").string(),
        "--slurpfile", "environment", (out / "environment.json").string(),
        "--slurpfile", "method", (out / "method.json").string(),
        "--slurpfile", "resources", (out / "resources.json").string(), "--arg", "directory", out.string(),
        "$execution[0] + {schema:\"veval-sby-result/1\",task:$task[0],selection:$selection[0],environment:$environment[0],"
        "method_evidence:$method[0],resources:$resources[0],directory:$directory}"}, out / "result-compose.log");
    save(out / "result.json", combined); render(out);
    return static_cast<int>(number(trim(jq(".exit_code // 0", out / "result.json", out / "exit-code.log")), 0, 255));
}
} // namespace

int taskMain(int argc, char** argv) {
    try {
        std::string error; need(util::ensureWaitableChildren(error), error);
        struct sigaction action{}; action.sa_handler = stop; ::sigemptyset(&action.sa_mask);
        for (int signal : {SIGINT, SIGTERM, SIGHUP}) need(::sigaction(signal, &action, nullptr) == 0, "Cannot install task cancellation handler");
        need(argc >= 3, "Usage: veval-fast-refute run|check|tasks DESIGN.sby [TASK], or show DIRECTORY");
        const std::string verb = argv[1];
        if (argc == 3 && std::string(argv[2]) == "--help") {
            std::cout << "veval-fast-refute run DESIGN.sby [TASK] [-d DIRECTORY]\n"
                         "veval-fast-refute check DESIGN.sby [TASK] [-d DIRECTORY]\n"
                         "veval-fast-refute tasks DESIGN.sby\n"
                         "veval-fast-refute show DIRECTORY\n\n"
                         "Use normal SBY [tasks], [options], [engines], [script], [files] and [file] sections.\n"
                         "Engine fast_refute: native C++ BMC; engine smtbmc: original SBY BMC or induction.\n"
                         "--context INSTANCE applies module-context checking with smtbmc in either bmc or prove mode.\n"
                         "[options] consflow on + consflow_context INSTANCE/PATH applies the ConsFlow scheme at the RTLIL level:\n"
                         "the design is cut around that module by the consflow_context Yosys pass and the selected engine\n"
                         "(smtbmc, or abc pdr/bmc3) checks the unchanged property; counterexamples are confirmed on the original.\n"
                         "Contexts grow on inconclusive results; proofs require checked inclusion, failures require an original witness.\n"
                         "Select one task per invocation; a single default is selected automatically.\n"
                         "Paths and environment follow SBY: relative [files] paths use the caller's cwd.\n"
                         "--out is an alias for -d; output must be new and under experiment/.\n"
                         "Optional --time-limit SECONDS (1..1190), --memory-limit BYTES (67108864..64000000000).\n"
                         "SBY timeout further limits the task. All stages share the aggregate cgroup limit,\n"
                         "with zero swap and 5 seconds for cleanup. expect controls the completed run's exit code.\n"
                         "Example: run test/fast_refute/tasks/accumulator.sby refute\n";
            return 0;
        }
        if (verb == "__task-worker") { need(argc == 3, "Invalid worker invocation"); return worker(fs::canonical(argv[2])); }
        if (verb == "show") { need(argc == 3, "show takes one result directory"); return render(fs::canonical(argv[2])); }
        need(verb == "run" || verb == "check" || verb == "tasks", "Unknown task command");
        Task task; task.source = fs::canonical(argv[2]); task.directory = fs::current_path(); task.action = verb;
        need(task.source.extension() == ".sby" && fs::is_regular_file(task.source), "Input must be an SBY .sby file");
        fs::path out;
        for (int i = 3; i < argc; ++i) {
            const std::string arg = argv[i];
            if (arg == "--out" || arg == "-d" || arg == "--time-limit" || arg == "--memory-limit" || arg == "--context") {
                need(i + 1 < argc, "Missing value for " + arg); const std::string value = argv[++i];
                if (arg == "--time-limit") task.seconds = static_cast<unsigned>(number(value, 1, 1190));
                else if (arg == "--memory-limit") task.memory = number(value, 67108864, 64000000000ULL);
                else if (arg == "--context") {
                    need(task.context.empty() && verb != "tasks", "Specify one context for run or check");
                    (void)contextPath(value); task.context = value;
                }
                else { need(out.empty(), "Specify one output directory"); out = fs::weakly_canonical(fs::absolute(value)); }
            } else {
                need(arg.rfind('-', 0) != 0 && task.name.empty() && verb != "tasks", "Unexpected argument: " + arg);
                task.name = arg;
            }
        }
        // The consflow keys are read in the worker, once the task name is settled.
        fs::create_directories(repo / "experiment/sby-interface");
        if (out.empty()) out = repo / "experiment/sby-interface" /
            ("run-" + std::to_string(::getpid()) + '-' + std::to_string(Clock::now().time_since_epoch().count()));
        const auto relative = out.lexically_relative(fs::canonical(repo / "experiment"));
        need(!relative.empty() && relative != "." && *relative.begin() != "..", "Output must be a new directory under experiment/");
        const int lock = ::open((repo / "experiment/.fast-refute-fm.lock").c_str(), O_WRONLY | O_CREAT | O_CLOEXEC, 0600);
        need(lock >= 0, "Cannot open experiment lock");
        struct Lock { int fd; ~Lock() { ::close(fd); } } owner{lock};
        need(::flock(lock, LOCK_EX | LOCK_NB) == 0, "Another bounded FM task is running");
        fs::create_directories(out.parent_path()); need(fs::create_directory(out), "Refusing to overwrite an existing task directory");
        save(out / "effective.json", task.normalized());
        std::cout << "Task: " << task.source << ' ' << task.name << '\n'
                  << "Budget: " << task.seconds << " s + 5 s cleanup, " << task.memory << " aggregate bytes, no swap\n"
                  << "Output: " << out << '\n' << std::flush;
        return supervise(task, out);
    } catch (const std::exception& error) { std::cerr << "Task error: " << error.what() << '\n'; return stopSignal ? 128 + stopSignal : 1; }
}
} // namespace veval::fast_refute
