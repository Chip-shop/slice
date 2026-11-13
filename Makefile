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
#                                build/consflow_table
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

BUILD_JOBS ?= 8
BUILD_DIR ?= build

# Apple ships an outdated Bison. Prefer Homebrew's keg-only tools on macOS
# without requiring a permanent change to the user's shell configuration.
ifeq ($(shell uname -s),Darwin)
BREW_PREFIX := $(shell command -v brew >/dev/null 2>&1 && brew --prefix)
ifneq ($(BREW_PREFIX),)
export PATH := $(BREW_PREFIX)/opt/bison/bin:$(BREW_PREFIX)/opt/flex/bin:$(PATH)
endif
endif
HW_CBMC_DIR := third_party/hw-cbmc

# One command builds everything: the bundled hw-cbmc (EBMC/CBMC with our patches, and MiniSat), then veval.
# Everything is in the repository; nothing is downloaded.
# The bundled copy is part of this tool; another hw-cbmc installation cannot replace it.
build: hw-cbmc
	cmake -S . -B $(BUILD_DIR) -DCMAKE_BUILD_TYPE=Release
	cmake --build $(BUILD_DIR) -j$(BUILD_JOBS)

.PHONY: hw-cbmc
hw-cbmc:
	$(MAKE) -C $(HW_CBMC_DIR)/src -j$(BUILD_JOBS)
	@test -f $(HW_CBMC_DIR)/src/verilog/verilog.a && test -x $(HW_CBMC_DIR)/src/ebmc/ebmc || \
	  { echo "The bundled hw-cbmc did not build completely. Look for the first error above." >&2; exit 1; }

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

ifneq ($(BENCH),)
table:
	build/consflow_table --spec "$(SPEC)" --top "$(TOP)" --log "$(LOG_DIR)" --name "$(BENCH)"
else
table:
	@set -e; for d in "$(EVAL_ROOT)"/log/*; do \
	  test -f "$$d/transport.json" || continue; \
	  $(MAKE) --no-print-directory table BENCH="$$(basename "$$d")"; \
	done
endif

# make e2e BENCH=X RUN_ID=ID PROVE_TIMEOUT=S PROVE_MEMORY=GiB
# Prepare an immutable input copy, run local checks, then qualify their answers.
# Other experiment arms and replay are explicit `make eval` phases.
RUN_ID ?=
CORES ?=
ESCALATE ?=
.PHONY: e2e
ifneq ($(BENCH),)
e2e: build $(NETLIST) $(PRELUDE)
	@test -n "$(RUN_ID)" -a -n "$(PROVE_TIMEOUT)" -a -n "$(PROVE_MEMORY)" || \
	  { echo 'e2e requires RUN_ID, PROVE_TIMEOUT and PROVE_MEMORY; it prepares a new experiment.' >&2; exit 2; }
	bash scripts/experiments/evaluate.sh prepare --run "$(EVAL_ROOT)/$(RUN_ID)" \
	  --spec "$(SPEC)" --top "$(TOP)" $(foreach p,$(PRELUDE),--prelude "$(p)") --design "$(NETLIST)" \
	  $(foreach p,$(patsubst -I%,%,$(INCLUDES)),--include "$(p)") --timeout "$(PROVE_TIMEOUT)" --memory "$(PROVE_MEMORY)"
	bash scripts/experiments/evaluate.sh run --run "$(EVAL_ROOT)/$(RUN_ID)" --arm local
	bash scripts/experiments/evaluate.sh qualify --run "$(EVAL_ROOT)/$(RUN_ID)" --arm local
else
e2e:
	@echo "usage: make e2e BENCH=<benchmark> RUN_ID=<id> PROVE_TIMEOUT=<s> PROVE_MEMORY=<GiB>" >&2
	@exit 2
endif

# Native task checking and explicit experiment phases.
TASK ?=
CHECK_OUT ?=
RUN ?=
ARM ?= local
PHASE ?= report
.PHONY: check eval container-build container-run
check: build
	@test -n "$(TASK)" || { echo 'make check TASK=design.sby [CHECK_OUT=experiment/name]' >&2; exit 2; }
	$(VEVAL) check "$(TASK)" $(if $(CHECK_OUT),--out "$(CHECK_OUT)",)
eval:
	bash scripts/experiments/evaluate.sh "$(PHASE)" --run "$(RUN)" --arm "$(ARM)" $(ARGS)
.PHONY: recount
recount:
	@test -n "$(RUN)" -a -n "$(OUT)" || { echo 'make recount RUN=experiment/campaign OUT=experiment/new-summary [ARGS="--design coral-npu"]' >&2; exit 2; }
	cmake -S . -B build
	cmake --build build --target consflow_qualify consflow_root_readback veval -j$(BUILD_JOBS)
	bash scripts/experiments/recount.sh --run "$(RUN)" --out "$(OUT)" $(ARGS)
.PHONY: recount-supplement
recount-supplement:
	@test -n "$(BASE)" -a -n "$(SUPPLEMENT)" -a -n "$(DESIGN)" -a -n "$(OUT)" || { echo 'make recount-supplement BASE=... SUPPLEMENT=... DESIGN=... OUT=...' >&2; exit 2; }
	cmake -S . -B build
	cmake --build build --target consflow_qualify consflow_root_readback veval -j$(BUILD_JOBS)
	bash scripts/experiments/recount_supplement.sh --base "$(BASE)" --supplement "$(SUPPLEMENT)" --design "$(DESIGN)" --out "$(OUT)" $(ARGS)
container-build:
	bash scripts/containers/build_runtime.sh $(ARGS)
container-run:
	bash scripts/containers/run_runtime.sh $(ARGS)

.PHONY: native-runtime-check
native-runtime-check: build
	bash test/tools/native_runtime_check.sh "$(CURDIR)/build"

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
test: export VEVAL := $(abspath $(BUILD_DIR))/veval
test: export CONSFLOW_BUILD_DIR := $(abspath $(BUILD_DIR))
test: build
	ctest --test-dir $(BUILD_DIR) --output-on-failure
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
	    --report docs/archive/closed-20261103/report/REPORT-generation-baseline.md
	python3 scripts/genbase_numbers.py --check \
	    --evidence docs/report/evidence/generation-baseline \
	    --report docs/archive/closed-20261103/report/REPORT-generation-baseline.md
