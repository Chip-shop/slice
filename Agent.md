# Agent.md — working rules for any agent in this repository

veval transports formal properties stated at one boundary of a SystemVerilog
design down its hierarchy, so each module can be verified alone. It is the
tool behind the ConsFlow ASPLOS 2027 submission. Decisions ("rulings") belong
to Leiqi; when blocked on one, record it in `docs/PLAN.md` §4 and move on —
never improvise past a ruling.

**`docs/PLAN.md` is the single current picture.** Read it first. Active
efforts have a task book in `docs/tasks/`; completed task books are deleted (their
trails live in git history).

## The three-way separation (never blur it)

| | lives in | is |
|---|---|---|
| tool | `src/`, `test/tools/` | reads netlist + Spec.sv + top; writes the product and logs |
| benchmark | `benchmark/` | six self-contained units: `rtl/ netlist/ spec/ config.mk` |
| experiment | source in `scripts/`; generated data in `experiment/` | runs, logs, products, temporary files and retained evidence share one data root |

The tool never reads experiment bookkeeping. Specs carry their own inventory
(kind sections with `// field: value` provenance comments) — there is no
side table to drift out of sync.

## Entry points

```
make run BENCH=PLENA_mcu    tool on one benchmark -> Result/<bench>Spec/ + log/<bench>/
make table                  tables from log/, via build/consflow_table
make test                   the regression corpus (42 known-answer cases)
cmake --build build -j8     build; after editing third_party/hw-cbmc/src/**,
                            first `make -C third_party/hw-cbmc/src/<dir> -j8`
                            (cmake links prebuilt .a archives, it will NOT
                            recompile them)
```

## Hard rules (each one was ruled or paid for)

1. **Code comments always English.** Docs may be Chinese.
2. **Testing uses unit corpora only.** No benchmark transports, no chip-scale
   runs, no full campaigns unless Leiqi names them. Acceptance runs need
   explicit (pre-)authorization.
3. **Spec direction:** an entry is written because this hardware OUGHT to
   have this spec — never because the implementation contains something
   statable. Method: promise list (no implementation files open) →
   provenance grading (external standard > design's own declaration > none;
   none = do not write) → only then bind signal names.
   `evidence_independence=true` only for external-document citations.
4. **Existing properties are immutable** without a ruling. Format-only moves
   must be verified byte-by-byte on the extracted property statements.
5. **Corpus iron rule:** known-answer shapes are copied off real RTL, never
   invented — an invented shape certifies a detector that finds nothing real.
   Each corpus header names where its shape came from.
6. **Subtree netlists are extracted from the chip netlist**
   (`rtl/subtree.py`), never synthesised standalone: a submodule as its own
   top takes default parameters, which is a different design (fp_sfu came
   out 16-bit against the chip's 12).
7. **Claims never mix.** The product speaks Tier-1 (compilable obligations,
   each carrying a `proof:` line) and Tier-2 (pointer notes that assert
   nothing), plus the design's own tied-off constants as a non-tier fact.
   A verdict is stated in the words of the question the user asked (Leiqi,
   2026-10-22): the task's `mode` and engine in the `.sby`, or `--engine`
   and `--bound` at the older entries, define the question, and the answer
   uses only the words that question admits. A bounded check answers
   `bounded-clean` (with its depth), `refuted` or `unknown`, never `proved`.
   A proof request answers `proved` only on the backend's complete proof
   receipt (smtbmc: basecase AND induction; abc pdr: its own proved),
   `refuted`, or `unknown` — an induction-step failure alone is not a
   counterexample. When the design was cut, `refuted` is said only after the
   counterexample is confirmed on the original model. Two NON-VERDICTS are
   never counted as undecided obligations — `unsupported` for a property no
   safety encoding can carry, and `assume-only` for a landing that is assumed
   there and discharged where it is asserted. Numbers with different
   denominators are never summed or compared bare; a summary counts each
   word in its own bucket and never folds bounded-clean into proved. The
   four PLENA benchmarks are nested views of one design — their tables sit
   side by side and are NEVER added.
8. **Report by attribution:** what was verified (with the measured numbers),
   what is blocked and by what — never a bald failure count, never an
   expected number written before it is measured.
9. **The quadratic habit:** before running anything design-sized, grep new
   code for a loop over `aliases`/`invar`/`drives`/`edges` inside a loop
   over signals; ask what the computation depends on and key it by that.
   This shape has cost four separate runs.
10. **Subagents:** always launched with `model` pinned explicitly (Opus 5;
    never Fable 5 — inheritance follows the current session model). Scope
    boundaries and acceptance criteria live in the task book; ticking an
    item requires its measured result appended.
11. **Commits:** the lead agent commits; commit often, in logical units.
    Working-tree state from subagents stays uncommitted until reviewed.
12. **Storage and checkouts (Leiqi, 2026-10-14):** all experiment-generated
    content belongs in `/home/magna/Projects/research/veval/experiment/` (singular).
    This supersedes the earlier sibling `research/eval` destination. Do not recreate
    `research/eval`, `~/experiments`, `~/veval-runs`, `research/veval-runs`, or compatibility
    symlinks. Keep only `research/veval` as a source checkout; use local branches
    and tags, not extra release worktrees. Do not automatically push. Large
    experiments are paused for the NVDLA repair (Leiqi, 2026-10-30); repair work
    and its diagnostic measurements follow `docs/spec/SPEC-transport-row-memory.md`.

13. **Experiment generation (Leiqi, 2026-10-30):** use the current software to
    generate current results. Do not embed or require the generating veval
    binary's SHA-256 in generated specifications or Jobs, or reject source
    reads and generation reuse because that binary has changed.

## Load-bearing background

- σ (port bindings) comes from `invar()`; registers live in `trans()` and
  transport must never read them — attribution may, and the separation is
  now enforced by type. Sequential search is bounded (4 hops) so REGISTERED
  means something; the bound is a disclosed criterion, not a budget.
- One row per (property, instance); the shallowest route survives.
- `bounded-clean` (the word was `proved-with-bound` until 2026-10-22) is not a
  proof; rule 7 says which words a proof request may answer with.
- The netlist is reproducible only up to the order of independent
  continuous assignments; the frozen artefact is the file.
- Frozen numbers from before 2026-08-01 (157/796/…) are void; every paper
  number comes from the next experiment round.
