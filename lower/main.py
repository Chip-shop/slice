import sys
import os
import re
import yaml
import pyslang
from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator
from src.Analyzer import MappingRelation, AtomicConstraintSet, ConstraintTranslator
from src.generator import VCFGenerator
from src.generator.smt_checker import check_full_translations, SmtCompileError
from src.util import init_debug_logger, get_debug_logger, DEBUG_ENABLED, DEBUG_VERBOSITY, EVALUATE_LOG_FILE, TRANSLATE_LOG_FILE

# ==================== CONFIGURATION ====================

CONFIG_FILE = "Config.yaml"

def load_config():
    """Load the YAML configuration file."""
    if not os.path.isfile(CONFIG_FILE):
        print(f"[ERROR] Configuration file not found: {CONFIG_FILE}")
        sys.exit(1)
    with open(CONFIG_FILE, 'r') as f:
        return yaml.safe_load(f)

def get_benchmark(config, pipeline_id=None):
    """
    Get benchmark configuration.
    
    - If pipeline_id is None: use the 'input' section directly.
    - If pipeline_id is given: look up from the 'benchmarks' section.
    
    Per-benchmark lib_files override the top-level lib_files if specified.
    
    Returns dict with keys:
        decoder_file, decoder_function, validity_file, validity_function, lib_files
    """
    if pipeline_id is None:
        # Use the 'input' section
        entry = config.get('input')
        if not entry:
            print("[ERROR] No 'input' section in Config.yaml")
            sys.exit(1)
    else:
        # Look up from 'benchmarks' section
        benchmarks = config.get('benchmarks', {})
        entry = benchmarks.get(pipeline_id)
        if not entry:
            print(f"[ERROR] Benchmark '{pipeline_id}' not found in Config.yaml benchmarks section")
            print(f"[INFO]  Available benchmarks:")
            for name in sorted(benchmarks.keys(),
                              key=lambda x: (int(re.search(r'\d+', x).group()) if re.search(r'\d+', x) else 0, x)):
                print(f"         {name}")
            sys.exit(1)
    
    # Per-benchmark lib_files override top-level default
    lib_files = entry.get('lib_files', config.get('lib_files', []))
    
    return {
        'decoder_file': entry['decoder_file'],
        'decoder_function': entry['decoder_function'],
        'validity_file': entry.get('validity_file'),
        'validity_function': entry.get('validity_function'),
        'lib_files': lib_files,
    }

# ==================== HELPER FUNCTIONS ====================

def compile_file(filelist):
    compilation = pyslang.Compilation()
    for file in filelist:
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(file))
    return compilation

def evaluate_file(filelist):
    """Evaluate SystemVerilog file and return (global_context, simulator)"""
    compilation = compile_file(filelist)
    global_context = GlobalContext(compilation)
    
    simulator = SymbolicSimulator(None, global_context)
    simulator.debug_mode = DEBUG_ENABLED
    simulator.evaluateContext(global_context)
    
    return global_context, simulator

# ==================== PIPELINE ====================

