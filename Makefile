# veval -- the whole flow, one entry point.
#
#   make build                 build the tool (into build/)
#   make run BENCH=PLENA_mcu   run the tool on one benchmark:
#                                product -> $(EVAL_ROOT)/Result/<BENCH>/products/*_spec.sv
#                                           (Tier-1) and
#                                           $(EVAL_ROOT)/Result/<BENCH>/tier2/*_notes.md
#                                log     -> $(EVAL_ROOT)/log/<BENCH>/transport.json
#   make run BENCH=X PROVE=1   the same, and decide every Tier-1 entry:
#                                $(EVAL_ROOT)/log/<BENCH>/verdicts.json, and a filled-in
#                                `proof:' line in each product. A refuted
#                                entry also writes the engine's own
#                                counterexample to $(EVAL_ROOT)/log/<BENCH>/cex/, which
#                                both the proof line and the record point at
#                                (the tool's `--trace-signals' caps how much
#                                of each timeframe it writes; nothing else
#                                writes a trace)
#                              PROVE_TIMEOUT=S and PROVE_MEMORY=G override the
#                                ruled per-attempt budget (60 s, 32 GB), which
#                                the tool applies on its own when neither is
#                                given. The engine is not a make variable:
#                                --prove picks k-induction, and anything else
#                                is the tool's own --engine.
#   make table                 tables from every $(EVAL_ROOT)/log/<bench>/, via
#                                scripts/table.py
#   make test                  the tool's own regression corpora, all of them:
#                                ctest (the C++ unit tests) then the six
#                                known-answer suites driven through the CLI --
#                                test/tools/config_check.py (the settings
#                                file: the file wins over the flag, the same
#                                values through either produce the same
#                                ledger, and a malformed line stops the run),
#                                test/tools/partial_reach_check.py (PART
#                                ARRIVED: the four classifications and the
#                                arrived/dropped lists they are a function
#                                of, the fixed reason vocabulary, and the
#                                soundness half -- reporting part-arrival
#                                did not widen what may be assumed),
#                                test/tools/reach_check.py (the per-entry
#                                reach report: its identity on every entry
#                                of eight corpora, that its four buckets are
#                                the same partition transport.json states,
#                                and that scripts/reach_table.py's table is
#                                a function of the file),
#                                test/tools/graph_explain_check.py (the
#                                design graph: that it is a graph, that
#                                |records| + untouched equals the ledger's
#                                record count, and A3 -- `veval explain''s
#                                chain is recoverable from records[].route,
#                                hop for hop and in its order),
#                                test/tools/decoder_reach_check.py (a
#                                constraint that only reaches the child
#                                THROUGH DECODE: blocked with binding-only
#                                transport, landed via symeval, and stated in
#                                the product over the decoded signal),
#                                test/tools/bottom_reach_check.py (the stop
#                                reasons: DISABLE-IFF-INCOMPATIBLE and
#                                NO-SAME-CYCLE-WITNESS at the record level
#                                and the signal level, read back out of
#                                reach.json, graph.json and the notes),
#                                scripts/reason_check.py (attribution codes),
#                                test/tools/product_check.py (the product's
#                                vocabulary, its split, --prove, and every
#                                generated .sv parsed by the vendored ebmc),
#                                test/tools/concat_m1_check.py (whole-
#                                member concatenation),
#                                test/tools/liveness_check.py (the liveness
#                                fail-closed refusal),
#                                test/tools/obligation_check.py (which
#                                landings are obligations: the `assume-only'
#                                status, and the whole-design landings the
#                                escalation is offered),
#                                test/tools/relabel_check.py (the
#                                relabelled-guarantee hazard: pairing by the
#                                property's sentence, and the tier a premise
#                                granted at its own driver costs),
#                                test/tools/abort_check.py (`disable iff'
#                                aborts an attempt at EVERY cycle of its
#                                window, on the assert side and the assume
#                                side alike, and W=0 shapes do not move),
#                                test/tools/premise_validation_check.py (the
#                                --validate-premises pass: every planted
#                                premise's formal obligation -- a healthy
#                                assume chain proves, a derived clamp/tie-off
#                                proves in the model it was read from, a host
#                                promise is disclosed trust, liveness is
#                                unconstructible; the hand-broken transport
#                                that must REFUTE is the premise_validation
#                                ctest, built at the validation layer's input
#                                format because the transport machinery
#                                refuses to create it) and
#                                test/tools/sby_check.py (the sby escalation
#                                engine), native_result_check.py (the retained
#                                by-verdict oracle over frozen read-only
#                                ledgers), symeval_check.py (the public
#                                ConsFlow demo plus fused unit corpus), and
#                                symeval_tier_check.py (antecedent premise
#                                tiers through checked symeval routes). Unit
#                                corpora only -- no benchmark is transported
#                                here.
#
#                              sby_check.py needs the OSS CAD Suite (sby,
#                                yosys, boolector) in ~/.local/oss-cad-suite/
#                                bin or on PATH, and REFUSES to run without
#                                it rather than reporting success for a flow
#                                nobody ran -- the same discipline
#                                product_check.py applies to the vendored
#                                ebmc. $OSS_CAD_BIN moves it.
#
# A benchmark is a folder under benchmark/ with rtl/ (patches + netlist.sh),
# netlist/ (the tool's input, regenerated by rtl/netlist.sh) and spec/ (the
# boundary specification). What the tool needs to run it -- which file is the
# specification, its top module, any include paths -- lives in the
# benchmark's own config.mk, so this file never grows a per-benchmark case.

