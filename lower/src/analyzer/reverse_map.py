"""
Reverse map: builds and queries the reverse mapping from source bits to target bits.

Given a forward map (components list), builds a reverse lookup table:
    source_variable[H:L] → target_variable[H':L']

Supports direct (IndexOpExpr), variable (VariableExpr), and ternary (TernaryOpExpr)
component types.
"""

import re
from ..util import DebugLogger


class ReverseMap:
    """Builds and stores the reverse map from forward map components."""
    
    def __init__(self, forward_map, logger=None):
        """
        Args:
            forward_map: ForwardMap object with components list
            logger: DebugLogger instance (optional)
        """
        self.forward_map = forward_map
        self.logger = logger or DebugLogger("/dev/null", enabled=False)
        self.entries = {}  # source_bit_range_str → list of mapping entry dicts
        
        self._build_reverse_table()
    
    # ==================== LOOKUP ====================
    
    def lookup(self, variable, source_high, source_low):
        """Find target bit range for a given source bit range.
        
        Strategy:
        1. Find all reverse map ranges that cover the requested bits
        2. Prefer non-ternary (direct) over ternary (conditional)
        3. Among same type, prefer shortest range (most specific)
        4. Calculate bit slice within the selected range
        
        Args:
            variable: Source variable name (e.g., "instr_isa")
            source_high: High bit of source range
            source_low: Low bit of source range
            
        Returns:
            Destination range string (e.g., "instr_simd[279:272]") or None
        """
        target = self.forward_map.variable_name
        
        # Step 1: Find all ranges that cover the requested bits
        candidates = []
        for bit_range, stored_entries in self.entries.items():
            range_match = re.match(rf'^{re.escape(variable)}\[(\d+):(\d+)\]$', bit_range)
            if not range_match:
                continue
            
            range_high = int(range_match.group(1))
            range_low = int(range_match.group(2))
            
            if source_high <= range_high and source_low >= range_low:
                range_length = range_high - range_low + 1
                entry_list = stored_entries if isinstance(stored_entries, list) else [stored_entries]
                for entry in entry_list:
                    if isinstance(entry, dict):
                        candidates.append({
                            'length': range_length,
                            'high': range_high,
                            'low': range_low,
                            'entry': entry,
                        })
        
        if not candidates:
            return None
        
        # Step 2: Select best candidate
        # Prefer non-ternary (direct) over ternary, then shortest range, then lowest bits
        def candidate_sort_key(c):
            is_ternary = 1 if c['entry'].get('type') == 'TernaryOpExpr' else 0
            return (is_ternary, c['length'], c['low'])
        candidates.sort(key=candidate_sort_key)
        best = candidates[0]
        
        range_high = best['high']
        range_low = best['low']
        best_entry = best['entry']
        
        # Step 3: Calculate bit slice within the selected range
        dest_high = best_entry['high_bit']
        dest_low = best_entry['low_bit']
        
        offset_from_high = range_high - source_high
        offset_from_low = source_low - range_low
        
        new_dest_high = dest_high - offset_from_high
        new_dest_low = dest_low + offset_from_low
        
        if new_dest_high >= dest_low and new_dest_low <= dest_high and new_dest_high >= new_dest_low:
            return f"{target}[{new_dest_high}:{new_dest_low}]"
        
        return None
    
    def translate_bit_range_direct(self, variable, high, low):
        """Translate source bit range to target using only direct (non-ternary) mappings.
        
        Used by _translate_ternary_conditions() to avoid circular lookups.
        
        Args:
            variable: Source variable name (e.g., "instr_isa")
            high: High bit on source variable
            low: Low bit on source variable
        
        Returns:
            (target_high, target_low) tuple, or None if no direct mapping found.
        """
        for key, entry_list in self.entries.items():
            entries = entry_list if isinstance(entry_list, list) else [entry_list]
            for entry in entries:
                if entry.get('type') == 'TernaryOpExpr':
                    continue
                
                m = re.match(r'^(\w+)\[(\d+):(\d+)\]$', key)
                if not m:
                    continue
                key_var = m.group(1)
                key_high = int(m.group(2))
                key_low = int(m.group(3))
                
                if key_var != variable:
                    continue
                if high <= key_high and low >= key_low:
                    dest_high = entry['high_bit']
                    dest_low = entry['low_bit']
                    simd_high = dest_high - (key_high - high)
                    simd_low = dest_low + (low - key_low)
                    return (simd_high, simd_low)
        
        return None
    
    def translate_ternary_conditions(self):
        """Second pass: translate ternary conditions from source to target domain.
        
        After _build_reverse_table() completes, all direct (IndexOpExpr) mappings
        are available. Use them to rewrite source bit references in ternary conditions
        to target domain.
        
        Example: "instr_isa[157] == 1'b1" → "instr_simd[1181] == 1'b1"
        """
        target = self.forward_map.variable_name
        
        for key, entry_list in self.entries.items():
            if not isinstance(entry_list, list):
                continue
            for entry in entry_list:
                if entry.get('type') != 'TernaryOpExpr':
                    continue
                cond = entry.get('ternary_condition', '')
                if not cond:
                    continue
                
                def replace_ref(match):
                    var = match.group(1)
                    high = int(match.group(2))
                    low = int(match.group(3)) if match.group(3) is not None else high
                    
                    result = self.translate_bit_range_direct(var, high, low)
                    if result:
                        simd_high, simd_low = result
                        if simd_high == simd_low:
                            return f"{target}[{simd_high}]"
                        else:
                            return f"{target}[{simd_high}:{simd_low}]"
                    self.logger.log(
                        f"[WARN] Cannot translate ternary condition bit: {match.group(0)}",
                        "TERNARY_TRANSLATE", 0)
                    return match.group(0)
                
                translated = re.sub(r'(\w+)\[(\d+)(?::(\d+))?\]', replace_ref, cond)
                entry['ternary_condition'] = translated
    
    # ==================== BUILD ====================
    
    def _build_reverse_table(self):
        """Build reverse table from forward map components."""
        self.entries = {}
        gc = self.forward_map.global_context
        context_name = self.forward_map.context_name
        context_type = self.forward_map.context_type
        variable_name = self.forward_map.variable_name
        simulator = self.forward_map.simulator
        
        for comp in self.forward_map.components:
            if 'high_bit' not in comp or 'low_bit' not in comp:
                continue
            
            source_expr = comp['expr']
            comp_type = comp.get('type', '')
            dest_range = f"{variable_name}[{comp['high_bit']}:{comp['low_bit']}]"
            
            mapping_entry = {
                'dest_range': dest_range,
                'type': comp_type,
                'length': comp.get('length'),
                'high_bit': comp['high_bit'],
                'low_bit': comp['low_bit'],
                'comp_info': comp
            }
            
            if comp_type == 'VariableExpr':
                from src.expr.variable import VariableExpr
                context = gc.functions.get(context_name) if context_type == 'function' else gc.modules.get(context_name)
                var_expr = VariableExpr(source_expr, context, simulator)
                if hasattr(var_expr, 'variable') and hasattr(var_expr, 'high_bit') and hasattr(var_expr, 'low_bit'):
                    self._add_entry(var_expr.variable, var_expr.high_bit, var_expr.low_bit, mapping_entry)
                else:
                    if source_expr not in self.entries:
                        self.entries[source_expr] = []
                    self.entries[source_expr].append(mapping_entry)
                    
            elif comp_type == 'IndexOpExpr':
                match = re.match(r'^(\w+)\[(\d+):(\d+)\]$', source_expr)
                if match:
                    variable = match.group(1)
                    source_high = int(match.group(2))
                    source_low = int(match.group(3))
                    self._add_entry(variable, source_high, source_low, mapping_entry)
                else:
                    if source_expr not in self.entries:
                        self.entries[source_expr] = []
                    self.entries[source_expr].append(mapping_entry)
                    
            elif comp_type == 'TernaryOpExpr':
                self._update_with_ternary(comp, mapping_entry)
                
            elif comp_type in ('LiteralExpr', 'OperandExpr'):
                continue
            else:
                print(f"WARNING: Unknown expression type '{comp_type}' in component: {source_expr}")
                continue
    
    def _update_with_ternary(self, comp, mapping_entry):
        """Handle ternary expressions for reverse mapping.
        
        Decomposes each branch to compute exact sub-range positions for each
        variable reference within the target destination.
        """
        from src.expr.operand import TernaryOpExpr
        from src.expr.structure import StructureExpr
        
        gc = self.forward_map.global_context
        context_name = self.forward_map.context_name
        context_type = self.forward_map.context_type
        simulator = self.forward_map.simulator
        
        source_expr = comp['expr']
        dest_high = mapping_entry['high_bit']
        dest_low = mapping_entry['low_bit']
        
        context = gc.functions.get(context_name) if context_type == 'function' else gc.modules.get(context_name)
        ternary = TernaryOpExpr(source_expr, context, simulator)
        
        if not ternary.condition or not ternary.true_expr or not ternary.false_expr:
            self.logger.log(f"WARNING: Could not parse ternary: {source_expr[:80]}...", "TERNARY_MAP", 1)
            return
        
        true_val = ternary.true_expr.evaluate()
        false_val = ternary.false_expr.evaluate()
        cond_val = ternary.condition.evaluate()
        
        def decompose_branch(branch_val, branch_name):
            results = []
            branch_val = branch_val.strip()
            
            if branch_val.startswith('{') and branch_val.endswith('}'):
                struct = StructureExpr(branch_val, context, simulator)
                struct.evaluate()
                components = struct.get_components_list()
                
                for sub_comp in components:
                    sub_expr = sub_comp.get('expr', '')
                    sub_length = sub_comp.get('length')
                    sub_low = sub_comp.get('low_bit')
                    sub_high = sub_comp.get('high_bit')
                    
                    if sub_low is None or sub_high is None or sub_length is None:
                        continue
                    
                    m = re.match(r'^(\w+)\[(\d+):(\d+)\]$', sub_expr.strip())
                    if m and not m.group(1).isdigit():
                        var = m.group(1)
                        src_h = int(m.group(2))
                        src_l = int(m.group(3))
                        dest_sub_low = dest_low + sub_low
                        dest_sub_high = dest_low + sub_high
                        results.append((var, src_h, src_l, dest_sub_high, dest_sub_low))
            else:
                m = re.match(r'^(\w+)\[(\d+):(\d+)\]$', branch_val.strip())
                if m and not m.group(1).isdigit():
                    var = m.group(1)
                    src_h = int(m.group(2))
                    src_l = int(m.group(3))
                    results.append((var, src_h, src_l, dest_high, dest_low))
            
            return results
        
        for branch_name, branch_val in [('true', true_val), ('false', false_val)]:
            refs = decompose_branch(branch_val, branch_name)
            for variable, source_high, source_low, dest_sub_high, dest_sub_low in refs:
                ref_entry = {
                    'dest_range': mapping_entry['dest_range'],
                    'type': 'TernaryOpExpr',
                    'length': mapping_entry.get('length'),
                    'high_bit': dest_high,
                    'low_bit': dest_low,
                    'ternary_branch': branch_name,
                    'ternary_condition': cond_val,
                    'dest_sub_high': dest_sub_high,
                    'dest_sub_low': dest_sub_low,
                    'comp_info': comp
                }
                self._add_entry(variable, source_high, source_low, ref_entry)
    
    def _add_entry(self, variable, source_high, source_low, mapping_entry):
        """Add entry to reverse map: variable[high:low] → mapping_entry_list."""
        source_key = f"{variable}[{source_high}:{source_low}]"
        if source_key not in self.entries:
            self.entries[source_key] = []
        self.entries[source_key].append(mapping_entry)