def run_pipeline(config, pipeline_id=None, map_only=False):
    """Run the ConsFlow pipeline for a single benchmark."""
    # Load config values
    target_var = config.get('target_var', 'instr_simd')
    
    # Get benchmark configuration (includes per-benchmark lib_files)
    bench = get_benchmark(config, pipeline_id)
    lib_files = bench['lib_files']
    
    # Determine display name
    display_name = pipeline_id if pipeline_id else "(from input)"
    
    print(f"Pipeline: {display_name}")
    print(f"  Decoder:  {bench['decoder_file']}  →  {bench['decoder_function']}()")
    if bench['validity_file']:
        print(f"  Validity: {bench['validity_file']}  →  {bench['validity_function']}()")
    else:
        print(f"  Validity: (none)")
    print()
    
    # Create result directory per benchmark
    result_dir = os.path.join("result", pipeline_id if pipeline_id else "default")
    os.makedirs(result_dir, exist_ok=True)
    
    if DEBUG_ENABLED:
        evaluate_logger = init_debug_logger(EVALUATE_LOG_FILE, enabled=True, verbosity=DEBUG_VERBOSITY)
    
    # --- Decoder Analysis ---
    print("="*60)
    print("DECODER ANALYSIS")
    print("="*60)
    
    decoder_filelist = lib_files + [bench['decoder_file']]
    decoder_context, decoder_simulator = evaluate_file(decoder_filelist)
    mapping_analyzer = MappingRelation(
        decoder_context, None,
        bench['decoder_function'], target_var,
        'function', TRANSLATE_LOG_FILE
    )
    
    # Write symbolic evaluation result
    eval_file = os.path.join(result_dir, "symbolic_eval.txt")
    func_context = decoder_context.functions.get(bench['decoder_function'])
    if func_context:
        decoder_simulator.write_evaluation_to_file(func_context, eval_file)
        print(f"  Symbolic eval: {len(func_context.varmap)} varmap entries")
        print(f"  -> {eval_file}")
    
    # Write mapping results to file
    mapping_file = os.path.join(result_dir, "mapping.txt")
    mapping_analyzer.write_mapping_to_file(mapping_file)
    total_length = sum(comp['length'] for comp in mapping_analyzer.components if comp['length'] is not None)
    total_entries = sum(len(e) if isinstance(e, list) else 1 for e in mapping_analyzer.reverse_map.values())
    print(f"  {target_var}: {len(mapping_analyzer.components)} components, {total_length} bits")
    print(f"  Reverse map: {total_entries} entries")
    print(f"  -> {mapping_file}")
    
    # If map-only, stop here
    if map_only:
        print("\n[INFO] --map mode: skipping validity/constraint analysis")
        if DEBUG_ENABLED:
            evaluate_logger.close()
        return
    
    # If no validity file, generate mapping proofs only
    if not bench['validity_file']:
        print(f"\n[INFO] No validity file for {display_name} — skipping constraint analysis")
        print("[INFO] Generating mapping proofs only...")
        
        vcf_config = {
            'decoder_function': bench['decoder_function'],
            'target_var': target_var,
            'lib_files': lib_files,
            'decoder_file': bench['decoder_file'],
            'output_dir': os.path.join(result_dir, "proof"),
        }
        vcf_gen = VCFGenerator(mapping_analyzer, None, None, vcf_config)
        vcf_gen.generate_mapping_proofs()
        
        if DEBUG_ENABLED:
            evaluate_logger.close()
        return
    
    # --- Validity Analysis ---
    print()
    print("="*60)
    print("VALIDITY ANALYSIS")
    print("="*60)
    
    validity_filelist = lib_files + [bench['validity_file']]
    validity_context, validity_simulator = evaluate_file(validity_filelist)
    
    # Write validity symbolic evaluation result
    validity_eval_file = os.path.join(result_dir, "symbolic_eval_validity.txt")
    validity_func_context = validity_context.functions.get(bench['validity_function'])
    if validity_func_context:
        validity_simulator.write_evaluation_to_file(validity_func_context, validity_eval_file)
        print(f"  Validity symbolic eval: {len(validity_func_context.varmap)} varmap entries")
        print(f"  -> {validity_eval_file}")
    
    constraint_set = AtomicConstraintSet(validity_context, bench['validity_function'])
    
    # Write ISA constraints to file
    isa_file = os.path.join(result_dir, "isa_constraints.txt")
    constraint_set.write_constraints_to_file(isa_file)
    print(f"  ISA constraints: {len(constraint_set.constraints)} atomic, {len(constraint_set.categories)} categories")
    print(f"  -> {isa_file}")
    
    # --- Constraint Translation ---
    translator = ConstraintTranslator(constraint_set, mapping_analyzer, TRANSLATE_LOG_FILE)
    
    # Check for --query mode
    query_field = None
    for i, arg in enumerate(sys.argv):
        if arg == '--query' and i + 1 < len(sys.argv):
            query_field = sys.argv[i + 1]
            break
    
    if query_field:
        if query_field == 'all':
            # Query all SIMD fields
            all_results = translator.translate_all_fields()
            # Print summary per field
            for field_name, field_result in all_results.items():
                n = len(field_result['constraints'])
                isa_names = ', '.join(field_result['isa_fields']) if field_result['isa_fields'] else '(none)'
                print(f"  {field_name}: {n} constraints (ISA: {isa_names})")
            # Write all query results to file
            query_file = os.path.join(result_dir, "query_all.txt")
            _write_query_all_results(all_results, query_file)
            print(f"\n[INFO] Query all results written to {query_file}")
        else:
            # Per-field query mode
            print(f"\n=== Query: {query_field} ===")
            result = translator.translate_for_field(query_field)
            if result:
                _print_query_result(result)
                # Write query result to file
                query_file = os.path.join(result_dir, f"query_{query_field}.txt")
                _write_query_result(result, query_file)
                print(f"\n[INFO] Query result written to {query_file}")
            else:
                print(f"[ERROR] Query failed for field '{query_field}'")
    else:
        # Normal mode: translate all constraints
        translator.translate_all_constraints()
        translator.print_translation_summary()
        
        # Write SIMD constraints to file
        simd_file = os.path.join(result_dir, "simd_constraints.txt")
        translator.write_translated_constraints_to_file(simd_file)
        print(f"\n[INFO] SIMD constraints written to {simd_file}")
        
        # Write summary to file
        summary_file = os.path.join(result_dir, "summary.txt")
        translator.write_summary_to_file(summary_file, constraint_set)
        print(f"[INFO] Translation summary written to {summary_file}")
    
    # --- VCF Proof Generation ---
    vcf_config = {
        'decoder_function': bench['decoder_function'],
        'target_var': target_var,
        'lib_files': lib_files,
        'decoder_file': bench['decoder_file'],
        'output_dir': os.path.join(result_dir, "proof"),
    }
    vcf_gen = VCFGenerator(mapping_analyzer, constraint_set, translator, vcf_config)
    vcf_gen.generate_all()

    # --- SMT Obligation Check (--smt-check) ---
    # VC Formal (what proof/constraints/run.tcl is written for) is
    # proprietary and unavailable in this environment; see
    # src/generator/smt_checker.py for why cvc5 is a sound substitute for
    # this obligation shape and why it's an independent check rather than a
    # restatement of the translator's own bookkeeping.
    if '--smt-check' in sys.argv:
        _run_smt_check(decoder_context, mapping_analyzer, constraint_set, translator,
                        target_var, result_dir)

    if DEBUG_ENABLED:
        evaluate_logger.close()
        translator.logger.close()