# Experiment outputs share one ignored directory; explicit overrides remain available.
BENCH ?=
REPO_ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
EVAL_ROOT ?= $(if $(VEVAL_EVAL_ROOT),$(VEVAL_EVAL_ROOT),$(REPO_ROOT)/experiment)
OUT_DIR ?= $(EVAL_ROOT)/Result/$(BENCH)
LOG_DIR ?= $(EVAL_ROOT)/log/$(BENCH)
VEVAL := build/veval

# make run BENCH=X PROVE=1 -- decide each Tier-1 entry in the product against
# the child alone, in the same run, and write the verdict into its `proof:'
# line and into $(EVAL_ROOT)/log/<BENCH>/verdicts.json. Off by default: proving is minutes
# per module where transporting is seconds. The verdicts are merged back on
# the next plain `make run', so the product stays rebuildable in one command.
#
# The two valves are RULED at 60 seconds and 32 GB per attempt (the memory
# valve was 8 GB until the refinement round, where it was firing on attempts a
# workstation could have finished) and the tool applies both by itself, so
# neither variable is needed for a ruled run. They exist because a valve that
# cannot be moved from the entry point gets moved by editing the entry point,
# and then a run's budget is whatever the file said that day. Set them and the
# run says what it used.
#
# The BMC scout -- one bounded attempt after every unknown, ruled at bound 20
# and 30 seconds -- is likewise the tool's own default, and is turned off with
# the tool's `--scout-bound 0' rather than from here.
PROVE ?=
PROVE_TIMEOUT ?=
PROVE_MEMORY ?=
ifneq ($(PROVE),)
PROVE_FLAGS := --prove
ifneq ($(PROVE_TIMEOUT),)
PROVE_FLAGS += --prove-timeout $(PROVE_TIMEOUT)
endif
ifneq ($(PROVE_MEMORY),)
PROVE_FLAGS += --prove-memory $(PROVE_MEMORY)
endif
endif

.PHONY: build run table by-verdict symeval-test symeval-tier-test native-result-check test

build:
	cmake --build build -j$(shell nproc)

ifneq ($(BENCH),)
include benchmark/$(BENCH)/config.mk

NETLIST := benchmark/$(BENCH)/netlist/design.v

$(NETLIST):
	benchmark/$(BENCH)/rtl/netlist.sh

run: build $(NETLIST) $(PRELUDE)
	$(VEVAL) transport $(PRELUDE) $(SPEC) $(NETLIST) --top $(TOP) \
	    --verilog $(INCLUDES) \
	    --out "$(OUT_DIR)" --result-layout --log "$(LOG_DIR)" $(PROVE_FLAGS)
else
run:
	@echo "usage: make run BENCH=<benchmark>   (a folder under benchmark/)" >&2
	@exit 2
endif

table:
	VEVAL_EVAL_ROOT="$(EVAL_ROOT)" python3 scripts/table.py

# make e2e BENCH=X [RUN_ID=ID] [PROVE_TIMEOUT=S] [PROVE_MEMORY=G] [CORES=N]
#                              [ESCALATE=sby]  the end-to-end glue driver
#                              (scripts/consflow.py all): the same transport
#                              --prove --result-layout call as `make run
#                              BENCH=X PROVE=1', but into $(EVAL_ROOT)/log/runs/<ID>/X and
#                              $(EVAL_ROOT)/Result/runs/<ID>/X (never the frozen ledgers),
#                              then the matched direct-at-the-top baseline
#                              (--redeem, same budget) into
#                              $(EVAL_ROOT)/log/runs/<ID>/X-baseline, then the per-intent
#                              report.json / report.md joined from the ledgers.
#                              The driver records CORES but remains serial;
#                              one-click applies CPU affinity externally.
#                              ESCALATE=sby reproduces frozen E4 tiny-tpu's
#                              10/11 split; the no-ladder demonstration was 8/13.
RUN_ID ?=
CORES ?=
ESCALATE ?=
.PHONY: e2e
ifneq ($(BENCH),)
e2e: build
	VEVAL_EVAL_ROOT="$(EVAL_ROOT)" python3 scripts/consflow.py all --bench $(BENCH) \
	    $(if $(RUN_ID),--run-id $(RUN_ID),) \
	    $(if $(PROVE_TIMEOUT),--prove-timeout $(PROVE_TIMEOUT),) \
	    $(if $(PROVE_MEMORY),--prove-memory $(PROVE_MEMORY),) \
	    $(if $(CORES),--cores $(CORES),) \
	    $(if $(ESCALATE),--escalate $(ESCALATE),)
