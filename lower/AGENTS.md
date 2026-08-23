# AGENTS.md — Guide for AI Coding Agents

This file helps AI coding agents (Claude Code, Kiro, Copilot, etc.) work
effectively with this codebase.

---

## Project Overview

**ConsFlow** is an automated constraint translation tool for hardware formal
verification. It takes ISA (Instruction Set Architecture) validity constraints
and automatically translates them into hardware signal-level constraints for
formal verification of ML accelerator decode logic.

The tool targets Mariana (Trainium/Inferentia) hardware, where 512-bit ISA
instructions are decoded into 2048-bit SIMD hardware signals across three
engines: PE (matrix), ACT (activation), and DVE (data vector).

This codebase is a **Python 3.11** project. It depends on **pyslang** (Python
bindings for the slang SystemVerilog parser) and generates proof environments
for **VC Formal** (Synopsys).

---

## Repository Layout

```
ConsFlow/
├── main.py                  # Entry point — CLI dispatcher
├── Makefile                 # Build targets: run, clean, test, help
├── TODO                     # Status overview and known limitations
├── Readme                   # User-facing documentation
├── AGENTS.md                # This file
├── Config.yaml              # Pipeline configuration
├── .gitignore               # Ignores result/, presentation/, prompt/, logs
├── src/                     # All source code
│   ├── Simulator.py         # SymbolicSimulator: evaluates SV functions symbolically
│   ├── Context.py           # Re-exports from context/ (GlobalContext)
│   ├── Analyzer.py          # Re-exports from analyzer/ (backward compat shim)
│   ├── util.py              # Debug logging, config constants
│   ├── expr/                # Expression system
│   │   ├── base.py          # Expr base class
│   │   ├── factory.py       # ExprFactory: classifies & creates expressions
│   │   ├── variable.py      # VariableExpr: symbolic variable references
│   │   ├── operand.py       # BinaryOpExpr, TernaryOpExpr, UnaryOpExpr, IndexOpExpr
│   │   ├── literal.py       # LiteralExpr: concrete values
│   │   ├── function.py      # FunctionCallExpr
│   │   ├── replication.py   # ReplicationExpr
│   │   └── structure.py     # StructureExpr
│   ├── context/             # SV compilation context
│   │   ├── global_context.py    # Top-level: parses SV, builds type DB
│   │   ├── module_context.py    # Module-level context
│   │   ├── function_context.py  # Function-level context
│   │   ├── base_context.py      # Shared context logic
│   │   ├── type_database.py     # SV type resolution (structs, enums, unions)
│   │   ├── type_struct.py       # Struct/union field layout
│   │   ├── variable.py          # Variable representation
│   │   └── assignment.py        # Assignment tracking
│   ├── analyzer/            # Mapping and constraint analysis (5 modules)
│   │   ├── forward_map.py   # ForwardMap: builds components list (simd = f(isa))
│   │   ├── reverse_map.py   # ReverseMap: builds/queries reverse lookup (isa → simd)
│   │   ├── mappings.py      # MappingRelation: facade over ForwardMap + ReverseMap
│   │   ├── field_resolver.py # FieldResolver: ISA/SIMD field name ↔ bit range
│   │   ├── constraints.py   # AtomicConstraintSet: constraint extraction
│   │   └── translator.py    # ConstraintTranslator: ISA→SIMD rewriting
│   ├── generator/           # VCF proof generation
│   │   ├── vcf_generator.py # VCFGenerator: generates SVA + TCL + Makefile
│   │   └── sva_formatter.py # SVA formatting utilities
│   └── llm_utils/           # LLM integration (optional)
│       ├── bedrockclient.py # Amazon Bedrock client
│       ├── mcp_client.py    # MCP server client
│       ├── helper.py        # LLM helper utilities
│       └── mcp_servers/     # MCP server implementations
├── benchmark/               # Input files
│   ├── benchmark.md         # Proof status for all 76 opcodes
│   ├── demo/                # Demo benchmarks (op2pe, op83dve)
│   ├── example/             # Small example benchmarks (decodef.sv, etc.)
│   └── mariana/op{N}{eng}/  # Per-opcode decoder + validity files (gitignored)
├── lib/                     # Shared SV packages
│   ├── tpb_pkg.sv           # Hardware package (struct definitions)
│   ├── tpb_isa_pkg.sv       # ISA package (enum/type definitions)
│   └── isa2sv.sv            # ISA-to-SV helper functions
├── result/                  # Generated outputs (gitignored)
├── test/                    # Unit tests
│   ├── failure/             # Tests for unimplemented features (excluded from make test)
│   └── old/                 # Deprecated tests (excluded from make test)
├── tasks/                   # Project management
│   ├── Task.md              # Current open tasks
│   ├── task2-solution.md    # Task 2 solution design
│   ├── History.md           # Development log
│   └── reference/           # Historical design docs and case studies
├── material/                # Reference materials
└── prompt/                  # AI assistant context (gitignored)
```

---

## Building & Running

### Prerequisites

- Python 3.11 (`/tools/python/python/3.11.3/bin/python3.11`)
- pyslang (Python bindings for slang SV parser)
- VC Formal (Synopsys) — only needed for running proofs

### Run the pipeline

```bash
# Run all 76 benchmarks
make run

# Run a single benchmark
make run op83dve

# Run directly
python3 main.py op83dve         # Full pipeline
python3 main.py op83dve --map   # Mapping only (skip validity)
python3 main.py op83dve --query num_partitions  # Query specific field
python3 main.py op83dve --query all             # Query all fields
python3 main.py all             # All benchmarks
```

### Clean generated files

```bash
make clean    # Removes result/* and *.log
```

### Run VCF proofs (requires Synopsys tools)

```bash
module load synopsys/vc_static
cd result/op83dve/proof/constraints && make run
```

---

## Testing

```bash
make test                          # Run all tests via Makefile
cd test && make                    # Run directly
python3 -m pytest test/ -v         # With pytest
```

Tests exclude `test/failure/` (unimplemented features) and `test/old/` (deprecated).

Key test files:
- `test_forward_map.py` — forward map structure and values (21 tests)
- `test_reverse_map_build.py` — reverse map entries and consistency (26 tests)
- `test_reverse_map.py` — reverse map integration
- `test_for_constraints.py` — constraint extraction
- `test_translate_example.py` — constraint translation
- `test_query.py` — per-field query
- `test_type.py`, `test_type_2.py` — type resolution
- `test_ternary_paren.py` — ternary expression handling
- `test_evaluator_unit_*.py` — expression evaluation
- `test_sva_formatter.py` — SVA output formatting
- `test_partial_translation.py` — partial translation reporting

---

## Key Architectural Concepts

### Pipeline

The tool has a 4-step pipeline:

1. **Symbolic Evaluation** (`Simulator.py`): Evaluates RTL decode functions
   without concrete values. Tracks how each output bit depends on input bits.

2. **Mapping Extraction** (`analyzer/forward_map.py` + `reverse_map.py`):
   Builds forward map (simd = f(isa)) and reverse map (isa → simd positions).
   The decoder copies 512-bit ISA to multiple SIMD positions (2048-bit),
   creating 1:N mappings by design.

3. **Constraint Translation** (`analyzer/translator.py`): Takes ISA validity
   constraints and rewrites them using SIMD signal encodings.

4. **VCF Proof Generation** (`generator/vcf_generator.py`): Auto-generates
   VC Formal proof environments with `assume` (ISA) and `assert` (SIMD) pairs.

### Analyzer Module (src/analyzer/)

The analyzer is split into 5 focused modules:

| File | Class | Purpose |
|------|-------|---------|
| `forward_map.py` | `ForwardMap` | Builds components list — source of truth |
| `reverse_map.py` | `ReverseMap` | Builds/stores/queries reverse map |
| `mappings.py` | `MappingRelation` | Facade — backward-compatible public API |
| `field_resolver.py` | `FieldResolver` | ISA/SIMD field name ↔ bit range resolution |
| `translator.py` | `ConstraintTranslator` | Constraint translation |

**Dependency graph:**
```
ForwardMap ← ReverseMap ← MappingRelation ← FieldResolver ← ConstraintTranslator
                                                                    ↓
                                                              VCFGenerator
```

**Key data structures:**
- `ForwardMap.components` — list of `{expr, high_bit, low_bit, length, type}` dicts
- `ReverseMap.entries` — dict: `"variable[H:L]"` → list of mapping entry dicts
- Each entry has: `dest_range`, `type` (IndexOpExpr/TernaryOpExpr), `high_bit`, `low_bit`
- Ternary entries also have: `ternary_condition`, `ternary_branch`, `dest_sub_high`, `dest_sub_low`

### Expression System

The `src/expr/` module implements a symbolic expression tree:
- All expressions inherit from `Expr` (in `base.py`)
- `ExprFactory` classifies pyslang AST nodes and creates the right `Expr` type
- Expressions support `evaluate(varmap)` for symbolic substitution
- Key types: `VariableExpr`, `IndexOpExpr`, `BinaryOpExpr`,
  `TernaryOpExpr`, `LiteralExpr`, `FunctionCallExpr`

### Context System

The `src/context/` module handles SV compilation:
- `GlobalContext` parses SV files via pyslang, builds type database
- `FunctionContext` represents a single SV function with variables and assignments
- `TypeDatabase` resolves structs, enums, unions, and package-scoped types
- `TypeStruct` computes field bit ranges for packed structs/unions

### Benchmark Structure

Each benchmark in `benchmark/mariana/op{N}{eng}/` contains:
- `*_translator.sv` or `*_hw_decode.sv` — the decoder function
- `*_validity.sv` — the ISA validity function (may not exist for all opcodes)

The pipeline ID format is `op{opcode_number}{engine}`:
- `pe` = PE engine, `act` = ACT engine, `dve` = DVE engine

### Output Structure

Each run produces `result/{pipeline_id}/`:
- `mapping.txt` — forward + reverse map
- `isa_constraints.txt` / `simd_constraints.txt` — constraints
- `summary.txt` — success rate
- `proof/` — VCF proof directories (map, reverse_map, constraints, field_map)

---

## Coding Conventions

### Language

Python 3.11. No external dependencies beyond pyslang.

### Style

- **Indentation:** 4 spaces
- **Naming:** Classes use CamelCase, functions/methods use snake_case
- **Module re-exports:** `src/Analyzer.py` re-exports from `analyzer/` package
- **Logging:** Use `debug_log()` from `src/util.py` with category tags

### File organization

- Each `src/expr/*.py` file defines one expression type
- Each `src/context/*.py` file defines one context type
- Each `src/analyzer/*.py` file defines one analysis class
- `src/generator/` handles all output generation

---

## Open Features

See `tasks/Task.md` for current status.

**Feature 1: Ternary implication guards** — Constraints referencing ternary-decoded
fields need SVA implication (`condition |-> body`). Requires smarter `ReverseMap.lookup()`
for 1:N entry selection. Affects op2pe, op48dve, op131dve, op132dve.

**Feature 2: Free input bit widths** — Hardcoded as `[19:0]`, should infer from
validity function parameters. Low priority.

---

## Common Tasks

### Add a new benchmark

1. Create directory `benchmark/mariana/op{N}{eng}/`
2. Add `*_translator.sv` and `*_validity.sv`
3. Run `python3 main.py op{N}{eng}`
4. Check `result/op{N}{eng}/summary.txt`

### Debug a failing benchmark

1. Run: `python3 main.py op{N}{eng}`
2. Check `evaluate.log` and `translate.log`
3. Check `result/op{N}{eng}/summary.txt`

### Run formal proofs

```bash
module load synopsys/vc_static
cd result/op{N}{eng}/proof/constraints && make run
```

---

## Dependencies

- **pyslang**: SV parsing. Installed via pip.
- **VC Formal (Synopsys)**: Only for proof execution. `module load synopsys/vc_static`.
- **lib/**: Shared SV packages (`tpb_pkg.sv`, `tpb_isa_pkg.sv`, `isa2sv.sv`).

---

## Git Conventions

- `result/`, `presentation/`, `prompt/`, `*.log`, `__pycache__/` are gitignored
- Reference docs: `tasks/reference/` (historical design docs, case studies)
- Development history: `tasks/History.md`
