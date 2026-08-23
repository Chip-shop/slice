"""
Variable class for representing SystemVerilog variables
"""

class Variable:
    def __init__(self, name, symbol=None, var_type=None, mapping=None, data_type=None, type_db=None):
        self.name = name
        self.symbol = symbol
        self.type = var_type
        self.mapping = mapping  # value
        self.data_type = data_type  # SystemVerilog data type (e.g., "logic [7:0]", "int", etc.)
        self.type_db = type_db  # TypeDatabase reference for querying struct/enum types
        self.length = self._analyze_length()  # Bit width of the variable
    
    def _analyze_length(self):
        """Analyze the bit width of the variable from its data type"""
        if not self.data_type:
            return None
        
        import re
        from ..util import debug_log
        
        # Check for bit range in data type (e.g., logic [7:0])
        range_match = re.search(r'\[([^:]+):([^\]]+)\]', self.data_type)
        if range_match:
            high_str = range_match.group(1).strip()
            low_str = range_match.group(2).strip()
            
            try:
                if high_str.isdigit() and low_str.isdigit():
                    high = int(high_str)
                    low = int(low_str)
                    return high - low + 1
                else:
                    return f"{high_str}-{low_str}+1"
            except:
                return f"{high_str}-{low_str}+1"
        
        # Check built-in types (strip whitespace for comparison)
        clean_type = self.data_type.strip()
        if clean_type in ['logic', 'bit', 'reg', 'wire']:
            return 1
        elif 'int' in clean_type:
            return 32
        
        # Check if it's a struct or enum type via type_db
        if self.type_db:
            type_info = self.type_db.get_type(self.data_type)
            if type_info:
                # Get total bit width from type info
                total_bits = type_info.get_total_bits()
                if total_bits:
                    debug_log(f"Variable '{self.name}' type '{self.data_type}' has {total_bits} bits from typedb", "VAR_LENGTH", level=3)
                    return total_bits
            else:
                debug_log(f"[Error] Unknown type {self.data_type} for variable {self.name}", 0)
        else:
            debug_log(f"FATAL ERROR in Variable._analyze_length(): No type_db available", "VAR_LENGTH", level=0)
            debug_log(f"  Variable: {self.name}, data_type: {self.data_type}", "VAR_LENGTH", level=0)
            debug_log(f"  This indicates TypeDatabase was not properly initialized", "VAR_LENGTH", level=0)
            print(f"[WARNING] Variable '{self.name}': No type database available for type lookup")
            return
        debug_log(f"FATAL ERROR in Variable._analyze_length(): Failed to determine length", "VAR_LENGTH", level=0)
        debug_log(f"  Variable: {self.name}, data_type: {self.data_type}", "VAR_LENGTH", level=0)
        debug_log(f"  Type found in type_db: {type_info is not None if self.type_db else 'N/A'}", "VAR_LENGTH", level=0)
        print(f"[WARNING] Variable '{self.name}': Cannot determine length for type '{self.data_type}'")
        return None
    
    def __str__(self):
        length_info = f", length={self.length}" if self.length else ""
        return f"Variable(name={self.name}, type={self.type}, data_type={self.data_type}{length_info}, mapping={self.mapping})"