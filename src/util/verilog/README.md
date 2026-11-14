# Verilog expression output

[ExpressionPrinter.cpp](ExpressionPrinter.cpp) and its
[header](ExpressionPrinter.h) provide shared output preparation for local
specifications and SBY monitors. They preserve bit widths and signedness,
translate array indices back to their declared ranges, and emit shared pure
expressions as Verilog helper functions.

The existing C++ namespace remains `veval::frontend`; this move changes file
organization, not the API or expression semantics.
