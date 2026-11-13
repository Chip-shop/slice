// Explicit saved-input acceptance, not a default benchmark campaign.
// Shapes are the real tiny-tpu source/product: pointer bounds, writeback
// disjointness and stalled pointer stability. Mutations are negative controls.
#include "result_validation/LoweringDatabase.h"
#include "result_validation/SourceCorrespondence.h"
#include <fstream>
#include <iostream>
using namespace veval::result_validation;
static size_t checks = 0;
static void check(bool ok, const std::string &why) {
    if (!ok) throw std::runtime_error(why);
    ++checks;
}
static std::string replaceOne(std::string s, const std::string &a, const std::string &b) {
    auto at = s.find(a);
    check(at != s.npos && s.find(a, at + a.size()) == s.npos, "unique negative-control token: " + a);
    s.replace(at, a.size(), b);
    return s;
}
int main(int argc, char **argv) {
    try {
        // Test the source-correspondence reader alone, without a solver Result.
        // An empty edge view exercises the independently checked typed fallback.
        if (argc == 7 && std::string(argv[1]) == "--single") {
            fs::path work = fs::absolute(argv[6]);
            check(!fs::exists(work), "fresh single-property test output");
            fs::create_directories(work);
            Budget budget(60);
            Files files;
            files.budget = &budget;
            const auto job = files.json(argv[2]);
            Product product(argv[3], files);
            const auto target = product.targets[argv[4]];
            check(!target.is_null(), "single-property target present");
#ifdef __APPLE__
            SourceReader reader(files, budget, work / "reads", {}, 30, 0);
#else
            SourceReader reader(files, budget, work / "reads", {}, 30, 4);
#endif
            SourceView view;
            std::string reason;
            const bool matched = reader.root(job, text(target["source_entry"]), target,
                                              product, view, reason);
            save(work / "reads.json", reader.reads);
            std::cout << (matched ? "matched" : reason) << '\n';
            check(matched == (std::string(argv[5]) == "yes"), "source correspondence expectation");
            return 0;
        }
        if (argc != 4) throw std::runtime_error("usage: test_root_readback JOB PRODUCT FRESH_WORK");
        fs::path work = fs::absolute(argv[3]);
        check(!fs::exists(work), "fresh test output");
        fs::create_directories(work);
        Budget budget(180);
        Files files;
        files.budget = &budget;
        auto job = files.json(argv[1]);
        Product original(argv[2], files);
        check(text(original.head["boundary"]) == "tpu_spec", "real Tiny input required");
        SourceReader reader(files, budget, work / "reads", {}, 60, 32);
        const auto &view = reader.get(job, original);
        check(view.good, "original frontend read");
        auto test = [&](const Product &product, const std::string &label, bool expected) {
            auto target = product.targets[label];
            check(!target.is_null(), "target present: " + label);
            std::string reason;
            auto matched = reader.root(job, text(target["source_entry"]), target, product, view, reason);
            check(matched == expected, label + (expected ? " rejected: " : " incorrectly accepted: ") + reason);
            check(matched || !reason.empty(), "refusal has reason");
            std::cout << label << ": " << (matched ? "matched" : reason) << '\n';
        };
        const std::string weight = "tpu_weight_read_pointer_in_range",
                          stable = "tpu_write_pointer_moves_only_on_write";
        for (auto &label : {weight, std::string("tpu_input_read_pointer_in_range"),
                            std::string("tpu_buffer_write_paths_disjoint"), stable})
            test(original, label, true);
        size_t typedRuns = 0, hits = 0;
        for (auto &r : items(reader.reads)) if (text(r["stage"]) == "typed-root-readback") {
            if (r["cache_hit"].is_true()) ++hits; else ++typedRuns;
        }
        check(typedRuns == 1 && hits == 3, "one batched typed read plus three cache hits");
        auto raw = files.read(original.path);
        // The real Coral generator names its root wrapper RvvCore_spec while
        // the authored wrapper is rvvcore_spec. Exercise that wrapper-only
        // rename on the retained small Tiny design, with unchanged circuitry.
        auto renamedPath = work / "renamed-wrapper.sv";
        std::ofstream(renamedPath) << replaceOne(raw, "module tpu_spec(", "module renamed_tpu_spec(");
        Product renamed(renamedPath, files);
        auto renamedJob = job;
        put(renamedJob.make_object()["target"], "top", str("renamed_tpu_spec"));
        for (const auto &label : {weight, stable}) {
            std::string why;
            const bool ok = reader.root(renamedJob, text(renamed.targets[label]["source_entry"]),
                                        renamed.targets[label], renamed, view, why);
            check(ok, "wrapper-only rename: " + why);
        }
        size_t mutation = 0;
        auto change = [&](const std::string &label, const std::string &from, const std::string &to) {
            auto content = raw;
            bool edited = false;
            for (const auto &range : original.propertyRanges) if (range.label == label) {
                auto body = replaceOne(content.substr(range.begin, range.end - range.begin), from, to);
                content.replace(range.begin, range.end - range.begin, body);
                edited = true;
            }
            check(edited, "negative-control property span present");
            auto path = work / ("changed-" + std::to_string(mutation++) + ".sv");
            std::ofstream(path) << content;
            Product changed(path, files);
            test(changed, label, false);
        };
        change(weight, "< 128", "< 129");
        change(weight, "< 128", "=== 128");
        change(weight, "u_dut.ub_inst.rd_weight_ptr", "u_dut.ub_inst.rd_input_ptr");
        change(weight, "u_dut.ub_inst.rd_weight_ptr", "u_dut.ub_inst.rd_weight_ptr[14:0]");
        change(weight, "u_dut.ub_inst.rd_weight_ptr", "$signed(u_dut.ub_inst.rd_weight_ptr)");
        change(weight, "disable iff (rst)", "disable iff (!rst)");
        change(weight, "posedge clk", "negedge clk");
        change(stable, "$past(u_dut.ub_inst.wr_ptr, 1)", "$past(u_dut.ub_inst.wr_ptr, 2)");
        change(stable, "always [1:1]", "always [2:2]");
        auto badPorts = replaceOne(raw, ".ub_rd_addr_in(ub_rd_addr_in)", ".ub_rd_addr_in(ub_rd_row_size)");
        auto portPath = work / "changed-port.sv";
        std::ofstream(portPath) << badPorts;
        Product changedPort(portPath, files);
        test(changedPort, weight, false);
        save(work / "reads.json", reader.reads);
        std::cout << checks << " saved-input root readback checks passed\n";
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
