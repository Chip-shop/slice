/--
  Core expression AST for ISA decode expressions.

  This represents atomic and compound expressions that can appear
  in opcode field values.
-/
inductive Expr where
  /-- Null/empty expression -/
  | null : Expr
  /-- Boolean literal -/
  | boolLit (value : Bool) : Expr
  /-- ISA stream access (e.g., ISA[0], ISA[1]) -/
  | isaAccess (index : Nat) : Expr
  /-- Constant enum value, all caps (e.g., NEURON_ISA_TPB_IMM_SRC_*) -/
  | constEnum (name : String) : Expr
  /-- Dimension value (e.g., 2D, 3D, 4D) -/
  | dimension (dim : Nat) : Expr
  /-- Register pointer function: REG(field_name) or REG(number) -/
  | regFunc (arg : String) : Expr
  /-- Constant function: CONST(value) -/
  | constFunc (value : String) : Expr
  /-- Struct field reference (lowercase name with underscores) -/
  | structField (name : String) : Expr
  /-- Binary expression: left op right -/
  | binary (op : BinaryOp) (left right : Expr) : Expr
  /-- Ternary conditional expression: condition ? thenBranch : elseBranch -/
  | ternary (condition : Expr) (thenBranch : Expr) (elseBranch : Expr) : Expr
  deriving Repr, BEq, Inhabited