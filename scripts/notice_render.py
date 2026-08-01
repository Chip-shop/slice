#!/usr/bin/env python3
"""Tell the module's owner that a rule above them concerns them.

When a root constraint cannot be carried into a module, the tool used to say
nothing. This renders the refusal instead: which rule, where its text is, what
of it reached this module, where the rest stopped, and why. The reader is the
person who will next work on that module, and the thing they need is not a
verdict -- it is a pointer to a specification they did not know applied to
them.

Three rules the output obeys, and each is load-bearing rather than stylistic.

**It must never be mistaken for a property.** The file is `.intent.md`, it
does not compile, the header says NON-CERTIFIED on the first line, and the
signal names are rendered inside a marker so that even a copy-pasted block
fails to elaborate rather than silently becoming an assumption. A notice that
can drift into a proof is a soundness hole with a friendly face.

**It must not claim more than the tool established.** A sequential witness
says a dependency was found and that no same-cycle certificate could be
issued. It does NOT say the values correspond a cycle later: a mux, stall,
flush or reset in between breaks that, and nothing here has looked for one.

**It must not be sent where it does not belong.** A pair with nothing mapped
and no witness gets no notice at all -- only a line in the rejection report.
The whole feature dies if it becomes noise.

  scripts/manifest.py out.json --run-id R > manifest.csv
  scripts/notice_render.py manifest.csv --spec-dir benchmark/plena_spec \\
      --inventory benchmark/plena_spec/constraints.tsv --out notices/
"""
import argparse
import collections
import csv
import glob
import os
import random
import re
import sys

DECLARED = re.compile(r"^\s+([a-z_0-9]+)\s*:\s*(assert|assume) property", re.M)


def spec_sources(spec_dir):
    """property name -> (file, line, the text as written)."""
    found = {}
    for path in sorted(glob.glob(os.path.join(spec_dir, "*.sv"))):
        with open(path, errors="replace") as handle:
            lines = handle.readlines()
        for index, line in enumerate(lines):
            match = DECLARED.match(line)
            if not match:
                continue
            # To the semicolon that ends the property, so a multi-line rule is
            # quoted whole. The reader is being sent to read it; half of it
            # would be worse than a pointer alone.
            text = []
            for following in lines[index:]:
                text.append(following.rstrip("\n"))
                if following.rstrip().endswith(");"):
                    break
            found[match.group(1)] = (path, index + 1, "\n".join(text))
    return found


def inventory(path):
    """provenance_id -> the five provenance fields."""
    rows = {}
    if not path or not os.path.exists(path):
        return rows
    with open(path) as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            rows[row["constraint_id"]] = row
    return rows


