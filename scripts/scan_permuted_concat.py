#!/usr/bin/env python3
"""Find concatenations that PERMUTE one signal, in an elaborated netlist.

Read-only.  Written for one question: does the alias bug fixed in
src/lowering/connectivity/ConnectionMap.cpp reach any of the frozen benchmarks?

THE BUG.  `signalAliases' treated `{sig[3:0], sig[7:4]}' as a rename of
`sig', because every part is a slice of `sig' and the widths add up to
`sig''s width -- without checking that the parts tile it IN ORDER.  A
half-word swap is built from exactly those bits and is not that signal, so a
boundary assumption `sig[3:0] == 5' was carried into the child as
`bundle[3:0] == 5': a sentence about the wrong four bits, recorded as
`path: ["whole"]' with a round trip that passed, because the round trip
substitutes the same wrong alias back.

WHAT THIS SCANS FOR.  A concatenation whose parts are all selects of ONE base
signal and which, read left to right (most significant first), is NOT a
descending contiguous run.  A run that IS descending and contiguous and whose
widths cover the signal is the identity, which is the packed-struct case the
alias exists for and which the fix leaves untouched; a run that is descending
and contiguous but does not cover the signal never aliased in the first place,
because the old code required the widths to sum to the whole width.  So
`same base, not descending-contiguous' is exactly the set the fix re-judges.

Two passes.  The wide one prints every same-base concatenation that is not a
descending contiguous run; most of those are sign extensions, which repeat a
bit and therefore make the widths sum to MORE than the signal, so the old
code rejected them too and the fix does not move them.  The narrow one keeps
only the concatenations that could actually have aliased: parts pairwise
disjoint, covering 0..N-1 with nothing repeated and nothing missing -- a
PERMUTATION of the whole signal, which is exactly what the old code accepted
and the new one refuses.  The narrow count is the one that bears on the
frozen numbers.

    python3 scripts/scan_permuted_concat.py benchmark/*/netlist/design.v
"""

import re
import sys

# `name[hi:lo]', `name[i]', or a bare `name'. Hierarchical names included.
PART = re.compile(r"""^\s*(?P<name>[\\]?[A-Za-z_][\w$.\\]*)\s*
                       (?:\[\s*(?P<hi>\d+)\s*(?::\s*(?P<lo>\d+)\s*)?\])?\s*$""",
                  re.VERBOSE)


def concatenations(text):
    """Every `{...}' with a comma at its top level, with its line number."""
    line = 1
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\n":
            line += 1
            index += 1
            continue
        if char != "{":
            index += 1
            continue
        depth = 0
        end = index
        while end < len(text):
            if text[end] == "{":
                depth += 1
            elif text[end] == "}":
                depth -= 1
                if depth == 0:
                    break
            elif text[end] == "\n":
                line += 1
            end += 1
        if end < len(text):
            yield line, text[index + 1:end]
        index = end + 1 if end < len(text) else len(text)


def split_top(body):
    parts, depth, current = [], 0, ""
    for char in body:
        if char in "{[(":
            depth += 1
        elif char in "}])":
            depth -= 1
        if char == "," and depth == 0:
            parts.append(current)
            current = ""
            continue
        current += char
    parts.append(current)
    return parts


def analyse(body):
    """(base, [(hi, lo)]) when every part selects one base signal, else None."""
    parts = split_top(body)
    if len(parts) < 2:
        return None
    base = None
    ranges = []
    for part in parts:
        match = PART.match(part)
        if match is None:
            return None
        name = match.group("name")
        if base is None:
            base = name
        elif base != name:
            return None
        if match.group("hi") is None:
            # A bare signal in a concatenation of its own slices: it is the
            # whole of itself, and any other part then overlaps it.
            ranges.append(None)
            continue
        high = int(match.group("hi"))
        low = int(match.group("lo")) if match.group("lo") is not None else high
        ranges.append((high, low))
    return base, ranges


def descending_contiguous(ranges):
    if any(r is None for r in ranges):
        return False
    for earlier, later in zip(ranges, ranges[1:]):
        if later[0] != earlier[1] - 1:
            return False
        if earlier[0] < earlier[1] or later[0] < later[1]:
            return False
    return True


def permutation(ranges):
    """Parts pairwise disjoint and covering 0..N-1 exactly: a permutation."""
    if any(r is None for r in ranges):
        return False
    seen = set()
    for high, low in ranges:
        if high < low:
            return False
        for bit in range(low, high + 1):
            if bit in seen:
                return False
            seen.add(bit)
    return seen == set(range(max(seen) + 1)) if seen else False


def main(paths):
    total = 0
    permuted = 0
    for path in paths:
        with open(path, errors="replace") as handle:
            text = handle.read()
        found = []
        for line, body in concatenations(text):
            result = analyse(body)
            if result is None:
                continue
            base, ranges = result
            if descending_contiguous(ranges):
                continue
            found.append((line, base, ranges, " ".join(body.split())[:100]))
        here = [row for row in found if permutation(row[2])]
        print("%s:\n  %d same-base concatenation(s) that are not a descending "
              "contiguous run\n  %d of those PERMUTE the whole signal -- the "
              "set the fix re-judges" % (path, len(found), len(here)))
        for line, base, ranges, body in here[:50]:
            print("    %s:%d  base=%s  {%s}" % (path, line, base, body))
        if len(here) > 50:
            print("    ... and %d more" % (len(here) - 50))
        total += len(found)
        permuted += len(here)
    print("\n%d same-base non-contiguous in all, %d of them permutations"
          % (total, permuted))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
