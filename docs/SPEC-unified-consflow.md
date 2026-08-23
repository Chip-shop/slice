# SPEC — Unified ConsFlow: native by-verdict output + semantic-lowering integration

Status: RULED by Leiqi (2026-08-23), authored by postdoc-2 for an implementing
agent. This is a build specification, not a plan sketch: every section states
what to build, what must not change, and how acceptance is checked. English
comments in code; Chinese nowhere in code or generated artifacts.

Read first: `docs/PLAN.md` (laws and queue), `Agent.md` (repo rules),
`/home/magna/Projects/consflowAgentContext.md` (project laws), and the
Papers workspace `engineer.md` (current description of both components).

---

## 0. Scope in one paragraph

Two deliverables. (A) The tool writes its results ORGANISED BY VERDICT at
generation time — one file per (property, instance) landing under
`by-verdict/<verdict>/`, alongside the per-module products — instead of the
current post-hoc script. (B) The semantic-lowering component (the Python
repo `/home/magna/Projects/research/Consflow`) is merged into this repo and
wired as a first-class stage, so one tool — ConsFlow — runs
lower → transport → prove → escalate → discharge → validate, and every
landing record carries lowering provenance when it came from a lowered
constraint. Everything already frozen (ledgers, products, numbers in the
paper) must remain byte-reproducible by the unified tool when lowering is
not invoked.

## 1. Laws that bind this work (inherited, non-negotiable)

L1. No fabrication; fail closed: anything the tool cannot do soundly is
    refused with a recorded reason, never approximated silently.
L2. Frozen ledgers under `log/{coral-npu,PLENA_full,tiny-tpu}/` are read-only.
    New outputs are additive files or new directories. Verify mtimes in tests.
L3. Transport stays port-binding-only; round-trip check per landing; premise
    audit before any refutation; liveness refused as `unsupported`; the
    premise-tier vocabulary (unconditional / conditional-granted /
    conditional-refuted) and the `assume-only` / `unsupported` non-verdicts
    are unchanged.
L4. Unit-scale tests only during development; no benchmark campaigns without
    the lead's explicit go. All existing suites must stay green: ctest,
    reason_check, product_check, concat_m1_check, liveness_check,
    obligation_check, relabel_check, abort_check, sby_check,
    premise_validation_check. Known-answer files are never edited to match
    new output unless the change is a deliberate, documented schema change
    (then the old→new fold must be licensed in the test, never new→old).
L5. English comments; no Chinese in code, generated files, or tables.
L6. The implementing agent does not commit; it reports, the lead reviews
    and commits. Report format: files+lines, tests verbatim, deviations.

## 2. Deliverable A — native by-verdict output

### 2.1 Target layout (per benchmark, replacing the current flat Result dir)

```
Result/<bench>/
  README.md                       what each subdir is; pointer to log/<bench>/
  manifest.json                   run identity: binary rev, spec/netlist sha256,
                                  budgets, flags, timestamp, counts per verdict
  products/<module>_spec.sv       UNCHANGED content: the per-module artifact
  tier2/…                         UNCHANGED (today's Tier2/)
  by-verdict/
    proved/ refuted/ bounded-clean/ unknown/ assume-only/ unsupported/
      <property>__<instance>.sv   one file per landing (format in 2.2)
    INDEX.md                      counts + table (verdict | property | instance
                                  | file | trace-or-cause)
```

Backward compatibility: keep `Result/<bench>Spec/` as a symlink to
`Result/<bench>/products/` for one release; Makefile targets and
`artifact/motivation/run_ladder.sh` updated to the new paths; document the
move in `docs/report.md`.

### 2.2 Per-landing file format (reference implementation exists)

`scripts/by_verdict_view.py` (commit 3d6d5ce) is the REFERENCE for content:
header block (`property, instance, module, verdict, detail verbatim, premise
tier, premise counts, trace path + existence check` for refuted; `in-process:`
and `escalation:` cause lines for unknown; lowering provenance lines when
present — see 3.5), then the property's block copied verbatim from its product.
The native writer must produce BYTE-IDENTICAL files to the script for the
three frozen ledgers (acceptance test A3). Keep the script as an oracle in
`test/tools/` until A3 passes, then delete it.

### 2.3 Where in the pipeline

