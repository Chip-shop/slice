#include "TaskReport.h"
#include "TaskIO.h"
#include "TaskProcess.h"
#include <iostream>

namespace veval::fast_refute::task {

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

int publishResult(const fs::path& out) {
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

} // namespace veval::fast_refute::task
