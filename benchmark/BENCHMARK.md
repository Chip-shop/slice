# The benchmark

## Units

A benchmark is **one top module** plus the intent stated at its boundary.
Four of them today, all cut from the same design:

| | top | intent | 类 |
|---|---|---|---|
| `PLENA_full` | the whole chip | 82 | 11 |
| `PLENA_systolic` | the systolic array | 7 | 2 |
| `PLENA_mcu` | the matrix compute unit | 9 | 3 |
| `PLENA_fp_sfu` | the scalar special-function unit | 9 | 6 |

**They share `PLENA/design/` and they are nested** — the MCU sits inside the
chip. So their results are four views of one design, not four independent
designs, and their per-benchmark numbers must never be summed as if they
were. Adding across nested views is how a binding census once came out at
1,027,652 when the design has 519,781.

Each keeps its own `spec/constraints.tsv`; there is no combined inventory.

## Layout

```
PLENA/design/rtl/       how the netlist is obtained — patches, recipe
PLENA/design/netlist/   the netlist — the tool's input, shared by all four
PLENA_<name>/spec/      the intent — the tool's other input
PLENA_retired/          benchmarks we withdrew, kept and excluded from every number
```

**The tool's input is a netlist, not "a netlist from Yosys".**
`design/rtl/` records how we obtained ours so the result is reproducible;
anyone may substitute a netlist from another synthesiser. That separation is
also what makes a "different synthesiser, same landings" check possible.

| | tracked | why |
|---|---|---|
| `design/rtl/*.patch`, `netlist.sh` | yes | an experiment whose actual input is not in version control cannot be read back correctly — the drift mutation lived in a scratch directory for a week and its results were repeatedly explained with the wrong patch |
| `design/rtl/src/` | no | borrowed, no licence to redistribute |
| `design/netlist/` | no | derived; rebuild from the two above |
| `*/spec/` | yes | this is the artifact |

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

| | upstream | state |
|---|---|---|
| `coral-npu` | public | 2 spec entries; the first whose evidence is an approved external standard rather than the design itself |
| `tiny-tpu` | public | netlist recipe only |

coral-npu exists to close the gap PLENA cannot: a rule read out of an
implementation and then proved against that implementation is close to
circular, and PLENA shipped no architecture document.

Our own known-answer corpora are **not** here — they belong to the tool and
live in `test/tools/`.
