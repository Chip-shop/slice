#!/usr/bin/env python3
"""Check retrospective resource decisions without starting a verification job."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from paper_figures.resource_limits import classify, MEMORY_BYTES, WALL_S

# The original ceiling is not actual consumption. A quick existing result is
# reusable whether it was obtained under a shorter or a much longer ceiling.
for original in (60, 600, 3600, 43200):
    for answer in ("proved", "refuted"):
        assert classify("completed", answer, 20, 8_000_000, original) == "reuse"
assert classify("completed", "proved", WALL_S, MEMORY_BYTES, 43200) == "reuse"
assert classify("completed", "proved", WALL_S + 1, 8_000_000, 43200) == "over-time"
assert classify("completed", "refuted", 20, MEMORY_BYTES + 1, 3600) == "over-memory"
# An early inconclusive attempt says nothing about what would happen at 1 h.
assert classify("completed", "unknown", 60, 8_000_000, 60) == "unresolved-short-budget"
assert classify("completed", "bounded-clean", 20, 8_000_000, 3600) == "unresolved"
assert classify("completed", "unknown", 3600.5, 8_000_000, 3600) == "unresolved"
assert classify("error", None, 1, 8_000_000, 3600) == "backend-failure"
assert classify("completed", "proved", 20, None, 3600) == "missing-measurement"
print("PASS: reuse by measured cost; no invented longer-budget verdicts")
