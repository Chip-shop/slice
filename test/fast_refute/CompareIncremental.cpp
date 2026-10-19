// Compare activation modes on models prepared by TestCorpus. The four tasks
// reuse sourced RTL/properties; this program creates no hardware or property.
#include "fast_refute/Search.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <unistd.h>

using namespace veval::fast_refute;
namespace fs = std::filesystem;
namespace {
using Clock = std::chrono::steady_clock;
struct Task { std::string name, text, expected; Path seed; };
struct Sample { double nativeMs, refinements, queries; };
void need(bool value, const std::string& message) { if (!value) throw std::runtime_error(message); }
std::vector<std::string> split(const std::string& text, char separator) {
    std::istringstream input(text); std::string item; std::vector<std::string> parts;
    while (std::getline(input, item, separator)) parts.push_back(item);
    return parts;
}
std::string read(const fs::path& path) {
    std::ifstream file(path); need(bool(file), "Cannot open " + path.string());
    std::string text((std::istreambuf_iterator<char>(file)), {});
    need(!file.bad(), "Cannot read " + path.string()); return text;
}
}

int main(int argc, char** argv) {
    try {
        need(argc == 4, "Usage: compare_fast_refute REPO CORPUS_MODELS.tsv OUTPUT_PREFIX");
        const auto root = fs::canonical(argv[1]);
        const auto out = fs::weakly_canonical(std::string(argv[3]) + '-' + std::to_string(::getpid()));
        need(out.string().rfind((root / "experiment").string() + '/', 0) == 0, "Output must be under experiment/");
        need(fs::create_directories(out), "Output already exists");
        std::vector<Task> tasks;
        std::istringstream manifest(read(argv[2])); std::string line;
        need(bool(std::getline(manifest, line)) && line == "case\tsmt2\tseed\tverdict", "Invalid corpus manifest");
        const std::vector<std::string> selected{"clamped", "tied", "loose", "stream"};
        while (std::getline(manifest, line)) {
            const auto columns = split(line, '\t'); need(columns.size() == 4, "Malformed corpus row");
            if (std::find(selected.begin(), selected.end(), columns[0]) == selected.end()) continue;
            const auto path = fs::canonical(columns[1]);
            need(path.string().rfind((root / "experiment").string() + '/', 0) == 0, "Expected a generated unit model");
            tasks.push_back({columns[0], read(path), columns[3], split(columns[2], '/')});
        }
        need(tasks.size() == selected.size(), "Missing selected sourced tasks");
        std::ofstream configuration(out / "configuration.txt");
        configuration << "input_manifest=" << fs::absolute(argv[2]).string()
                      << "\nrepetitions=5\nwarmups_per_configuration=1\ndepths=8,32\n"
                         "timing=native import + solver startup + search + cleanup + fresh witness check\n"
                         "excluded=model preparation, input file read, result publication\n"
                         "order=rotate the four strategy/activation combinations each round\n";
        std::ofstream measurements(out / "measurements.tsv"), summary(out / "summary.tsv");
        measurements << "case\tsolver\tdepth\tstrategy\tactivation\tround\twarmup\tverdict\tnative_ms\tsearch_ms"
                        "\tquery_ms\trefinements\tqueries\tactive_groups\ttotal_groups\tloaded_definitions"
                        "\tlast_frame\tclean_frames\n" << std::fixed << std::setprecision(3);
        summary << "case\tsolver\tdepth\tstrategy\tactivation\tmedian_ms\tmin_ms\tmax_ms\tmean_refinements\tmean_queries\n"
                << std::fixed << std::setprecision(3);
        std::map<std::string, std::vector<Sample>> samples;
        unsigned measured = 0, warmups = 0;
        const std::array<std::pair<std::string, std::string>, 4> variants{{
            {"direct", "scoped"}, {"core", "scoped"}, {"direct", "assumptions"}, {"core", "assumptions"}}};
        for (const auto& task : tasks) {
            const auto work = out / task.name; fs::create_directory(work);
            for (const std::string solver : {"z3", "cvc5"}) for (unsigned depth : {8U, 32U}) {
                for (unsigned round = 0; round <= 5; ++round) for (unsigned index = 0; index < variants.size(); ++index) {
                    const auto& [strategy, activation] = variants[(index + round) % variants.size()];
                    SearchOptions options; options.seed = task.seed; options.depth = depth;
                    options.solver = solver; options.strategy = strategy; options.activation = activation;
                    const auto started = Clock::now();
                    Model model(task.text);
                    const auto result = Search(model, options).run();
                    const auto nativeMs = std::chrono::duration<double, std::milli>(Clock::now() - started).count();
                    const auto stem = solver + '-' + std::to_string(depth) + '-' + strategy + '-' + activation + '-' + std::to_string(round);
                    std::ofstream json(work / (stem + ".json")); result.writeJson(json);
                    need(result.verdict == task.expected && result.cleanupConfirmed &&
                         (result.verdict != "refuted" || result.witnessChecked), "Invalid result: " + stem);
                    double queryMs = 0;
                    for (const auto& query : result.queries) queryMs += query.elapsedMs;
                    const auto key = task.name + '\t' + solver + '\t' + std::to_string(depth) + '\t' + strategy + '\t' + activation;
                    measurements << key << '\t' << round << '\t' << (round == 0) << '\t' << result.verdict << '\t'
                                 << nativeMs << '\t' << result.elapsedMs << '\t' << queryMs << '\t' << result.refinements
                                 << '\t' << result.queries.size() << '\t' << result.activeGroups << '\t' << result.totalGroups
                                 << '\t' << result.loadedDefinitions << '\t' << result.lastFrame << '\t' << result.cleanFrames << '\n';
                    if (round) {
                        ++measured;
                        samples[key].push_back({nativeMs, double(result.refinements), double(result.queries.size())});
                    } else ++warmups;
                }
                measurements.flush();
                std::cout << "PASS " << task.name << ' ' << solver << " depth=" << depth
                          << ": both strategies/activation modes, warmup + 5 measured rounds\n" << std::flush;
            }
        }
        for (auto& [key, values] : samples) {
            std::sort(values.begin(), values.end(), [](const auto& a, const auto& b) { return a.nativeMs < b.nativeMs; });
            double refinements = 0, queries = 0;
            for (const auto& value : values) { refinements += value.refinements; queries += value.queries; }
            summary << key << '\t' << values[values.size() / 2].nativeMs << '\t' << values.front().nativeMs
                    << '\t' << values.back().nativeMs << '\t' << refinements / values.size() << '\t' << queries / values.size() << '\n';
        }
        need(bool(configuration) && bool(measurements) && bool(summary), "Cannot write comparison evidence");
        std::cout << "PASS " << measured << " measured runs and " << warmups << " warmups over four sourced tasks\nEvidence: " << out << '\n';
        return 0;
    } catch (const std::exception& error) { std::cerr << "FAIL: " << error.what() << '\n'; return 1; }
}
