# Native qualification

2026-10-05. Owner: Astra implements; Luna independently reviews. User explicitly requires the complete qualification path in C++, with Python used only for shell-like invocation and orchestration.

Replace the `qualify` / completed-attempt `fold` computation: artifact reading, product parsing, source/environment/reset correspondence, premise ownership and proof dependency resolution, source classifications, bounded execution, ledger and audit emission. The executable must not embed or invoke Python for any of these operations. No solver calls; the original frontend may be invoked once per file-path/configuration key to recover port relations. Both successful and failed reads are remembered within the invocation with explicit evidence and cost.

User ruling during implementation: **no runtime hashing or hash validation**. Do not recompute file SHA, Job IDs, IR hashes or audit-file hashes. Input paths and frontend configuration determine the in-process cache; versions and old hash fields are provenance only. Continue to check semantic content: target sentences, actual premises, scopes, sampling, reset, typed relations and proof dependencies. This supersedes earlier hash/tamper requirements in referenced plans.

Preserve raw Result/Job/Product/input bytes, source membership, arm/instance identity, bounded versus unbounded distinction, conditional tiers, cycles and explicit refusals. Unsupported correspondence cannot become eligible. A timeout preserves all discovered raw results in an incomplete ledger and revokes source promotion. Large transport records are streamed and indexed; dependency resolution is linear in the actual graph rather than enumerating paths.

Latest user ruling: **SQLite is the working data store, not repeated JSON scans**.
One database belongs to one lowering invocation. Instances, premises, routes,
ordered route hops, arrivals, owner sites, attempt identities, qualification
runs, proof support and source status are relational tables with indexed keys.
Repeated graph routes retain their row order; the reader preserves the former
last-route/first-arrival rules. Writes use transactions. A lowering database is
published only after completion. SQLite WAL with NORMAL synchronization is
used; no external database server is required.

The native producer writes the database from its finalized in-memory objects,
including original port bindings. Qualification queries the required landings
and reuses these bindings under the matching frontend configuration. Old runs
have an explicit one-time native importer; a successful legacy source read is
retained in the database. Python invokes the native executable only.

The giant graph/transport/discharge/symeval logs are not runtime qualification
inputs after migration. Existing engine Result/Job receipts and product SV
remain evidence files. Existing typed IR and full field certificates retain
their legacy encoding in separate evidence columns and are decoded only when
used. JSON exports remain for other existing consumers and optional review;
replacing the engine adapter, job generation, replay, and all export formats is
outside this change. This is a concrete migration of qualification, not a claim
that the whole repository no longer uses JSON or Python.

Work occurs in `veval-qualification-cpp`, based on `6c35725`. The old experiment/tag/manifest remain immutable. Native consumer version and frozen frontend identity are recorded separately. Existing Results can be used for qualification-only differential validation; old failures/costs remain. New results are not silently registered as produced by the old release.

Acceptance: native build; real-shape unit/control checks for product content, premises, constants, proof cycles, missing owners, clocks/reset, malformed evidence and expiry; indexed query plans, transaction rollback, operation with migrated JSON logs absent, native producer parity, comparison to saved Python ledgers and bounded fresh qualification of the exact PLENA 299-result input set. All hardware properties remain unchanged. No full experiment restart or solver rerun is part of implementation acceptance.
