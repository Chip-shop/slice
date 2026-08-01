# Running the experiments

Everything goes through `scripts/run.py`. It exists because three things went
wrong repeatedly on 2026-07-31, and each of them is now structurally
prevented rather than remembered.

```
scripts/run.py --status              what exists, and how long it took
scripts/run.py plena transport -n    the plan, without running it
scripts/run.py plena transport       build what is missing, skip the rest
scripts/run.py --budget 120 all      everything, three designs
```

## What it prevents

**Repeating a run that cannot have changed.** Each stage is keyed by a
SHA-256 of everything that can change its answer: the input files' *contents*,
the command line, and the `veval` binary. The key names the output directory,
and a directory carrying a `done` marker is skipped. So editing one boundary
specification re-runs that boundary and nothing else; running twice with no
edit costs the time to hash the inputs. Names and timestamps are deliberately
not part of the key — a regenerated netlist keeps its name, and `touch`
changes a time without changing an answer.

**Losing results to a scratch directory.** Runs land under `~/veval-runs`
(override with `VEVAL_RUNS`), one directory per stage per key, each with
`meta.json` recording the exact argv, every input path, the reservation, the
exit code and the wall time.

**Taking the host down.** This is the one that matters. Sixty-four idle cores
is not permission to start ten jobs: a single entailment attempt on
`vector_machine` peaks at 110 GB, ten such jobs exhausted 250 GB of RAM,
drove 82 GB into swap, and made the machine unusable for its owner for
several minutes. Memory is the scarce resource, its distribution across
attempts is wildly uneven — p50 10.5 GB, p90 48 GB, a tail at 110–160 GB over
713 measured attempts — and it is not knowable in advance for any given
attempt.

So every job **declares** a reservation; the scheduler admits jobs only while
the declarations fit `--budget` (120 GB by default); and each child gets
`RLIMIT_AS` set to *its own declaration*. The cap is what makes the
declarations safe to be wrong about: a job that wants more than it declared
dies alone, with a recorded verdict, instead of competing for the host's
memory. A job whose reservation exceeds the whole budget still runs — alone —
rather than deadlocking the queue.

Declarations live in `RESERVE` and `WIDE` in `scripts/run.py`. `plena`,
`vmachine` and `matrix_sram` are named as wide because discovering it
empirically costs a host.

## The three subjects

None of the designs is tracked in this repository — they carry no licence
permitting redistribution. What is tracked is the recipe: the patches, the
exclusions, and the configuration.

| design | upstream | recipe | patches | what is excluded |
|---|---|---|---|---|
| `plena` | borrowed, unreleased | `benchmark/PLENA/design/rtl/netlist.sh` | `design/rtl/*.patch` (9) | memories blackboxed; 5 unparseable dead files; `-D SYNTHESIS` |
| `coral` | coral-npu, public | `benchmark/coral-npu/design/rtl/netlist.sh` | `design/rtl/*.patch` (1) | float units (CVFPU dependency) — this is what makes it the **integer subset**; dead FIFOs; `-D VLEN_128` |
| `tinytpu` | tiny-tpu, public | `benchmark/tiny-tpu/design/rtl/netlist.sh` | `design/rtl/*.patch` (1) | nothing |

Every patch in all three is a defect a conforming elaborator rejects — a
declaration read before it appears, `$fatal("...")` with a string where the
finish number goes, an asynchronous reset arm testing a signal absent from
its event list. None is a workaround for a limitation of this tool. That
distinction is worth keeping sharp: it is the difference between "the design
was wrong" and "our frontend is incomplete", and the second would be a threat
to validity.

`tinytpu` earns its place partly by being the simple case: sixteen sources,
one patch, no exclusions, no configuration macros, nothing blackboxed. When a
measurement differs across the three, it is the one where the recipe cannot
be the explanation.

## Stages, and what depends on what

```
netlist ── transport ─┬─ coverage.py        modules reached
                      ├─ closure_check.py   discharged / trust base
                      ├─ constraint_table.py  the input-side table
                      └─ transport_report.py  reach and blocking reasons
        └─ entailment ─── entailment.py     would a module-only spec imply it
```

`netlist` is the only stage that is not `veval`. Transport and entailment
both take the netlist and one boundary specification; the analyses are pure
data processing over their text output and cost nothing.

Two stages are *not* in the runner yet and are run by hand: `drift`, which
needs a second netlist built from a modified upstream, and the proof-side
`evaluate` without `--entailment`. Both should move in.