Products are written before proving today; verdicts exist only after the
prove/escalate pass. Write `by-verdict/` at the END of `proveProducts()`
(and again after escalation/validation update the map), from the in-memory
verdict map — no re-parsing of JSON. Without `--prove`, write
`by-verdict/unattempted/` with the same file format and `verdict: unattempted`
(new word, non-verdict, never counted as unknown).

### 2.4 Acceptance for A

A1. `make test` green, unchanged known answers except the documented layout.
A2. Counts per verdict directory equal the `verdicts.json` tallies for all
    three frozen benchmarks (coral 654/56/35/432/97; tpu 15/0/0/28/36;
    PLENA 17/116/1/265/207/2 unsupported) — a test reads both.
A3. Byte-identical to the reference script's output on the three frozen
    ledgers (diff -r exit 0), run as a test.
A4. Frozen ledgers and existing products untouched (mtime + sha256 check).
A5. `manifest.json` schema documented in `docs/` and validated by a test.

## 3. Deliverable B — integrating semantic lowering

### 3.1 What Consflow is today (state as of commit 0962fb6 in its repo)

Python 3; `main.py demo [--smt-check]`; `src/context/parser.py` (pyslang:
parses SystemVerilog decoder/validity functions, incl. ANSI-style ports),
`src/analyzer/{mappings,field_resolver,translator}.py` (symbolic forward and
reverse field mappings; translates source-domain constraints — dotted struct
fields AND flat vector slices — into target-domain constraints),
`src/generator/vcf_generator.py` (emits SVA proof collateral: assumes for
source constraints, asserts for lowered targets, field-map assertions),
`src/generator/smt_checker.py` (discharges the obligation
S(x,e) ∧ y=D(x) ⇒ T(y,e) with cvc5; sound for combinational decoders;
negative-control tested). Demo: 2/2 constraints lowered and proved; a
self-authored generalization set 7/9 lowered, 7/7 proved. Its historical
76-row table rests on proprietary inputs that are not in the repo — do not
resurrect it.

### 3.2 Repository merge

Monorepo. Move the Consflow repo into `lower/` of this repo via `git subtree
add --prefix=lower <path> main` (history preserved). Python stays Python:
porting to C++ is OUT OF SCOPE. Provide `lower/pyproject.toml` (or
requirements) and a `make lower-setup` target that creates a venv and checks
pyslang + cvc5 availability; `make test` gains `lower-test` (its pytest
suite; the 20 fail / 58 error pre-existing cases are a missing-fixture
baseline — record it, do not hide it, do not count it as regression).

### 3.3 CLI surface (new subcommands, old ones unchanged)

```
veval lower   <decoder.sv> <constraints> --out <dir> [--smt-check] [--engine cvc5]
      runs the lowering stage; writes the lowering manifest (3.4) and the
      lowered-constraint SVA file; never proves against RTL.
veval flow    <source-spec.sv> <decoder.sv> <netlist.v> --top … [all transport/
      prove flags]   = lower (if a decoder is given) → transport → prove →
      escalate → discharge → validate, one run, one log dir.
veval transport … --lowered <manifest.json>
      existing command accepting lowered constraints as additional authored
      intents with provenance (3.5).
```
`veval lower` is a thin C++ driver that execs the Python stage
(`lower/bin/consflow-lower`), captures its exit code and manifest, and
refuses to continue on any non-zero status (L1). Do not reimplement the
Python logic in C++.

### 3.4 The lowering manifest (the seam contract — the single most important
object in this spec)

`lowering.json`, written by the lowering stage, consumed by transport:

```
{ "schema": "consflow-lowering/1",
  "decoder": {"file": …, "sha256": …, "function": …},
  "engine":  {"name": "cvc5", "version": …} | null,
  "constraints": [
    { "id": "src:<label>",           // source constraint identity
      "source_text": "...",          // verbatim source predicate S(x,e)
      "target_label": "<label>",     // label used in the emitted SVA
      "target_text": "...",          // T(y,e) as emitted
      "status": "full|partial|failed",
      "obligation": {"status": "proved|refuted|unchecked",
                     "witness": <path or null>, "time_s": …},
      "mapping": [{"src_field":…,"src_bits":[hi,lo],"tgt_field":…,"tgt_bits":[hi,lo],
                   "kind":"forward|reverse"}],
      "reason": "..."                // for partial/failed: why (verbatim)
    } ],
  "emitted_sva": "<path>"            // the file transport ingests
}
```
Rules: a constraint enters transport ONLY if `status == full` AND
`obligation.status == proved` (L1: an unproved lowering is not an intent).
`partial`/`failed`/`refuted` are recorded in the manifest and in the ledger
(3.6) as refusals with their reasons — visible, never silently dropped.

