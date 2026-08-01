#!/usr/bin/env python3
"""What do the root constraints actually say?

A property count is not a specification. This produces the input-side table:
every root constraint classified by what it SAYS, before transport, before
any role is assigned to it and before any solver sees it.

The counting rule, and it is the whole point of the file:

    ONE ROOT CONSTRAINT IS ONE NAMED SEMANTIC RULE WITH ONE STABLE PROVENANCE
    ID, COUNTED BEFORE TRANSPORT.

So normalisation, conjunction splitting, monitor states and multiple module
landings cannot inflate it. `isa_matrix_alone' is one root constraint whether
it lands at three modules or thirty, and if it were split into two named
properties tomorrow it would become two -- because two rules would then have
been written.

Three things are deliberately NOT in this taxonomy, because they are not
properties of the input:

  assertion vs environmental constraint   a ROLE, assigned per module after
                                          transport, from signal direction
  full / partial / blocked                a TRANSPORT outcome
  proved / refuted / undecided            a VERDICT

Mixing any of them in would make the table describe what happened to a
constraint rather than what the constraint says.

The inventory lives in benchmark/PLENA/spec/constraints.tsv and is checked
against the specification sources on every run: a property with no class, or
a class entry with no property, is an error rather than a warning. That is
what keeps the classification exhaustive as the corpus changes.

  scripts/constraint_table.py                       # the table alone
  scripts/constraint_table.py transport1.txt ...    # with landings joined
"""
import argparse
import collections
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INVENTORY = os.path.join(ROOT, "benchmark/PLENA/spec/constraints.tsv")
SPECS = os.path.join(ROOT, "benchmark/PLENA/spec/*.sv")

DECLARED = re.compile(r"^\s+([a-z_0-9]+)\s*:\s*(assert|assume) property", re.M)
LANDED = re.compile(r"^(\S+)  ->  \S+ : (.*?)   \[(full|partial|blocked)")

# One sentence per class, and one representative that a reader can look up.
MEANING = {
    "encoding-legality":
        ("A field of a decoded instruction takes only a value the ISA "
         "enumerates.", "isa_m_op_defined"),
    "build-configuration-legality":
        ("A field takes only a value THIS build implements, which is narrower "
         "than the ISA enumeration.", "isa_v_ele_op_available"),
    "illegal-encoding-inertness":
        ("An encoding the decoder does not decode leaves the machine "
         "unchanged.", "isa_undecoded_is_invalid_type"),
    "operand-addressability":
        ("An index or address names a location the addressed resource "
         "actually has.", "isa_addr1_in_range"),
    "issue-exclusivity":
        ("One instruction engages at most one functional unit.",
         "isa_matrix_alone"),
    "field-dependency":
        ("A modifier field is meaningful only together with the operation it "
         "modifies.", "isa_update_v_needs_vector"),
    "execution-state-sequencing":
        ("A constraint on machine state across cycles: stall, break, drain, "
         "idle.", "isa_no_issue_after_break"),
    "reset-behaviour":
        ("What must hold while reset is asserted and on the cycles after it "
         "is released.", "rst_break"),
    "interface-handshake":
        ("A valid/ready protocol obligation on a bus crossing this boundary.",
         "hs_instr_a"),
    "payload-stability":
        ("A datum must not change while the qualifier that announces it is "
         "asserted.", "pay_instr_a"),
    "numeric-format":
        ("A datum is a well-formed number of the format the ISA declares for "
         "it.", "alu_a_finite"),
    "writeback-consistency":
        ("A result's address or qualifier agrees with the request that "
         "produced it.", "vm_addr_with_req"),
    "transaction-legality":
        ("A channel or transaction type is one this interface permits.",
         "no_c_instr"),
    "access-well-formedness":
        ("An access mode appears only together with the request that "
         "authorises it.", "msram_transpose_is_read"),
    "response-causality":
        ("A response is announced only after a request that could have "
         "produced it.", "fmt_out_needs_in"),
    "port-conflict-freedom":
        ("Two ports of one resource are not driven into the same location "
         "at once.", "vsram_no_same_address_write"),
}


