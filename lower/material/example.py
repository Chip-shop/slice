#!/usr/bin/env python3
"""
Script to extract and print all submodule instantiations from a SystemVerilog file.
This uses pyslang to parse the file and extract module instances, even when compilation
fails due to missing dependencies.
"""

import sys
import os
import re
import pyslang

def extract_submodules_from_syntax(filename, filelist):
    """
    Extract submodule names using syntax tree parsing.
    This works even when semantic analysis fails due to missing dependencies.
    """
    print(f"\n{'='*80}")
    print(f"Analyzing file: {filename}")
    print(f"{'='*80}\n")
    
    # Parse the syntax tree without full compilation
    try:
        tree = pyslang.SyntaxTree.fromFile(filename)
    except Exception as e:
        print(f"ERROR: Failed to parse file: {e}")
        return []
    
    submodules = []
    
    class ModuleInstanceVisitor:
        """Visitor to extract module instantiation information from syntax"""
        def __init__(self):
            self.instances = set()  # Use set to avoid duplicates
            
        def __call__(self, node):
            if node.kind == pyslang.SyntaxKind.HierarchyInstantiation:
                type_str = str(node.type).strip()
                type_str = re.sub(r'//.*?$', '', type_str, flags=re.MULTILINE)
                type_str = re.sub(r'/\*.*?\*/', '', type_str, flags=re.DOTALL)
                type_str = type_str.strip()
                self.instances.add(type_str)
    
    class ASTInstanceVisitor:
        """Visitor to extract module instantiation information from AST"""
        def __init__(self):
            self.instances = set()  # Use set to avoid duplicates
            
        def __call__(self, symbol):
            if isinstance(symbol, pyslang.InstanceSymbol):
                module_type = symbol.definition.name
                self.instances.add(module_type)
    
    # Visit the top module syntax tree
    syntax_visitor = ModuleInstanceVisitor()
    tree.root.visit(syntax_visitor)
    
    # Try Compilation
    driver = pyslang.Driver()
    driver.addStandardArgs()

    driver_args = f"--allow-toplevel-iface-ports --cmd-ignore +libext,1 --cmd-ignore +libext,2 --cmd-ignore +nospecify,1 --cmd-ignore +notimingcheck,1 --compat vcs --enable-legacy-protect --error-limit=2147483647 --single-unit --timescale 100ps/1ps -f {filelist} --top notific_top"
    
    if not driver.parseCommandLine(driver_args, pyslang.CommandLineOptions()):
        raise Exception("Failed to parse command line arguments")
    
    if not driver.processOptions():
        raise Exception(f"Slang failed to process args: {driver_args}")

    if not driver.parseAllSources():
        raise Exception("Slang failed to parse source")

    # driver.runFullCompilation(quiet=False)
    
    compilation = driver.createCompilation()
    diagnostics = compilation.getAllDiagnostics()
    
    # Print diagnostics for debugging
    for diag in diagnostics:
        if not diag.isError():
            continue
        code_str = str(diag.code).replace('DiagCode(', '').replace(')', '')
        try:
            args_str = ', '.join(str(a) for a in diag.args)
        except:
            args_str = str(diag)
        print(f"ERROR: [{code_str}] {args_str} at symbol={diag.symbol} location={diag.location}")
    
    # Visit AST to find instances
    # ast_visitor = ASTInstanceVisitor()
    # compilation.getRoot().visit(ast_visitor)
    
    # Combine instances from both visitors
    all_instances = syntax_visitor.instances # | ast_visitor.instances
    
    print(f"\nFound {len(all_instances)} unique module types:")
    for inst in sorted(all_instances):
        print(f"  - {inst}")
    
    # Extract module declarations
    class ModuleDeclarationVisitor:
        """Visitor to extract module declarations"""
        def __init__(self, target_modules):
            self.target_modules = target_modules
            self.declarations = {}  # module_name -> header_text
            self.interfaces = set()  # track which are interfaces
            
        def __call__(self, node):
            if node.kind == pyslang.SyntaxKind.ModuleDeclaration:
                module_name = str(node.header.name.value).strip()
                if module_name in self.target_modules:
                    self.declarations[module_name] = str(node.header) + "\nendmodule"
            elif node.kind == pyslang.SyntaxKind.InterfaceDeclaration:
                module_name = str(node.header.name.value).strip()
                if module_name in self.target_modules:
                    self.declarations[module_name] = str(node.header) + "\nendinterface"
                    self.interfaces.add(module_name)
    
    decl_visitor = ModuleDeclarationVisitor(all_instances)
    
    # Visit all syntax trees to find declarations
    for syntax_tree in compilation.getSyntaxTrees():
        syntax_tree.root.visit(decl_visitor)
    
    # Save declarations to files
    output_dir = "extracted_modules"
    os.makedirs(output_dir, exist_ok=True)
    
    for module_name, module_text in decl_visitor.declarations.items():
        output_file = os.path.join(output_dir, f"{module_name}.sv")
        with open(output_file, 'w') as f:
            f.write(module_text)
        type_str = "interface" if module_name in decl_visitor.interfaces else "module"
        print(f"Saved {type_str}: {output_file}")
    
    print(f"\nExtracted {len(decl_visitor.declarations)} module declarations to {output_dir}/")
    
    return all_instances

def main():
    print(f"pyslang version: {pyslang.__version__}")
    
    # Target file to analyze
    target_file = "example/notific/notific_top.sv"
    target_filelist = "example/notific/lib.f"
    
    # Check if file exists
    if not os.path.exists(target_file):
        print(f"ERROR: File not found: {target_file}")
        return 1
    
    print("="*80)
    print("DVE Model Submodule Extraction Tool")
    print("="*80)
    print(f"Target: {target_file}")
    print(f"Note: This file will fail full compilation due to missing dependencies,")
    print(f"      but syntax-level parsing will extract submodule instantiations.")
    print()
    
    # Extract submodules using syntax tree (works without full dependencies)
    submodules = extract_submodules_from_syntax(target_file, target_filelist)
    
    # Print results
    if submodules:
        print(f"\n{'='*80}")
        print(f"FOUND {len(submodules)} SUBMODULE INSTANTIATION(S)")
        print(f"{'='*80}\n")
    else:
        print("\nNo submodule instantiations found.")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
