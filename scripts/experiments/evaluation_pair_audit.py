#!/usr/bin/env python3
"""Evidence-only paired Job audit. Does not qualify or solve either property."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import consflow_product as product
import consflow_lift as lift
import consflow_contract as contract


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked_job(path):
    job = json.loads(Path(path).read_text())
    errors = contract.validate_job(job)
    if errors:
        raise ValueError("Public Job validator refused: " + json.dumps(errors))
    if contract.job_id(job) != job["job_id"]:
        raise ValueError("Job content identity changed")
    products = [row for row in job["inputs"] if row["role"] == "product"]
    if len(products) != 1:
        raise ValueError("Job must identify one actual product")
    for row in job["inputs"]:
        if digest(row["path"]) != row["sha256"]:
            raise ValueError("Job input bytes changed: " + row["path"])
    actual = product.manifest(products[0]["path"])
    errors = product.verify(job, actual)
    if errors:
        raise ValueError("Public product verification refused: " + json.dumps(errors))
    config = job.get("provenance", {}).get("effective_config")
    if not config or digest(config["path"]) != config["sha256"]:
        raise ValueError("Missing or changed effective configuration")
    effective = json.loads(Path(config["path"]).read_text())
    check_frontend(job["frontend"], effective["frontend"])
    if effective.get("binary", {}).get("sha256") != job.get("provenance", {}).get("veval_binary_sha256"):
        raise ValueError("Job/effective native identity differs")
    toml = effective.get("config")
    if not toml or digest(toml["path"]) != toml["sha256"]:
        raise ValueError("Missing or changed transport TOML")
    return job, actual, effective


def check_frontend(backend, effective):
    defines = dict((item.split('=', 1) + [''])[:2] if '=' not in item else item.split('=', 1)
                   for item in effective.get("defines", []))
    comparable = {"include_order": effective.get("include_paths", []),
                  "defines": defines, "systemverilog": effective.get("system_verilog", True)}
    if backend != comparable:
        raise ValueError("Actual backend Job frontend differs from effective frontend")


def checked_placement(path, expected_sha256, job):
    if digest(path) != expected_sha256:
        raise ValueError("Frozen placement provenance bytes changed")
    row = json.loads(Path(path).read_text())
    if row.get("kind") not in ("native", "field"):
        raise ValueError("Placement must explicitly classify native or field")
    target = job["target"]
    if any(row.get(k) != target[k] for k in ("instance", "label")) or row.get("printed_source_entry") != target["source_entry"]:
        raise ValueError("Frozen placement differs from selected target")
    evidence = row.get("route_evidence") or {}
    if not evidence.get("complete_source_restatement"):
        raise ValueError("Frozen placement does not certify a complete source restatement")
    if row["kind"] == "field":
        if not evidence.get("validated_full_field"):
            raise ValueError("Frozen field placement lacks preselected field provenance")
    elif row.get("original_source_entry") != target["source_entry"] or not evidence.get("native_full_routes") or evidence.get("validated_full_field"):
        raise ValueError("Frozen native classification lacks native route/source identity")
    return row


def audit(local_path, empty_path, local_log, empty_log, placement_path, placement_sha256):
    local, lm, lc = checked_job(local_path)
    empty, em, ec = checked_job(empty_path)
    placement = checked_placement(placement_path, placement_sha256, local)
    checks = {}
    # Full target identity includes source/instance/type boundary/actual sentence.
    for key in ("target", "setup", "frontend", "engine"):
        checks[key + "_equal"] = local[key] == empty[key]
    other_inputs = lambda j: [r for r in j["inputs"] if r["role"] != "product"]
    checks["design_include_harness_inputs_equal"] = other_inputs(local) == other_inputs(empty)
    fixed = lambda j: [p for p in j["premises"] if p["kind"] != "transported-assume"]
    am = lambda j: [p for p in j["premises"] if p["kind"] == "transported-assume"]
    checks["all_nontransported_premises_equal"] = fixed(local) == fixed(empty)
    checks["empty_compiles_no_transported_assume"] = not am(empty)
    # The product verifier already checks the complete compiled assumption set,
    # including assumptions absent from the target's named-premises comment.
    checks["product_boundary_equal"] = all(lm[k] == em[k] for k in ("instance", "module", "top", "reset", "derived_premises"))
    checks["native_identity_equal"] = lc["binary"]["sha256"] == ec["binary"]["sha256"]
    checks["original_frontend_content_equal"] = lc["frontend"] == ec["frontend"]
    checks["registered_environment_profiles"] = (lc["effective"].get("environment_profile") == "full" and ec["effective"].get("environment_profile") == "isolation")
    settings = lambda c: {k: v for k, v in c["effective"].items() if k != "environment_profile"}
    checks["other_effective_settings_equal"] = settings(lc) == settings(ec) and lc["engine"] == ec["engine"]
    # Configuration bytes can differ only at the registered profile value.
    import re
    full_toml = Path(lc["config"]["path"]).read_bytes()
    empty_toml = Path(ec["config"]["path"]).read_bytes()
    pattern = rb'(?m)^(environment_profile\s*=\s*)"full"(\s*(?:#.*)?)$'
    expected_empty, replacements = re.subn(pattern, rb'\1"isolation"\2', full_toml)
    checks["toml_only_registered_profile_changes"] = replacements == 1 and empty_toml == expected_empty

    def target_records(log, job, actual):
        # This is the unchanged public /3 reader, not private certification.
        if Path(job["provenance"]["effective_config"]["path"]).resolve() != (Path(log) / "effective_config.json").resolve():
            raise ValueError("Pair log differs from this Job's effective configuration")
        rows = lift.symeval_records(str(log))
        t = job["target"]
        matches = []
        for row in rows:
            if not (row.get("schema") == "consflow-symeval/3" and row.get("status") == "full" and row.get("instance") == t["instance"] and row.get("field", {}).get("derived_entry") == t["source_entry"] and row.get("source_property") == placement["original_source_entry"]):
                continue
            validation = row.get("_field_validation") or {}
            emitted = validation.get("product") or {}
            if validation.get("checked") and emitted.get("label") == t["label"] and emitted.get("role") == "assert" and emitted.get("body") == t["sentence"] and emitted.get("clock") == job["setup"]["clock"] and emitted.get("edge") == job["setup"]["clock_edge"] and emitted.get("product_sha256") == actual["sha256"] and Path(emitted.get("product_file", "")).resolve() == Path(actual["path"]).resolve():
                matches.append(row)
        return matches

    lr, er = target_records(local_log, local, lm), target_records(empty_log, empty, em)
    fields = ("original_source_entry", "source_boundary", "source_role", "target_role", "source_sva_sha256", "source_readset", "source_typed_sha256", "target_typed_sha256", "target_interface", "target_parameters", "conditions", "relation_sha256", "temporal_skeleton", "printed_body")
    field_details = []
    if placement["kind"] == "field":
        checks["unique_same_field_target_in_both_runs"] = len(lr) == len(er) == 1
        if len(lr) == len(er) == 1:
            checks["field_type_scope_target_equal"] = all(lr[0]["field"].get(k) == er[0]["field"].get(k) for k in fields)
            field_details = [{"local_record_id": lr[0]["id"], "empty_record_id": er[0]["id"], "compared_fields": list(fields)}]
    else:
        checks["native_has_no_field_substitution"] = not lr and not er
    return {"scope": "pair comparability only; source proof eligibility remains public fold",
            "passed": all(checks.values()), "checks": checks,
            "local_job": str(Path(local_path).resolve()), "local_job_sha256": digest(local_path),
            "empty_job": str(Path(empty_path).resolve()), "empty_job_sha256": digest(empty_path),
            "local_target": local["target"], "setup": local["setup"],
            "local_fixed_premises": fixed(local), "empty_fixed_premises": fixed(empty),
            "local_Am": am(local), "empty_Am": am(empty),
            "local_product": {"path": lm["path"], "sha256": lm["sha256"], "compiled_assumes": lm["compiled_assumes"], "assumes": lm["assumes"]},
            "empty_product": {"path": em["path"], "sha256": em["sha256"], "compiled_assumes": em["compiled_assumes"], "assumes": em["assumes"]},
            "local_effective_config": lc, "empty_effective_config": ec,
            "field_target_pairs": field_details,
            "frozen_placement": placement, "frozen_placement_sha256": placement_sha256,
            "derived_identity_rule": "TOML/config/product/records references may differ; each is verified against its own actual bytes. No source/target type or premise-content differences are ignored.",
            "Am_already_empty": not am(local)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime-root", required=True)
    p.add_argument("--local-job", required=True)
    p.add_argument("--empty-job", required=True)
    p.add_argument("--local-log", required=True)
    p.add_argument("--empty-log", required=True)
    p.add_argument("--placement-provenance", required=True)
    p.add_argument("--placement-sha256", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if Path(a.runtime_root).resolve() != ROOT:
        p.error("runtime-root must match executing checkout")
    out = Path(a.out)
    if out.exists():
        p.error("refusing to overwrite an existing evidence record")
    try:
        result = audit(a.local_job, a.empty_job, a.local_log, a.empty_log, a.placement_provenance, a.placement_sha256)
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        result = {"passed": False, "reason": str(exc), "scope": "pair preparation refusal; no solver verdict"}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
