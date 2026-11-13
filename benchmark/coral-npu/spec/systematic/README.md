# Complete rule catalogs in actual Coral scopes

Run `python3 benchmark/coral-npu/spec/systematic/author.py` to reproduce these
sources. This is specification authoring, not a replacement for ConsFlow.
The author reads the existing requirement catalogs and pinned netlist; it
does not read transport results, proof outcomes, or the new experiment queue.

The catalog contains 7,981 assertions and 48 assumptions in 11 contexts:
753 decoder requirement identities (436 accept rules, 102 previously added
width instances, field mappings and reject/control rules), 27 full-vector
MAC result identities, and four MAC control identities. The 784 identities
are mostly existing requirements. A repeated context or slot is not a new
instruction or independent hardware design. Identical statements within a
context are deduplicated; their aliases remain in `rules.csv`.

The decoder variants use decode-unit ports, that unit's real shared dispatch
wires, the two-slot decode-stage ports, or backend shared buses. Workload
profiles factor the existing vill/VL/vstart/LMUL conditions into assumptions;
they are not a claim that arbitrary workloads satisfy those conditions.
Two component-local arithmetic reject rules need an explicit arithmetic
dispatch domain above the parent output selector. That scope qualification
is recorded in the author; the original component clauses remain unchanged.

The MAC catalog covers both physical lanes, and both possible input packets
for lane 1, using the actual ready-dependent dispatcher. Each numerical rule
compares the full 128-bit result, including signed high products, accumulation,
saturation and rounding. Complex expressions are retained even if generation
or verification does not support them. No property reads a child scope.

Validation:

```bash
python3 test/tools/systematic_spec_check.py
python3 test/tools/systematic_mac_reference_check.py
python3 test/tools/source_scope_check.py \
  --manifest benchmark/coral-npu/spec/systematic/cases.tsv \
  --out experiment/systematic-1103/audit/coral-scope.csv
```

The input witnesses establish nonempty interface conditions, not reachability
inside a sequential parent. The numerical test checks authored expressions
against the prior reference functions, not that the hardware is correct.
Claude's 192-case diagnostic corpus informed the scope of this expansion;
these are not an independent blind holdout. Full families and unsuccessful
members are retained to avoid selecting only successful lowerings.
