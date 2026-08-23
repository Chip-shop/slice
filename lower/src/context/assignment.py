"""
Assignment class for representing operations in SystemVerilog
"""

class Assignment:
    def __init__(self, op_type, content=None, destination=None, is_blocking=True, block_id=None, order=None, branch_id=None, branch_condition=None, func_name=None, func_args=None, dest_variable=None, dest_fieldname=None, dest_low_bit=None, dest_high_bit=None):
        self.op_type = op_type
        self.content = content or []  # RHS expression parts
        self.destination = destination  # LHS string
        self.is_blocking = is_blocking
        self.block_id = block_id
        self.order = order
        self.branch_id = branch_id
        self.branch_condition = branch_condition
        self.func_name = func_name  # For function calls: name of function
        self.func_args = func_args or []  # For function calls: list of argument expressions
        
        # Parsed destination information
        self.dest_variable = dest_variable
        self.dest_fieldname = dest_fieldname
        self.dest_low_bit = dest_low_bit
        self.dest_high_bit = dest_high_bit
    
    def toString(self):
        """Simple string representation: destName = content [branchCondition]"""
        content_str = ' '.join(self.content)
        branch_info = f" [{self.branch_condition}]" if self.branch_condition else ""
        return f"{self.destination} = {content_str}{branch_info}"
    
    def __str__(self):
        op_symbol = "=" if self.is_blocking else "<="
        condition_info = f"[{self.branch_condition}] " if self.branch_condition else ""
        operand_info = f"{self.destination} {op_symbol} {' '.join(self.content)}"
        block_info = f" [{self.block_id}:{self.order}]" if self.block_id else ""
        return f"{condition_info}{operand_info}{block_info}"