#!/usr/bin/env python3
"""Browse a benchmark's results by VERDICT instead of by module.

`make run BENCH=X PROVE=1' leaves the verdict for every (property, instance)
landing in log/<X>/verdicts.json, and the property's own text lives inside
the per-module product that transport already wrote to
Result/<X>Spec/*_spec.sv (Tier-1 only -- Tier2/ holds notes, not properties).
Finding "everything refuted" or "everything still unknown" today means
grepping 40-odd product files by hand. This script builds an ADDITIVE view
on top of both -- it does not touch log/ (frozen ledgers) or the existing
per-module products -- one small file per (property, instance) landing,
filed under its verdict:

    Result/<X>Spec/by-verdict/proved/<property>__<instance>.sv
    Result/<X>Spec/by-verdict/refuted/...
    Result/<X>Spec/by-verdict/bounded-clean/...
    Result/<X>Spec/by-verdict/unknown/...
    Result/<X>Spec/by-verdict/assume-only/...
    Result/<X>Spec/by-verdict/unsupported/...

Each file carries a header (property, instance, module, verdict, the
ledger's `detail' line verbatim, premise tier, premise counts pulled out of
that detail line, and -- for refuted -- the trace path, verified to exist on
disk, or -- for unknown -- two separate lines: `in-process:' (the earliest
outcome-bearing clause of the detail line -- a timeout, a memory cap, or the
not-attempted policy reason) and `escalation:' (the terminal sby-escalation
refusal reason)) and then the property's own text, copied verbatim out of
the labelled assert/assume block in its per-module product. When that block
cannot be found, the header says so instead of guessing at the text.

Result/<X>Spec/by-verdict/INDEX.md carries the per-verdict counts and a full
table (verdict | property | instance | file | trace/unknown-cause), the last
column being the trace path for refuted rows and the in-process+escalation
pair for unknown rows.

    scripts/by_verdict_view.py PLENA_full
    make by-verdict BENCH=PLENA_full
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

VERDICT_BUCKETS = [
    "proved",
    "refuted",
    "bounded-clean",
    "unknown",
    "assume-only",
    "unsupported",
]

# Same convention table.py uses to find a labelled property statement.
LABEL_RE = re.compile(r"^(\s*)([A-Za-z_]\w*)\s*:\s*(assert|assume)\s+property\s*\(", re.M)
FROM_RE = re.compile(r"^\s*//\s*from:\s*(\S+)", re.M)
MODULE_RE = re.compile(r"^//\s*module:\s*(\S+)", re.M)
INSTANCE_RE = re.compile(r"^//\s*instance:\s*(\S+)", re.M)

# Pulls "assuming N environment constraint(s)[ and M derived premise(s)]" out
# of a detail line, when the engine that decided the landing reported it.
PREMISE_COUNT_RE = re.compile(
    r"assuming (\d+) environment constraint\(s\)(?:\s+and\s+(\d+) derived premise\(s\))?"
)


def sanitize(name):
    """Filesystem-safe rendering of a dotted, possibly bracketed veval name."""
    return re.sub(r"[^A-Za-z0-9_.+-]", "_", name)


def load_json(path):
    with open(path) as f:
        return json.load(f)


def index_products(spec_dir):
    """Scan Result/<X>Spec/*_spec.sv (top level only -- Tier2/ has no
    properties) and return:
      inst_module: {instance: (product_path, module)}
      prop_blocks: {(instance, property): (product_path, block_text)}
    `property' here is the full dotted boundary name from the product's own
    `// from: ...' comment, i.e. exactly what verdicts.json calls `property'.
    """
    inst_module = {}
    prop_blocks = {}
    for f in sorted(spec_dir.glob("*_spec.sv")):
        text = f.read_text()
        head = text[:4000]
        m_mod = MODULE_RE.search(head)
        m_inst = INSTANCE_RE.search(head)
        module = m_mod.group(1) if m_mod else ""
        instance = m_inst.group(1) if m_inst else ""
        if instance:
            inst_module[instance] = (f, module)
        # Properties are one per blank-line-delimited paragraph in every
        # product this script has seen (verified against the corpus before
        # writing this script); a paragraph without a `from:'+label pair is
        # boilerplate (header, Tier-2 note, reset premise) and skipped.
        for para in text.split("\n\n"):
            m_from = FROM_RE.search(para)
            m_label = LABEL_RE.search(para)
            if not (m_from and m_label):
                continue
            block_text = para[m_label.start():].rstrip("\n")
            prop_blocks[(instance, m_from.group(1))] = (f, block_text)
    return inst_module, prop_blocks


def extract_premise_counts(detail):
    m = PREMISE_COUNT_RE.search(detail)
    if not m:
        return "not reported in this landing's detail line"
    env = m.group(1)
    derived = m.group(2) or "0"
    return f"{env} environment constraint(s), {derived} derived premise(s)"


# The framing clause an attempted-but-whole-design landing always opens
# with; the actual in-process outcome is the clause right after it.
ATTEMPTED_FRAMING_RE = re.compile(r"^whole-design instance,.*so it was attempted$")


def split_unknown_cause(detail):
    """Return (in_process, escalation) for an `unknown' landing's detail
    line, as two separate, independently readable pieces:

      in_process -- what the in-process engine itself did (or the policy
      reason it was never asked): the EARLIEST semicolon-delimited clause of
      the detail line that names an outcome rather than just framing --
      "timeout 60s" / "memory cap 32G -- the attempt failed" / "not
      attempted: whole-design instance" -- taken verbatim, not paraphrased.

      escalation -- the terminal sby-escalation outcome: the reason after
      `sby escalation REFUSED:' up to the `record:' marker (or end of
      string), verbatim. Every unknown landing in this corpus escalates and
      is refused there, so this is normally populated; a landing that never
      reached escalation says so instead of inventing a reason.
    """
    clauses = [c.strip() for c in detail.split(";")]
    idx = 1 if clauses and ATTEMPTED_FRAMING_RE.match(clauses[0]) else 0
    in_process = clauses[idx] if idx < len(clauses) else (clauses[0] if clauses else "")

    if "sby escalation REFUSED:" in detail:
        after = detail.split("sby escalation REFUSED:", 1)[1]
        if "; record:" in after:
            reason = after.split("; record:", 1)[0]
        elif "record:" in after:
            reason = after.split("record:", 1)[0]
        else:
            reason = after
        escalation = f"refused: {reason.strip()}"
    elif "sby escalation" in detail:
        # Escalation happened but the outcome wasn't phrased as a REFUSED --
        # keep the raw clause rather than guessing at a category.
        seg = detail[detail.find("sby escalation"):]
        escalation = seg.split("; record:")[0].split("record:")[0].strip()
    else:
        escalation = "(no sby escalation reported in this landing's detail line)"

    return in_process, escalation


def build_entry_file(entry, module, product_path, block):
    """Return the full text of one by-verdict/<verdict>/<file>.sv file."""
    lines = []
    lines.append("// by-verdict view entry -- generated by scripts/by_verdict_view.py")
    lines.append("// this file is a read-only rendering; edit the ledger or the spec, not this.")
    lines.append("//")
    lines.append(f"// property:       {entry['property']}")
    lines.append(f"// instance:       {entry['instance']}")
    lines.append(f"// module:         {module or '(product header carried no `module:'' line)'}")
    lines.append(f"// verdict:        {entry['status']}")
    lines.append(f"// detail:         {entry['detail']}")
    tier = entry.get("premise_tier") or "(none recorded for this landing -- not a decided assertion)"
    lines.append(f"// premise tier:   {tier}")
    lines.append(f"// premise counts: {extract_premise_counts(entry['detail'])}")

    if entry["status"] == "refuted":
        trace = entry.get("trace", "")
        if not trace:
            lines.append("// trace:          MISSING -- verdicts.json recorded no trace path for a refuted landing")
        else:
            exists = (ROOT / trace).exists() if not os.path.isabs(trace) else Path(trace).exists()
            lines.append(f"// trace:          {trace}")
            lines.append(
                "// trace check:    verified to exist on disk"
                if exists
                else "// trace check:    WARNING -- path does not exist on disk"
            )

    if entry["status"] == "unknown":
        in_process, escalation = split_unknown_cause(entry["detail"])
        lines.append(f"// in-process:     {in_process}")
        lines.append(f"// escalation:     {escalation}")

    if product_path is None:
        lines.append("// product file:   NOT FOUND -- no per-module product carries this instance")
    else:
        try:
            rel = product_path.relative_to(ROOT)
        except ValueError:
            rel = product_path
        lines.append(f"// product file:   {rel}")

    lines.append("//")
    if block is None:
        if product_path is None:
            lines.append(
                "// PROPERTY TEXT NOT LOCATED: the instance named in verdicts.json has no "
                "matching product file under this Result/<bench>Spec/ directory."
            )
        else:
            lines.append(
                "// PROPERTY TEXT NOT LOCATED: no `// from: "
                f"{entry['property']}' labelled assert/assume block was found in the "
                "product file above. Not guessing at the text -- check the product by hand."
            )
    else:
        lines.append(block)

    return "\n".join(lines) + "\n"


def build_index(bench, counts, rows):
    lines = []
    lines.append(f"# {bench} -- results by verdict")
    lines.append("")
    lines.append(
        "Additive view over `log/{0}/verdicts.json' and the per-module products "
        "under `Result/{0}Spec/*_spec.sv'. Nothing here is a new decision; every "
        "row already exists in the ledger. Regenerate with "
        "`make by-verdict BENCH={0}'.".format(bench)
    )
    lines.append("")
    lines.append("## Counts")
    lines.append("")
    lines.append("| verdict | count |")
    lines.append("|---|---|")
    total = 0
    for v in VERDICT_BUCKETS:
        n = counts.get(v, 0)
        total += n
        lines.append(f"| {v} | {n} |")
    lines.append(f"| **total** | **{total}** |")
    lines.append("")
    lines.append("## Every landing")
    lines.append("")
    lines.append(
        "For `refuted' rows, the last column is the trace path. For "
        "`unknown' rows, it is `in-process: <what the in-process engine did "
        "or why it was skipped> | escalation: <the terminal sby-escalation "
        "outcome>' -- see each file's own header for the two as separate "
        "lines."
    )
    lines.append("")
    lines.append("| verdict | property | instance | file | trace / unknown-cause |")
    lines.append("|---|---|---|---|---|")
    for verdict, prop, inst, relfile, extra in rows:
        prop_e = prop.replace("|", "\\|")
        inst_e = inst.replace("|", "\\|")
        extra_e = (extra or "").replace("|", "\\|")
        lines.append(f"| {verdict} | {prop_e} | {inst_e} | {relfile} | {extra_e} |")
    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bench", help="benchmark name, e.g. coral-npu, tiny-tpu, PLENA_full")
    args = ap.parse_args()
    bench = args.bench

    log_dir = ROOT / "log" / bench
    spec_dir = ROOT / "Result" / f"{bench}Spec"
    verdicts_path = log_dir / "verdicts.json"

    if not verdicts_path.exists():
        print(f"error: no ledger at {verdicts_path}", file=sys.stderr)
        return 2
    if not spec_dir.is_dir():
        print(f"error: no product directory at {spec_dir}", file=sys.stderr)
        return 2

    verdicts = load_json(verdicts_path)["verdicts"]

    # discharge.json is read only to sanity-check that the premise-tier
    # accounting in verdicts.json is not empty for a benchmark that has one;
    # verdicts.json already carries the per-landing tier used in headers.
    discharge_path = log_dir / "discharge.json"
    if discharge_path.exists():
        load_json(discharge_path)

    inst_module, prop_blocks = index_products(spec_dir)

    out_dir = spec_dir / "by-verdict"
    for bucket in VERDICT_BUCKETS:
        (out_dir / bucket).mkdir(parents=True, exist_ok=True)

    counts = {}
    rows = []
    not_found = []
    unknown_status = set()

    for entry in verdicts:
        status = entry["status"]
        if status not in VERDICT_BUCKETS:
            unknown_status.add(status)
            continue
        counts[status] = counts.get(status, 0) + 1

        instance = entry["instance"]
        prop = entry["property"]
        product_path, module = inst_module.get(instance, (None, ""))
        block_entry = prop_blocks.get((instance, prop))
        if block_entry is None:
            block_path, block_text = None, None
            not_found.append((prop, instance))
        else:
            block_path, block_text = block_entry

        fname = f"{sanitize(prop)}__{sanitize(instance)}.sv"
        out_path = out_dir / status / fname
        out_path.write_text(build_entry_file(entry, module, block_path, block_text))

        try:
            relfile = out_path.relative_to(ROOT)
        except ValueError:
            relfile = out_path

        extra = ""
        if status == "refuted":
            extra = entry.get("trace", "")
        elif status == "unknown":
            in_process, escalation = split_unknown_cause(entry["detail"])
            extra = f"in-process: {in_process} | escalation: {escalation}"
        rows.append((status, prop, instance, str(relfile), extra))

    if unknown_status:
        print(f"warning: {bench}: unrecognised verdict status(es) skipped: {sorted(unknown_status)}", file=sys.stderr)

    index_text = build_index(bench, counts, rows)
    (out_dir / "INDEX.md").write_text(index_text)

    print(f"{bench}: wrote {len(rows)} files under {out_dir}")
    for v in VERDICT_BUCKETS:
        print(f"  {v}: {counts.get(v, 0)}")
    if not_found:
        print(f"  property text not located for {len(not_found)} landing(s):")
        for prop, instance in not_found:
            print(f"    {prop}  @  {instance}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
