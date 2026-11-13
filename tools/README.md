# Developer probes

- `SmtConversionProbe.cpp`: test which typed expressions CBMC can export to SMT-LIB.
- `FieldQueryProbe.cpp`: compare source bit-field relations with the expressions printed in generated properties.

These are built as `smt2_probe` and `field_query_probe`; `make devcheck` uses them.
They are not production verification backends.
