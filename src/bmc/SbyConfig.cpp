#include "SbyConfig.h"
#include "ModuleContext.h"
#include "TaskIO.h"
#include "TaskProcess.h"
#include <cctype>
#include <regex>
#include <set>
#include <sstream>

namespace veval::bmc::task {

namespace {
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
} // namespace

GenerationConfig configuration(const fs::path& path, const fs::path& info, const fs::path& log, bool consflow) {
    GenerationConfig cfg; std::istringstream input(read(path)); std::string line, current;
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
std::vector<std::string> nativeArguments(const GenerationConfig& cfg, const fs::path& out) {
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

void contextConfiguration(const GenerationConfig& cfg) {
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
void consflowConfiguration(const GenerationConfig& cfg) {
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

} // namespace veval::bmc::task
