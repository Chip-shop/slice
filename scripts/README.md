# Scripts

Production lowering and verification are implemented in C++ under `src/`.
The main user commands are `veval lower`, `veval check`, and `consflow_check`.

| Area | Purpose |
|---|---|
| `experiments/evaluate.sh` | Prepare, run and summarize an experiment using native helpers. |
| `experiments/hwmcc_matrix.sh` | Run the container-based resource-controlled matrix. |
| `containers/` | Build and launch the runtime image. |
| `paper_figures/`, `plot_evaluation.py` | Read measurements and render paper figures. |
| `engine_adapter.py`, `engines/`, `sby_engine.py` | Python compatibility adapters and the independent test oracle for the native runner. |
| `consflow_jobs.py`, `consflow_product.py`, `consflow_contract.py` | Compatibility readers/generators used to check the native implementation. |
| `consflow_lift.py`, `local_contracts.py`, `consflow_local_contracts.py` | Existing lift/contract interchange helpers and reporting compatibility. |
| `consflow.py`, `table.py`, `reach_table.py`, `reason_check.py` | Read existing generation/results and check summaries. Embedded `run`/`baseline` are retired. |
| `sva_*`, `devdeps.py` | Developer checks for SVA support and conversion; used by `make devcheck`. |
| `genbase_numbers.py` | Read existing generation-baseline evidence; used by `make audit-generation-baseline`. |
| Other `experiments/` scripts | Named benchmark studies and saved-campaign analysis. They are not required to compile or run the tool. |

The dated N6–N9 launchers, old in-process redemption/E4 runners and the original
SBY escalation driver were removed on `clean`. Their history is available in
Git; they must not be used to start a new experiment. Saved results are not
removed by this source cleanup.

The separate inference, BMC and context-expansion prototypes are retained only
in the local, Git-ignored `research-extras/` directory. They are not needed by
these runtime scripts.
