# ConsFlow Test Suite

## Running Tests

```bash
# Run all tests
make                    # from test/ directory
cd .. && python3.11 -m pytest test/ -v   # from project root

# Run specific test group
make test_type          # TypeDatabase / TypeStruct tests
make test_constraints   # Constraint extraction (AND-splitting)
make test_evaluator     # Expression evaluation / parenthesization
make test_mapping       # Field translation (ISA -> SIMD bit mapping)
make test_reverse_map   # Reverse map analysis
make test_translate     # Step-by-step translation walkthrough

# Run a single test file
python3.11 -m pytest test/test_bug8_passthrough.py -v
```

## Test Files

### Type System (`src/context/type_struct.py`, `src/context/type_database.py`)

| File | What it tests |
|------|--------------|
| `test_type.py` | TypeDatabase — type collection, struct/union handling |
| `test_type_2.py` | Reverse bit-range-to-fieldname lookup (`get_struct_field_by_bits`) on `nx_simd_instr_t` |
| `test_type_field.py` | Field path resolution (`get_bits_by_struct_field`) — nested paths like `instr_isa.src_mem_pattern.t.start_addr.addr_reg.marker` |
| `test_field_resolve.py` | Sub-field bit-range resolution edge case (1-bit field at offset 0) |

### Expression Evaluation (`src/expr/`, `src/Simulator.py`)

| File | What it tests |
|------|--------------|
| `test_evaluator_unit_paren.py` | Parenthesization of compound expressions during variable substitution |
| `test_evaluator_unit_bitwise_paren.py` | SV operator precedence — bitwise `&` vs comparison operators |
| `test_ternary_paren.py` | Ternary `?:` operator precedence — missing parentheses |
| `test_zeroext.py` | `/* ZeroExt */` handling in op33act validity |

### Mapping & Translation (`src/analyzer/mappings.py`, `src/analyzer/translator.py`)

| File | What it tests |
|------|--------------|
| `test_mapping.py` | Field translation — ALL `instr_isa` field paths map correctly to `instr_simd` bit ranges (op83dve) |
| `test_reverse_map.py` | Reverse map analysis — overlaps, coverage gaps, ambiguities |
| `test_translate_example.py` | Step-by-step translation walkthrough for a single constraint |
| `test_bug8_passthrough.py` | partial-translation: Mapping returns passthrough positions (≥1024) for ternary-overlapping fields (op48dve) |

### Constraints (`src/analyzer/constraints.py`)

| File | What it tests |
|------|--------------|
| `test_for_constraints.py` | AND-splitting logic — top-level `&&` splits, nested preservation, balanced parentheses |
| `test_ternary_constraint.py` | ternary: Ternary constraint translation — implication-based assertions |
| `test_undeclared_vars.py` | undeclared-vars: Undeclared variables become free inputs in proof module |

## Benchmark Dependencies

- Most tests use `benchmark/example/` (simplified test files)
- `test_mapping.py` uses `benchmark/example/decodef.sv` (op83dve simplified)
- `test_bug8_passthrough.py` uses `benchmark/mariana/op48dve/` (real op48dve decoder)
- `test_ternary_constraint.py` uses `benchmark/example/decodef2.sv`
