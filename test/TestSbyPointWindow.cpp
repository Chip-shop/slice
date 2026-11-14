// Coral's expanded vsmul_e8 reference exposed recursion over the whole
// consequent in the point-window regex. Test the wrapper, not a regex copy.
#include "../src/util/sby/SbyHarness.h"
#include <iostream>
#include <stdexcept>
#include <unistd.h>

using namespace veval::verification;
static void require(bool yes, const char *message) {
    if (!yes) throw std::runtime_error(message);
}
int main() {
    const auto path = fs::current_path() /
        (".sby-point-window-" + std::to_string(getpid()) + ".sv");
    struct Cleanup { fs::path path; ~Cleanup() { fs::remove(path); } } cleanup{path};
    write(path, "module product(\ninput clk,\ninput a,\ninput b\n);\nendmodule\n");
    SbyProduct product(path);
    auto encode = [&](const std::string &body, const NativeEncoder &native = {}) {
        product.blocks = list();
        append(product.blocks, object({{"label",str("p")},{"kind",str("assert")},
            {"body",str("@(posedge clk) " + body)}}));
        return buildWrapper(product, {"p"}, native);
    };
    const auto shortCase = encode("(!a) or (always [1:1] b)");
    require(items(shortCase["asserts"]).size() == 1, "short point window lost");
    const auto shortText = text(shortCase["text"]);
    require(shortText.find("always @(posedge clk) veval_d1 <= ((!a));") != shortText.npos,
        "antecedent delay changed");
    require(shortText.find("if (veval_started) assert ((veval_d1) || ((b)));") != shortText.npos,
        "point-window conclusion changed");
    std::string consequent = "b";
    for (unsigned i = 0; i < 15000; ++i) consequent += " && b";
    const auto large = encode("(!a) or (always [1:1] (" + consequent + "))");
    require(items(large["asserts"]).size() == 1, "large consequent lost");
    require(text(large["text"]).find("(veval_d1) || ((" + consequent + "))") != std::string::npos,
        "large consequent was truncated or changed");
    unsigned calls = 0;
    const std::string historyBody = "(!a) or (always [1:1] ($past(" + consequent + ")))";
    const auto history = encode(historyBody, [&](const auto &label, const auto &body, size_t) {
        require(label == "p" && body == "@(posedge clk) " + historyBody,
            "native fallback did not receive the entire original property");
        ++calls;
        Encoding result; result.guard = "1'b1"; result.expr = "b";
        return result;
    });
    require(calls == 1 && items(history["asserts"]).size() == 1,
        "long compound history must reach the native compiler once");
    for (const auto &body : {"always [1:2] b", "always [1025:1025] b",
                            "always [1:x] b", "always [1:1] (always [1:1] b)"}) {
        const auto refused = encode(body);
        require(items(refused["asserts"]).empty() && items(refused["dropped_asserts"]).size() == 1,
            "unsupported window was accepted");
    }
    // Controlled refusal after allocating history and delay registers: native
    // fallback must discard those registers before encoding the next property.
    product.blocks = list({
        object({{"label",str("p")},{"kind",str("assert")},
            {"body",str("@(posedge clk) ($past(a)) or (always [2:2] unknown_name)")}}),
        object({{"label",str("q")},{"kind",str("assert")},
            {"body",str("@(posedge clk) ($past(a)) or (always [1:1] b)")}})});
    calls = 0;
    const auto fallback = buildWrapper(product, {"p", "q"}, [&](const auto &label, const auto &, size_t offset) {
        require(label == "p" && offset == 0, "failed encoding leaked generated registers to native fallback");
        ++calls;
        Encoding result; result.guard = "1'b1"; result.expr = "b";
        return result;
    });
    const auto fallbackText = text(fallback["text"]);
    require(calls == 1 && items(fallback["asserts"]).size() == 2, "fallback lost a selected property");
    require(fallbackText.find("veval_past_0_0") != std::string::npos &&
            fallbackText.find("veval_d1") != std::string::npos &&
            fallbackText.find("veval_d2") == std::string::npos,
            "failed encoding's history or delay state was retained");
    const auto invalidNative = encode("always [1:2] b", [](const auto &, const auto &, size_t) {
        Encoding result; result.guard = "1'b1"; result.expr = "unknown_name";
        return result;
    });
    require(items(invalidNative["asserts"]).empty() && items(invalidNative["dropped_asserts"]).size() == 1,
            "native fallback bypassed the declared-name check");

    write(path, "module product(\ninput clk,\ninput rst,\ninput rst_n,\ninput a,\ninput b\n);\nendmodule\n");
    product = SbyProduct(path);
    product.premises = list({str("reset asserted at the initial instant (predicate: !rst_n)")});
    const auto explicitReset = encode("b");
    require(text(explicitReset["reset"]["assume"]) == "veval_started || !rst_n" &&
            !items(explicitReset["premise_witnesses"]).empty() &&
            text((*items(explicitReset["premise_witnesses"]).begin())["label"]) == "reset_contract_power_on",
            "explicit reset predicate or witness changed");
    product.premises = list({str("reset asserted at the initial instant")});
    bool refused = false;
    try { encode("b"); }
    catch (const Unsupported &e) {
        refused = std::string(e.what()) == "reset premise without a predicate and more than one reset-like port";
    }
    require(refused, "ambiguous legacy reset was guessed");
    product.ports.erase("rst");
    require(text(encode("b")["reset"]["assume"]) == "veval_started || !rst_n", "legacy active-low reset changed");
    product.ports.erase("rst_n");
    refused = false;
    try { encode("b"); }
    catch (const Unsupported &e) { refused = std::string(e.what()) == "reset premise stated but no reset port found"; }
    require(refused, "missing reset port was accepted");
    product.premises = list();
    require(encode("b")["reset"].is_null(), "reset was invented without a contract");
    std::cout << "sby point windows: exact encoding, fallback isolation, reset contracts and refusals\n";
}
