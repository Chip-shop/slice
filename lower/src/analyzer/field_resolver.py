"""
Field resolver: resolves ISA/SIMD field names to/from bit ranges.

Provides field resolution logic used by both ConstraintTranslator and
per-field query workflows. Depends on ForwardMap (components) and
ReverseMap (entries) directly.
"""

import re
from ..util import DebugLogger


class FieldResolver:
    """Resolves ISA/SIMD field names to/from bit ranges."""
    
    def __init__(self, mapping_relation, logger=None):
        """
        Args:
            mapping_relation: MappingRelation object (facade)
            logger: DebugLogger instance (optional)
        """
        self.mapping_relation = mapping_relation
        self.logger = logger or DebugLogger("/dev/null", enabled=False)
        self.target_type_struct = self._get_target_type_struct()
    
    # ==================== SIMD FIELD RESOLUTION ====================
    
    def resolve_target_field(self, translated_ref):
        """Resolve a translated bit range like 'instr_simd[279:272]' to a field name.
        
        Returns:
            - 'instr_simd.field_name' if exact match
            - 'instr_simd.field_name[H:L]' if partial slice
            - None if no resolution possible (keeps original bit range)
        """
        if not self.target_type_struct:
            return None
        
        var_name = self.mapping_relation.variable_name
        m = re.match(rf'^{re.escape(var_name)}\[(\d+):(\d+)\]$', translated_ref)
        if not m:
            return None
        
        high = int(m.group(1))
        low = int(m.group(2))
        
        result = self.target_type_struct.get_struct_field_by_bits(high, low)
        if not result:
            return None
        
        field_name, field_slice = result
        if field_slice is None:
            self.logger.log(f"  Resolved {translated_ref} -> {var_name}.{field_name} (exact)", "FIELD_RESOLVE", 3)
            return f"{var_name}.{field_name}"
        else:
            if field_slice[0] == field_slice[1]:
                self.logger.log(f"  Resolved {translated_ref} -> {var_name}.{field_name}[{field_slice[0]}] (single bit)", "FIELD_RESOLVE", 3)
                return f"{var_name}.{field_name}[{field_slice[0]}]"
            else:
                self.logger.log(f"  Resolved {translated_ref} -> {var_name}.{field_name}[{field_slice[0]}:{field_slice[1]}] (partial)", "FIELD_RESOLVE", 3)
                return f"{var_name}.{field_name}[{field_slice[0]}:{field_slice[1]}]"
    
    def get_all_simd_fields(self):
        """List all top-level SIMD field names from the target TypeStruct.
        
        Returns:
            List of field name strings (e.g. ['num_partitions', 'opcode', ...])
        """
        if not self.target_type_struct:
            return []
        return list(self.target_type_struct.sub_structs.keys())
    
    # ==================== ISA FIELD RESOLUTION ====================
    
    def resolve_isa_field(self, isa_expr, isa_high, isa_low):
        """Resolve an ISA bit range to field name(s) using ISA TypeStruct.
        
        Returns:
            List of ISA field name strings (e.g. ['instr_isa.op0', 'instr_isa.op1'])
            or empty list if not resolved.
        """
        m = re.match(r'^(\w+)', isa_expr.strip())
        if not m:
            return []
        isa_var = m.group(1)
        
        mr = self.mapping_relation
        if mr.context_type == 'function':
            context = mr.global_context.functions.get(mr.context_name)
        else:
            context = mr.global_context.modules.get(mr.context_name)
        
        if not context or isa_var not in context.variables:
            return []
        
        var_obj = context.variables[isa_var]
        if not var_obj.data_type or not context.type_db:
            return []
        
        isa_type_struct = context.type_db.get_type(var_obj.data_type)
        if not isa_type_struct:
            return []
        
        # Try exact match first
        result = isa_type_struct.get_struct_field_by_bits(isa_high, isa_low)
        if result:
            field_name, field_slice = result
            if field_slice is None:
                return [f"{isa_var}.{field_name}"]
        
        # Range spans multiple fields — enumerate
        return self._enumerate_isa_fields_in_range(isa_type_struct, isa_var, isa_high, isa_low)
    
    def _enumerate_isa_fields_in_range(self, type_struct, var_name, high_bit, low_bit):
        """Enumerate all ISA field names whose bits fall within [high_bit:low_bit]."""
        results = []
        if not type_struct.sub_structs:
            return results
        
        current_bit = 0
        for field_name, field_struct in reversed(list(type_struct.sub_structs.items())):
            field_bits = field_struct.bits if field_struct else 0
            field_low = current_bit
            field_high = current_bit + field_bits - 1
            current_bit += field_bits
            
            if field_high < low_bit or field_low > high_bit:
                continue
            
            results.append(f"{var_name}.{field_name}")
            
            if field_struct and field_struct.sub_structs:
                sub_high = min(high_bit, field_high) - field_low
                sub_low = max(low_bit, field_low) - field_low
                sub_results = self._enumerate_isa_fields_in_range(
                    field_struct, f"{var_name}.{field_name}", sub_high, sub_low)
                results.extend(sub_results)
        
        return results
    
    # ==================== SIMD → ISA LOOKUP ====================
    
    def lookup_simd_to_isa(self, simd_high, simd_low):
        """Use forward map (components) to find ISA source(s) for a SIMD bit range.
        
        Returns:
            List of (isa_expr, isa_high, isa_low) tuples, or empty list.
        """
        results = []
        
        for comp in self.mapping_relation.components:
            comp_high = comp.get('high_bit')
            comp_low = comp.get('low_bit')
            comp_type = comp.get('type', '')
            comp_expr = comp.get('expr', '')
            
            if comp_high is None or comp_low is None:
                continue
            if comp_high < simd_low or comp_low > simd_high:
                continue
            if comp_type == 'LiteralExpr':
                continue
            
            if comp_type in ('VariableExpr', 'IndexOpExpr'):
                m = re.match(r'^(\w+)\[(\d+):(\d+)\]$', comp_expr.strip())
                if m:
                    isa_high = int(m.group(2))
                    isa_low = int(m.group(3))
                    if simd_low > comp_low:
                        isa_low += simd_low - comp_low
                    if simd_high < comp_high:
                        isa_high -= comp_high - simd_high
                    results.append((comp_expr, isa_high, isa_low))
                else:
                    results.append((comp_expr, comp_high - comp_low, 0))
            elif comp_type == 'TernaryOpExpr':
                results.append((comp_expr, comp_high - comp_low, 0))
        
        return results
    
    # ==================== TERNARY / AMBIGUITY CHECKS ====================
    
    def get_ternary_condition(self, variable, field):
        """Check if a field's mapping goes through a ternary path in the reverse map.

        Returns:
            dict with 'condition' and 'branch' if ternary, or None if direct.
        """
        source_bit_range = self.mapping_relation.get_field_bit_range(variable, field)
        if not source_bit_range:
            return None

        source_high, source_low = source_bit_range
        return self.get_ternary_condition_range(variable, source_high, source_low)

    def get_ternary_condition_range(self, variable, source_high, source_low):
        """Same as get_ternary_condition(), but for an already-resolved bit range.

        Used for constraint fields referenced as a plain vector slice (e.g.
        "isa[7:4]") that have no struct field name to resolve via
        get_field_bit_range().
        """
        for bit_range, stored_entries in self.mapping_relation.reverse_map.items():
            range_match = re.match(rf'^{re.escape(variable)}\[(\d+):(\d+)\]$', bit_range)
            if not range_match:
                continue
            rh, rl = int(range_match.group(1)), int(range_match.group(2))
            if source_high <= rh and source_low >= rl:
                entries = stored_entries if isinstance(stored_entries, list) else [stored_entries]
                for entry in entries:
                    if isinstance(entry, dict) and entry.get('type') == 'TernaryOpExpr':
                        return {
                            'condition': entry.get('ternary_condition', None),
                            'branch': entry.get('ternary_branch', None),
                        }
        return None

    def check_ambiguous_mapping(self, variable, field):
        """Warn if a field has multiple non-ternary mappings to different destinations.

        Returns:
            Warning key tuple if ambiguous, or None.
        """
        source_bit_range = self.mapping_relation.get_field_bit_range(variable, field)
        if not source_bit_range:
            return None

        source_high, source_low = source_bit_range
        return self.check_ambiguous_mapping_range(variable, source_high, source_low, f"{variable}.{field}")

    def check_ambiguous_mapping_range(self, variable, source_high, source_low, label=None):
        """Same as check_ambiguous_mapping(), but for an already-resolved bit range.

        Used for constraint fields referenced as a plain vector slice (e.g.
        "isa[7:4]") that have no struct field name. `label` is the text shown
        in the ambiguity warning; defaults to the bracket-slice spelling.
        """
        if label is None:
            label = f"{variable}[{source_high}:{source_low}]"

        candidates = []
        for bit_range, stored_entries in self.mapping_relation.reverse_map.items():
            range_match = re.match(rf'^{re.escape(variable)}\[(\d+):(\d+)\]$', bit_range)
            if not range_match:
                continue
            rh, rl = int(range_match.group(1)), int(range_match.group(2))
            if source_high <= rh and source_low >= rl:
                entries = stored_entries if isinstance(stored_entries, list) else [stored_entries]
                for entry in entries:
                    if isinstance(entry, dict) and entry.get('type') != 'TernaryOpExpr':
                        width = rh - rl + 1
                        candidates.append((width, rh, rl, entry))

        if len(candidates) <= 1:
            return None

        min_width = min(c[0] for c in candidates)
        same_width = [c for c in candidates if c[0] == min_width]
        if len(same_width) > 1:
            dests = set()
            for _, rh, rl, entry in same_width:
                oh = rh - source_high
                ol = source_low - rl
                dh = entry['high_bit'] - oh
                dl = entry['low_bit'] + ol
                dests.add((dh, dl))
            if len(dests) > 1:
                warning_key = (label, f"{source_high}:{source_low}", len(dests))
                self.logger.log(
                    f"[WARNING] Ambiguous mapping: {label} [{source_high}:{source_low}] -> {len(dests)} destinations",
                    "TRANSLATE_AMBIGUOUS", 0)
                return warning_key
        return None
    
    # ==================== INTERNAL ====================
    
    def _get_target_type_struct(self):
        """Get TypeStruct for the target variable (e.g., instr_simd)."""
        mr = self.mapping_relation
        if mr.context_type == 'function':
            context = mr.global_context.functions.get(mr.context_name)
        else:
            context = mr.global_context.modules.get(mr.context_name)
        
        if context and mr.variable_name in context.variables:
            var_obj = context.variables[mr.variable_name]
            if var_obj.data_type and context.type_db:
                return context.type_db.get_type(var_obj.data_type)
        return None