## Conventions that are load-bearing

- **`--min-signals` must be at least 3.** Clock and reset arrive at every
  module, so at 1 nearly everything counts as covered — the chip alone
  appears to reach 69 of 74 modules, which is an artefact of the criterion
  rather than a result.
- **`proved-with-bound` is not a proof.** Only k-induction results are.
- **Published runs are uncapped.** `--memory` and the scheduler's `RLIMIT_AS`
  exist so the campaign is safe to run and so an evaluator on a smaller host
  degrades gracefully; the numbers in the paper come from runs where the tail
  attempts were allowed to finish. State the platform, not a requirement.
- **A lookup written as a loop over a design-sized container, inside a loop
  over signals, is the bug.** This shape has now cost three separate runs:
  the original `connectionMap` walked the whole invariant per instance and
  never finished on PLENA; the sequential-witness search scanned the whole
  delayed-drive map per frontier signal and turned a 5m39s chip transport
  into one still running after half an hour; and the same search then scanned
  the whole alias map per refused signal, which produced a 60-minute timeout
  with a zero-byte output file. Each time the fix was the same — invert the
  map once, outside both loops — and each time it was found by reading the
  code rather than by profiling, because the symptom (a run that does not
  finish) is identical to the symptom of a design that is simply large. The
  habit: before running anything chip-wide, grep the new code for a `for`
  over `aliases`, `invar`, `drives` or `edges` and check what encloses it.
  The fourth appearance was not an index at all but the same shape once
  removed: the sequential search was run per (property, instance, signal)
  triple when it depends only on the signal — 1,330,443 searches over 123
  distinct signals. Ask what a computation actually depends on, then key it
  by that.
- **A known-answer case must copy a shape off real RTL, never invent one.**
  Twice in one day a unit corpus certified code that found nothing on the
  chip, because the case had been built to the code's assumptions:
  `reason_unit.sv` wrote its register as `staged <= wide`, the one form whose
  elaboration needs no auxiliary wire, so a search that could only follow
  auxiliary-free registers passed; and `crossclock_unit.sv` puts both modules
  under one parent, where a clock has the same name at both levels, so a
  domain test that compared names rather than nets passed. Both bugs were
  found on PLENA, by numbers that were obviously wrong (0 of 25, then 25 of
  25 cross-clock on a single-clock chip) rather than by the tests.
  `test/tools/register_shapes.sv` exists for the first of these, and its
  header records where each shape was copied from.
- **One row per (root, instance), because that is what the pair is.** An
  instance is tried from every ancestor the search passes through, so the
  same pair used to be evaluated once from the boundary and again from each
  level between — 26,086 rows for 13,050 pairs at the `mcu` boundary alone.
  It never moved a count, since landings are counted as a set, but it breaks
  the manifest, whose whole claim is that every candidate pair appears
  exactly once, and it makes `prove` attempt the same obligation twice. The
  shallowest route survives: its names are in the scope the specification a
  reader will open is written in. Two routes disagreeing on the verdict would
  be a finding rather than bookkeeping, so it is reported rather than
  resolved quietly — measured across five boundaries, zero.
- **The netlist is not byte-reproducible, and the frozen artefact is the
  FILE.** Regenerating PLENA's netlist from the same tree gives a file of the
  same size whose sorted lines are identical, differing only in the order of
  two independent `assign` statements in one module. The same tree at two
  different paths gives identical output, so this is not run-to-run
  randomness — something upstream orders by a path-dependent key. The designs
  are equivalent, and it was checked rather than assumed: all ten boundaries
  re-transported against the regenerated netlist give byte-identical certified
  sets (337 + 459 = the frozen 796). State reproduction as "up to the order of
  independent continuous assignments", never as byte-identical.
- **Upstream trees under `benchmark/` may already carry our fixes.** PLENA's
  does — it was patched in place months before the runner learned to work on
  its own copy. So the runner *ensures applied* rather than applies: a patch
  that reverse-applies cleanly is already present; otherwise it is applied; if
  neither works the run stops. A blind `patch --forward` prompts for a
  filename and exits non-zero, which is why that path had never once run to
  completion.
- **The frozen corpus is `benchmark/PLENA/spec/constraints.tsv`.**
  `scripts/constraint_table.py` errors — not warns — if a specification
  contains a property with no class, or the inventory names one that no
  specification declares. A table that silently stops being exhaustive is
  worse than no table.