# ==================== SMT OBLIGATION CHECK ====================

def _run_smt_check(decoder_context, mapping_analyzer, constraint_set, translator, target_var, result_dir):
    """Check every FULLY translated constraint's obligation
    S(x) AND y=D(x) => T(y) with cvc5 (see src/generator/smt_checker.py for
    scope/soundness). Prints a summary and writes per-obligation .smt2
    files + a results log under result_dir/smt/."""
    print()
    print("=" * 60)
    print("SMT OBLIGATION CHECK (cvc5 — VC Formal substitute, see smt_checker.py)")
    print("=" * 60)

    decoder_func_ctx = decoder_context.functions.get(mapping_analyzer.context_name)
    if decoder_func_ctx is None:
        print(f"[ERROR] No function context for decoder '{mapping_analyzer.context_name}'; skipping SMT check")
        return

    out_dir = os.path.join(result_dir, "smt")
    try:
        results = check_full_translations(
            mapping_analyzer, constraint_set, translator, decoder_func_ctx, target_var, out_dir)
    except SmtCompileError as e:
        print(f"[SMT] Could not build the obligation set: {e}")
        with open(os.path.join(result_dir, "smt_check.txt"), 'w') as f:
            f.write(f"SMT check aborted before any obligation was checked:\n{e}\n")
        return

    proved = sum(1 for r in results if r['status'] == 'proved')
    refuted = sum(1 for r in results if r['status'] == 'refuted')
    other = len(results) - proved - refuted

    log_path = os.path.join(result_dir, "smt_check.txt")
    with open(log_path, 'w') as f:
        f.write("=== SMT Obligation Check (cvc5) ===\n")
        f.write(f"Full translations checked: {len(results)}\n")
        f.write(f"Proved:  {proved}\n")
        f.write(f"Refuted: {refuted}\n")
        f.write(f"Other:   {other}\n\n")
        for r in results:
            f.write(f"[{r['index']}] {r['status'].upper()}: {r['translated']}\n")
            f.write(f"    -> {r['smt_path']}\n")
            if r['status'] == 'refuted':
                f.write(f"    counterexample:\n")
                for line in r['solver_stdout'].splitlines():
                    f.write(f"      {line}\n")
            if r['status'] not in ('proved', 'refuted'):
                f.write(f"    stdout: {r['solver_stdout']!r}\n")
                f.write(f"    stderr: {r['solver_stderr']!r}\n")
            f.write("\n")

    print(f"  Obligations checked: {len(results)} (of {len(translator.translated_constraints)} translated)")
    print(f"  Proved:  {proved}")
    print(f"  Refuted: {refuted}")
    if other:
        print(f"  Other:   {other}")
    print(f"  -> {log_path}")
    print(f"  -> {out_dir}/ (.smt2 files)")


