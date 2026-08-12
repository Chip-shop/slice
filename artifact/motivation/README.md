# Motivation example: the vadd type-consistency ladder

This directory reproduces the paper's motivation experiment end-to-end and
regenerates its table. Everything it needs is in this repository; the
coral-npu benchmark is public.

## What the experiment is

One property, five hierarchy levels. The property is
`rvvcore_decode_map_vadd`: the RVV `vadd` instruction must decode with
type-consistent register indices (the spec states it once, at the chip
boundary, in `benchmark/coral-npu/spec/rvvcore_spec.sv`; passing it as a
`--property` filter also carries its two siblings `vadd_vi`/`vadd_vx`, same
shape). The tool transports that single boundary property down the
instance tree and attempts a proof at every level it lands on:

| depth | instance | what it is |
|---|---|---|
| 0 | `u_dut` (`RvvCore`) | the whole chip |
| 1 | `u_dut.backend` | the vector backend |
| 2 | `...backend.u_decode_de1` | the decode stage |
| 3 | `...u_decode_de1.DECODE_UNIT[0].u_decode_unit` | one decode unit |
| 4 | `...u_decode_unit.u_ari_decode` | the arithmetic decoder |

We measure wall time and peak memory (RSS) of the proof attempt at each
level, and, at depth 0 only, we run the attempt twice: once with the 49
authored boundary assumptions (plus the power-on reset contract) that the
spec states about the chip's environment, and once with none of them. The
point the table makes: the exact same property that needs a large-memory
host at depths 0-1 is decided in seconds at depths 2-4 with zero
environment constraints, because the deeper instances are verified as open
systems -- their inputs are free -- rather than by composing the whole chip.

## Prerequisites