def read_inventory():
    rows = {}
    with open(INVENTORY) as handle:
        header = handle.readline()
        for line in handle:
            # provenance_id, boundary, class, provenance, source_locator
            fields = line.rstrip("\n").split("\t")
            rows[fields[0]] = (fields[1], fields[2], fields[3])
    return rows


def declared_properties():
    found = {}
    for path in sorted(glob.glob(SPECS)):
        # Extension batches carry their own inventory and their own accounting
        # (PD2-20260801-031 §2: never merged with the frozen corpus), so the
        # frozen inventory must not be checked against them. Recognised by the
        # file name rather than by a list, so adding a batch needs no edit here.
        if os.path.basename(path).startswith("ext_"):
            continue
        boundary = os.path.basename(path)[:-3]
        with open(path) as handle:
            for match in DECLARED.finditer(handle.read()):
                found[match.group(1)] = boundary
    return found


def check(inventory, declared):
    """A property with no class is an error. So is a class with no property.

    Not a warning: an unclassified constraint means the table no longer
    covers the corpus, and a table that silently stops being exhaustive is
    worse than no table.
    """
    missing = sorted(set(declared) - set(inventory))
    orphan = sorted(set(inventory) - set(declared))
    moved = sorted(n for n in declared
                   if n in inventory and inventory[n][0] != declared[n])

    for name in missing:
        print(f"error: {name} is in {declared[name]}.sv with no class",
              file=sys.stderr)
    for name in orphan:
        print(f"error: {name} is in the inventory but in no specification",
              file=sys.stderr)
    for name in moved:
        print(f"error: {name} is in {declared[name]}.sv, inventory says "
              f"{inventory[name][0]}", file=sys.stderr)

    return not (missing or orphan or moved)


def landings(paths):
    """property -> (landing count, destination source modules)."""
    count = collections.Counter()
    where = collections.defaultdict(set)
    for path in paths:
        with open(path, errors="replace") as handle:
            for line in handle:
                found = LANDED.match(line.rstrip("\n"))
                if not found or found.group(3) == "blocked":
                    continue
                bare = found.group(1).split(".")[-1]
                count[bare] += 1
                where[bare].add(found.group(2).split("$")[0])
    return count, where


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("transports", nargs="*",
                        help="`veval transport' output, to join landings")
    args = parser.parse_args()

    inventory = read_inventory()
    declared = declared_properties()
    if not check(inventory, declared):
        return 1

    count, where = landings(args.transports) if args.transports else ({}, {})

    by_class = collections.defaultdict(list)
    for name, (boundary, cls, prov) in inventory.items():
        by_class[cls].append((name, boundary, prov))

    print(f"{'CLASS':<30}{'ROOT':>5}{'LANDED':>7}{'DERIVED':>8}  PROVENANCE")
    print("-" * 78)

    total_root = total_landed = total_derived = 0
    for cls in sorted(by_class, key=lambda c: -len(by_class[c])):
        members = by_class[cls]
        provenance = sorted({p for _, _, p in members})
        landed = sum(1 for n, _, _ in members if count.get(n, 0) > 0)
        derived = sum(count.get(n, 0) for n, _, _ in members)
        total_root += len(members)
        total_landed += landed
        total_derived += derived
        print(f"{cls:<30}{len(members):>5}{landed:>7}{derived:>8}  "
              f"{', '.join(provenance)}")
    print("-" * 78)
    print(f"{'':<30}{total_root:>5}{total_landed:>7}{total_derived:>8}")

    print("\nper class, in full:\n")
    for cls in sorted(by_class, key=lambda c: -len(by_class[c])):
        meaning, representative = MEANING.get(cls, ("", ""))
        members = sorted(by_class[cls])
        boundaries = sorted({b for _, b, _ in members})
        print(f"## {cls}  ({len(members)})")
        print(f"   {meaning}")
        print(f"   representative: {representative}")
        if representative in where:
            destinations = sorted(where[representative])[:6]
            print(f"   it reaches: {', '.join(destinations)}"
                  f"{' ...' if len(where[representative]) > 6 else ''}")
        print(f"   boundaries: {', '.join(b.replace('_spec', '') for b in boundaries)}")
        print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
