# ConsFlow one-click artifact

`run_experiment.sh` takes a Verilog design, boundary specification, and explicit experiment budget. It builds when necessary, makes the netlist, runs transport plus a matched top-level baseline, and writes a report, six tables, and optional CSV-derived figures under `artifact/runs/<run-id>/`.

There is deliberately no package-wide memory default. Every result is about the particular `timeout / memory / cores` passed for that benchmark. The driver remains serial; a core count above one is CPU affinity and is stated as not exploited in every caption.

## Container

Build from the repository root:

```bash
artifact/oneclick/build_image.sh --tag consflow-artifact
```

The build helper creates and removes a temporary context containing the source, three benchmark inputs, and exactly the frozen E4/redemption ledger records consumed by the paper-table generators. It does not scan or package disposable solver work directories. The image pins Slang `v7.0`, Spot `2.11.6`, cvc5 `1.2.0`, and OSS CAD Suite release `2025-06-04` (suite build `20250604`). Its frozen records live at `/artifact/frozen/`, owned by the image and read-only to the unprivileged artifact user. No validation step uses a file hash.

Run from the repository root with the three writable output locations mounted;
the image never writes `/artifact/frozen/`.

```bash
mkdir -p artifact/runs log/runs Result/runs
```

Run Round 0 first. It starts no solver: it regenerates the historical tables from `/artifact/frozen/` and compares their bytes with the shipped tables; derived CSV/SVG outputs are compared with the image's frozen goldens.

```bash
docker run --rm --name consflow-round0 \
  -v "$PWD/artifact/runs:/work/veval/artifact/runs" \
  -v "$PWD/log/runs:/work/veval/log/runs" \
  -v "$PWD/Result/runs:/work/veval/Result/runs" \
  consflow-artifact round0
```

The resulting `artifact/runs/round0-*/ROUND0.md` says `PASS` only after every checked table and figure matches. The frozen ledger is never a run target; new ledgers land under `log/runs/<run-id>/` and `Result/runs/<run-id>/`.

## Round 1: tiny-tpu

The two required Tiny runs are separate measurements:

```bash
docker run --rm --memory=40g --cpuset-cpus=0-7 \
  -v "$PWD/artifact/runs:/work/veval/artifact/runs" \
  -v "$PWD/log/runs:/work/veval/log/runs" \
  -v "$PWD/Result/runs:/work/veval/Result/runs" \
  consflow-artifact \
  artifact/oneclick/run_experiment.sh --bench tiny-tpu \
  --memory 32 --cores 8 --timeout 60 --run-id tiny-32g-8c

docker run --rm --memory=8g --cpuset-cpus=0 \
  -v "$PWD/artifact/runs:/work/veval/artifact/runs" \
  -v "$PWD/log/runs:/work/veval/log/runs" \
  -v "$PWD/Result/runs:/work/veval/Result/runs" \
  consflow-artifact \
  artifact/oneclick/run_experiment.sh --bench tiny-tpu \
  --memory 4 --cores 1 --timeout 60 --run-id tiny-4g-1c
```

The 32 GiB / 8-core run is approximately 40 minutes on the ruled setup. The small-budget run is not an error case: its top-level result is budget-relative while local checks may still decide. Each `SUMMARY.md` prints the exact budget, matched baseline table, per-intent counts, claim boundary, table/report links, and any figures or a named skip reason.

To exercise the supplied-design route, use Tiny's own inputs under a fresh name:

```bash
docker run --rm --memory=8g --cpuset-cpus=0 \
  -v "$PWD/artifact/runs:/work/veval/artifact/runs" \
  -v "$PWD/log/runs:/work/veval/log/runs" \
  -v "$PWD/Result/runs:/work/veval/Result/runs" \
  consflow-artifact \
  artifact/oneclick/run_experiment.sh \
  --verilog benchmark/tiny-tpu/netlist/design.v \
  --spec benchmark/tiny-tpu/spec/tpu_spec.sv --top tpu_spec --name tiny-tpu-copy \
  --memory 4 --cores 1 --timeout 60 --run-id tiny-copy-4g-1c
```

Compare the three ledgers with the N5 tool; it prints parity or the first real difference and never edits the reference:

```bash
python3 test/tools/n5_ledger_diff.py \
  log/runs/tiny-4g-1c/tiny-tpu log/runs/tiny-copy-4g-1c/tiny-tpu-copy
```

## Round 2: coral-npu and PLENA_full

Coral and PLENA do **not** inherit Tiny's 32 GiB / 8-core condition. Pass the approved budget for the specific benchmark and arm explicitly; the driver has no benchmark preset and records it in `steps.log`, `command.txt`, every table caption, and `SUMMARY.md`.

The shipped ledgers distinguish their historical standards: coral production rows record a 60-second per-obligation limit but not a uniform memory-cap string; PLENA production rows record 60 seconds / 32 GiB; the redemption arms are separate measurements (coral 181/190 GiB, PLENA 180/185 GiB, and the PLENA whole-chip arm 1800 seconds / 205 GiB). Those larger redemption arms are included as frozen evidence only: this artifact's live safety guard refuses any new run above 128 GiB.

For normal formal reproduction, coral takes roughly 28 hours and PLENA's module side roughly 5 hours at their ruled benchmark-specific conditions; the top baseline adds its own attempts. After each fresh run, compare against the corresponding shipped ledger and retain `PARITY PASS` or `PARITY FAIL` rather than explaining a difference away:

```bash
python3 test/tools/n5_ledger_diff.py /artifact/frozen/log/coral-npu log/runs/<id>/coral-npu
python3 test/tools/n5_ledger_diff.py /artifact/frozen/log/PLENA_full log/runs/<id>/PLENA_full
```

## Resource and output contract

- The tool's per-attempt `--prove-memory` is paired with a whole-step cgroup when available, otherwise `prlimit`. `steps.log` and every caption state the actual method.
- A process-tree monitor records `resource-samples.tsv` and stops a run at 128 GiB. This is a hard safety ceiling, not an experimental budget recommendation.
- At least 40 GB host RAM is needed for the normal 32-GiB Tiny arm; the 4-GiB arm needs less. The optional 200+ GiB redemption measurements are frozen inputs, not live commands. Allow about 30 GB disk for the coral ledger plus outputs.
- `--figures` uses only emitted CSVs. If matplotlib is unavailable, `figures/SKIPPED.md` names the reason.

The image build is in scope; publishing `consflow-artifact` is not.