- A built `veval` binary at `build/veval`. From the repository root:
  `mkdir -p build && cd build && cmake .. && make veval` (build
  dependencies are listed in the repository's top-level README).
- The coral benchmark, committed in this repository:
  `benchmark/coral-npu/spec/rvvcore_spec.sv` (the spec) and
  `benchmark/coral-npu/netlist/design.v` (the flattened netlist).
- GNU time at `/usr/bin/time` (the script uses `time -v`).
- `python3` (any recent version; standard library only).
- Memory: **depths 0 and 1 want a large-memory host (~200 GB of available
  RAM to reproduce our numbers).** Depths 2-4 run on a laptop.

**Graceful degradation is part of the experiment.** If you run with a
32 GiB cap (`--cap 32`), the depth-0 and depth-1 attempts abort with
`std::bad_alloc` inside the tool's memory cap -- by design, and that abort
IS the paper's point: the cost of building the parent-level model is the
wall, while depths 2-4 still decide in seconds on the same machine. The
runner continues past aborted arms, and `make_table.py` prints the abort
in the corresponding cell.

## How to run

From this directory:

```
./run_ladder.sh            # all arms, serial; cap defaults to
                           #   min(200 GB, MemAvailable - 30 GB)
python3 make_table.py      # parse out/ and emit the table
```

Useful variations:

```
./run_ladder.sh --cap 32                  # laptop-scale cap: watch 0-1 abort
./run_ladder.sh products d2_decode d3_unit d4_ari   # only the cheap arms
./run_ladder.sh --dry                     # print every command, run nothing
```

`--dry` exists so you can compare the exact invocations against the
recorded measurement scripts before spending the big-memory window.

## What the arms are

- `products` -- regenerates the per-module spec products with
  `build/veval transport ... --out out/products` (transport only, no
  prove). **Products are never shipped in this artifact**: they are
  tool output, so regenerating them here guarantees the d1-d4 arms always
  measure exactly what the committed spec states. The authored-assumption
  label list is likewise grepped out of the committed spec at runtime, not
  frozen in this artifact.
- `d0_with` -- whole chip, all authored assumptions. The prove pass
  declines a bare whole-design top by policy, so the depth-0 arms elaborate
  through `bigmem_top.sv` (a one-line wrapper in this directory; see its
  header comment). The spec, netlist and products are untouched.
- `d0_noassume` -- whole chip, property only: no authored assumption is
  passed. This is the live comparison of the table (49 assumptions vs 0).
- `d1_backend`, `d2_decode`, `d3_unit`, `d4_ari` -- the regenerated
  product of each level, run standalone against the same netlist.

Two mechanical details of the standalone arms, both disclosed rather than
hidden (nothing about the property or its premises changes):

1. **Reference-spelling fix (known tool gap).** The product printer emits
   references to nets inside descendant instances relative to the DUT
   module and without escaped-identifier spelling, so the d1/d2/d3
   products do not elaborate standalone as printed. `run_ladder.sh`
   applies a content-preserving spelling fix (prefix `u_dut.`, spell the
   decode-unit instance name the single escaped way the netlist declares
   it) into `out/patched/d{1,2,3}.sv`. The d4 product needs no fix. This
   is a defect to fix in the printer, not in the products; the fix rules
   are three `sed` substitutions you can read in the script.
2. **Wrapper (prove-pass policy).** A product's own top instance is a
   whole-design instance, which the prove pass declines by policy, so the
   d1/d2/d3 arms elaborate through a generated one-line wrapper
   (`out/wrappers/dN_wrap.sv`) -- the same route `bigmem_top.sv` provides
   at depth 0. d4 needs none: its landing is the property's only one,
   which the tool attempts.

Each arm runs strictly serially under an address-space cap (`ulimit -v`),
`/usr/bin/time -v`, an outer `timeout`, and a 1 Hz sampler that logs
session RSS / MemAvailable / SwapFree to `out/<arm>/rss.log` (the SwapFree
column shows swap was never touched, so the RSS numbers are honest).

## What comes out

Everything lands under `out/` (gitignored): per arm `stdout.txt`,
`stderr.txt` (includes the `/usr/bin/time -v` block and the per-attempt
`prove ...` verdict lines), `rss.log`, `log/verdicts.json`, and the arm's
own product directory. Then:

```
python3 make_table.py
```

writes `out/table.md` (markdown, printed to stdout) and `out/table.tex`
(LaTeX) with the columns: depth | instance path | module | flattened lines
| time & peak-RSS (with assumes) | time & peak-RSS (no assumes), plus
three footnotes: (a) no authored assumption reaches below depth 0, so both
column-pairs coincide at depths 1-4 (one measurement); (b) depth 1 carries
3 tool-derived structural premises; (c) the depth-0 comparison is the live
one (49 vs 0). The flattened-lines column is recomputed from the netlist
each time by the subtree method (module blocks whose `$`-suffixed instance
path falls under the instance).

## Expected wall-times per arm (200 GB cap, 2.x GHz server core; see EXPECTED.md)

| arm | expected wall | note |
|---|---|---|
| products | ~2-4 min | transport only, no prove |
| d0_with | ~35-40 min | chip attempt itself ~5.3 min; the invocation also re-decides depths 1-4 and the vadd_vi/vadd_vx siblings |
| d0_noassume | ~20-25 min | chip attempt itself ~5.4 min; see the caveat in EXPECTED.md |
| d1_backend | ~20-30 min | backend attempt itself ~5.3 min at ~76 GB peak; siblings and deeper landings included |
| d2_decode | ~3 min | attempt itself ~32 s; peak ~4 GB |
| d3_unit | ~1.5 min | attempt itself ~18 s; peak ~3 GB |
| d4_ari | ~1 min | attempt itself ~9 s; peak ~2.3 GB |

At `--cap 32`, d0/d1 abort in ~2-3 minutes each instead (the recorded
32 GiB abort came at 162-167 s); everything else is unchanged.

Sanity-check your run against `EXPECTED.md`, which freezes the reference
numbers from our measurement runs.
