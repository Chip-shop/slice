"""
Expression evaluation module for ConsFlow.
Provides a type hierarchy for different expression types in SystemVerilog.
"""

# Export base class
from .base import Expr

# Export concrete expression types
from .literal import LiteralExpr
from .variable import VariableExpr
from .operand import OperandExpr, BinaryOpExpr, TernaryOpExpr, UnaryOpExpr, IndexOpExpr
from .function import FunctionCallExpr
from .structure import StructureExpr
from .replication import ReplicationExpr

# Export factory
from .factory import ExprFactory

__all__ = [
    'Expr',
    'LiteralExpr',
    'VariableExpr',
    'OperandExpr',
    'BinaryOpExpr',
    'TernaryOpExpr',
    'UnaryOpExpr',
    'IndexOpExpr',
    'FunctionCallExpr',
    'StructureExpr',
    'ReplicationExpr',
    'ExprFactory'
]
