# Unified result layout

The transport command with --out Result/<bench> --result-layout writes one
native result tree containing README.md, manifest.json, products/, tier2/,
and by-verdict/.

For a clean target, Result/<bench>Spec is a one-release compatibility symlink
to products/. An existing frozen Result/<bench>Spec directory is preserved
instead of being replaced, per the read-only ledger/product rule. The product
writer remains the source of the SystemVerilog and Tier-2 note content; the
native result writer only renders the in-memory landing verdict map after
proving and escalation have completed.

## manifest.json — consflow-result/1

The manifest has stable key ordering and this schema:

| Key | Meaning |
|---|---|
| schema | Always consflow-result/1. |
| binary_revision | Git revision of the running checkout. |
| timestamp | UTC generation timestamp. |
| inputs | Boundary-spec and netlist paths plus SHA-256 digests. |
| budgets | Proof, scout, and lowering limits used by the run. |
| flags | Whether proof, escalation, premise validation, and lowering ran. |
| counts | Landing counts for every rendered verdict bucket, including zeroes. |

Without --prove, the native view puts Tier-1 landings in
by-verdict/unattempted/. Unattempted is deliberately not unknown.

For a lowering-enabled run, log/<bench>/lowering.json is an array of
consflow-lowering/2 records. A transport landing that used one has an edges
entry with the record id, and its verdict record and rendered view carry
route, evidence_origin, and lowered provenance.
