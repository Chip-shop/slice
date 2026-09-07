#!/usr/bin/env python3
"""Write a product variant that carries a proved guarantee -- SPEC-lift D3.

THE ORIGINAL FILE IS NEVER TOUCHED.  A variant is a new file: the product
byte for byte, with one `assume property' inserted INSIDE the target module,
before its `endmodule'.  Appending to the end of the file would put the
assume after `endmodule', where it is not a premise of anything -- the
products this repository generates end with `endmodule' (review L4).

THE COMMENT IS MACHINE-READABLE.  The block above the inserted assume carries
the same fields every other product entry carries, plus a `guarantee:' line
holding the record's content digest.  That is what lets the reader, the
generator and the product check bind the premise in the Job to the sentence
actually compiled; a comment somebody would have to read binds nothing.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import consflow_contract as contract

MODULE_HEAD = re.compile(r"^\s*module\s+(\w+)\s*\(")


def guarantee_id(record):
    """The record's content identity. It is what `evidence_ref' names."""
    body = {key: value for key, value in record.items()
            if key not in ("id", "ready_event", "used_by")}
    return "lift:" + contract.sha256_bytes(
        contract.canonical(dict(body, job_id="")))


def block(record, label):
    """The comment and the assume, in the product's own shape."""
    proof = record["support"][0] if record.get("support") else {}
    return "\n".join([
        "",
        "  // Tier-1 -- LIFTED GUARANTEE, proved at a child and carried here.",
        "  // from: %s" % record["from"]["entry"],
        "  // route: lifted(%s, %s -> %s)"
        % (record["mapping"]["kind"], record["from"]["instance"],
           record["to"]["instance"]),
        "  // arrival: full",
        "  // guarantee: %s" % record["id"],
        "  // proof: proved (%s; attempt %s)"
        % (proof.get("method"), proof.get("attempt")),
        "  %s: assume property (@(%s %s)" % (label, record["to"]["clock_edge"],
                                             record["to"]["clock"]),
        "      %s);" % record["to"]["sentence"],
    ]) + "\n"


def write(product, record, label, out_path):
    """The variant, and the module it was inserted into.

    Raises when the target module cannot be found: inserting into the wrong
    module, or after `endmodule', would produce a file that compiles and
    means something else.
    """
    with open(product) as handle:
        lines = handle.read().splitlines(True)

    # THE PRODUCT'S OWN WRAPPER, not the design module. The engine compiles
    # the product's top -- `chain_spec', whose ports carry the design
    # module's names -- and an assume inserted into anything else is either
    # a syntax error or a premise of the wrong thing.
    want = record["to"]["top"]
    module = None
    for index, line in enumerate(lines):
        match = MODULE_HEAD.match(line)
        if match:
            module = match.group(1)
        if line.strip() == "endmodule" and module == want:
            body = block(record, label)
            edited = lines[:index] + [body] + lines[index:]
            contract.atomic_write_bytes(out_path,
                                        "".join(edited).encode("utf-8"))
            return {"path": os.path.abspath(out_path), "module": module,
                    "inserted_before_line": index + 1,
                    "sha256": contract.sha256_file(out_path),
                    "original_sha256": contract.sha256_file(product)}
    raise SystemExit(
        "no `endmodule' for module %r in %s; the guarantee was not inserted"
        % (record["to"]["top"], product))
