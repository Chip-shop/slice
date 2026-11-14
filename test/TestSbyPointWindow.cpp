// Coral's expanded vsmul_e8 reference exposed recursion over the whole
// consequent in the point-window regex. Test the wrapper, not a regex copy.
#include "../src/util/yosys/verification/SbyHarness.h"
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
    std::cout << "sby point windows: exact short/long encoding, whole native fallback, four refusals\n";
}
