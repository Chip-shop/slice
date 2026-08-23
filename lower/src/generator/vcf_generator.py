"""
VCF Generator: Generates VC Formal proof directories from ConsFlow analysis results.

Generates three proof directories:
  - proof/map/          : Verify forward mapping (decode correctness)
  - proof/reverse_map/  : Verify reverse mapping correctness
  - proof/constraints/  : Verify constraint translation (assume ISA, assert SIMD)
"""

import os
from .sva_formatter import format_sva_assume, format_sva_assert, format_mapping_assert, format_implication_assert


class VCFGenerator:
    """Generates VCF proof files from ConsFlow analysis results."""
    
    def __init__(self, mapping_relation, constraint_set, translator, config):
        """
        Args:
            mapping_relation: MappingRelation object with components and reverse_map
            constraint_set: AtomicConstraintSet with ISA constraints
            translator: ConstraintTranslator with translated SIMD constraints
            config: dict with keys:
                - decoder_function: function name (e.g., "TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode")
                - target_var: target variable name (e.g., "instr_simd")
                - lib_files: list of lib file paths
                - decoder_file: path to decoder SV file
                - output_dir: base output directory (e.g., "result/proof")
        """
        self.mapping = mapping_relation
        self.constraints = constraint_set
        self.translator = translator
        self.config = config
    
    def generate_all(self):
        """Generate all four proof directories."""
        base_dir = self.config['output_dir']
        os.makedirs(base_dir, exist_ok=True)
        
        self._generate_map_proof(os.path.join(base_dir, "map"))
        self._generate_reverse_map_proof(os.path.join(base_dir, "reverse_map"))
        self._generate_constraints_proof(os.path.join(base_dir, "constraints"))
        self._generate_field_map_proof(os.path.join(base_dir, "field_map"))
        
        field_map_assertions = self._get_field_map_assertions()
        print(f"\n=== VCF Proof Generation ===")
        print(f"  proof/map/          : {len(self._get_map_assertions())} assertions")
        print(f"  proof/reverse_map/  : {len(self._get_reverse_map_assertions())} assertions")
        print(f"  proof/constraints/  : {len(self.constraints.constraints)} assumes, "
              f"{len(self.translator.translated_constraints)} asserts")
        print(f"  proof/field_map/    : {len(field_map_assertions)} assertions")
        print(f"  -> {base_dir}/")
    
    def generate_mapping_proofs(self):
        """Generate only map and reverse_map proof directories (no constraints)."""
        base_dir = self.config['output_dir']
        os.makedirs(base_dir, exist_ok=True)
        
        self._generate_map_proof(os.path.join(base_dir, "map"))
        self._generate_reverse_map_proof(os.path.join(base_dir, "reverse_map"))
        
        print(f"\n=== VCF Proof Generation (mapping only) ===")
        print(f"  proof/map/          : {len(self._get_map_assertions())} assertions")
        print(f"  proof/reverse_map/  : {len(self._get_reverse_map_assertions())} assertions")
        print(f"  -> {base_dir}/")
    
    # ==================== PROOF GENERATORS ====================
    
    def _generate_map_proof(self, out_dir):
        """Generate proof/map/ — verify forward mapping (decode correctness)."""
        os.makedirs(out_dir, exist_ok=True)
        
        assertions = self._get_map_assertions()
        
        # Generate test_map.sv
        lines = self._module_header("test_map")
        lines.append("")
        lines.append("    // =========================================================================")
        lines.append("    // Forward Mapping Assertions: verify decode produces correct bit assignments")
        lines.append("    // =========================================================================")
        for assertion in assertions:
            lines.append(assertion)
        lines.append("")
        lines.append("endmodule")
        
        self._write_file(os.path.join(out_dir, "test_map.sv"), "\n".join(lines))
        self._write_tcl(out_dir, "test_map", "test_map.sv")
        self._write_makefile(out_dir, "test_map")
    
    def _generate_reverse_map_proof(self, out_dir):
        """Generate proof/reverse_map/ — verify reverse mapping correctness."""
        os.makedirs(out_dir, exist_ok=True)
        
        assertions = self._get_reverse_map_assertions()
        
        # Generate test_reverse_map.sv
        lines = self._module_header("test_reverse_map")
        lines.append("")
        lines.append("    // =========================================================================")
        lines.append("    // Reverse Mapping Assertions: verify reverse map entries are correct")
        lines.append("    // =========================================================================")
        for assertion in assertions:
            lines.append(assertion)
        lines.append("")
        lines.append("endmodule")
        
        self._write_file(os.path.join(out_dir, "test_reverse_map.sv"), "\n".join(lines))
        self._write_tcl(out_dir, "test_reverse_map", "test_reverse_map.sv")
        self._write_makefile(out_dir, "test_reverse_map")
    
    def _find_undeclared_vars(self, expression):
        """Find undeclared identifiers in a constraint expression.
        
        Uses GlobalContext.is_declared_identifier() to check each standalone
        identifier in the expression.
        
        Returns list of undeclared variable names, or empty list if all OK.
        """
        import re
        gc = self.mapping.global_context
        undeclared = []
        
        # Find all standalone identifiers (not preceded by dot, not digits-only)
        for m in re.finditer(r'\b([a-zA-Z_]\w*)', expression):
            ident = m.group(1)
            pos = m.start()
            # Skip if preceded by dot (field access of a known struct)
            if pos > 0 and expression[pos-1] == '.':
                continue
            # Skip if preceded by ' (SV literal suffix, e.g. 32'h1fffffff, 'd32, 'hA0)
            if pos > 0 and expression[pos-1] == "'":
                continue
            # Check via GlobalContext
            if not gc.is_declared_identifier(ident):
                if ident not in undeclared:
                    undeclared.append(ident)
        
        return undeclared
    
    def _collect_all_undeclared_vars(self):
        """Collect all undeclared variables across ISA and SIMD constraints.
        
        Returns a set of undeclared variable names that need to be declared
        as free inputs in the constraints proof module.
        """
        all_undeclared = set()
        
        for constraint in self.constraints.constraints:
            for var in self._find_undeclared_vars(constraint.expression):
                all_undeclared.add(var)
        
        for constraint in self.translator.translated_constraints:
            for var in self._find_undeclared_vars(constraint.expression):
                all_undeclared.add(var)
        
        return all_undeclared
    
    def _generate_constraints_proof(self, out_dir):
        """Generate proof/constraints/ — verify constraint translation.
        
        Undeclared variables (e.g., src0_tensor_size) are declared as free
        unconstrained inputs in the proof module, keeping all constraints active.
        """
        os.makedirs(out_dir, exist_ok=True)
        
        # Collect all undeclared vars — these will be declared as extra module inputs
        extra_inputs = self._collect_all_undeclared_vars()
        
        # Build assumes and asserts — all constraints stay active (no commenting out)
        assumes = []
        sorted_isa = sorted(self.constraints.constraints, key=lambda c: (c.constraint_type, len(c.expression)))
        for i, constraint in enumerate(sorted_isa, 1):
            line = format_sva_assume(constraint.expression, f"isa_{constraint.constraint_type}_{i}")
            assumes.append(line)
        
        asserts = []
        sorted_simd = sorted(self.translator.translated_constraints, key=lambda c: (c.constraint_type, len(c.expression)))
        for i, constraint in enumerate(sorted_simd, 1):
            line = format_sva_assert(constraint.expression, f"simd_{constraint.constraint_type}_{i}")
            asserts.append(line)
        
        # Generate test_constraints.sv with extra inputs
        lines = self._module_header("test_constraints", extra_inputs=extra_inputs)
        lines.append("")
        lines.append("    // =========================================================================")
        lines.append("    // ISA Constraints (assume): constrain input instr_isa")
        lines.append("    // =========================================================================")
        for assume in assumes:
            lines.append(assume)
        lines.append("")
        lines.append("    // =========================================================================")
        lines.append("    // SIMD Constraints (assert): verify translated constraints hold on instr_simd")
        lines.append("    // =========================================================================")
        for a in asserts:
            lines.append(a)
        lines.append("")
        lines.append("endmodule")
        
        self._write_file(os.path.join(out_dir, "test_constraints.sv"), "\n".join(lines))
        self._write_tcl(out_dir, "test_constraints", "test_constraints.sv")
        self._write_makefile(out_dir, "test_constraints")
    
    def _generate_field_map_proof(self, out_dir):
        """Generate proof/field_map/ — verify per-field translation correctness.
        
        For each ISA field translated to a SIMD field during constraint translation,
        generates an assertion: assert instr_simd.field == instr_isa.field
        For ternary-dependent fields: ternary_cond |-> instr_simd.field == instr_isa.field
        """
        os.makedirs(out_dir, exist_ok=True)
        
        assertions = self._get_field_map_assertions()
        
        if not assertions:
            return
        
        lines = self._module_header("test_field_map")
        lines.append("")
        lines.append("    // =========================================================================")
        lines.append("    // Field-Level Translation Assertions: verify each ISA→SIMD field mapping")
        lines.append("    // Direct:  assert instr_simd.field == instr_isa.field")
        lines.append("    // Ternary: ternary_cond |-> instr_simd.field == instr_isa.field")
        lines.append("    // =========================================================================")
        for assertion in assertions:
            lines.append(assertion)
        lines.append("")
        lines.append("endmodule")
        
        self._write_file(os.path.join(out_dir, "test_field_map.sv"), "\n".join(lines))
        self._write_tcl(out_dir, "test_field_map", "test_field_map.sv")
        self._write_makefile(out_dir, "test_field_map")
    
    def _get_field_map_assertions(self):
        """Build per-field translation assertions from translator.field_translations.
        
        Returns list of SVA assertion strings. Deduplicates by (isa_ref, simd_ref).
        For ternary fields, uses implication: cond |-> simd == isa
        For direct fields, uses: assert simd == isa
        """
        if not self.translator or not self.translator.field_translations:
            return []
        
        assertions = []
        seen = set()  # deduplicate by (isa_ref, simd_ref)
        label_idx = 0
        
        for ft in self.translator.field_translations:
            isa_ref = ft['isa_ref']
            simd_ref = ft['simd_ref']
            ternary_cond = ft.get('ternary_cond')
            
            key = (isa_ref, simd_ref)
            if key in seen:
                continue
            seen.add(key)
            
            label_idx += 1
            # Clean label from field name
            label_name = isa_ref.replace('.', '_').replace('[', '_').replace(']', '').replace(':', '_')
            label = f"fmap_{label_name}"
            
            if ternary_cond:
                # Ternary-dependent: use implication
                if isa_ref is None:
                    print(f"[WARN] Skipping field_map implication assertion: rhs (isa_ref) is None for {simd_ref}")
                    continue
                # Negate condition for false branch fields
                ternary_branch = ft.get('ternary_branch')
                negate = (ternary_branch == 'false')
                assertions.append(format_implication_assert(
                    ternary_cond,
                    simd_ref,
                    isa_ref,
                    label,
                    negate_cond=negate
                ))
            else:
                # Direct mapping: unconditional assert
                assertions.append(format_mapping_assert(simd_ref, isa_ref, label))
        
        return assertions
    
    # ==================== ASSERTION BUILDERS ====================
    
    def _get_map_assertions(self):
        """Build forward mapping assertions from components."""
        assertions = []
        target = self.mapping.variable_name
        
        for idx, comp in enumerate(self.mapping.components):
            if 'high_bit' not in comp or 'low_bit' not in comp:
                continue
            
            dest = f"{target}[{comp['high_bit']}:{comp['low_bit']}]"
            source = comp['expr']
            comp_type = comp.get('type', '')
            width = comp.get('length', '?')
            label = f"map_{comp['high_bit']}_{comp['low_bit']}"
            
            if comp_type == 'IndexOpExpr':
                assertions.append(format_mapping_assert(dest, source, label))
            elif comp_type == 'LiteralExpr':
                assertions.append(format_mapping_assert(dest, source, f"{label}_lit"))
            elif comp_type == 'TernaryOpExpr':
                assertions.append(format_sva_assert(
                    f"{dest} == ({source})",
                    f"{label}_ternary"
                ))
        
        return assertions
    
    def _get_reverse_map_assertions(self):
        """Build reverse mapping assertions from reverse_map entries.
        
        For direct (IndexOpExpr) entries:
            rev_H_L: assert property (@(posedge clk) source == dest);
        
        For ternary entries with sub-range positions:
            true branch:  rev_H_L_true:  assert property (@(posedge clk) cond |-> source == simd[sub_H:sub_L]);
            false branch: rev_H_L_false: assert property (@(posedge clk) !(cond) |-> source == simd[sub_H:sub_L]);
        """
        import re
        assertions = []
        target = self.mapping.variable_name
        label_counts = {}  # Track label usage to disambiguate duplicates
        
        def make_unique_label(base_label):
            """Generate a unique label, appending _1, _2, etc. for duplicates."""
            if base_label in label_counts:
                label_counts[base_label] += 1
                return f"{base_label}_{label_counts[base_label]}"
            else:
                label_counts[base_label] = 0
                return base_label
        
        # Sort by source low bit
        sorted_items = []
        for source_expr, entries in self.mapping.reverse_map.items():
            match = re.match(r'^(\w+)\[(\d+):(\d+)\]$', source_expr)
            low_bit = int(match.group(3)) if match else 0
            sorted_items.append((low_bit, source_expr, entries))
        sorted_items.sort(key=lambda x: x[0])
        
        for _, source_expr, entries in sorted_items:
            if not isinstance(entries, list):
                continue
            for entry in entries:
                comp_type = entry.get('type', '')
                dest = entry.get('dest_range', '')
                length = entry.get('length', '?')
                
                # Extract bits for label base: instr_isa[H:L] -> rev_H_L
                m = re.match(r'^(\w+)\[(\d+):(\d+)\]$', source_expr)
                bits_label = f"{m.group(2)}_{m.group(3)}" if m else f"{length}b"
                
                if comp_type == 'IndexOpExpr':
                    label = make_unique_label(f"rev_{bits_label}")
                    assertions.append(format_mapping_assert(source_expr, dest, label))
                    
                elif comp_type == 'TernaryOpExpr':
                    branch = entry.get('ternary_branch', '?')
                    cond = entry.get('ternary_condition', '?')
                    dest_sub_high = entry.get('dest_sub_high')
                    dest_sub_low = entry.get('dest_sub_low')
                    
                    if dest_sub_high is not None and dest_sub_low is not None:
                        # Generate implication assertion with precise sub-range
                        dest_sub = f"{target}[{dest_sub_high}:{dest_sub_low}]"
                        negate = (branch == 'false')
                        branch_suffix = 'T' if branch == 'true' else 'F'
                        label = make_unique_label(f"rev_{bits_label}_{branch_suffix}")
                        assertions.append(format_implication_assert(
                            cond, source_expr, dest_sub, label, negate_cond=negate
                        ))
                    else:
                        # Fallback: no sub-range info — emit as comment
                        assertions.append(
                            f"    // Ternary: {source_expr} -> {dest} [branch={branch}, cond={cond}]"
                        )
        
        return assertions
    
    # ==================== FILE GENERATORS ====================
    
    def _get_function_io(self):
        """Extract function parameters and return type from the decoder context."""
        mr = self.mapping
        if mr.context_type == 'function':
            context = mr.global_context.functions.get(mr.context_name)
        else:
            context = mr.global_context.modules.get(mr.context_name)
        
        if not context:
            return [], []
        
        inputs = []  # list of (name, data_type)
        outputs = []
        
        for var in context.variables.values():
            if var.type == 'function_param':
                inputs.append((var.name, getattr(var, 'data_type', None)))
            elif var.type == 'function_return':
                outputs.append((var.name, getattr(var, 'data_type', None)))
        
        return inputs, outputs
    
    def _get_packages(self):
        """Extract package names from lib files (files ending with _pkg.sv)."""
        packages = []
        for f in self.config.get('lib_files', []):
            basename = os.path.basename(f)
            if basename.endswith('_pkg.sv'):
                pkg_name = basename.replace('.sv', '')
                packages.append(pkg_name)
        return packages
    
    def _module_header(self, module_name, extra_inputs=None):
        """Generate common module header with decode function call.
        
        Derives port types from the decoder function's parameter/return types,
        and package imports from lib files.
        
        Args:
            module_name: Name for the generated module
            extra_inputs: Optional set of variable names to declare as free
                         unconstrained logic inputs (e.g., {'src0_tensor_size'})
        """
        func = self.config['decoder_function']
        target = self.config['target_var']
        decoder_file = self.config.get('decoder_file', '')
        
        # Get function IO from analysis context
        inputs, outputs = self._get_function_io()
        packages = self._get_packages()
        
        lines = [
            f"// =============================================================================",
            f"// {module_name}.sv - Auto-generated by ConsFlow VCF Generator",
            f"// =============================================================================",
            f"",
        ]
        
        # Package imports
        for pkg in packages:
            lines.append(f"import {pkg}::*;")
        if packages:
            lines.append("")
        
        # Include shared functions (non-package .sv files from lib)
        for lib_file in self.config.get('lib_files', []):
            basename = os.path.basename(lib_file)
            if basename.endswith('.sv') and not basename.endswith('_pkg.sv'):
                lines.append(f'`include "{basename}"')
        
        # Include decoder function
        if decoder_file:
            lines.append(f'`include "{os.path.basename(decoder_file)}"')
        
        # Module declaration with ports derived from function signature
        lines.extend([
            f"",
            f"module {module_name}(",
            f"    input  clk,",
            f"    input  rst_n,",
        ])
        
        # Add function parameters as module inputs (exclude target var — it's the output)
        func_call_args = []
        for i, (name, dtype) in enumerate(inputs):
            if name == target:
                continue  # target var handled as output below
            if dtype:
                lines.append(f"    input  {dtype} {name},")
            else:
                lines.append(f"    input  {name},")
            func_call_args.append(name)
        
        # Add extra free inputs (undeclared vars from constraints, e.g., src0_tensor_size)
        # TODO: Infer actual bit width from constraint usage or validity function signature
        #       Currently hardcoded to [19:0] (20 bits) — may not match all cases
        if extra_inputs:
            lines.append(f"    // --- Extra free inputs (undeclared variables from constraints) ---")
            for var_name in sorted(extra_inputs):
                lines.append(f"    input  logic [19:0] {var_name},  // TODO: infer actual width")
        
        # Add function output (the target variable)
        # Find its type from inputs or outputs. Two decoder calling
        # conventions exist: an "output-argument" style function
        # (`function automatic void decode(input ..., output logic simd);`)
        # where the target variable IS a declared function_param/output, and
        # a "return-value" style function
        # (`function automatic logic [N:0] decode(input ...);
        #    ...; return instr_simd; endfunction`) where the function has no
        # output port at all and the caller must assign the call result.
        # `outputs` (populated from FunctionPrototype/function_return
        # parsing) is always keyed by the function's own name, never by the
        # local variable ConsFlow tracks as target_var, so a returned value
        # never matches `target` by name — detect it structurally instead.
        return_entry = next((o for o in outputs if o[0] == func), None)
        is_return_valued = bool(return_entry and return_entry[1] and 'void' not in return_entry[1])

        target_dtype = None
        for name, dtype in inputs + outputs:
            if name == target:
                target_dtype = dtype
                break
        if target_dtype is None and is_return_valued:
            target_dtype = return_entry[1]

        if target_dtype:
            lines.append(f"    output {target_dtype} {target}")
        else:
            lines.append(f"    output {target}")

        if not is_return_valued:
            func_call_args.append(target)

        lines.extend([
            f");",
            f"",
            f"    always_comb begin",
        ])
        if is_return_valued:
            lines.append(f"        {target} = {func}({', '.join(func_call_args)});")
        else:
            lines.append(f"        {func}({', '.join(func_call_args)});")
        lines.append(f"    end")

        return lines
    
    def _write_tcl(self, out_dir, module_name, sv_file):
        """Generate run.tcl for VC Formal."""
        # Compute relative path back to project root from out_dir
        # e.g. result/op83dve/proof/map/ -> ../../../../
        depth = len(os.path.normpath(out_dir).split(os.sep))
        rel_prefix = "/".join([".."] * depth)
        
        lib_dirs = set()
        for f in self.config.get('lib_files', []):
            lib_dirs.add(os.path.dirname(f))
        decoder_file = self.config.get('decoder_file', '')
        if decoder_file:
            lib_dirs.add(os.path.dirname(decoder_file))
        
        incdir = " ".join([f"+incdir+{rel_prefix}/{d}" for d in sorted(lib_dirs)])
        vcs_flags = f"-error=all,noTMR,noIPDW,noSFCORW,noNS,noDFD -assert svaext {incdir}"
        
        # Get package files
        pkg_files = []
        for f in self.config.get('lib_files', []):
            basename = os.path.basename(f)
            if basename.endswith('_pkg.sv'):
                pkg_files.append(f"{rel_prefix}/{f}")
        
        lines = [
            f"# =============================================================================",
            f"# run.tcl - Auto-generated by ConsFlow VCF Generator",
            f"# Proof: {module_name}",
            f"# =============================================================================",
            f"",
            f"# 1. Analyze & Elaborate",
        ]
        
        for pkg in pkg_files:
            lines.append(f'analyze -format sverilog -vcs {{ {vcs_flags} }} {pkg}')
        lines.append(f'analyze -format sverilog -vcs {{ {vcs_flags} }} {sv_file}')
        
        lines.extend([
            f"",
            f"elaborate {module_name} -sva",
            f"",
            f"# 2. Clock and Reset",
            f"create_clock clk -period 100",
            f"create_reset rst_n -sense low",
            f"",
            f"# 3. Proof",
            f"sim_run -stable",
            f"sim_save_reset",
            f"",
            f"# 4. Run",
            f"check_fv -block",
            f"",
            f"# 5. Report",
            f"report_fv -list",
            f"",
            f"exit",
        ])
        
        self._write_file(os.path.join(out_dir, "run.tcl"), "\n".join(lines))
    
    def _write_makefile(self, out_dir, module_name):
        """Generate Makefile for the proof directory."""
        content = f"""# Makefile - Auto-generated by ConsFlow VCF Generator
# Proof: {module_name}

VCF_ARTIFACTS := vcf.log vcf.log.bak vcst_command.log \\
                 novas.conf novas.rc \\
                 vcst_rtdb vcst_rtdb.bak \\
                 *_learn_dir \\
                 .vc_env_*.txt \\
                 AN.DB csrc simv simv.daidir \\
                 DVEfiles inter.vpd ucli.key \\
                 verdiLog

.PHONY: run clean

run:
\tvcf -f run.tcl

clean:
\trm -rf $(VCF_ARTIFACTS)
"""
        self._write_file(os.path.join(out_dir, "Makefile"), content)
    
    @staticmethod
    def _write_file(filepath, content):
        """Write content to file."""
        with open(filepath, 'w') as f:
            f.write(content)
