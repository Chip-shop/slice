// The compilation-unit-scope half of the ruling-6 known answer.
//
// A FILE OF ITS OWN, and no `package' and no `module' around the declaration
// -- which is the whole shape. `plena_spec.sv:77' pulls
// `rtl/src/src/definitions/operation.svh' in with a `\`include' at FILE
// scope, so its opcode enumeration lands in the compilation unit and every
// member elaborates as `$unit::...'. A product that prints one of those names
// parses on its own and then fails to typecheck: `identifier C_BREAK not
// found in package $unit' (measured on the vendored ebmc, docs/PLAN.md, the
// 2026-08-03 entry).
//
// Kept apart from the modules in `package_ref_unit.sv' on purpose. The
// prerequisite this file answers for is a DECLARATION, not a design, and a
// corpus where one file carried both could not tell the two apart when the
// prerequisite is withheld -- the error would be `module not found' rather
// than the `$unit' one.
//
// SHAPE PROVENANCE, per Agent.md rule 5: copied off
// `benchmark/PLENA_full/rtl/src/src/definitions/operation.svh:109,175', two
// members of the opcode enumeration with their real values -- the two the
// chip boundary names in `isa_opcode_defined' and `isa_opcode_not_invalid'
// (plena_spec.sv:575-582). The enumeration is cut to those two; nothing about
// their scope is changed.

typedef enum logic [5:0] {
  INVALID_OPCODE = 6'h00,
  C_BREAK        = 6'h34
} opcode_e;
