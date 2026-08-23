"""
Structure/concatenation expression type
"""

import re
from .base import Expr


class StructureExpr(Expr):
    """Structure/concatenation"""
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        self.components = []
        self._parse()
        debug_log(f"StructureExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
    
    def toString(self):
        if not self.components:
            return f"StructureExpr({{empty}})"
        
        result = f"StructureExpr with {len(self.components)} components:\n"
        for i, comp in enumerate(self.components):
            result += f"  [{i}] {comp.toString()}\n"
        return result.rstrip()
    
    def get_components_list(self):
        """Get a formatted list of component expressions with bit positions"""
        if not self.components:
            return []
        
        components_list = []
        
        # Calculate bit positions from right to left (lowest to highest bits)
        current_low_bit = 0
        
        # Process components in reverse order to calculate positions
        for i, comp in enumerate(reversed(self.components)):
            comp_info = {
                'index': len(self.components) - 1 - i,  # Original index
                'type': type(comp).__name__,
                'expr': comp.expr_string,
                'length': comp.length if hasattr(comp, 'length') else None
            }
            
            # Add bit positions if component has length
            if comp_info['length'] is not None:
                high_bit = current_low_bit + comp_info['length'] - 1
                low_bit = current_low_bit
                comp_info['high_bit'] = high_bit
                comp_info['low_bit'] = low_bit
                current_low_bit += comp_info['length']
            
            components_list.insert(0, comp_info)  # Insert at beginning to maintain order
        
        return components_list
    
    def _parse(self):
        from .factory import ExprFactory
        from src.util import debug_log
        
        splits = self._split_components()
        if splits:
            for i, split in enumerate(splits):
                debug_log(f"StructureExpr parsing component [{i}]: '{split}'", "STRUCT_PARSE", level=4)
                comp = ExprFactory.create(split, self.context, self.simulator)
                debug_log(f"  → Created {type(comp).__name__}", "STRUCT_PARSE", level=4)
                self.components.append(comp)
    
    def _split_components(self):
        expr = self.expr_string.strip()
        if not expr.startswith('{'):
            return []
        
        depth = 0
        for i, char in enumerate(expr):
            if char == '{':
                depth += 1
            elif char == '}':
                depth -= 1
                if depth == 0:
                    content = expr[1:i]
                    break
        else:
            return []
        
        # If no comma, return single component
        if ',' not in content:
            return [content.strip()] if content.strip() else []
        
        parts, current, depths = [], "", {'{': 0, '[': 0, '(': 0}
        closers = {'}': '{', ']': '[', ')': '('}
        
        for char in content:
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
            elif char == ',' and all(d == 0 for d in depths.values()):
                parts.append(current.strip())
                current = ""
                continue
            current += char
        
        if current.strip():
            parts.append(current.strip())
        return parts
    
    def evaluate(self, target_length=None):
        """Evaluate structure with optional target length"""
        from src.util import debug_log
        
        if not self.components:
            return self.expr_string
        
        evaluated_parts = []
        total_length = 0
        
        for i, comp in enumerate(self.components):
            evaluated = comp.evaluate()
            evaluated_parts.append(evaluated)
            
            # Check if component has length
            if not hasattr(comp, 'length') or comp.length is None:
                debug_log(f"FATAL ERROR in StructureExpr.evaluate(): Component missing length", "EVAL_STRUCT", level=0)
                debug_log(f"  Structure: '{self.expr_string}'", "EVAL_STRUCT", level=0)
                debug_log(f"  Component index: [{i}]", "EVAL_STRUCT", level=0)
                debug_log(f"  Component type: {type(comp).__name__}", "EVAL_STRUCT", level=0)
                debug_log(f"  Component expr: '{comp.expr_string}'", "EVAL_STRUCT", level=0)
                debug_log(f"  Component evaluated to: '{evaluated}'", "EVAL_STRUCT", level=0)
                debug_log(f"  Structure evaluation requires all components to have known lengths", "EVAL_STRUCT", level=0)
                print(f"[FATAL] StructureExpr component [{i}] has no length")
                print(f"[FATAL] Component: {comp.expr_string} -> {evaluated}")
                print(f"[FATAL] Component type: {type(comp).__name__}")
                self.length = 0
            
            # Sum up component lengths
            total_length += comp.length
        
        result = '{' + ','.join(evaluated_parts) + '}'
        combined = self._try_combine_literals(result)
        
        # Set length
        if combined != result:
            # Combined into single literal - extract length
            import re
            literal_match = re.match(r"(\d+)'[bdhox]", combined.strip())
            if literal_match:
                self.length = int(literal_match.group(1))
        elif total_length > 0:
            self.length = total_length
        
        length_str = f" (length={self.length})" if self.length else ""
        debug_log(f"StructureExpr: '{self.expr_string}' → '{combined}'{length_str}", "EVAL_STRUCT", level=3)
        return combined
    
    def _try_combine_literals(self, expr):
        concat_match = re.match(r'^\{([^{}]+)\}$', expr)
        if not concat_match:
            return expr
        
        parts = [p.strip() for p in concat_match.group(1).split(',')]
        base_map = {'b': 2, 'd': 10, 'h': 16, 'x': 16, 'o': 8}
        all_literals = True
        total_bits = total_value = 0
        
        for part in parts:
            literal_match = re.match(r"(\d+)'([bdhox])([0-9a-fA-F]+)", part)
            if not literal_match:
                all_literals = False
                break
            
            width = int(literal_match.group(1))
            base = literal_match.group(2)
            value = int(literal_match.group(3), base_map.get(base, 10))
            
            total_value = (total_value << width) | value
            total_bits += width
        
        if all_literals and total_bits > 0:
            return f"{total_bits}'h{total_value:x}"
        
        return expr
