"""
Context module - imports from context/ subdirectory for backward compatibility
"""

from .context import (
    Variable,
    Assignment,
    TypeStruct,
    TypeDatabase,
    Context,
    FunctionContext,
    ModuleContext,
    GlobalContext
)

__all__ = [
    'Variable',
    'Assignment',
    'TypeStruct',
    'TypeDatabase',
    'Context',
    'FunctionContext',
    'ModuleContext',
    'GlobalContext'
]
