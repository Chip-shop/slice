# gala2 full reproduction, 2026-11-15

Kit: e6e8ca8ae75d1ca479c262e84a95a770a84b2ff9 (gala-full-1115).
Tool: 355d529 plus exactly the three frozen kit patches, Release, GCC 12.4.
Machine: two AMD EPYC 9355 CPUs, 64 physical cores / 128 logical CPUs;
RAM 1,584,831,000 KiB (1511.4 GiB). All experiments, including the pre-existing
PLENA-512 lowering, share app.slice MemoryMax=1,000,000,000,000 bytes; swap=0.
The 512 lowering was already running and using about 380 GiB at launch. Early
PLENA checks overlapped its CPU/RAM usage; times are diagnostic, not craftm replacements.
The full run was later paused for the six serial lowering measurements and resumed
at 2026-11-16T00:16:35Z. Interrupted attempts were archived and are excluded from
completed checks; see lowering-priority-preemption.json and metadata.json.

Lowering: LOWER_JOBS=8, LOWER_THREADS=16. Checks: --jobs 32
--cpus-results 0-31,64-95 --cpus-timeouts 32-63,96-127
--pool-gib 400 initially; after the 512 lowering finished, --pool-gib 800
--reserve-gib 32 (see metadata.json pool_history). Existing engine units were retained. The two queues have distinct physical cores
(including their SMT siblings); the older 512 task retains its existing affinity.
Every lowering/engine retains the kit's 120,000,000,000 byte process-tree cap,
swap=0 and original runtime budgets. The global 1 TB hard cap is unchanged.

Environment compatibility: the unchanged plugin sources were compiled with GCC 12
against the previously archived Ubuntu glibc 2.35 headers so that they load in the
OSS CAD Suite 2025-06-04 runtime. The actual final binaries are in binaries.sha256;
compile/link commands and plugin hashes are in build-receipt.json. Specifications,
RTL, frozen patches, limits and expected-result tables were not edited.
Python scripts without executable mode are invoked with python3. CPU affinity is
set with the kit's CPUAffinity property (no cpuset controller is delegated here).
No --keep-work: the engine's default cleanup applies to these new runs; all earlier
SMT2 archives and all disagreement receipts are retained.

The frozen kit's preparation initially rejected the six known matrix read_bases
translator refusals. The harness now records their baseline as unsupported, with
blank solver times/memory, and runs every available Job. See HARNESS-NOTES.md;
the measured binary manifest and all frozen input hashes were unchanged.

No Bark notification was attempted. Snapshots are committed on gala-full-1115;
pushes occur only at the user's explicit request. See each suite's SNAPSHOT.json
for the capture time, pending rows, completed counts and table hashes.
completed-checks/ retains the small original receipts of every completed engine run;
differences/ retains additional evidence for every DIFFERENT row. Large engine work
directories and the archived interrupted attempts stay on the server.

Stage times (UTC):

- build: 2026-11-15T17:56:52Z → 2026-11-15T17:57:14Z; exit=0
- plena-cases: 2026-11-15T18:05:31Z → 2026-11-15T18:05:31Z; exit=0
- plena-checks: 2026-11-16T00:16:35Z → running; exit=pending
- plena-design: 2026-11-15T17:57:22Z → 2026-11-15T17:57:42Z; exit=0
- plena-lowering: 2026-11-15T17:57:42Z → 2026-11-15T18:00:43Z; exit=0
- plena-verify: 2026-11-15T17:57:42Z → 2026-11-15T17:57:42Z; exit=0
- plugin-compat: 2026-11-15T17:57:14Z → 2026-11-15T17:57:22Z; exit=0