def render(row, source, provenance):
    path, line, text = source or ("(not found)", 0, "(specification text not "
                                                    "located)")
    indented = "\n".join("  " + l for l in text.split("\n"))

    codes = row["all_reason_codes"].split()
    mapped, total = (row["obs_map"].split("/") + ["?"])[:2]

    out = []
    out.append(f"# NON-CERTIFIED -- informational only.")
    out.append(f"#")
    out.append(f"# This file is not a specification and must never be assumed,")
    out.append(f"# asserted, or compiled. It records a rule stated above this")
    out.append(f"# module which the transport tool could not carry down.")
    out.append("")
    out.append(f"notice_id: N-{row['run_id']}-{row['manifest_row_hash'][7:19]}")
    out.append(f"root_constraint_id: {row['root_id']}")
    out.append(f"root_spec_location: {path}:{line}")
    out.append("quoted_root_text: |")
    out.append(indented)
    out.append("")
    if provenance:
        out.append("provenance:")
        for field in ("semantic_class", "semantic_domain", "evidence_origin",
                      "evidence_locator", "evidence_independence"):
            if provenance.get(field):
                out.append(f"  {field}: {provenance[field]}")
    out.append("review_status: unadjudicated")
    out.append("correction_history: []")
    out.append("")
    out.append("observation_map:")
    out.append(f"  mapped: {mapped} of {total} observation(s) reached this "
               f"module")
    if row["first_stop_edge"]:
        out.append(f"  stopped: ⟨notice⟩{row['first_stop_edge']}")
    out.append("")
    if row["primary_reason_code"]:
        out.append("first_stop:")
        out.append(f"  owner_instance: ⟨notice⟩{row['instance_path']}")
        out.append(f"  primary_reason_code: {row['primary_reason_code']}")
        if len(codes) > 1:
            out.append(f"  all_reason_codes: {' '.join(codes)}")
        if row["witness_kind"]:
            out.append(f"  witness_kind: {row['witness_kind']}")
    else:
        # Nothing was refused. This module hears about the rule because part
        # of it is ABOUT something here, and the rest of it is about signals
        # with no relationship to this module that the tool could find. Saying
        # "first stop: <code>" would invent a refusal that did not happen, so
        # the shape of the message changes rather than a code being made up.
        out.append("no_refusal:")
        out.append(f"  owner_instance: ⟨notice⟩{row['instance_path']}")
        out.append("  note: part of this rule is about signals in this "
                   "module; the")
        out.append("        rest names signals with no relationship to it "
                   "that this")
        out.append("        tool could establish. Nothing was refused.")
    out.append("")
    out.append(f"run_id: {row['run_id']}")
    out.append(f"manifest_row_hash: {row['manifest_row_hash']}")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest")
    parser.add_argument("--spec-dir", required=True)
    parser.add_argument("--inventory", default="")
    parser.add_argument("--out", required=True)
    # PD2-20260801-019 withdrew the ruling that no-refusal pairs may be
    # delivered; the policy is now the author's to make. Rendering them is
    # therefore OFF until he rules -- the manifest still counts them, so
    # nothing goes quiet, but nobody receives a notice whose form has not been
    # agreed. The flag exists so the ruling is one word to apply, not an edit.
    parser.add_argument("--render-no-refusal", action="store_true",
                        help="also render pairs that had nothing refused "
                             "(held pending the author's ruling)")
    parser.add_argument("--audit-sample", type=int, default=20,
                        help="how many notices to export for human review")
    parser.add_argument("--seed", type=int, default=20260801,
                        help="recorded, so the sample can be reproduced")
    args = parser.parse_args()

    sources = spec_sources(args.spec_dir)
    provenance = inventory(args.inventory)

    with open(args.manifest) as handle:
        noticed = [r for r in csv.DictReader(handle) if r["tier"] == "noticed"]

    held = [r for r in noticed if not r["primary_reason_code"]]
    rows = noticed if args.render_no_refusal else \
        [r for r in noticed if r["primary_reason_code"]]
    if held and not args.render_no_refusal:
        print(f"holding {len(held)} no-refusal notice(s): the delivery policy "
              f"for them is not settled (PD2-20260801-019)", file=sys.stderr)

    if not rows:
        print("no noticed pairs: nothing to render", file=sys.stderr)
        return 0

    os.makedirs(args.out, exist_ok=True)

    # One file per first-stop owner, per spec v3: delivery stops at the owner
    # of the edge where the carry failed, and does not fan out below it.
    by_owner = collections.defaultdict(list)
    for row in rows:
        by_owner[row["instance_path"]].append(row)

    written = 0
    for owner, group in sorted(by_owner.items()):
        safe = owner.replace(".", "_").replace("[", "_").replace("]", "_")
        target = os.path.join(args.out, f"{safe}.intent.md")
        with open(target, "w") as out:
            for index, row in enumerate(group):
                if index:
                    out.write("\n" + "-" * 70 + "\n\n")
                out.write(render(row, sources.get(row["root_id"]),
                                 provenance.get(row["root_id"])))
        written += 1

    print(f"{len(rows)} notice(s) across {written} module(s) -> {args.out}",
          file=sys.stderr)

    # A sample for humans to check against the RTL, drawn across reason codes
    # so a rare code is not invisible, and seeded so the draw is reproducible.
    by_code = collections.defaultdict(list)
    for row in rows:
        by_code[row["primary_reason_code"]].append(row)
    generator = random.Random(args.seed)
    sample = []
    for code in sorted(by_code):
        pool = by_code[code]
        share = max(1, round(args.audit_sample * len(pool) / len(rows)))
        sample.extend(generator.sample(pool, min(share, len(pool))))

    with open(os.path.join(args.out, "audit-sample.csv"), "w",
              newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(sample)
    print(f"audit sample: {len(sample)} row(s), seed {args.seed}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
