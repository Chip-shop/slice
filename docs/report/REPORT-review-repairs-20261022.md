# Review repair completion — 2026-10-22

Contract: `docs/spec/SPEC-review-repairs-20261022.md`.
Branch: `sby-fast-refute`. Starting commit for the remaining work: `b6cd219`.
Evidence: `experiment/review-repairs-20261022-D0q3vm/`.
The lead implements, reviews and commits. No delegated agents are running.

| Item | State | Acceptance evidence |
| --- | --- | --- |
| M1/M2 | Complete at b6cd219 | qualification: 1,225 checks; both old-code controls caught; `experiment/qualification-failure-20261022-u1mDoV/result.txt` |
| M6 | Complete at 9a1a7a8 | property_transport and landing_admission pass; old transport library fails the new sibling/Partial check |
| M4 | Complete at 9a1a7a8 | 52 landing-admission checks including JSON/text counters; old CLI fails assumption-role checks |
| M3 | Complete at 95c3865 | CLI assumption-present/absent, driven-signal warning, reset input/output, entailment and requested-premise records; old CLI omits top assumptions |
| H5 | Complete at 44a3717 | Patch 0031; safety_monitors: 14 checks, 0.10 s; old printer object fails the alternating-input verdict |
| H4 | Complete at 04f6715 | 768 exhaustive traces, native BMC/BDD implication, existing monitor_proof; old automaton library produces the spurious native refutation |
| M5 | Complete at 200c1fd | 31 checks pass; absent runtime skips (77); present /bin/false fails, as required |
| Engineering | Complete at d497f92 and ed81617 | Selective docs tracking, copy ignore, configure instructions; inherited memory-cap regression fixed |
| Final audit | Complete | Full make test: 39/39 CTests and all 19 CLI suites; 36 resource groups cleaned; source/binary hashes verified |

The active task book was versioned in d497f92 and updated in ed81617. It is
archived here after completion, per Agent.md; no active repair task remains.
The M1/M2 evidence is retained separately. The running campaign was untouched.

M6/M4 validation: independent Release build; `property_transport` 0.33 s and
`landing_admission` 0.88 s, 2/2 CTests passed. New controls cover a Partial
reader alongside two Full siblings, a sole producer, a sole Partial reader,
and authored/reset/non-reader exemptions. Actual prove/evaluate calls exercise
both placement modes and report only the real obligation as proved/refuted.
The archived pre-fix transport library and CLI each fail their new check (exit
1). Evidence: `m6-m4-build/`, `m6-m4-tests/`, `m6-m4-old-check/`, and
`m6-m4-controls/` in the evidence root. Passing test peak: 18,677,760 bytes.
M3 was handled separately at 95c3865. No original RTL/property text changed.

H5 validation: `h5-tests/` passed its 14 checks in 0.10 s. The archived printer
object in `h5-control-object/` gives bounded-clean on alternating input, so the
new known-answer assertion fails as intended. The first archive-only control
did not link because the vendored archive is thin; that failed setup is retained
in `h5-control/` and is not semantic evidence. Patch 0031 reverse-applies.

H4 validation: `h4-real-inputs/` passes monitor_proof (0.15 s) and
safety_monitors (0.22 s), including 3,092 checks over 768 exhaustive traces.
The native monitor-implication check is bounded-clean under BMC and proved
under BDD; `h4-real-control/` with the archived pre-fix automaton library
refutes under BMC and fails the new check. These are monitor-encoding tests,
not hardware proofs. The copied two-cycle property and free-input declaration
are unchanged statements from two existing sourced fixtures. Earlier iterations
and their failures are retained: subset-encoding deterministic automata weakened
induction and changed backend behaviour, so a single SAT miter now preserves
already deterministic automata. An initial BDD test cleared a design's wire
definitions; it was replaced by the existing free-input interface, which is
valid for both engines. No pre-existing expected verdict was relaxed.

M3 validation: the old CLI in `m3-old-control/` refutes p_lockstep at the top
while proving the local obligation, because it omitted the source assumption.
The new CLI tests require both to prove with the assumption and both to refute
without it. They also require authored assumptions over driven signals to be
listed and warned about; valid reset inputs remain initial-only, driven reset
contracts are refused, and entailment keeps the existing SelfAssumption policy.
An early test exposed the source-root versus top-instance naming error, which
was fixed. The first entailment expectation wrongly excluded the corpus's
reset-only self premise; the test now pins the existing clock/reset convention.

M5 validation: `m5-present/` passes 31 checks in 1.00 s; `m5-missing/` reports
Skipped in 0.03 s (return 77); `m5-broken/` fails in 0.05 s with an executable
but failing runtime. These outcomes are expected and recorded separately.

Full-regression follow-up: the first `full-make-test/` passed all 39 CTests
(205.33 s), then product_check reported 884/887. Its three tiny-memory-cap
checks exposed inherited allocator reuse after the new SAT query: RLIMIT_AS
blocks new mappings, but previously allowed an already over-budget child to
reuse existing arenas and return a verdict. Isolate now checks inherited
virtual size before work and refuses an exhausted cap with an explicit memory
budget error. `inherited-memory-tests/` passes isolate and landing_admission;
`inherited-memory-control/` linked with the old isolate fails the new arena
reuse test. The unchanged product suite passes 887/887 in
`inherited-memory-product/`. This regression fix is part of engineering
closeout; the full entry was rerun successfully. No Python test or expected verdict
was changed.

## Final acceptance and resources

`full-make-test-final/` exits 0 on the final source state: all 39 CTests in
205.02 s and all 19 CLI suites. Full entry elapsed time is 295.856215 s.
Key readbacks: qualification 1,225 checks; landing admission 99; safety monitors
3,092; task contracts 31; product 887/887; abort 40/40; SBY 162/162.
The opt-in complete SBY task interface suite was not rerun in this repair
batch; the normal SBY and native-backend suites are part of the passing entry.

All 36 command groups in this evidence root have confirmed cleanup and are
inactive or failed with no remaining work. Each had a 64,000,000,000-byte
aggregate memory cap, zero swap and at most 1190 s plus 5 s cleanup. The maximum
measured peak was 2,463,559,680 bytes; the longest group was the final full
entry at 295.856215 s. The separately retained M1/M2 batch had four confirmed
cleanup receipts and a maximum peak of 799,625,216 bytes.

Audit artifacts: `review-audit.txt`, `resource-audit.jsonl`,
`resource-audit-summary.json`, `final-sources.sha256`, `final-binaries.sha256`,
`full-make-test-final/task.log`, and the CTest transcript copied as
`final-ctest.log`. Source and binary hash readbacks match. `git diff --check`
passes and patch 0031 reverse-applies. No existing .sv, .v or .py file changed.
The pre-existing benchmark copy remains on disk and is now ignored. No push.

The completed scope is M1–M6, H4/H5 and engineering closeout. Later SBY landing
selection, SMT/RTLIL comparisons, isolation study, wave2 hardening, campaigns,
paper changes and remeasurement remain outside this scope. Historical database
rows were not rewritten. Safety monitoring retains its documented 4096-state
limit and existing liveness refusal; these repairs do not claim broader
temporal-logic support or benchmark performance improvements.
