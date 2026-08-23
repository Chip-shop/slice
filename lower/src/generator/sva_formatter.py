"""
SVA Formatter: Converts ConsFlow expressions to valid SystemVerilog Assertion syntax.
"""


def format_sva_assume(constraint_expr, label=None):
    """Format a constraint expression as an SVA assume property."""
    if label:
        return f"    {label}: assume property (@(posedge clk) {constraint_expr});"
    return f"    assume property (@(posedge clk) {constraint_expr});"


def format_sva_assert(constraint_expr, label=None):
    """Format a constraint expression as an SVA assert property."""
    if label:
        return f"    {label}: assert property (@(posedge clk) {constraint_expr});"
    return f"    assert property (@(posedge clk) {constraint_expr});"


def format_mapping_assert(lhs, rhs, label=None):
    """Format a mapping relation as an SVA assert property."""
    if label:
        return f"    {label}: assert property (@(posedge clk) {lhs} == {rhs});"
    return f"    assert property (@(posedge clk) {lhs} == {rhs});"


def format_implication_assert(condition, lhs, rhs, label=None, negate_cond=False):
    """Format an SVA implication assertion: condition |-> lhs == rhs.
    
    Args:
        condition: The antecedent condition (e.g., "instr_isa[157] == 1'b1")
        lhs: Left-hand side of equality
        rhs: Right-hand side of equality
        label: Optional assertion label
        negate_cond: If True, negate the condition (for false branch)
    """
    if negate_cond:
        cond_str = f"!({condition})"
    else:
        cond_str = condition
    
    assert rhs is not None, \
        f"format_implication_assert: rhs must not be None (lhs={lhs}, condition={condition})"
    
    if label:
        return f"    {label}: assert property (@(posedge clk) {cond_str} |-> {lhs} == {rhs});"
    return f"    assert property (@(posedge clk) {cond_str} |-> {lhs} == {rhs});"
