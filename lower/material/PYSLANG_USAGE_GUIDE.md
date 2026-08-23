# PySlang Usage Guide

## Overview
PySlang is Python bindings for the Slang SystemVerilog compiler library. It provides two main approaches:
1. **Syntax-level parsing** - Parse files without full semantic analysis (works with incomplete code)
2. **Full compilation** - Complete semantic analysis and elaboration (requires all dependencies)

## Key Classes and Usage

### 1. SyntaxTree - Parse without full compilation

```python
import pyslang

# Parse a single file
tree = pyslang.SyntaxTree.fromFile("file.sv")
tree = pyslang.SyntaxTree.fromText("module m; endmodule")

# Access the root node
root = tree.root  # Returns SyntaxNode

# Check for parse errors
diagnostics = tree.diagnostics
```

### 2. Compilation - Full semantic analysis

```python
# Create compilation
compilation = pyslang.Compilation()

# Add syntax trees
tree = pyslang.SyntaxTree.fromText("module m; endmodule")
compilation.addSyntaxTree(tree)

# Get root symbol (contains all elaborated modules)
root = compilation.getRoot()

# Get diagnostics
diags = compilation.getAllDiagnostics()
for diag in diags:
    if diag.isError():
        print(f"Error: {diag.code}")
```

### 3. Driver - High-level compilation workflow

```python
driver = pyslang.Driver()
driver.addStandardArgs()

# Parse command line (space-separated string)
args = "--top mymodule file1.sv file2.sv"
if not driver.parseCommandLine(args, pyslang.CommandLineOptions()):
    return

# Process and parse
if not driver.processOptions():
    return
if not driver.parseAllSources():
    return

# Create compilation
compilation = driver.createCompilation()

# Or run full compilation with reporting
driver.runFullCompilation(quiet=False)
```

## Visitor Pattern

### Syntax Visitor (for SyntaxNode)

```python
def visit_syntax(node):
    # node can be SyntaxNode or Token
    if isinstance(node, pyslang.Token):
        print(f"Token: {node.kind}")
    elif node.kind == pyslang.SyntaxKind.ModuleDeclaration:
        print(f"Module: {node.header.name.value}")
    
    # Return VisitAction to control traversal
    return pyslang.VisitAction.Advance  # Continue
    # return pyslang.VisitAction.Skip     # Skip children
    # return pyslang.VisitAction.Interrupt # Stop visiting

tree.root.visit(visit_syntax)
```

### AST Visitor (for Symbol)

```python
def visit_ast(symbol):
    if isinstance(symbol, pyslang.InstanceSymbol):
        print(f"Instance: {symbol.name}")
        print(f"Type: {symbol.getDefinition().name}")
    elif isinstance(symbol, pyslang.VariableSymbol):
        print(f"Variable: {symbol.name}, Type: {symbol.type}")

compilation.getRoot().visit(visit_ast)
```

## Common Syntax Node Types

Access via `node.kind`:
- `SyntaxKind.ModuleDeclaration`
- `SyntaxKind.HierarchyInstantiation` - Module instances
- `SyntaxKind.ContinuousAssign`
- `SyntaxKind.AlwaysBlock`
- `SyntaxKind.PortDeclaration`

## Common Symbol Types

Check with `isinstance()`:
- `pyslang.InstanceSymbol` - Module instances
- `pyslang.VariableSymbol` - Variables
- `pyslang.PortSymbol` - Ports
- `pyslang.ModuleSymbol` - Module definitions
- `pyslang.DefinitionSymbol` - Module/interface definitions

## Extracting Module Instances

### Method 1: Syntax-level (works without dependencies)

```python
tree = pyslang.SyntaxTree.fromFile("file.sv")

instances = []
def visit(node):
    # IMPORTANT: Check node.kind, NOT isinstance()
    # Syntax node classes are NOT exposed in Python
    if node.kind == pyslang.SyntaxKind.HierarchyInstantiation:
        # After checking kind, you can access members directly
        # node.type contains the module type name
        module_type = str(node.type).strip()
        instances.append(module_type)

tree.root.visit(visit)
```

### Method 2: Full compilation (requires all dependencies)

```python
compilation = pyslang.Compilation()
compilation.addSyntaxTree(tree)

instances = []
def visit(symbol):
    if isinstance(symbol, pyslang.InstanceSymbol):
        inst_name = symbol.name
        module_type = symbol.getDefinition().name
        instances.append((inst_name, module_type))

compilation.getRoot().visit(visit)
```

## Diagnostics

```python
diags = compilation.getAllDiagnostics()

for diag in diags:
    print(f"Code: {diag.code}")
    print(f"Location: {diag.location}")
    print(f"Is Error: {diag.isError()}")
    print(f"Args: {diag.args}")

# Format diagnostics
report = pyslang.DiagnosticEngine.reportAll(
    compilation.sourceManager, 
    diags
)
print(report)
```

## Key Differences from C++ API

1. **Visitor pattern**: Use callable (function/lambda) instead of visitor class
2. **Command line**: Pass as single string, not list
3. **Return values**: Many methods return Python objects directly
4. **Type checking**: Use `isinstance()` for symbol types, `.kind` for syntax nodes

## Common Pitfalls

1. **Syntax node types are NOT exposed as Python classes** - Use either `node.kind == pyslang.SyntaxKind.HierarchyInstantiation` or `isinstance(node, pyslang.HierarchyInstantiationSyntax)` since we have `static bool isKind(SyntaxKind kind)`, which
returns true if the provided syntax kind is represented by this type.
2. **Visitor must be callable** - Use function, not class (though class with `__call__` works)
3. **Command line format** - Must be space-separated string, not list
4. **parseCommandLine** - Takes string and CommandLineOptions object
5. **Accessing syntax node members** - After checking `node.kind`, you can access members like `node.type`, `node.header`, etc. directly

## Example: Complete Instance Extraction

```python
import pyslang

def extract_instances(filename):
    # Parse file
    tree = pyslang.SyntaxTree.fromFile(filename)
    
    instances = []
    
    def visitor(node):
        if node.kind == pyslang.SyntaxKind.HierarchyInstantiation:
            module_type = str(node.type).strip()
            instances.append(module_type)
    
    tree.root.visit(visitor)
    return instances

# Usage
instances = extract_instances("design.sv")
for inst in instances:
    print(f"Found instance of type: {inst}")
```
