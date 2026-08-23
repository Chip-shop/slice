SHELL := /bin/bash
MODULE_INIT := source /usr/share/Modules/init/bash 2>/dev/null
LOAD_DEPS := $(MODULE_INIT) && source .lib

PYTHON ?= python3
RESULT_DIR = result

DOCKER ?= docker
IMAGE ?= consflow

# --- Argument parsing for "make run <id>" syntax ---
# Known targets that are NOT benchmark IDs
KNOWN_TARGETS := run all clean test help setup shell build

# If 'run' is among the goals, treat any other unknown goal as the benchmark ID
ifneq ($(filter run,$(MAKECMDGOALS)),)
  # Everything in MAKECMDGOALS that isn't a known target
  RUN_ARGS := $(filter-out $(KNOWN_TARGETS),$(MAKECMDGOALS))
endif

.PHONY: all clean run test help setup build shell

help: ## Show this help
	@echo "ConsFlow Makefile"
	@echo ""
	@echo "Usage:"
	@echo "  make setup            Load dependencies and install pip packages"
	@echo "  make run              Run default benchmark (input section in Config.yaml)"
	@echo "  make run op83dve      Run a named benchmark from Config.yaml"
	@echo "  make all              Run all benchmarks in Config.yaml"
	@echo "  make clean            Remove all generated results and log files"
	@echo "  make test             Run unit tests"
	@echo "  make build            Build the consflow Docker image"
	@echo "  make shell            Enter an interactive shell inside the image"
	@echo "  make help             Show this help"
	@echo ""
	@echo "Note: 'make run', 'make all', and 'make test' auto-load modules from .lib"

setup: ## Load dependencies and install pip packages
	$(LOAD_DEPS)
	@echo "Dependencies loaded. Python: $$($(MODULE_INIT) && module load python 2>&1 && python3 --version)"

run: ## Run default benchmark, or "make run <id>" for a named one
ifneq ($(RUN_ARGS),)
	$(LOAD_DEPS) && $(PYTHON) main.py $(RUN_ARGS)
else
	$(LOAD_DEPS) && $(PYTHON) main.py
endif

all: ## Run all benchmarks in Config.yaml
	$(LOAD_DEPS) && $(PYTHON) main.py all

clean: ## Remove all generated results and log files
	rm -rf $(RESULT_DIR)/*
	rm -f *.log
	@echo "Cleaned $(RESULT_DIR)/ and log files"

test: ## Run unit tests
	$(LOAD_DEPS) && cd test && make

build-docker: ## Build the consflow Docker image
	$(DOCKER) build -t $(IMAGE) .

shell: ## Enter an interactive shell inside the consflow image
	$(DOCKER) run --rm -it \
		--security-opt label=disable \
		-v "$(CURDIR):/workspace" \
		-w /workspace \
		$(IMAGE) /bin/bash

# Accept any unknown target silently (used for "make run <id>" syntax)
%:
	@:
