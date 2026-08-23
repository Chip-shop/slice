# ConsFlow `src/` — Source Directory

ConsFlow is a **SystemVerilog constraint extraction and verification framework**. It parses SystemVerilog designs, performs symbolic simulation of RTL logic, extracts formal constraints and variable mappings, and generates **SystemVerilog Assertion (SVA)** based verification collateral files (VCFs). An optional LLM-powered utilities layer provides AI-assisted workflows through MCP servers.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     SystemVerilog Source                     │
└──────────────────────────┬──────────────────────────────────┘
                           │  pyslang AST
                           ▼
                ┌─────────────────────┐
                │      Context        │
                │  (context/)         │
                │  Parse & model SV   │
                │  types, variables,  │
                │  assignments, scope │
                └─────────┬───────────┘
                          │
                          ▼
              ┌───────────────────────┐
              │      Simulator        │
              │  Symbolic evaluation  │
              │  via expr/ engine     │
              └─────────┬─────────────┘
                        │  varmap (symbolic results)
                        ▼
              ┌───────────────────────┐
              │      Analyzer         │
              │  (analyzer/)          │
              │  Extract constraints  │
              │  & mapping relations  │
              └─────────┬─────────────┘
                        │
                        ▼
              ┌───────────────────────┐
              │      Generator        │
              │  (generator/)         │
              │  Emit SVA assumes,    │
              │  asserts & VCF files  │
              └───────────────────────┘
