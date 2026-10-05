# Qualification in C++ and SQLite

2026-10-05. Astra implemented; Luna reviewed read-only. Branch
`qualification-cpp`, based on `6c35725`, in
`/home/magna/Projects/research/veval-qualification-cpp`.

The completed-result `fold` / `qualify` computation now runs in C++ against
SQLite. Python launches the executable. No Python qualification helpers,
property solvers, runtime hashing, or hash validation are called by the native
checker. Generated records and saved solver answers are trusted. Semantic
checks remain: target, compiled premises, reset source, sampling, typed
relations, owner eligibility, and proof dependencies.

## What changed

- `src/qualify/`: native product/evidence readers, qualification, dependency
  resolution, SQLite storage, legacy import, and producer export.
- `veval transport --log DIR` now publishes `DIR/consflow.sqlite` from its
  finalized in-memory graph and original port bindings. A transaction marks
  the database complete, then the closed pending file is renamed into place.
  Repeating generation may replace static-only data. Existing attempts or
  qualification results cause refusal before outputs are rewritten.
- Instances, premises, route hops, arrivals, owners, attempts, proof support,
  refusals and source statuses have indexed relational tables. One database
  belongs to one lowering invocation. Separate arms and qualification runs
  retain their identities. Duplicate routes retain order; queries preserve
  the old last-route and first-arrival rules.
- Port bindings are queried by instance. Clock correspondence follows the
  connected component of whole-symbol bindings using indexed endpoint
  queries, preserving the old union-find relation without loading every
  expression. The PLENA cache contains 519,781 bindings over 3,941 graph nodes.
- Old logs require one explicit native import. Missing original bindings are
  recovered once through `veval sigma`, not an EBMC proof, and persist in the
  database. Both success and failure are cached within a check; a failed
  read cannot launch the same frontend repeatedly.
- Cyclic and missing proof dependencies are refused. Dependency resolution
  traverses nodes and support edges rather than enumerating support paths.
- `scripts/run_evaluation.py qualify` invokes the native executable directly.
  The legacy `consflow_lift.py fold` CLI immediately `exec`s that executable
  before importing the old Python implementation.

SQLite is a local library, not a server. This change needs its development
headers and library (`sqlite3.h`, `libsqlite3`; tested with SQLite 3.34.1).
WAL and NORMAL synchronization are used. `CMakeLists.txt` permits an explicit
read-only `HW_CBMC` dependency path for isolated worktrees.

## Measurements on saved experiment results

Frozen run: `/home/magna/Projects/research/veval-runs/isca-20261004-01`.
No solver attempts or hardware properties were changed or rerun. Original
failures, commands, tag and manifest remain untouched. Development checks
have separate outputs under `operator/qualification-native-v1/`.

PLENA uses the exact 299 Results from the failed qualification input list:
203 initial attempts and 96 retries, representing 203 source entries.

| Operation | Measured time | Meaning |
|---|---:|---|
| Previous Python qualification | 1,838.324 s before outer failure | No completed ledger; not a comparable completed run |
| One-time old-log SQLite import | 28.951 s | Includes indexing 894,612 transport rows |
| Native check with original 60 s frontend cap | 66.063 s internal wall | One failed read, reused 66 times; conservative output |
| Native check with disclosed 180 s frontend cap | 118.01 s external wall | Successful source read: 88.047 s; persists original bindings |
| Native check using persisted indexed bindings | **2.67 s external wall** | Same 299 Results; no frontend or solver subprocess |

The indexed check used 500,656 KiB maximum RSS (approximately 489 MiB).
Its internal qualification stage was 1.520 s; the external number also
includes database opening/index maintenance, final commit and compatibility
exports. This was a development measurement with warm filesystem caches,
not a repeated cold-start benchmark. The 2.67 s excludes migration/recovery;
it is not presented as a proof-engine speedup or a completed-run speedup over
the old timeout.

The successful source-recovery and indexed checks agree on attempt identity,
engine/method, outcome/verdict, premises, proof eligibility, support IDs and
source conclusions. Each reports four eligible proofs; source states are
4 `verified`, 7 `refuted`, 87 `refuted-below`, and 105 `unknown`.
With the failed 60 s source read, those seven root counterexamples remain
`refuted-below`; refusing the unavailable correspondence is intentional.

Tiny's 22 saved Results also agree with the old Python ledger on attempt
identity, engine/method, outcome/verdict, premises, proof eligibility, support
IDs, and source status/tier. The final cached native qualification stage was
0.033 s. Diagnostics, provenance encoding and timing are not required to be
byte-identical to the Python ledger.

## Validation

