// Same-producer metadata projection checks, not new hardware contracts.
// Private helpers are included without adding a production importer API.
#include "../../src/symbolic/BitFieldLowering.cpp"
#include <iostream>
#include <unistd.h>

namespace {
using namespace veval::symbolic;
int failures = 0;
void check(bool ok, const std::string& name) {
    std::cout << (ok ? "ok  " : "FAIL ") << name << '\n';
    failures += !ok;
}
std::string read(const std::filesystem::path& p) {
    std::ifstream in(p);
    return std::string((std::istreambuf_iterator<char>(in)), {});
}
bool refuses(const Record& record, const std::filesystem::path& products,
             const std::filesystem::path& log, const std::string& message) {
    try { writeFieldProductManifest({record}, products, log); }
    catch (const std::runtime_error& error) {
        return std::string(error.what()).find(message) != std::string::npos;
    }
    return false;
}
}
int main(int argc, char** argv) {
    using namespace veval::symbolic;
    if (argc == 6 && std::string(argv[1]) == "--saved-field") {
        // Test-only replay: Python independently parsed the unchanged full
        // saved field. CBMC parses ONLY the extracted small metadata file.
        std::ifstream input(argv[3]);
        null_message_handlert messages;
        jsont meta;
        if (parse_json(input, "small projection", messages, meta)) return 2;
        Record record;
        record.schema = "consflow-symeval/3"; record.status = "full";
        record.id = meta["record_id"].value;
        record.instance = meta["instance"].value;
        record.sourceProperty = meta["source_entry"].value;
        record.targetLabel = meta["label"].value;
        record.targetRole = meta["role"].value;
        record.targetClock = meta["clock"].value;
        record.targetText = meta["body"].value;
        record.fieldEvidence = read(argv[2]);
        record.productProjection = productProjection(to_json_object(meta["projection"]), record.fieldEvidence);
        writeFieldProductManifest({record}, argv[4], argv[5]);
        return 0;
    }
    if (argc != 1) return 2;
    auto root = std::filesystem::temp_directory_path() /
                ("veval-field-products-" + std::to_string(getpid()));
    auto products = root / "products", log = root / "log";
    std::filesystem::create_directories(products);
    std::filesystem::create_directories(log);
    std::ofstream(log / "effective_config.json") << "{}\n";
    json_objectt field;
    field["target_parameters"] = json_arrayt{};
    field["target_interface"] = json_arrayt{};
    field["frontend_identity_sha256"] = json_stringt(std::string(64, 'a'));
    field["preserved_evidence"] = json_stringt("payload stays in full record");
    Record record;
    record.schema = "consflow-symeval/3"; record.status = "full";
    record.id = "projection-test"; record.instance = "top.u";
    record.sourceProperty = "top.p"; record.targetLabel = "derived";
    record.targetRole = "assume"; record.targetClock = "clk";
    record.targetText = "a == b";
    record.fieldEvidence = json(field);
    record.productProjection = productProjection(field, record.fieldEvidence);
    auto content = "// instance: top.u\n  derived: assume property (@(posedge clk)\n      a == b);\n";
    auto product = products / "unit.sv";
    std::ofstream(product) << content;
    writeFieldProductManifest({record}, products, log);
    std::ifstream saved(log / "symeval-products.json");
    null_message_handlert messages;
    jsont manifest;
    bool parsed = !parse_json(saved, "manifest", messages, manifest);
    const auto& target = *to_json_array(manifest["targets"]).begin();
    check(parsed && target["target_parameters"] == field["target_parameters"] &&
          target["target_interface"] == field["target_interface"] &&
          target["frontend_identity_sha256"] == field["frontend_identity_sha256"],
          "manifest retains exact three finalized producer values");
    // The old small-field CBMC reparse remains an independent old-path oracle.
    jsont old; std::istringstream oldInput(record.fieldEvidence);
    check(!parse_json(oldInput, "old field", messages, old) &&
          old["target_parameters"] == target["target_parameters"] &&
          old["target_interface"] == target["target_interface"] &&
          old["frontend_identity_sha256"] == target["frontend_identity_sha256"],
          "small original CBMC path and new producer projection agree");
    auto bad = record;
    bad.fieldEvidence += " ";
    check(refuses(bad, products, log, "stale"), "changed full field bytes refuse stale projection");
    bad = record; bad.productProjection.reset();
    check(refuses(bad, products, log, "missing"), "absent producer projection refuses");
    json_objectt incomplete;
    incomplete["target_parameters"] = field["target_parameters"];
    incomplete["frontend_identity_sha256"] = field["frontend_identity_sha256"];
    bad = record; bad.productProjection = productProjection(incomplete, bad.fieldEvidence);
    check(refuses(bad, products, log, "types"), "missing projected member refuses even with current hashes");
    auto typed = field; typed["target_parameters"] = json_stringt("wrong");
    bad = record; bad.productProjection = productProjection(typed, bad.fieldEvidence);
    check(refuses(bad, products, log, "types"), "wrong projected member type refuses");
    bad = record;
    to_json_object(bad.productProjection->values)["frontend_identity_sha256"] = json_stringt(std::string(64, 'b'));
    check(refuses(bad, products, log, "stale"), "altered projection refuses unchanged full-field binding");
    bad = record; bad.targetText = "a != b";
    check(refuses(bad, products, log, "sentence"), "actual sentence remains checked");
    bad = record; bad.targetRole = "assert";
    check(refuses(bad, products, log, "sentence"), "actual premise role remains checked");
    bad = record; bad.targetClock = "wrong_clk";
    check(refuses(bad, products, log, "sentence"), "actual sampling clock remains checked");
    bad = record; bad.instance = "top.other";
    check(refuses(bad, products, log, "absent"), "wrong actual instance still refuses");
    // Mechanism controls for actual writer receipts; real receipt production
    // is additionally exercised by the public full/isolation tool fixture.
    std::ofstream(log / "effective_config.json")
        << "{\"effective\":{\"environment_profile\":\"isolation\"}}\n";
    const auto omittedContent = "// instance: top.u\n"
        "  // omitted environment assumption from: derived\n";
    std::ofstream(product) << omittedContent;
    veval::lowering::FieldProductOmission receipt{
        record.id, record.instance, record.targetLabel, record.sourceProperty,
        product.string(), "isolation"};
    writeFieldProductManifest({record}, products, log, {receipt});
    std::ifstream omittedFile(log / "symeval-products.json");
    jsont omittedManifest;
    check(!parse_json(omittedFile, "omitted manifest", messages, omittedManifest) &&
          to_json_array(omittedManifest["targets"]).empty() &&
          to_json_array(omittedManifest["omitted_targets"]).size() == 1 &&
          (*to_json_array(omittedManifest["omitted_targets"]).begin())["record_id"].value == record.id,
          "omission binds original full record without creating compiled target");
    auto omissionRefuses = [&](Record candidate,
                               std::vector<veval::lowering::FieldProductOmission> receipts,
                               const std::string& reason) {
        try { writeFieldProductManifest({candidate}, products, log, receipts); }
        catch (const std::runtime_error& error) {
            return std::string(error.what()).find(reason) != std::string::npos;
        }
        return false;
    };
    check(omissionRefuses(record, {}, "sentence"),
          "missing sentence never infers omission without actual writer receipt");
    bad = record; bad.targetRole = "assert";
    check(omissionRefuses(bad, {receipt}, "role"), "assert cannot be profile omitted");
    auto wrongReceipt = receipt; wrongReceipt.property = "other";
    check(omissionRefuses(record, {wrongReceipt}, "identity"), "wrong omission property refuses");
    wrongReceipt = receipt; wrongReceipt.sourceProperty = "top.other";
    check(omissionRefuses(record, {wrongReceipt}, "identity"), "wrong omission original source refuses");
    check(omissionRefuses(record, {receipt, receipt}, "ambiguous"), "duplicate omission refuses");
    std::ofstream(log / "effective_config.json")
        << "{\"effective\":{\"environment_profile\":\"full\"}}\n";
    check(omissionRefuses(record, {receipt}, "identity"), "effective full profile rejects omission");
    std::ofstream(log / "effective_config.json")
        << "{\"effective\":{\"environment_profile\":\"isolation\"}}\n";
    std::ofstream(product) << omittedContent << "derived: assume property (@(posedge clk) a == b);\n";
    check(omissionRefuses(record, {receipt}, "actual product"), "compiled entry contradicts omission");
    std::ofstream(product) << "// instance: top.u\n";
    check(omissionRefuses(record, {receipt}, "actual product"), "missing actual writer marker refuses");
    std::filesystem::remove_all(root);
    std::cout << (failures ? "FAIL" : "PASS") << " -- " << failures << " failure(s)\n";
    return failures ? 1 : 0;
}