else
e2e:
	@echo "usage: make e2e BENCH=<benchmark> [RUN_ID=<id>] [PROVE_TIMEOUT=<s>] [PROVE_MEMORY=<GiB>] [CORES=<N>] [ESCALATE=sby]" >&2
	@exit 2
endif

# make by-verdict BENCH=X    show the native view created by `make run'.
#                              It is written during transport from the
#                              in-memory verdict map, never by reparsing a
#                              frozen ledger after the run.
ifneq ($(BENCH),)
by-verdict:
	@test -d "$(OUT_DIR)/by-verdict" || \
	  (echo "run make run BENCH=$(BENCH) first" >&2; exit 2)
	@echo "$(OUT_DIR)/by-verdict"
else
by-verdict:
	@echo "usage: make by-verdict BENCH=<benchmark>" >&2
	@exit 2
endif

symeval-test: build
	python3 test/tools/symeval_check.py

symeval-tier-test: build
	python3 test/tools/symeval_tier_check.py

native-result-check: build
	python3 test/tools/native_result_check.py

# Every known-answer suite in the repository, in the order that fails fastest.
# `test' ran reason_check.py alone until 2026-08-02, which meant the other
# three were reachable only by someone who knew their paths -- and a suite
# nobody runs from the documented entry point is a suite that is not run.
# ctest first: it needs no corpus and takes seconds. Each line stops the
# target on failure, which is what a regression should do.
# The OSS CAD Suite tools (yosys, sby, z3, yosys-smtbmc) that the SBY-side
# checks and the fast_refute CTest group call by name.
OSS_CAD_BIN ?= $(HOME)/.local/oss-cad-suite/bin
test: export PATH := $(OSS_CAD_BIN):$(PATH)
test: build
	ctest --test-dir build --output-on-failure
	python3 test/tools/config_check.py
	python3 test/tools/partial_reach_check.py
	python3 test/tools/reach_check.py
	python3 test/tools/graph_explain_check.py
	python3 test/tools/decoder_reach_check.py
	python3 test/tools/bottom_reach_check.py
	python3 scripts/reason_check.py
	python3 test/tools/product_check.py
	python3 test/tools/concat_m1_check.py
	python3 test/tools/liveness_check.py
	python3 test/tools/obligation_check.py
	python3 test/tools/relabel_check.py
	python3 test/tools/abort_check.py
	python3 test/tools/premise_validation_check.py
	python3 test/tools/sby_check.py
	python3 test/tools/symeval_check.py
	python3 test/tools/symeval_tier_check.py
	python3 test/tools/symeval_parity_check.py
	python3 test/tools/verdict_cost_check.py

# Suites that read the frozen benchmark ledgers and products (log/<bench>,
# Result/<bench>Spec, the retained Tiny baseline). They are benchmark data,
# not unit corpora (Agent.md rule 2), and the data is not in git, so they run
# on request and never inside `make test'.
.PHONY: frozen-check
frozen-check: export PATH := $(OSS_CAD_BIN):$(PATH)
frozen-check: build
	python3 test/tools/partial_reach_check.py --frozen
	python3 test/tools/native_result_check.py
	python3 test/tools/oneclick_artifact_check.py
	python3 test/tools/consflow_report_check.py

# ---------------------------------------------------------------------------
# devcheck: the checks that need the development-only dependencies.
#
# `make test' does not need pyslang or sv-tests and its set is unchanged.
# This target does need them, and it stops at the first step when one is
# missing -- a support table with a silently skipped column has reported a
# number about a run nobody made (SPEC-generation-baseline D2).
DEV_EVIDENCE ?= docs/report/evidence/generation-devcheck/current
.PHONY: devcheck
devcheck:
	python3 scripts/devdeps.py verify --require-env \
	    --evidence $(DEV_EVIDENCE)/dependencies
	python3 test/tools/devdeps_check.py
	python3 test/tools/sva_support_check.py
	python3 test/tools/smt2_probe_check.py \
	    --evidence $(DEV_EVIDENCE)/typed-converter
	python3 test/tools/genbase_numbers_check.py
	python3 test/tools/field_lowering_check.py --evidence $(DEV_EVIDENCE)/field-lowering

# The evidence audit is a SEPARATE target, on purpose.
#
# `docs/' is not version controlled (.gitignore), so in a fresh worktree the
# evidence tree this reads simply is not there -- and a devcheck that failed
# for that reason would be failing about the checkout, not about the code.
# Run it where the evidence lives, after regenerating it (review M3).
.PHONY: audit-generation-baseline
audit-generation-baseline:
	python3 test/tools/evidence_index_check.py \
	    --evidence docs/report/evidence/generation-baseline \
	    --report docs/report/REPORT-generation-baseline.md
	python3 scripts/genbase_numbers.py --check \
	    --evidence docs/report/evidence/generation-baseline \
	    --report docs/report/REPORT-generation-baseline.md
