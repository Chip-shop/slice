"""
Constraint translation using mapping relations and field resolver.
"""

from .constraints import AtomicConstraint
from .field_resolver import FieldResolver
from ..util import DebugLogger, DEBUG_VERBOSITY


class ConstraintTranslator:
    """Translates constraints using mapping relations."""
    
    def __init__(self, constraint_set, mapping_relation, log_file="translate.log"):
        self.constraint_set = constraint_set
        self.mapping_relation = mapping_relation
        self.translated_constraints = []
        self.translation_results = {}
        self.field_translations = []
        self._ambiguous_warnings = {}
        self.logger = DebugLogger(log_file, enabled=True, verbosity=DEBUG_VERBOSITY)
        
        # Field resolver handles all ISA/SIMD field resolution
        self.resolver = FieldResolver(mapping_relation, self.logger)
        self.target_type_struct = self.resolver.target_type_struct
    
    # ==================== PUBLIC I/O FUNCTIONS ====================
    
    def translate_all_constraints(self):
        """Translate all constraints in the constraint set."""
        total_constraints = len(self.constraint_set.constraints)
        full_translations = 0
        partial_translations = 0
        failed_translations = 0
        self._ambiguous_warnings = {}
        
        self.logger.log(f"Starting translation of {total_constraints} constraints", "TRANSLATE_START", 1)
        self.logger.log(f"Using mapping relation for: {self.mapping_relation.variable_name}", "TRANSLATE_INFO", 2)
        
        print(f"\n=== Constraint Translation ===")
        
        for i, constraint in enumerate(self.constraint_set.constraints, 1):
            self.logger.log(f"Translating constraint {i}/{total_constraints}: [{constraint.constraint_type}] {constraint.expression[:100]}...", "TRANSLATE_PROGRESS", 3)
            
            translated = self.translate_constraint(constraint)
            
            if translated:
                self.translated_constraints.append(translated)
                status = translated.metadata.get('translation_status', 'full')
                if status == 'full':
                    full_translations += 1
                else:
                    partial_translations += 1
                self.logger.log(f"SUCCESS: Constraint {i} translated ({status})", "TRANSLATE_SUCCESS", 2)
                self.logger.log(f"  Original: {constraint.expression}", "TRANSLATE_SUCCESS", 3)
                self.logger.log(f"  Translated: {translated.expression}", "TRANSLATE_SUCCESS", 3)
            else:
                failed_translations += 1
                self.logger.log(f"FAILURE: Constraint {i} translation failed", "TRANSLATE_FAILURE", 1)
                self.logger.log(f"  Failed constraint: {constraint.expression}", "TRANSLATE_FAILURE", 2)
        
        successful_translations = full_translations + partial_translations
        self.translation_results = {
            'total_constraints': total_constraints,
            'successful_translations': successful_translations,
            'full_translations': full_translations,
            'partial_translations': partial_translations,
            'failed_translations': failed_translations,
            'translated_constraints': self.translated_constraints
        }
        
        self.logger.log(f"Translation complete: {successful_translations}/{total_constraints} (full={full_translations}, partial={partial_translations})", "TRANSLATE_COMPLETE", 1)
        
        print(f"  Full:    {full_translations}/{total_constraints}")
        if partial_translations > 0:
            print(f"  Partial: {partial_translations}/{total_constraints}")
        if failed_translations > 0:
            print(f"  Failed:  {failed_translations}/{total_constraints}")
        
        if self._ambiguous_warnings:
            print(f"\n  Ambiguous mappings ({len(self._ambiguous_warnings)} unique):")
            for warning_key, count in sorted(self._ambiguous_warnings.items()):
                field, bits, num_dests = warning_key
                suffix = f" (x{count})" if count > 1 else ""
                print(f"    {field} [{bits}] -> {num_dests} destinations{suffix}")
        
        return self.translation_results
    
    def translate_constraint(self, constraint, priority_field=None):
        """Translate a single constraint using mapping relation.
        
        Returns:
            Translated AtomicConstraint or None if translation failed.
        """
        import re
        
        original_expr = constraint.expression
        translated_expr = original_expr
        translation_count = 0
        failed_fields = []
        total_fields = 0
        
        field_pattern = r'\b(\w+)\.((?:\w+(?:\[\d+\])?\.)*\w+(?:\[\d+\])?)'
        matches = re.findall(field_pattern, original_expr)
        matches = sorted(set(matches), key=lambda m: len(m[0] + m[1]), reverse=True)
        
        for variable, field in matches:
            total_fields += 1
            translated_field = self.mapping_relation.translate(variable, field)
            
            if translated_field:
                original_ref = f"{variable}.{field}"
                
                # Check ambiguity via resolver
                warning_key = self.resolver.check_ambiguous_mapping(variable, field)
                if warning_key:
                    self._ambiguous_warnings[warning_key] = self._ambiguous_warnings.get(warning_key, 0) + 1
                
                # Resolve bit range to field name via resolver
                resolved = self.resolver.resolve_target_field(translated_field)
                simd_ref = resolved if resolved else translated_field
                translated_expr = translated_expr.replace(original_ref, simd_ref)
                
                # Record field translation + ternary info via resolver
                ternary_info = self.resolver.get_ternary_condition(variable, field)
                self.field_translations.append({
                    'isa_ref': original_ref,
                    'simd_ref': simd_ref,
                    'ternary_cond': ternary_info.get('condition') if ternary_info else None,
                    'ternary_branch': ternary_info.get('branch') if ternary_info else None,
                })
                
                translation_count += 1
            else:
                self.logger.log(f"WARNING: No translation found for {variable}.{field}", "TRANSLATE_WARNING", 0)
                failed_fields.append(f"{variable}.{field}")
                print(f"[WARN] No translation for {variable}.{field}")

        # Vector-slice references (e.g. "isa[7:4]" or "isa[5]"). Not every
        # source variable is a packed struct with named fields — a flat
        # `logic [N:0]` input has none, so its constraints reference bits
        # directly. These have no dotted field name to resolve, so the bit
        # range is parsed straight from the slice and looked up in the
        # reverse map via translate_bit_range()/*_range() instead of the
        # field-name path above.
        range_pattern = r'\b(\w+)\[(\d+):(\d+)\]'
        range_matches = re.findall(range_pattern, original_expr)
        bit_pattern = r'\b(\w+)\[(\d+)\](?!\s*:)'
        bit_matches = [(v, b, b) for v, b in re.findall(bit_pattern, original_expr)]
        slice_matches = sorted(set(range_matches) | set(bit_matches),
                                key=lambda m: int(m[1]) - int(m[2]), reverse=True)

        for variable, high_str, low_str in slice_matches:
            high_bit, low_bit = int(high_str), int(low_str)
            original_ref = f"{variable}[{high_bit}:{low_bit}]" if high_bit != low_bit else f"{variable}[{high_bit}]"
            total_fields += 1
            translated_field = self.mapping_relation.translate_bit_range(variable, high_bit, low_bit)

            if translated_field:
                warning_key = self.resolver.check_ambiguous_mapping_range(variable, high_bit, low_bit)
                if warning_key:
                    self._ambiguous_warnings[warning_key] = self._ambiguous_warnings.get(warning_key, 0) + 1

                resolved = self.resolver.resolve_target_field(translated_field)
                simd_ref = resolved if resolved else translated_field
                translated_expr = translated_expr.replace(original_ref, simd_ref)

                ternary_info = self.resolver.get_ternary_condition_range(variable, high_bit, low_bit)
                self.field_translations.append({
                    'isa_ref': original_ref,
                    'simd_ref': simd_ref,
                    'ternary_cond': ternary_info.get('condition') if ternary_info else None,
                    'ternary_branch': ternary_info.get('branch') if ternary_info else None,
                })

                translation_count += 1
            else:
                self.logger.log(f"WARNING: No translation found for {original_ref}", "TRANSLATE_WARNING", 0)
                failed_fields.append(original_ref)
                print(f"[WARN] No translation for {original_ref}")

        if translation_count > 0:
            if failed_fields:
                print(f"[WARN] Partial translation ({translation_count}/{total_fields} fields): "
                      f"untranslated: {', '.join(failed_fields)}")
            
            translated_constraint = AtomicConstraint(
                translated_expr,
                constraint.constraint_type,
                {
                    **constraint.metadata,
                    'translation_status': 'partial' if failed_fields else 'full',
                    'fields_translated': translation_count,
                    'fields_failed': failed_fields,
                    'total_fields': total_fields,
                }
            )
            return translated_constraint
        
        return None
    
    # ==================== PER-FIELD TRANSLATION ====================
    
    def translate_for_field(self, simd_field_name):
        """Translate only constraints relevant to a specific SIMD field."""
        var_name = self.mapping_relation.variable_name
        
        bare_field = simd_field_name
        if bare_field.startswith(f"{var_name}."):
            bare_field = bare_field[len(f"{var_name}."):]
        
        if not self.target_type_struct:
            print(f"[ERROR] No TypeStruct for target variable {var_name}")
            return None
        
        simd_bits = self.target_type_struct.get_bits_by_struct_field(bare_field)
        if not simd_bits:
            print(f"[ERROR] Field '{bare_field}' not found in {var_name} TypeStruct")
            return None
        
        simd_high, simd_low = simd_bits
        full_simd_field = f"{var_name}.{bare_field}"
        
        self.logger.log(f"Query: {full_simd_field} -> [{simd_high}:{simd_low}]", "QUERY", 1)
        
        # Lookup ISA source via resolver
        isa_sources = self.resolver.lookup_simd_to_isa(simd_high, simd_low)
        if not isa_sources:
            print(f"[WARN] No ISA source found for {full_simd_field} [{simd_high}:{simd_low}]")
            return {
                'simd_field': full_simd_field,
                'simd_bits': (simd_high, simd_low),
                'isa_fields': [],
                'isa_bits': [],
                'constraints': [],
            }
        
        # Resolve ISA bit ranges to field names via resolver
        isa_fields = []
        isa_bits_list = []
        for isa_expr, isa_high, isa_low in isa_sources:
            isa_field_names = self.resolver.resolve_isa_field(isa_expr, isa_high, isa_low)
            isa_fields.extend(isa_field_names)
            isa_bits_list.append((isa_high, isa_low))
            self.logger.log(f"  ISA source: {isa_expr} [{isa_high}:{isa_low}] -> {isa_field_names}", "QUERY", 2)
        
        matched_constraints = self._find_constraints_with_fields(isa_fields)
        self.logger.log(f"  Found {len(matched_constraints)} ISA constraints for {isa_fields}", "QUERY", 1)
        
        results = []
        for constraint in matched_constraints:
            translated = self.translate_constraint(constraint, priority_field=full_simd_field)
            results.append({'isa': constraint, 'simd': translated})
        
        seen = {c.expression for c in self.translated_constraints}
        for pair in results:
            if pair['simd'] and pair['simd'].expression not in seen:
                seen.add(pair['simd'].expression)
                self.translated_constraints.append(pair['simd'])
        
        self.translation_results = {
            'total_constraints': len(matched_constraints),
            'successful_translations': len([p for p in results if p['simd']]),
            'failed_translations': len([p for p in results if not p['simd']]),
            'translated_constraints': self.translated_constraints,
        }
        
        return {
            'simd_field': full_simd_field,
            'simd_bits': (simd_high, simd_low),
            'isa_fields': isa_fields,
            'isa_bits': isa_bits_list,
            'constraints': results,
        }
    
    def translate_all_fields(self):
        """Translate constraints for ALL SIMD fields (default mode)."""
        self.translated_constraints = []
        
        all_results = {}
        all_simd_fields = self.resolver.get_all_simd_fields()
        
        print(f"\n=== Per-Field Constraint Translation ===")
        print(f"  SIMD fields: {len(all_simd_fields)}")
        
        for simd_field in all_simd_fields:
            field_result = self.translate_for_field(simd_field)
            if field_result and field_result['constraints']:
                all_results[simd_field] = field_result
        
        total = len(self.constraint_set.constraints)
        success = len(self.translated_constraints)
        self.translation_results = {
            'total_constraints': total,
            'successful_translations': success,
            'failed_translations': total - success,
            'translated_constraints': self.translated_constraints,
        }
        
        print(f"  Fields with constraints: {len(all_results)}")
        print(f"  Translated constraints: {success}/{total}")
        
        return all_results
    
    # ==================== FILE OUTPUT FUNCTIONS ====================
    
    def write_translated_constraints_to_file(self, filepath):
        """Write translated SIMD constraints to a file, sorted by type then length."""
        if not self.translation_results or not self.translation_results.get('translated_constraints'):
            with open(filepath, 'w') as f:
                f.write("No translated constraints available.\n")
            return
        
        with open(filepath, 'w') as f:
            translated = self.translation_results['translated_constraints']
            f.write(f"=== SIMD Translated Constraints ===\n")
            f.write(f"Total: {len(translated)}\n\n")
            
            sorted_translated = sorted(translated, key=lambda c: (c.constraint_type, len(c.expression)))
            for i, constraint in enumerate(sorted_translated, 1):
                f.write(f"{i:2}. [{constraint.constraint_type}] {constraint.expression}\n")
    
    def write_summary_to_file(self, filepath, constraint_set=None):
        """Write translation summary to a file."""
        with open(filepath, 'w') as f:
            f.write(f"=== ConsFlow Translation Summary ===\n\n")
            
            if constraint_set:
                f.write(f"--- ISA Constraints ---\n")
                f.write(f"Total atomic constraints: {len(constraint_set.constraints)}\n")
                f.write(f"Constraint categories: {len(constraint_set.categories)}\n")
                for category, constraints in constraint_set.categories.items():
                    f.write(f"  {category}: {len(constraints)}\n")
                f.write(f"Original expression length: {len(constraint_set.original_expression)} characters\n\n")
            
            if self.translation_results:
                results = self.translation_results
                total = results['total_constraints']
                success = results['successful_translations']
                failed = results['failed_translations']
                rate = (success / total * 100) if total > 0 else 0
                f.write(f"--- Translation Results ---\n")
                f.write(f"Total constraints: {total}\n")
                f.write(f"Successfully translated: {success}\n")
                f.write(f"Failed to translate: {failed}\n")
                f.write(f"Success rate: {rate:.1f}%\n\n")
            
            if self.mapping_relation:
                mr = self.mapping_relation
                f.write(f"--- Mapping Info ---\n")
                f.write(f"Target variable: {mr.variable_name}\n")
                f.write(f"Total components: {len(mr.components)}\n")
                total_entries = sum(len(e) if isinstance(e, list) else 1 for e in mr.reverse_map.values())
                f.write(f"Reverse map entries: {total_entries}\n")
    
    def print_translation_summary(self):
        """Print summary of translation results."""
        if not self.translation_results:
            print("No translation results available. Run translate_all_constraints() first.")
            return
        
        results = self.translation_results
        print(f"\n=== Translation Summary ===")
        print(f"Total constraints: {results['total_constraints']}")
        print(f"Successfully translated: {results['successful_translations']}")
        print(f"Failed to translate: {results['failed_translations']}")
        rate = (results['successful_translations']/results['total_constraints']*100) if results['total_constraints'] > 0 else 0
        print(f"Success rate: {rate:.1f}%")
    
    # ==================== INTERNAL HELPERS ====================
    
    def _find_constraints_with_fields(self, isa_field_names):
        """Search ISA constraints for ones containing any of the given ISA field names."""
        if not isa_field_names:
            return []
        
        matched = []
        for constraint in self.constraint_set.constraints:
            expr = constraint.expression
            for field_name in isa_field_names:
                bare_name = field_name.split('.')[-1] if '.' in field_name else field_name
                if bare_name in expr:
                    matched.append(constraint)
                    break
        
        return matched
