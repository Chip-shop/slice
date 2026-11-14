// Real verdict writer/reader interfaces; pure text cases, no hardware run.
#include "../src/util/database/SavedVerdicts.h"
#include "../src/lowering/output/WriteLocalSpecs.h"
#include <iostream>
#include <fstream>
#include <filesystem>
#include <unistd.h>
#include <limits>
#include <sstream>
#include <stdexcept>

static void need(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}
int main() {
    std::string special = "\t\r";
    special += '\x01';
    special += "\b\f\"\\";
    special += u8"中文 🙂";
    veval::lowering::ProofLine line;
    line.status = "refuted";
    line.detail = special;
    line.content = special; line.environment = special; line.trace = special;
    line.premiseTier = special; line.engine = special; line.escalatedFrom = special;
    line.route = special; line.symEvalRecord = special; line.evidenceOrigin = special;
    line.symEvalAntecedent = special;
    line.seconds = .125; line.peakRssKb = 17;
    line.assumptionsInForce = {special, "", "plain"};
    line.assumptionsDropped = {special};
    veval::environment::VerdictMap original;
    original[veval::lowering::proofKey("unit", "p")] = line;
    std::stringstream wire;
    veval::environment::writeVerdicts(original, wire);
    auto reread = veval::environment::readVerdicts(wire);
    need(reread.size() == 1, "roundtrip row lost");
    const auto& row = reread.begin()->second;
    need(row.detail == special, "detail control/Unicode roundtrip corrupted");
    std::stringstream rewritten;
    veval::environment::writeVerdicts(reread, rewritten);
    need(rewritten.str() == wire.str(), "scalar/array/cost roundtrip bytes changed");
    // Every string slot, including arbitrary metadata status, and both arrays.
    // The map key uses one literal tab delimiter, so instance tabs are rejected.
    std::string all;
    for (unsigned c = 0; c < 32; ++c) all += static_cast<char>(c);
    all += special;
    line.status = all;
    line.detail = all; line.content = all; line.environment = all; line.trace = all;
    line.premiseTier = all; line.engine = all; line.escalatedFrom = all;
    line.route = all; line.symEvalRecord = all; line.evidenceOrigin = all;
    line.symEvalAntecedent = all;
    line.assumptionsInForce = {all, "", all}; line.assumptionsDropped = {all};
    line.peakRssKb = std::numeric_limits<long>::max();
    original.clear();
    original[veval::lowering::proofKey(u8"unit\r\x01中文🙂", all)] = line;
    std::stringstream every;
    veval::environment::writeVerdicts(original, every);
    auto again = veval::environment::readVerdicts(every);
    std::stringstream equal;
    veval::environment::writeVerdicts(again, equal);
    need(equal.str() == every.str(), "all scalar/array string or max RSS roundtrip changed");

    auto read = [](const std::string& text) {
        std::istringstream input(text);
        return veval::environment::readVerdicts(input);
    };
    auto legacy = read(R"({"verdicts":[{"instance":"unit","property":"p","status":"proved"}]})");
    const auto& defaults = legacy.begin()->second;
    need(defaults.content.empty() && defaults.environment.empty() && defaults.trace.empty() &&
         defaults.assumptionsInForce.empty() && defaults.assumptionsDropped.empty() &&
         !defaults.seconds && !defaults.peakRssKb, "legacy optional defaults changed");
    legacy = read(R"({"verdicts":[{"instance":"unit","property":"p","status":"unknown","content":null,"seconds":null,"peak_rss_kb":null,"assumptions_in_force":null,"assumptions_dropped":null}]})");
    need(legacy.size() == 1 && !legacy.begin()->second.seconds, "optional null defaults changed");
    auto unicode = read(R"({"verdicts":[{"instance":"unit","property":"p","status":"refuted","detail":"\uD83D\uDE42\u4E2D\t\r\b\f\u0001","assumptions_in_force":["\uD83D\uDE42"],"assumptions_dropped":["\u4E2D"]}]})");
    const auto& decoded = unicode.begin()->second;
    need(decoded.detail == std::string(u8"🙂中") + "\t\r\b\f\x01" &&
         decoded.assumptionsInForce == std::vector<std::string>{u8"🙂"} &&
         decoded.assumptionsDropped == std::vector<std::string>{u8"中"},
         "JSON Unicode surrogate/scalar/array decode changed");

    const std::vector<std::string> damaged = {
        "", "{}", R"({"verdicts":null})", R"({"verdicts":[7]})",
        R"({"verdicts":[{"instance":"unit","property":"p"}]})",
        R"({"verdicts":[{"instance":null,"property":"p","status":"proved"}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":true}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","detail":7}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","seconds":"bad"}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","seconds":-1}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","seconds":1e9999}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","peak_rss_kb":0.5}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","peak_rss_kb":1e99}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","assumptions_in_force":["ok",7]}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","assumptions_dropped":false}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","symeval":7}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","detail":"\uD800"}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","detail":"\uDC00"}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","detail":"\uD800\u0041"}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","detail":"\x41"}]})",
        R"({"verdicts":[{"instance":"unit\tp","property":"p","status":"proved"}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved","status":"unknown"}]})",
        R"({"verdicts":[{"instance":"unit","property":"p","status":"proved"},{"instance":"unit","property":"p","status":"unknown"}]})",
        R"({"verdicts":[{"instance":"good","property":"p","status":"proved"},{"instance":"broken","property":"p","status":7}]})",
        R"({"verdicts":[{"instance":"good","property":"p","status":"proved"},{"instance":"broken")",
    };
    for (const auto& bad : damaged) {
        bool rejected = false;
        try { (void)read(bad); } catch (const std::exception&) { rejected = true; }
        need(rejected, "damaged document returned a partial/promoted verdict map");
    }
    auto pattern = (std::filesystem::temp_directory_path() / "veval-verdict-path-XXXXXX").string();
    const int descriptor = ::mkstemp(pattern.data());
    need(descriptor >= 0, "path diagnostic fixture create failed");
    ::close(descriptor);
    struct RemoveFixture {
        std::string path;
        ~RemoveFixture() { ::unlink(path.c_str()); }
    } fixture{pattern};
    for (const auto& bad : damaged) {
        { std::ofstream output(pattern, std::ios::binary); output << bad; }
        std::ifstream input(pattern, std::ios::binary);
        bool pathReported = false;
        try { (void)veval::environment::readVerdicts(input, pattern); }
        catch (const std::exception& error) {
            pathReported = std::string(error.what()).find(pattern) != std::string::npos;
        }
        need(pathReported, "malformed on-disk ledger failure omitted source path");
    }
    // The legacy raw-tab writer output is intentionally rejected, never migrated.
    { std::ofstream output(pattern, std::ios::binary);
      output << "{\"verdicts\":[{\"instance\":\"unit\",\"property\":\"p\",\"status\":\"proved\",\"detail\":\"raw\tcontrol\"}]}"; }
    std::ifstream rawTab(pattern, std::ios::binary);
    bool rawRejected = false;
    try { (void)veval::environment::readVerdicts(rawTab, pattern); }
    catch (const std::exception& error) {
        rawRejected = std::string(error.what()).find(pattern) != std::string::npos;
    }
    need(rawRejected, "legacy raw-tab ledger accepted or error omitted path");
    std::istringstream failedInput("{}"); failedInput.setstate(std::ios::badbit);
    bool readFailurePath = false;
    try { (void)veval::environment::readVerdicts(failedInput, pattern); }
    catch (const std::exception& error) {
        readFailurePath = std::string(error.what()).find(pattern) != std::string::npos;
    }
    need(readFailurePath, "stream read failure omitted path");
    std::cout << "real verdict write/read scalar/array/control/Unicode roundtrip, legacy defaults and "
              << damaged.size() << " whole-document rejection controls, real-file error paths and strict raw-tab rejection: PASS\n";

}