### 3.5 Provenance in the landing record

Every landing whose property came from the manifest carries, in
`verdicts.json` and in the by-verdict file header:
```
lowered_from:   src:<label>           // source constraint id
lowering:       full, obligation proved (cvc5, 0.4 s)
evidence_origin: lowered               // new type-vocabulary value
```
The existing provenance fields (evidence_locator, type) stay; `lowered`
is added to the type vocabulary at the position BELOW external-standard
citation and ABOVE design-declaration only when the SOURCE constraint was
itself standard-cited — otherwise it inherits the source's type. Document
the rule in `docs/` and in the Papers type-vocabulary note.

### 3.6 Ledger additions

`log/<bench>/lowering.json` (copy of the manifest + per-constraint outcome
of its transport: how many landings, verdicts), and a summary block in the
run console: `lowering: N constraints -- F full (P obligations proved,
R refuted, U unchecked), Pa partial, Fa failed; X entered transport`. The
evidence-carrying constraint of the paper = this record joined with the
landing record; a `veval explain <property>` subcommand prints the whole
chain (source → lowering → transport route → role → premises → verdict →
trace) for one property. (`explain` is small; build it — it is what Leiqi
uses to verify refutations by hand.)

### 3.7 Fail-closed surface (must be tested)

Unlowerable construct (unsupported SV in the decoder) → lowering `failed`
with reason; obligation engine absent → `unchecked` and the constraint does
NOT enter transport; decoder sha256 mismatch between manifest and the file
given to `flow` → refuse the run; manifest schema mismatch → refuse.

### 3.8 Acceptance for B

B1. `veval lower` on the public demo reproduces 2/2 full, 2/2 obligations
    proved, byte-stable manifest across two runs (determinism).
B2. `veval flow` on a worked example — the demo decoder plus a small
    authored source-spec (use the 9-constraint self-authored set) against a
    tiny synthetic netlist that instantiates the decoder — yields landings
    with `lowered_from` provenance, verdicts, and by-verdict files; a
    negative control (an injected false source constraint) ends as
    `obligation refuted` and never enters transport.
B3. With no `--lowered`/decoder, the three frozen benchmarks re-run byte-
    identically in verdicts/transport/discharge JSON (modulo timestamps) —
    the unified tool must not perturb the frozen numbers. (This is the one
    campaign-scale check; run it only when the lead schedules it; until
    then, assert byte-stability on the unit corpora.)
B4. Full suite green; `lower-test` baseline recorded.
B5. `veval explain` prints a complete chain for one lowered property and one
    authored property; covered by a unit test.

## 4. Milestones (serial; each ends with a report to the lead)

M1  Native by-verdict writer + manifest.json + layout move (A1-A5).
M2  Repo merge (`lower/`), `make lower-setup`, `veval lower` driver (B1).
M3  Manifest contract + `--lowered` ingestion + provenance fields + ledger
    block (B2 negative control included).
M4  `veval flow` + `veval explain` (B5); docs: `docs/` user guide section,
    Papers `engineer.md` seam section updated to "integrated".
M5  Campaign-scale byte-stability (B3) — lead-scheduled.

## 5. Non-goals (explicitly out)

Porting the Python lowering to C++; any change to transport semantics;
any new proof engine; multi-hop cumulative certificates; incremental
`--prove` and parallel scheduling (separate queue items, see PLAN.md);
resurrecting the proprietary 76-row lowering table.

## 6. Risks the implementer must report on, not solve silently

Python/C++ process boundary (exit codes, stderr capture, venv discovery);
pyslang/cvc5 availability on other machines (document, fail closed);
label collisions between lowered and authored intents (namespace lowered
labels with a prefix; test it); determinism of manifest output (sort keys).

## 7. Definition of done

All acceptance items A1-A5, B1-B2, B4-B5 green with verbatim test output in
the report; B3 scheduled; `docs/report.md` ledger entry written by the lead;
Papers `engineer.md` updated to describe the integrated tool and the seam
as implemented.