Build succeeded for `veval`, `consflow_qualify`, and `test_qualification`.
`ctest --test-dir build -R '^qualification$' --output-on-failure` passed.

- 1,058 native checks: real generated Tiny product and saved Result/Job,
  target/premise/reset/clock/bounded-method refusals, timeout membership,
  malformed legacy evidence, streaming, original-source success/failure
  caching, cycles, absent owners, and a 20,000-node shared dependency graph.
  Migration rollback and indexed route lookup are checked; qualification
  runs after removing its legacy graph/transport/discharge files.
- 17 producer/database checks on the existing provenance-bearing `sby_unit`
  corpus: native export versus import of its compatibility logs, multihop
  clock connectivity in both directions, unrelated/scope-mismatched clocks,
  per-instance/missing binding lookup, and indexed clock lookup.
  Empty optional strings and absent optional JSON fields are normalized in
  the comparison. Native DB additionally retains the owner property name
  which the old discharge JSON writer omitted; the current consumer selects
  owners using source/instance metadata and does not depend on that extra field.
- Five full `/3` field records from the actual PLENA generation pass. Five
  single-field controls (clock, AP coverage, relation completeness, emitted
  body, and added condition) are refused. This caught and fixed an off-by-one
  in stripping `Verilog::$root.` from a recorded signal name.
- Static-only regeneration succeeds. After recording a qualification run,
  regeneration is refused and `effective_config.json` stays byte-identical.
- Native units, producer checks and field controls run without property
  solvers. No full chip generation or solver campaign was restarted.

Luna's focused reviews found no remaining concrete blocker in target/reset
checks, proof-cycle handling, ownership, producer/import semantics,
transaction rollback, exact frontend binding reuse, or indexed clock
connectivity. An earlier suspected owner-lookup discrepancy was retracted
after comparison with the Python implementation. Review did not request or
restore runtime hashing, in accordance with the user's decision.

## Evidence and reproduction

The checked-in unit fixture has provenance in `test/qualify/README.md`.
Native unit commands:

```bash
cmake --build build --target veval test_qualification -j6
ctest --test-dir build -R '^qualification$' --output-on-failure
build/test_qualification --databases GENERATED_DB IMPORTED_DB
build/test_qualification --fields PLENA_DB
```

Local development evidence in this worktree:
`test-output/qualification/final-unit.txt`, `final-database.txt`,
`final-fields.txt`, `producer-v3/`, and `tiny-db/lift-final.json`.
`tiny-{old,final}-projection.json` and
`plena-{before,indexed}-projection.json` are equal comparison projections.
Large experiment files are retained locally rather than committed as fixtures.

PLENA evidence under the frozen run's separate operator directory:

- `import-plena-db.sh`, `plena-db-import-time.txt` and its console log.
- `qualify-plena-db.sh`: original-cap refusal and disclosed-cap recovery.
- `qualify-plena-indexed.sh`: indexed check command and external timing.
- `plena-db/consflow.sqlite`: static data, attempts and all three checks.
- `plena-db/lift-{60,180,indexed}.json`, matching qualification audits,
  and `qualify-*-time.txt`; successful source-read receipt and output under
  `lift-180.json.native/sigma-0/`.

tmux window: `cons-exp:astra-db-qualify`. Commands and outcomes were appended
to `operator/tmux-workflow.txt`. The original `astra-eval` workflow is still
stopped. README-artifact.md documents native import, checking and SQL queries.

## Scope and limits

This replaces completed-result qualification, not all of ConsFlow. Existing
engine Result/Job receipts, generated SV, and detailed typed field certificates
remain evidence files/encoded evidence columns. JSON logs remain compatibility
exports for other consumers. They are not rescanned by migrated qualification.
Python job generation, engine adapter and pair/replay orchestration outside
this completed-result path are not rewritten by this change. The experiment
runner's release-manifest hashing also remains separate from qualification.

Original facts, paths and saved solver answers are trusted, as requested;
this is not a malicious-artifact authenticity checker. Missing or unsupported
semantic evidence still cannot qualify a proof. Legacy root correspondence
keeps its supported expression grammar and refuses unsupported expressions.
The producer has not acquired a new independently checked correspondence
feature: it exports the same graph facts as before.

Raw Result membership is loaded before deadline-limited semantic work so an
expired check can retain every discovered result. Database opening/schema
maintenance and final result persistence are not preempted by the inner SQL
budget; the outer runner cap is still needed as a hard wall limit. Expiry
retains raw verdicts and revokes source promotion. No claim of adversarial
resource bounding is made.

The development branch is ready for integration. The historical release tag
does not contain these changes; a new release must identify the new consumer
before a new formal campaign. Existing recovery measurements remain separately
attributed rather than relabelled as old-release outputs.