# ==================== QUERY OUTPUT ====================

def _print_query_result(result):
    """Print per-field query result to console."""
    print(f"\nSIMD field: {result['simd_field']} [{result['simd_bits'][0]}:{result['simd_bits'][1]}]")
    
    if result['isa_fields']:
        for i, (isa_field, isa_bits) in enumerate(zip(result['isa_fields'], result['isa_bits'])):
            print(f"ISA origin: {isa_field} [{isa_bits[0]}:{isa_bits[1]}]")
    else:
        print("ISA origin: (none — literal or no mapping)")
    
    constraints = result['constraints']
    print(f"\nFound {len(constraints)} constraints:")
    
    for i, pair in enumerate(constraints, 1):
        isa_expr = pair['isa'].expression
        simd_expr = pair['simd'].expression if pair['simd'] else "(translation failed)"
        # Truncate long expressions for console display
        if len(isa_expr) > 200:
            isa_expr = isa_expr[:200] + "..."
        if len(simd_expr) > 200:
            simd_expr = simd_expr[:200] + "..."
        print(f"\n[{i}] ISA:  {isa_expr}")
        print(f"    SIMD: {simd_expr}")


def _write_query_result(result, filepath):
    """Write per-field query result to a file."""
    with open(filepath, 'w') as f:
        f.write(f"=== Query: {result['simd_field']} ===\n")
        f.write(f"SIMD bits: [{result['simd_bits'][0]}:{result['simd_bits'][1]}]\n")
        
        if result['isa_fields']:
            for isa_field, isa_bits in zip(result['isa_fields'], result['isa_bits']):
                f.write(f"ISA origin: {isa_field} [{isa_bits[0]}:{isa_bits[1]}]\n")
        else:
            f.write("ISA origin: (none)\n")
        
        constraints = result['constraints']
        f.write(f"\nConstraints: {len(constraints)}\n")
        f.write("=" * 60 + "\n")
        
        for i, pair in enumerate(constraints, 1):
            f.write(f"\n[{i}] ISA:\n")
            f.write(f"  {pair['isa'].expression}\n")
            f.write(f"\n    SIMD:\n")
            if pair['simd']:
                f.write(f"  {pair['simd'].expression}\n")
            else:
                f.write(f"  (translation failed)\n")
            f.write("-" * 60 + "\n")

