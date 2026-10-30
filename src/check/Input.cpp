#include "Support.h"
#include <algorithm>
#include <cmath>
#include <map>
#include <set>
#include <sstream>

namespace veval::check {
namespace {
// The lines of `text' in sorted order, one per line.
std::string sortedLines(const std::string &text) {
    std::vector<std::string> lines; std::istringstream in(text);
    for (std::string line; std::getline(in, line);) lines.push_back(line);
    std::sort(lines.begin(), lines.end());
    std::string out;
    for (const auto &line : lines) out += line + "\n";
    return out;
}
std::vector<std::string> split(const std::string &line) {
    std::vector<std::string> out; std::string current; bool quote = false, token = false;
    for (size_t i = 0; i < line.size(); ++i) {
        char c = line[i];
        if (c == '"') { quote = !quote; token = true; }
        else if (c == '\\') {
            require(i + 1 < line.size(), "unsupported line continuation in script");
            current += line[++i]; token = true;
        } else if (!quote && c == '#') break;
        else if (!quote && std::isspace(static_cast<unsigned char>(c))) {
            if (token) { out.push_back(current); current.clear(); token = false; }
        } else { current += c; token = true; }
    }
    require(!quote, "unterminated script quote");
    if (token) out.push_back(current);
    return out;
}
std::string checked(Process &process, const std::string &stage, std::vector<std::string> argv, const fs::path &cwd) {
    auto receipt = process.run(stage, argv, cwd);
    auto directory = fs::path(text(receipt["directory"]));
    if (text(receipt["status"]) == "timeout" && text(receipt["timeout_scope"]) == "task")
        throw Expired(stage + " task deadline exhausted; see " + directory.string());
    require(text(receipt["status"]) == "completed", stage + " failed; see " + directory.string());
    return readText(directory / "stdout.log");
}
}
Input prepareTask(Process &process, const fs::path &source, const std::string &selected) {
    Input input; input.source = fs::canonical(source); input.out = process.out; input.task = selected;
    const auto cwd = source.parent_path();
    auto command = sbyCommand(); command.insert(command.end(), {"--dumpdefaults", source.string()});
    if (selected.empty()) {
        auto names = words(checked(process, "sby-defaults", command, cwd));
        require(names.size() <= 1, "several default tasks: select TASK after the .sby filename");
        if (!names.empty()) input.task = names.front();
    }
    command = sbyCommand(); command.insert(command.end(), {"--dumpcfg", source.string()});
    if (!input.task.empty()) command.push_back(input.task);
    auto expanded = checked(process, "sby-expand", command, cwd);
    writeText(process.out / "task/expanded.sby", expanded);
    std::map<std::string, std::vector<std::string>> sections;
    std::istringstream lines(expanded); std::string line, section;
    while (std::getline(lines, line)) {
        auto value = trim(line);
        if (!value.empty() && value.front() == '[' && value.back() == ']') {
            section = trim(value.substr(1, value.size() - 2));
            require(section == "options" || section == "engines" || section == "script" || section == "files" ||
                    section.rfind("file ", 0) == 0, "unsupported SBY section: " + section);
        } else sections[section].push_back(line);
    }
    for (const auto &row : sections["options"]) {
        auto fields = split(row); if (fields.empty()) continue;
        require(fields.size() == 2, "unsupported SBY option: " + row);
        const auto key = fields[0];
        require(std::set<std::string>{"mode", "depth", "timeout"}.count(key), "unsupported SBY option: " + key);
        put(input.options, key, str(fields[1]));
    }
    input.mode = text(input.options["mode"]);
    require(input.mode == "prove" || input.mode == "bmc", "S1 supports mode prove or bmc");
    if (truth(input.options["depth"])) {
        const auto value = text(input.options["depth"]); size_t n = 0;
        auto depth = std::stoul(value, &n);
        require(n == value.size() && depth >= 1 && depth <= 1000000, "invalid depth"); input.depth = depth;
    }
    if (truth(input.options["timeout"])) {
        auto value = text(input.options["timeout"]); size_t n = 0; input.timeout = std::stod(value, &n);
        require(n == value.size() && std::isfinite(input.timeout) && input.timeout > 0, "invalid timeout");
        process.deadline = std::min(process.deadline, process.timeOrigin + input.timeout);
    }
    std::vector<std::vector<std::string>> engines;
    for (const auto &row : sections["engines"]) { auto e = split(row); if (!e.empty()) engines.push_back(e); }
    require(engines.size() == 1, "S1 requires exactly one SBY engine");
    auto engine = engines.front();
    require(engine.size() == 2, "unsupported SBY engine arguments");
    if (engine[0] == "smtbmc") {
        require(std::set<std::string>{"z3", "boolector", "cvc5", "yices"}.count(engine[1]), "unsupported SMT solver");
        input.method = "smtbmc"; input.solver = engine[1];
    } else {
        require(engine[0] == "abc" && engine[1] == "pdr" && input.mode == "prove", "unsupported engine/mode combination");
        input.method = "abc pdr";
    }
    command = sbyCommand(); command.insert(command.end(), {"--dumpfiles", source.string()});
    if (!input.task.empty()) command.push_back(input.task);
    // SBY prints the --dumpfiles set in Python hash order, which changes per
    // process; kept sorted, so a resume compares the set and not the order.
    auto externalFiles = sortedLines(checked(process, "sby-files", command, cwd));
    writeText(process.out / "task/external-files.txt", externalFiles);
    J identities = list({fileIdentity(source, process.out / "task")});
    std::istringstream paths(externalFiles); std::string file;
    while (std::getline(paths, file)) {
        if (monotonic() >= process.deadline) throw Expired("task deadline during input snapshot");
        require(!interrupted(), "verification interrupted");
        file = trim(file); if (file.empty()) continue;
        const auto path = fs::absolute(cwd / file).lexically_normal();
        require(fs::exists(path), "SBY input unavailable: " + path.string());
        if (fs::is_directory(path)) {
            std::vector<std::string> names;
            for (const auto &entry : fs::recursive_directory_iterator(path)) {
                if (monotonic() >= process.deadline) throw Expired("task deadline during directory snapshot");
                require(!entry.is_symlink() || !entry.is_directory(), "nested directory symlinks are outside the S1 input contract");
                if (entry.is_regular_file()) {
                    append(identities, fileIdentity(entry.path(), process.out / "task"));
                    names.push_back(entry.path().lexically_relative(path).string());
                }
            }
            std::sort(names.begin(), names.end());
            append(identities, object({{"path", str(path.string())}, {"directory", boolean(true)},
                {"resolved_path", str(fs::canonical(path).string())}, {"files", stringArray(names)}}));
        } else append(identities, fileIdentity(path, process.out / "task"));
    }
    save(process.out / "task/input-identities.json", identities);
    // SBY owns file aliases, environment expansion and embedded file bodies.
    command = sbyCommand(); command.insert(command.end(), {"--setup", "-d", (process.out / "task/sby").string(), source.string()});
    if (!input.task.empty()) command.push_back(input.task);
    checked(process, "sby-setup", command, cwd);
    auto staged = fs::canonical(process.out / "task/sby/src");
    auto resolve = [&](const std::string &name) {
        require(!fs::path(name).is_absolute(), "script input must use a staged relative path: " + name);
        auto path = fs::canonical(staged / name);
        auto relative = path.lexically_relative(staged);
        require(!relative.empty() && *relative.begin() != "..", "script path escapes staged inputs: " + name);
        return path.string();
    };
    bool prepared = false;
    for (const auto &row : sections["script"]) {
        auto args = split(row); if (args.empty()) continue;
        if (args[0] == "prep") {
            require(!prepared && args.size() == 3 && args[1] == "-top", "S1 supports only prep -top TOP");
            input.top = args[2]; prepared = true; continue;
        }
        require(!prepared && args[0] == "read_verilog", "unsupported SBY script command: " + row);
        bool sv = false, formal = false; J includes = list(), defines = list();
        std::vector<std::string> paths;
        for (size_t i = 1; i < args.size(); ++i) {
            const auto &a = args[i];
            if (a == "-sv") sv = true;
            else if (a == "-formal") formal = true;
            else if (a.rfind("-I", 0) == 0 || a.rfind("-D", 0) == 0) {
                auto value = a.substr(2);
                if (value.empty()) { require(i + 1 < args.size(), "missing read option value"); value = args[++i]; }
                if (a[1] == 'I') append(includes, str(resolve(value))); else append(defines, str(value));
            } else {
                require(!a.empty() && a[0] != '-' && a.find_first_of(";*?[]") == a.npos, "unsupported read_verilog argument: " + a);
                paths.push_back(resolve(a));
            }
        }
        require(!paths.empty(), "read_verilog has no source files");
        std::set<std::string> macros;
        for (const auto &define : items(defines)) {
            const auto value = text(define), name = value.substr(0, value.find('='));
            require(name != "YOSYS" && name != "FORMAL" && name != "SYNTHESIS", "builtin macro override is outside the S1 contract: " + name);
            require(macros.insert(name).second, "duplicate read_verilog macro: " + name);
        }
        append(defines, str(formal ? "FORMAL=1" : "SYNTHESIS=1"));
        append(defines, str("YOSYS=1"));
        // The native frontend consumes preprocessed text with per-read flags.
        for (const auto &path : paths) append(input.units, object({{"path", str(path)},
            {"systemverilog", boolean(sv)}, {"formal", boolean(formal)}, {"include", includes}, {"defines", defines}}));
    }
    require(prepared && !items(input.units).empty(), "S1 requires source reads followed by prep -top TOP");
    save(process.out / "task/source-request.json", object({{"top", str(input.top)}, {"units", input.units},
        {"staged_root", str(staged.string())}}));
    save(process.out / "task/input.json", describeInput(input));
    return input;
}
void verifyTask(Process &process, const Input &input, const std::string &requestedTask) {
    const auto cwd = input.source.parent_path();
    if (requestedTask.empty()) {
        auto command = sbyCommand(); command.insert(command.end(), {"--dumpdefaults", input.source.string()});
        const auto names = words(checked(process, "resume-defaults", command, cwd));
        require(names.size() <= 1 && (names.empty() ? "" : names.front()) == input.task, "default task changed; choose a new --out directory");
    }
    for (const auto &field : {std::make_pair("--dumpcfg", "expanded.sby"), std::make_pair("--dumpfiles", "external-files.txt")}) {
        auto command = sbyCommand(); command.insert(command.end(), {field.first, input.source.string()});
        if (!input.task.empty()) command.push_back(input.task);
        auto actual = checked(process, "resume-task-validation", command, cwd);
        auto saved = readText(process.out / "task" / field.second);
        if (std::string(field.first) == "--dumpfiles") { actual = sortedLines(actual); saved = sortedLines(saved); }
        require(actual == saved, "expanded SBY inputs changed; choose a new --out directory");
    }
}
J describeInput(const Input &i) {
    return object({{"source", str(i.source.string())}, {"task", str(i.task)}, {"mode", str(i.mode)},
        {"method", str(i.method)}, {"solver", str(i.solver)}, {"top", str(i.top)},
        {"depth", num(i.depth)}, {"timeout", num(i.timeout)}, {"units", i.units}, {"options", i.options}});
}
Input restoreInput(const J &j, const fs::path &out) {
    Input i; i.source = text(j["source"]); i.out = out; i.task = text(j["task"]);
    i.mode = text(j["mode"]); i.method = text(j["method"]); i.solver = text(j["solver"]);
    i.top = text(j["top"]); i.depth = numeric(j["depth"]); i.timeout = numeric(j["timeout"]);
    i.units = j["units"]; i.options = j["options"]; return i;
}
}