```

---

## Module Descriptions

### Top-Level Entry Points

| File | Description |
|------|-------------|
| `Context.py` | Re-export shim — imports all public classes from `context/` for convenient top-level access. |
| `Simulator.py` | **Symbolic simulation engine.** Walks the assignment graph produced by the context layer, symbolically evaluates expressions using the `expr/` engine, and builds a *varmap* (variable → symbolic expression mapping) for each function. |
| `Analyzer.py` | Re-export shim — imports all public classes from `analyzer/`. |
| `util.py` | Shared utility functions used across the project. |

---

### `context/` — Design Context & Type System

Parses SystemVerilog ASTs (via [pyslang](https://github.com/MikePopoloski/pyslang)) into a structured, hierarchical representation of the design.

| File | Key Classes | Purpose |
|------|-------------|---------|
| `variable.py` | `Variable` | Represents a SV variable/port/parameter with name, type, bit-width, and mapping info. |
| `assignment.py` | `Assignment` | Models a single assignment or operation, including destination, content expression, branch conditions, and bit-slice info. |
| `type_struct.py` | `TypeStruct` | Represents a user-defined struct type with named fields and bit widths. |
| `type_database.py` | `TypeDatabase` | Registry of all known types; resolves type names to `TypeStruct` definitions. |
| `base_context.py` | `Context` | Abstract base providing common variable/assignment storage and AST-walking logic. |
| `function_context.py` | `FunctionContext` | Extends `Context` for a single SV function — tracks parameters, return values, local variables, and the assignment list. |
| `module_context.py` | `ModuleContext` | Extends `Context` for a SV module — manages ports, parameters, internal variables, and contained `FunctionContext` instances. |
| `global_context.py` | `GlobalContext` | Top-level container that holds all `ModuleContext` objects, the `TypeDatabase`, and orchestrates full-design parsing. |

---

### `expr/` — Expression Evaluation Engine

Implements a **Composite + Abstract Factory** expression tree for parsing, classifying, and symbolically evaluating SystemVerilog expressions.

| File | Key Classes | Purpose |
|------|-------------|---------|
| `base.py` | `Expr` (ABC) | Abstract base for all expression nodes; defines the `evaluate()` interface and bit-width validation. |
| `factory.py` | `ExprFactory` | Classifies raw expression strings and instantiates the correct `Expr` subclass. |
| `literal.py` | `LiteralExpr` | Handles numeric/string literals (e.g., `8'hFF`, `32'd0`). |
| `variable.py` | `VariableExpr` | Resolves variable references against the current context, supporting bit-selects and struct field access. |
| `operand.py` | `BinaryOpExpr`, `UnaryOpExpr`, `TernaryOpExpr`, `IndexOpExpr` | Evaluates arithmetic, logical, bitwise, comparison, ternary, and indexing operations. |
| `function.py` | `FunctionCallExpr` | Handles function call expressions by symbolically inlining the callee. |
| `structure.py` | `StructureExpr` | Evaluates struct literal / aggregate expressions. |
| `replication.py` | `ReplicationExpr` | Evaluates SV replication operators (e.g., `{4{expr}}`). |

---

### `analyzer/` — Constraint Extraction & Translation

Transforms symbolic simulation results into formal, categorized constraints and mapping relations.

| File | Key Classes | Purpose |
|------|-------------|---------|
| `constraints.py` | `AtomicConstraint`, `AtomicConstraintSet` | Parses the validity expression from a function's varmap, splits on top-level `&&`, and categorizes each atomic constraint (e.g., `alu_operation`, `data_type`, `memory_pattern`, `reserved_field`, etc.). |
| `mappings.py` | `MappingRelation` | Represents a variable-to-expression mapping extracted from the varmap, including conditional (branch-aware) mappings. |
| `translator.py` | `ConstraintTranslator` | Orchestrates the translation: takes a `GlobalContext` with populated varmaps and produces `AtomicConstraintSet` and `MappingRelation` collections for each function. |

---

### `generator/` — Verification Collateral Generation

Produces synthesizable SVA files from extracted constraints and mappings.

| File | Key Classes / Functions | Purpose |
|------|------------------------|---------|
| `sva_formatter.py` | `format_sva_assume()`, `format_sva_assert()`, `format_mapping_assert()`, `format_implication_assert()` | Low-level formatting utilities that convert constraint expressions into valid SVA `assume property` / `assert property` statements, all clocked on `posedge clk`. |
| `vcf_generator.py` | `VCFGenerator` | High-level generator that takes analyzer output and emits complete VCF (Verification Collateral File) modules containing SVA assumes for constraints and asserts for mappings. |

---

### `llm_utils/` — LLM-Powered Utilities & MCP Servers

An optional layer providing AI-assisted workflows via the **Model Context Protocol (MCP)**.

| Component | Description |
|-----------|-------------|
| `bedrockclient.py` | AWS Bedrock LLM client wrapper. |
| `helper.py` | Shared helpers for LLM interactions. |
| `mcp_client.py` | Generic MCP client for connecting to MCP servers. |
| **MCP Servers** | A collection of specialized MCP servers under `mcp_servers/`: |
| ↳ `doc_rag/` | Document RAG (Retrieval-Augmented Generation) server — processes documents, builds vector stores, and answers queries. |
| ↳ `gerrit/` | Gerrit code review integration. |
| ↳ `quip/` | Quip document access. |
| ↳ `sim_tb_gen/` | Simulation testbench generation via LLM. |
| ↳ `sim_ticket/` | Simulation ticket management. |
| ↳ `simscope/` | Simscope waveform/debug integration. |
| ↳ `smartsheet/` | Smartsheet project tracking integration. |
| ↳ `terminal/` | Terminal command execution server. |
| ↳ `astra/` | Astra platform integration with Quip RAG. |
| ↳ `graph/` | Graph-based analysis utilities. |

---

## Quick Start

```python
from Context import GlobalContext
from Simulator import Simulator
from Analyzer import ConstraintTranslator
from generator import VCFGenerator

# 1. Parse the design
ctx = GlobalContext("path/to/design.sv")

# 2. Symbolically simulate
sim = Simulator(ctx)
sim.run()

# 3. Extract constraints & mappings
translator = ConstraintTranslator(ctx)
results = translator.translate()

# 4. Generate VCF
gen = VCFGenerator(results)
gen.generate("output.sv")
```

---

## Dependencies

- **[pyslang](https://github.com/MikePopoloski/pyslang)** — SystemVerilog parsing (AST generation)
- **Python 3.8+**
- **AWS Bedrock SDK** *(optional, for `llm_utils/`)*
- See `llm_utils/requirements.txt` for LLM-specific dependencies