def _write_query_all_results(all_results, filepath):
    """Write all per-field query results to a file."""
    with open(filepath, 'w') as f:
        f.write(f"=== Query All SIMD Fields ===\n")
        f.write(f"Fields with constraints: {len(all_results)}\n")
        total_constraints = sum(len(r['constraints']) for r in all_results.values())
        f.write(f"Total constraints: {total_constraints}\n")
        f.write("=" * 60 + "\n\n")
        
        for field_name, field_result in all_results.items():
            f.write(f"--- {field_result['simd_field']} [{field_result['simd_bits'][0]}:{field_result['simd_bits'][1]}] ---\n")
            if field_result['isa_fields']:
                for isa_field, isa_bits in zip(field_result['isa_fields'], field_result['isa_bits']):
                    f.write(f"ISA: {isa_field} [{isa_bits[0]}:{isa_bits[1]}]\n")
            f.write(f"Constraints: {len(field_result['constraints'])}\n")
            for i, pair in enumerate(field_result['constraints'], 1):
                f.write(f"  [{i}] ISA: {pair['isa'].expression[:150]}{'...' if len(pair['isa'].expression) > 150 else ''}\n")
                if pair['simd']:
                    f.write(f"      SIMD: {pair['simd'].expression[:150]}{'...' if len(pair['simd'].expression) > 150 else ''}\n")
            f.write("\n")


# ==================== MAIN ====================

def main():
    """Entry point: parse arguments and dispatch."""
    config = load_config()
    
    # Parse arguments
    pipeline_id = sys.argv[1] if len(sys.argv) >= 2 else None
    map_only = '--map' in sys.argv
    
    if pipeline_id in ('-h', '--help'):
        print("Usage: python3 main.py [pipeline_id] [--map] [--query <field>]")
        print()
        print("  (no args):   run using 'input' section from Config.yaml")
        print("  pipeline_id: e.g. op83dve — look up from 'benchmarks' section in Config.yaml")
        print("  all:         run all benchmarks in 'benchmarks' section")
        print("  --map:       run decoder/mapping only (skip validity/constraints)")
        print("  --query <f>: query constraints for a specific SIMD field")
        print()
        benchmarks = config.get('benchmarks', {})
        if benchmarks:
            print(f"Available benchmarks ({len(benchmarks)}):")
            for name in sorted(benchmarks.keys(),
                              key=lambda x: (int(re.search(r'\d+', x).group()) if re.search(r'\d+', x) else 0, x)):
                print(f"  {name}")
        sys.exit(0)
    
    if pipeline_id == 'all':
        # Run all benchmarks from benchmarks section
        benchmarks = config.get('benchmarks', {})
        if not benchmarks:
            print("[ERROR] No 'benchmarks' section in Config.yaml")
            sys.exit(1)
        available = sorted(benchmarks.keys(),
                          key=lambda x: (int(re.search(r'\d+', x).group()) if re.search(r'\d+', x) else 0, x))
        print(f"Running all {len(available)} benchmarks from Config.yaml...")
        print("="*60)
        results = {}
        for pid in available:
            print(f"\n{'#'*60}")
            print(f"# Benchmark: {pid}")
            print(f"{'#'*60}")
            try:
                run_pipeline(config, pid, map_only)
                results[pid] = "✅ OK"
            except Exception as e:
                results[pid] = f"❌ {e}"
                print(f"[ERROR] {pid} failed: {e}")
        
        # Print summary
        print(f"\n{'='*60}")
        print(f"SUMMARY: {len(available)} benchmarks")
        print(f"{'='*60}")
        ok = sum(1 for v in results.values() if v.startswith("✅"))
        fail = len(results) - ok
        for pid, status in results.items():
            print(f"  {pid:20s} {status}")
        print(f"\n  Passed: {ok}/{len(results)}, Failed: {fail}/{len(results)}")
        return
    
    # Single benchmark: pipeline_id from arg, or None (use 'input' section)
    run_pipeline(config, pipeline_id, map_only)

if __name__ == "__main__":
    main()
