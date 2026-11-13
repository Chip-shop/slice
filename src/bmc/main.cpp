#include "BoundedSearch.h"
#include "VerificationTask.h"
#include "ModuleContext.h"
#include "util/AtomicOutput.h"
#include "util/ChildProcess.h"

#include <charconv>
#include <csignal>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

using namespace veval::bmc;
namespace {
volatile sig_atomic_t interrupted = 0;
void interrupt(int signal) { interrupted = signal; }
unsigned number(const std::string& value) {
    unsigned result = 0;
    const auto parsed = std::from_chars(value.data(), value.data() + value.size(), result);
    if (parsed.ec != std::errc() || parsed.ptr != value.data() + value.size() || result == 0)
        throw std::runtime_error("Expected a positive integer: " + value);
    return result;
}
Path instancePath(const std::string& value) {
    if (value == ".") return {};
    Path path;
    std::istringstream input(value);
    std::string cell;
    while (std::getline(input, cell, '/')) {
        if (cell.empty()) throw std::runtime_error("Empty instance path component");
        path.push_back(cell);
    }
    if (path.empty() || value.back() == '/') throw std::runtime_error("Invalid instance path");
    return path;
}
}

int main(int argc, char** argv) {
    if (argc > 1 && std::string(argv[1]) == "__smtbmc-context") return contextSmtbmcMain(argc, argv);
    if (argc > 1 && (std::string(argv[1]) == "run" || std::string(argv[1]) == "check" ||
                    std::string(argv[1]) == "show" || std::string(argv[1]) == "tasks" || std::string(argv[1]) == "__task-worker"))
        return taskMain(argc, argv);
    std::string modelPath, outputPath, dumpPath;
    SearchOptions options;
    bool sawSeed = false;
    SearchResult result;
    const auto start = std::chrono::steady_clock::now();
    try {
        for (int i = 1; i < argc; ++i) {
            const std::string arg = argv[i];
            if (arg == "--help") {
                std::cout << "veval-fast-refute run DESIGN.sby [TASK] [-d DIRECTORY]\n"
                             "veval-fast-refute check DESIGN.sby [TASK]\n"
                             "veval-fast-refute tasks DESIGN.sby\n"
                             "veval-fast-refute show DIRECTORY\n\n"
                             "Prepared-SMT interface:\n"
                             "veval-fast-refute MODEL.smt2 --seed INSTANCE --output RESULT.json\n"
                             "  --depth N --solver z3|cvc5 --strategy core|ancestor|direct\n"
                             "  --query-timeout MS --encoding lazy|eager --projection boundary|active\n"
                             "  --activation scoped|assumptions\n"
                             "  --validation-session shared|separate\n"
                             "  --full-query incremental|qfufbv (qfufbv requires scoped Z3)\n"
                             "  --dump-smt2 FILE\n";
                return 0;
            }
            if (arg.rfind("--", 0) != 0) {
                if (!modelPath.empty()) throw std::runtime_error("Unexpected positional argument: " + arg);
                modelPath = arg; continue;
            }
            if (i + 1 >= argc) throw std::runtime_error("Missing value for " + arg);
            const std::string value = argv[++i];
            if (arg == "--seed") { options.seed = instancePath(value); sawSeed = true; }
            else if (arg == "--output") outputPath = value;
            else if (arg == "--depth") options.depth = number(value);
            else if (arg == "--query-timeout") options.queryTimeout = std::chrono::milliseconds(number(value));
            else if (arg == "--solver") options.solver = value;
            else if (arg == "--strategy") options.strategy = value;
            else if (arg == "--activation") options.activation = value;
            else if (arg == "--validation-session") options.validationSession = value;
            else if (arg == "--full-query") options.fullQuery = value;
            else if (arg == "--dump-smt2") dumpPath = value;
            else if (arg == "--encoding") {
                if (value != "lazy" && value != "eager") throw std::runtime_error("Unknown encoding");
                options.eager = value == "eager";
            } else if (arg == "--projection") {
                if (value != "boundary" && value != "active") throw std::runtime_error("Unknown projection");
                options.activeProjection = value == "active";
            } else throw std::runtime_error("Unknown option: " + arg);
        }
        if (modelPath.empty() || outputPath.empty() || !sawSeed)
            throw std::runtime_error("MODEL, --seed and --output are required (see --help)");
        std::string error;
        if (!veval::util::ensureWaitableChildren(error)) throw std::runtime_error(error);
        struct sigaction action {};
        action.sa_handler = interrupt; sigemptyset(&action.sa_mask);
        for (const int signal : {SIGINT, SIGTERM, SIGHUP})
            if (::sigaction(signal, &action, nullptr) < 0) throw std::runtime_error("Cannot install cancellation handler");
        options.cancelled = [] { return interrupted != 0; };
        options.log = &std::cout;
        std::ifstream input(modelPath);
        if (!input) throw std::runtime_error("Cannot open model: " + modelPath);
        const auto checkpoint = [] {
            if (interrupted) throw SolverFailure(FailureKind::cancelled, "Model import cancelled");
        };
        std::string text;
        char block[65536];
        while (input) {
            checkpoint(); input.read(block, sizeof block);
            text.append(block, static_cast<std::size_t>(input.gcount()));
        }
        if (input.bad()) throw std::runtime_error("Cannot read model: " + modelPath);
        const auto importStart = std::chrono::steady_clock::now();
        std::cout << "FR import-start bytes=" << text.size() << '\n' << std::flush;
        Model model(text, checkpoint);
        std::cout << "FR import-done ms="
                  << std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - importStart).count()
                  << " modules=" << model.modules.size() << " instances=" << model.instances.size()
                  << " groups=" << model.groups.size() << " definitions=" << model.forms.size() << '\n' << std::flush;
        result.property = model.property;
        result.propertyInstance = pathName(model.propertyPath);
        std::ofstream dump, validationDump;
        if (!dumpPath.empty()) {
            dump.open(dumpPath);
            if (!dump) throw std::runtime_error("Cannot open SMT transcript: " + dumpPath);
            options.dump = &dump;
            if (options.validationSession == "separate") {
                validationDump.open(dumpPath + ".validation");
                if (!validationDump) throw std::runtime_error("Cannot open validation SMT transcript");
                options.validationDump = &validationDump;
            }
        }
        const auto setupStart = std::chrono::steady_clock::now();
        Search search(model, options);
        std::cout << "FR search-ready ms="
                  << std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - setupStart).count()
                  << '\n' << std::flush;
        result = search.run();
    } catch (const SolverFailure& error) {
        result.verdict = (error.kind == FailureKind::timeout || error.kind == FailureKind::cancelled ||
                          error.kind == FailureKind::inconclusive) ? "unknown" : "error";
        result.reason = error.what();
        result.cleanupConfirmed = error.cleanupConfirmed;
    } catch (const std::exception& error) {
        result.verdict = "error"; result.reason = error.what();
    }
    result.depth = options.depth;
    result.activation = options.activation;
    result.validationSession = options.validationSession;
    result.fullQuery = options.fullQuery;
    result.elapsedMs = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
    try {
        if (!outputPath.empty()) veval::util::writeAtomic(outputPath, [&](std::ostream& out) { result.writeJson(out); });
        else std::cerr << result.reason << '\n';
    } catch (const std::exception& error) {
        std::cerr << "Cannot publish result: " << error.what() << '\n'; return 1;
    }
    std::cout << "FR_RESULT " << result.verdict << '\n';
    if (!result.reason.empty()) std::cerr << result.reason << '\n';
    return interrupted ? 128 + interrupted : result.verdict == "error" ? 1 : 0;
}
