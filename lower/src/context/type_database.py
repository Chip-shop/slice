"""
TypeDatabase for managing SystemVerilog type definitions
"""

from .type_struct import TypeStruct



class TypeDatabase:
    """Database for managing SystemVerilog type definitions"""
    
    # ==================== INITIALIZATION ====================
    
    def __init__(self, compilation=None):
        self.types = {}  # type_name -> TypeStruct
        self.raw_types = {}  # pyslang symbols
        if compilation:
            self._collect_types(compilation)
            self._analyze_all_types()
    
    # ==================== PUBLIC I/O FUNCTIONS ====================
    
    def get_type(self, name):
        """Get a TypeStruct by name, also tries stripping package prefix"""
        result = self.types.get(name)
        if result is None and '::' in name:
            result = self.types.get(name.split('::')[-1])
        return result
    
    # ==================== INTERNAL HELPER FUNCTIONS ====================
    
    def _collect_types(self, compilation):
        """Collect all type definitions from compilation"""
        from ..util import debug_log
        
        def collect_type(symbol):
            if hasattr(symbol, 'name') and hasattr(symbol, 'targetType'):
                self.raw_types[symbol.name] = symbol
                debug_log(f"Collected type: {symbol.name}", "TYPE_COLLECT", level=3)
        
        compilation.getRoot().visit(collect_type)
        debug_log(f"Total types collected: {len(self.raw_types)}", "TYPE_COLLECT", level=2)
        debug_log(f"Collected types: {list(self.raw_types.keys())}", "TYPE_COLLECT", level=4)
    
    def _analyze_all_types(self):
        """Analyze all types in the database"""
        from ..util import debug_log
        debug_log(f"Analyzing {len(self.raw_types)} collected types", "TYPE_ANALYZE", level=2)
        
        for type_name in self.raw_types.keys():
            debug_log(f"Analyzing type: {type_name}", "TYPE_ANALYZE", level=3)
            self._build_type_struct(type_name)
        
        debug_log(f"Analysis complete. Built types: {list(self.types.keys())}", "TYPE_ANALYZE", level=2)
    
    def _add_type(self, type_struct):
        """Add a TypeStruct to the database"""
        self.types[type_struct.name] = type_struct
    
    def _build_type_struct(self, type_name, visited=None):
        """Build TypeStruct objects from pyslang types"""
        from ..util import debug_log
        
        if visited is None:
            visited = set()
        
        # Avoid infinite recursion
        if type_name in visited:
            return self.get_type(type_name)
        
        # Check if already built
        existing = self.get_type(type_name)
        if existing:
            return existing
        
        # Strip package prefix (e.g., "tpb_pkg::tpb_indirect_frmt_t" -> "tpb_indirect_frmt_t")
        # Always strip — the base type or array base type may be in raw_types without the prefix.
        if '::' in type_name:
            stripped_name = type_name.split('::')[-1]
            debug_log(f"Stripped package prefix: '{type_name}' -> '{stripped_name}'", "TYPE_BUILD", level=3)
            type_name = stripped_name
        
        # Handle typedef arrays: e.g., "NEURON_ISA_TPB_CCINST[14:0]"
        # or with package prefix: "tpb_isa_pkg::NEURON_ISA_TPB_CCINST[14:0]"
        # These are arrays of a typedef/struct type, NOT bit/logic arrays.
        # Split into base type + array dimensions, look up base type, multiply.
        if type_name not in self.raw_types:
            import re
            # Try matching with optional package prefix (pkg::TYPE[H:L])
            array_name = type_name
            if '::' in array_name:
                array_name = array_name.split('::')[-1]
            array_match = re.match(r'^(\w+?)(\[[\d:]+\])+$', array_name)
            if array_match:
                base_type_name = array_match.group(1)
                # Only handle non-bit/logic types (bit/logic handled by _calculate_type_bit_width)
                if base_type_name not in ('bit', 'logic'):
                    dimensions = re.findall(r'\[(\d+):(\d+)\]', array_name)
                    if dimensions and (base_type_name in self.raw_types or self.get_type(base_type_name)):
                        debug_log(f"Typedef array detected: '{type_name}' -> base='{base_type_name}', dims={dimensions}", "TYPE_BUILD", level=3)
                        base_struct = self._build_type_struct(base_type_name, visited)
                        if base_struct:
                            element_bits = base_struct.bits
                            array_size = 1
                            for high_str, low_str in dimensions:
                                array_size *= (int(high_str) - int(low_str) + 1)
                            total_bits = element_bits * array_size
                            debug_log(f"Typedef array '{type_name}': {element_bits} bits/elem × {array_size} elems = {total_bits} bits", "TYPE_BUILD", level=3)
                            type_struct = TypeStruct(type_name, total_bits)
                            self._add_type(type_struct)
                            return type_struct
        
        # Special Situation of undefined Type
        if type_name not in self.raw_types:
            # Basic type - calculate bits from string
            bits = self._calculate_type_bit_width(type_name)
            debug_log(f"Building basic type '{type_name}': estimated {bits} bits", "TYPE_BUILD", level=4)
            
            # For unknown struct types, use a reasonable default
            if bits == 0 and (type_name.endswith('_STRUCT') or type_name.endswith('_t')):
                debug_log(f"FATAL ERROR in TypeDatabase._build_type_struct(): Unknown struct type", "TYPE_BUILD", level=0)
                debug_log(f"  Type name: '{type_name}'", "TYPE_BUILD", level=0)
                debug_log(f"  Available raw_types: {list(self.raw_types.keys())}", "TYPE_BUILD", level=0)
                debug_log(f"  This struct type is not defined in the source files", "TYPE_BUILD", level=0)
                print(f"[ERROR] Unknown struct type '{type_name}' - not found in source files")
                print(f"[ERROR] Available types: {list(self.raw_types.keys())[:10]}...")
                bits = 512  # fallback default
            elif bits == 0:
                debug_log(f"ERROR in TypeDatabase._build_type_struct(): Unknown basic type", "TYPE_BUILD", level=0)
                debug_log(f"  Type name: '{type_name}'", "TYPE_BUILD", level=0)
                debug_log(f"  Could not estimate bits from type string", "TYPE_BUILD", level=0)
                print(f"[ERROR] Unknown basic type '{type_name}' - cannot determine bit width, using 0")
            
            type_struct = TypeStruct(type_name, bits)
            self._add_type(type_struct)
            debug_log(f"Added basic type '{type_name}' with {bits} bits", "TYPE_BUILD", level=3)
            return type_struct
        
        visited.add(type_name)
        symbol = self.raw_types[type_name]
        declared_type = symbol.targetType
        
        debug_log(f"Building complex type '{type_name}' from symbol", "TYPE_BUILD", level=3)
        
        if hasattr(declared_type, 'type'):
            actual_type = declared_type.type
            type_class = type(actual_type).__name__
            
            debug_log(f"Type class for '{type_name}': {type_class}", "TYPE_BUILD", level=4)
            
            # Get bit width
            bits = actual_type.bitWidth if hasattr(actual_type, 'bitWidth') else 0
            debug_log(f"Pyslang bitWidth for '{type_name}': {bits}", "TYPE_BUILD", level=4)
            
            # If pyslang returns 0 bits, try to calculate from type string
            if bits == 0:
                bits = self._calculate_type_bit_width(type_name)
                debug_log(f"Calculated bits for '{type_name}': {bits}", "TYPE_BUILD", level=4)
            
            # Handle enums
            if type_class == 'EnumType':
                type_struct = TypeStruct(type_name, bits, is_enum=True)
                self._add_type(type_struct)
                debug_log(f"Built enum '{type_name}' with {bits} bits", "TYPE_BUILD", level=3)
                visited.remove(type_name)
                return type_struct
            
            # Handle packed arrays
            if type_class == 'PackedArrayType':
                debug_log(f"Building packed array '{type_name}' with {bits} bits", "TYPE_BUILD", level=3)
                type_struct = TypeStruct(type_name, bits)
                self._add_type(type_struct)
                debug_log(f"Built packed array '{type_name}' with {bits} bits", "TYPE_BUILD", level=3)
                visited.remove(type_name)
                return type_struct
            
            # Handle packed structs
            elif type_class == 'PackedStructType':
                debug_log(f"Building struct '{type_name}' with {bits} bits", "TYPE_BUILD", level=3)
                
                type_struct = TypeStruct(type_name, bits, is_union=False)
                self._add_type(type_struct)  # Add early to handle recursion
                
                members = self._get_struct_members(actual_type)
                debug_log(f"Found {len(members)} members in struct '{type_name}'", "TYPE_BUILD", level=4)
                
                for member_name, member_type in members:
                    type_str = str(member_type)
                    debug_log(f"  Processing struct member '{member_name}': {type_str}", "TYPE_BUILD", level=4)
                    sub_struct = self._build_type_struct(type_str, visited)
                    if sub_struct is not None:
                        type_struct.add_field(member_name, sub_struct)
                        debug_log(f"  Added field '{member_name}' to struct '{type_name}'", "TYPE_BUILD", level=4)
                
                debug_log(f"Successfully built struct '{type_name}' with {len(type_struct.sub_structs)} fields", "TYPE_BUILD", level=3)
                visited.remove(type_name)
                return type_struct
            
            # Handle packed unions
            elif type_class == 'PackedUnionType':
                debug_log(f"Building union '{type_name}' with {bits} bits", "TYPE_BUILD", level=3)
                
                # For unions, calculate the size as the maximum of all member sizes
                members = self._get_struct_members(actual_type)
                max_bits = 0
                for member_name, member_type in members:
                    type_str = str(member_type)
                    member_bits = self._calculate_type_bit_width(type_str)
                    if member_bits > max_bits:
                        max_bits = member_bits
                # Use the calculated max size instead of pyslang's bitWidth
                if max_bits > bits:
                    bits = max_bits
                    debug_log(f"Adjusted union '{type_name}' size to {bits} bits", "TYPE_BUILD", level=4)
                
                type_struct = TypeStruct(type_name, bits, is_union=True)
                self._add_type(type_struct)  # Add early to handle recursion
                
                debug_log(f"Found {len(members)} members in union '{type_name}'", "TYPE_BUILD", level=4)
                
                for member_name, member_type in members:
                    type_str = str(member_type)
                    debug_log(f"  Processing union member '{member_name}': {type_str}", "TYPE_BUILD", level=4)
                    sub_struct = self._build_type_struct(type_str, visited)
                    if sub_struct is not None:
                        type_struct.add_field(member_name, sub_struct)
                        debug_log(f"  Added field '{member_name}' to union '{type_name}'", "TYPE_BUILD", level=4)
                
                debug_log(f"Successfully built union '{type_name}' with {len(type_struct.sub_structs)} fields", "TYPE_BUILD", level=3)
                visited.remove(type_name)
                return type_struct
            else:
                debug_log(f"FATAL ERROR in TypeDatabase._build_type_struct(): Unhandled type class", "TYPE_BUILD", level=0)
                debug_log(f"  Type name: '{type_name}'", "TYPE_BUILD", level=0)
                debug_log(f"  Type class: '{type_class}'", "TYPE_BUILD", level=0)
                debug_log(f"  Symbol: {symbol}", "TYPE_BUILD", level=0)
                debug_log(f"  Declared type: {declared_type}", "TYPE_BUILD", level=0)
                debug_log(f"  Supported classes: EnumType, PackedArrayType, PackedStructType, PackedUnionType", "TYPE_BUILD", level=0)
                print(f"[ERROR] Cannot build type '{type_name}' - unhandled type class '{type_class}'")
                print(f"[ERROR] This typically means:")
                print(f"[ERROR]   - Type definition has syntax errors (ErrorType)")
                print(f"[ERROR]   - Missing dependencies in compilation")
                print(f"[ERROR]   - Unsupported type construct")
        else:
            debug_log(f"No declared_type.type for '{type_name}'", "TYPE_BUILD", level=2)
        
        visited.remove(type_name)
        debug_log(f"Failed to build type '{type_name}'", "TYPE_BUILD", level=2)
        return None
    
    def _calculate_type_bit_width(self, type_str):
        """Calculate bit width from type string"""
        if 'bit' in type_str or 'logic' in type_str:
            import re
            # Handle multi-dimensional arrays like bit[2:0][15:0] or bit signed[2:0][15:0]
            dimensions = re.findall(r'\[(\d+):(\d+)\]', type_str)
            if dimensions:
                total_bits = 1
                for high_str, low_str in dimensions:
                    high, low = int(high_str), int(low_str)
                    total_bits *= (high - low + 1)
                return total_bits
            else:
                # No dimensions means single bit for logic/bit types
                return 1
        return 0
    
    def _get_struct_members(self, type_obj):
        """Extract members from a struct/union type"""
        members = []
        
        def visit_member(member):
            if hasattr(member, 'name') and hasattr(member, 'type'):
                members.append((member.name, member.type))
        
        if hasattr(type_obj, 'visit'):
            type_obj.visit(visit_member)
        return members