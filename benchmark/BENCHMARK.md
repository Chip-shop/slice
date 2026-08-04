# The benchmark

## Units

A benchmark is **one top module** plus the intent stated at its boundary.
Six of them today: four cut from one design (below), plus the two public
subjects of "The other subjects":

| | top | intent | 类 |
|---|---|---|---|
| `PLENA_full` | the whole chip | 203 | 7 |
| `PLENA_systolic` | the systolic array | 9 | 2 |
| `PLENA_mcu` | the matrix compute unit | 11 | 5 |
| `PLENA_fp_sfu` | the scalar special-function unit | 9 | 5 |

**They are four cuts of one design and they are nested** — the MCU sits
inside the chip, the systolic array inside the MCU. Each folder carries its
own identical copy of the borrowed PLENA source under `rtl/src` (the shared
`PLENA/design/` was retired 2026-08-01), but the results are still four
views of one design, not four independent designs, and their per-benchmark
numbers must never be summed as if they were. Adding across nested views
once inflated a binding census to roughly double the design's true count
(the figures themselves predate 2026-08-01 and are void; the lesson is not).

Each keeps its own inventory, and the inventory IS the specification: the
properties are grouped by kind, one section per kind, and each section's
banner carries the provenance as `// field: value` comment lines (a line of
the same shape above one property overrides the section's value there). There
is no `constraints.tsv` any more and no combined inventory — a table is read
off the corpus, so it cannot drift from it.

Every count on this page is that reading: `scripts/table.py`'s `kinds()` run
against the one specification declaring each `config.mk`'s `TOP` (measured
2026-08-02). They are counts of INTENT, so they exclude the `reset-contract`
sections: an entry there is an environment fact — what the host promises the
design about reset — and the script drops it by label, exactly as the tool
does. `PLENA_full`, `coral-npu` and `tiny-tpu` each carry one such entry, and
none of the three is counted anywhere on this page.

## Layout

```
<name>/rtl/        how the netlist is obtained — src, patches, one-command netlist.sh
<name>/netlist/    the netlist — the tool's clean input (design.v; chip.v where extracted)
<name>/spec/       the intent — the tool's other input, provenance inline
<name>/config.mk   what the tool needs to run it — SPEC/TOP/INCLUDES/PRELUDE
PLENA_retired/     benchmarks we withdrew, kept and excluded from every number
```

**The tool's input is a netlist, not "a netlist from Yosys".**
`rtl/` records how we obtained ours so the result is reproducible;
anyone may substitute a netlist from another synthesiser. That separation is
also what makes a "different synthesiser, same landings" check possible.

**Subtree netlists are extracted, never synthesised standalone.** A
submodule synthesised as its own top takes its DEFAULT parameters, and the
chip does not use the defaults: standalone `fp_sfu` came out 16 bits wide
against the chip's 12, and the standalone systolic array came out larger
than the whole chip. So `PLENA_systolic`, `PLENA_mcu` and `PLENA_fp_sfu`
synthesise the chip whole (`netlist/chip.v`) and cut their module's closure
out of it with `rtl/subtree.py`, top renamed to the plain module name.
Parameters are exact by construction, and the acceptance check is that the
extracted top's ports match the chip netlist's specialised module
port-for-port.

| | tracked | why |
|---|---|---|
| `rtl/*.patch`, `rtl/netlist.sh` | yes | an experiment whose actual input is not in version control cannot be read back correctly — the drift mutation lived in a scratch directory for a week and its results were repeatedly explained with the wrong patch |
| `rtl/src/` | no | borrowed designs carry no licence to redistribute (PLENA is unreleased; coral-npu and tiny-tpu are public but still not vendored) |
| `netlist/` | no | derived; rebuild from the two above |
| `spec/`, `config.mk` | yes | this is the artifact |

## What was withdrawn, and what it costs

Six boundaries were tried and withdrawn as too thin to be specifications
rather than examples: `vector_sram`, `matrix_sram`, `fp_alu`, `fp_format`,
`vmachine`, `bdb_alone`. Their intent is kept in `PLENA_retired/` and enters
no number. Keeping them is the point — "we tried this boundary and judged it
too thin" is disclosable; deleting it is not.

**One consequence has to be stated rather than discovered later.**
`vector_sram` was the only benchmark containing a blackboxed instance — two of
the three memories Yosys blackboxes sit under it. With it withdrawn,
`BLACKBOX-INTERFACE` has no target in any remaining benchmark. That code is
therefore *inapplicable to this benchmark set*, **not** absent from the design.
The distinction matters: a per-code table must say which of the two it is.

## The other subjects

| | upstream | top | intent | 类 |
|---|---|---|---|---|
| `coral-npu` | public | `RvvCore` (the chip) | 52 | 8 |
| `tiny-tpu` | public | `tpu` (the chip) | 21 | 5 |

coral-npu exists to close the gap PLENA cannot: a rule read out of an
implementation and then proved against that implementation is close to
circular, and PLENA shipped no architecture document. tiny-tpu's 21 entries
were written from zero in the B5 audit and extended since (6 → 11 → 20 → 21);
the boundary inventory for both is in `docs/benchmark-coverage.md`.

**coral-npu's chip table is the top boundary and nothing else** (ruled
2026-08-01). The folder holds a second, NESTED boundary — the arithmetic
decode unit, `spec/decode_ari_spec.sv`, 210 entries — and `config.mk` explains
how to point the tool at it. That boundary is a SECONDARY DIAGNOSTIC VIEW, in
exactly the position the three PLENA submodule benchmarks now occupy: it
exists because it is where the RVV clauses are checkable one field at a time,
it is not a transport argument (its properties stop in the single module they
wrap), and it does not enter the chip table. `scripts/table.py` enforces that
by reading kinds only from the specification declaring `config.mk`'s `TOP`.
Whoever runs the decode boundary archives its product and log first: both are
keyed on BENCH, so the second run overwrites the first, and a number that
cannot be reproduced is not a number. Nested views sit side by side and are
never added — the rule that already governs the four PLENA cuts.

Our own known-answer corpora are **not** here — they belong to the tool and
live in `test/tools/`.
