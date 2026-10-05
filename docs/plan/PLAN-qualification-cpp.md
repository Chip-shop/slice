# Native qualification implementation

1. Port the artifact/JSON/product readers and original semantic checks, preserving an explicit supported grammar.
2. Store static and dynamic facts in SQLite, with keyed queries, native producer export, one-time legacy import, original source-binding reuse and native dependency resolution with cycle refusal.
3. Commit qualification statuses and dependencies atomically in SQLite; optionally export the complete `consflow-lift/1` ledger and continuous-budget audit in C++. Retain the Python qualify runner as invocation glue only.
4. Exercise actual saved artifacts and controlled negatives, then qualify the frozen PLENA input set in a separate evidence directory. Compare source states, eligibility, tiers, support identities and raw membership; disclose intentional diagnostic differences.
5. Luna reviews implementation/evidence. Root fixes findings, commits the reviewed native consumer, and records adoption requirements for the frozen run separately.

State: implemented and reviewed, 2026-10-05. Measured acceptance is in
`docs/report/REPORT-qualification-cpp.md`. Native units: 1,058 checks; producer
and database: 17; five real PLENA field certificates and five changed-field
controls. Tiny's 22 saved attempts match the old ledger. PLENA's 299 saved
attempts complete with indexed persistent bindings in 2.67 seconds external
wall time, after separately costed legacy import and relation recovery.
Original campaign remains paused; this branch does not replace its release.
