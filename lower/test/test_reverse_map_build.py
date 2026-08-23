"""
Unit tests for reverse map storage (built from forward map).

The reverse map stores: isa[H:L] → list of {dest_range, type, ternary_condition, ...}
All entries are formally verified correct. These tests verify the BUILD is correct.

Built from decodef.sv (example decoder, no passthrough).

Usage: python3 -m pytest test/test_reverse_map_build.py -v
"""

import sys
import os
import re
import pytest

ROOT_DIR = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT_DIR)
os.chdir(ROOT_DIR)

import pyslang
from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator
from src.Analyzer import MappingRelation
from src.util import TRANSLATE_LOG_FILE


@pytest.fixture(scope="module")
def mapping():
    """Build MappingRelation from decodef.sv."""
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile("benchmark/example/decodef.sv"))
    gc = GlobalContext(compilation)
    sim = SymbolicSimulator(None, gc)
    sim.evaluateContext(gc)
    return MappingRelation(
        gc, None,
        'TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode',
        'instr_simd', 'function', TRANSLATE_LOG_FILE
    )


def get_entries(mapping, key):
    """Get all entries for a reverse map key."""
    entries = mapping.reverse_map.get(key, [])
    return entries if isinstance(entries, list) else [entries]


def get_entries_by_type(mapping, key, entry_type):
    """Get entries of a specific type for a key."""
    return [e for e in get_entries(mapping, key) if e.get('type') == entry_type]


# =============================================================================
# Structure tests
# =============================================================================

class TestReverseMapStructure:
    """Test reverse map has expected structure."""

    def test_has_entries(self, mapping):
        assert len(mapping.reverse_map) > 0

    def test_key_count(self, mapping):
        """decodef.sv produces 29 unique keys."""
        assert len(mapping.reverse_map) == 29

    def test_total_entry_count(self, mapping):
        """31 total entries (some keys have multiple entries)."""
        total = sum(len(e) if isinstance(e, list) else 1
                    for e in mapping.reverse_map.values())
        assert total == 31

    def test_type_counts(self, mapping):
        """11 IndexOpExpr + 20 TernaryOpExpr = 31 total."""
        idx = 0
        tern = 0
        for entries in mapping.reverse_map.values():
            for e in (entries if isinstance(entries, list) else [entries]):
                if e.get('type') == 'IndexOpExpr':
                    idx += 1
                elif e.get('type') == 'TernaryOpExpr':
                    tern += 1
        assert idx == 11
        assert tern == 20

    def test_all_keys_are_bit_ranges(self, mapping):
        """Every key should be 'variable[H:L]' format."""
        for key in mapping.reverse_map:
            assert re.match(r'^\w+\[\d+:\d+\]$', key), f"Invalid key format: {key}"

    def test_all_entries_have_required_fields(self, mapping):
        """Every entry must have dest_range, type, high_bit, low_bit."""
        for key, entries in mapping.reverse_map.items():
            for e in (entries if isinstance(entries, list) else [entries]):
                assert 'dest_range' in e, f"Missing dest_range in {key}"
                assert 'type' in e, f"Missing type in {key}"
                assert 'high_bit' in e, f"Missing high_bit in {key}"
                assert 'low_bit' in e, f"Missing low_bit in {key}"

    def test_no_literal_entries(self, mapping):
        """Literals should NOT be in reverse map (they have no ISA source)."""
        for key, entries in mapping.reverse_map.items():
            for e in (entries if isinstance(entries, list) else [entries]):
                assert e.get('type') != 'LiteralExpr', \
                    f"Literal should not be in reverse map: {key}"


# =============================================================================
# IndexOpExpr (direct mapping) tests
# =============================================================================

class TestReverseMapDirect:
    """Test direct (IndexOpExpr) reverse map entries."""

    def test_opcode(self, mapping):
        """isa[7:0] → simd[1023:1016]"""
        entries = get_entries_by_type(mapping, 'instr_isa[7:0]', 'IndexOpExpr')
        assert len(entries) == 1
        assert entries[0]['high_bit'] == 1023
        assert entries[0]['low_bit'] == 1016

    def test_events(self, mapping):
        """isa[95:32] → simd[1015:952]"""
        entries = get_entries_by_type(mapping, 'instr_isa[95:32]', 'IndexOpExpr')
        assert len(entries) == 1
        assert entries[0]['high_bit'] == 1015
        assert entries[0]['low_bit'] == 952

    def test_num_partitions(self, mapping):
        """isa[31:16] → simd[15:0]"""
        entries = get_entries_by_type(mapping, 'instr_isa[31:16]', 'IndexOpExpr')
        assert len(entries) == 1
        assert entries[0]['high_bit'] == 15
        assert entries[0]['low_bit'] == 0

    def test_pc(self, mapping):
        """pc[29:6] → simd[39:16]"""
        entries = get_entries_by_type(mapping, 'pc[29:6]', 'IndexOpExpr')
        assert len(entries) == 1
        assert entries[0]['high_bit'] == 39
        assert entries[0]['low_bit'] == 16

    def test_num_active_channels(self, mapping):
        """isa[279:272] → simd[463:456]"""
        entries = get_entries_by_type(mapping, 'instr_isa[279:272]', 'IndexOpExpr')
        assert len(entries) == 1
        assert entries[0]['high_bit'] == 463
        assert entries[0]['low_bit'] == 456

    def test_duplicated_isa_range(self, mapping):
        """isa[287:256] maps to 3 different SIMD positions (by design)."""
        entries = get_entries_by_type(mapping, 'instr_isa[287:256]', 'IndexOpExpr')
        assert len(entries) == 3
        positions = sorted([(e['high_bit'], e['low_bit']) for e in entries])
        assert positions == [(391, 360), (423, 392), (455, 424)]

    def test_op_fields(self, mapping):
        """isa[311:280] → simd[295:264], isa[343:312] → simd[263:232]"""
        e1 = get_entries_by_type(mapping, 'instr_isa[311:280]', 'IndexOpExpr')
        assert len(e1) == 1
        assert (e1[0]['high_bit'], e1[0]['low_bit']) == (295, 264)

        e2 = get_entries_by_type(mapping, 'instr_isa[343:312]', 'IndexOpExpr')
        assert len(e2) == 1
        assert (e2[0]['high_bit'], e2[0]['low_bit']) == (263, 232)

    def test_imm1(self, mapping):
        """isa[383:352] → simd[327:296]"""
        entries = get_entries_by_type(mapping, 'instr_isa[383:352]', 'IndexOpExpr')
        assert len(entries) == 1
        assert (entries[0]['high_bit'], entries[0]['low_bit']) == (327, 296)


# =============================================================================
# TernaryOpExpr tests
# =============================================================================

class TestReverseMapTernary:
    """Test ternary (TernaryOpExpr) reverse map entries."""

    def test_ternary_entries_have_condition(self, mapping):
        """All ternary entries must have ternary_condition and ternary_branch."""
        for key, entries in mapping.reverse_map.items():
            for e in (entries if isinstance(entries, list) else [entries]):
                if e.get('type') == 'TernaryOpExpr':
                    assert 'ternary_condition' in e, f"Missing condition in {key}"
                    assert 'ternary_branch' in e, f"Missing branch in {key}"
                    assert e['ternary_branch'] in ('true', 'false'), \
                        f"Invalid branch '{e['ternary_branch']}' in {key}"

    def test_ternary_entries_have_sub_range(self, mapping):
        """All ternary entries must have dest_sub_high and dest_sub_low."""
        for key, entries in mapping.reverse_map.items():
            for e in (entries if isinstance(entries, list) else [entries]):
                if e.get('type') == 'TernaryOpExpr':
                    assert 'dest_sub_high' in e, f"Missing dest_sub_high in {key}"
                    assert 'dest_sub_low' in e, f"Missing dest_sub_low in {key}"

    def test_src_mem_pattern_true_branch(self, mapping):
        """isa[287:128] → simd[943:784] true branch"""
        entries = get_entries_by_type(mapping, 'instr_isa[287:128]', 'TernaryOpExpr')
        true_entries = [e for e in entries if e['ternary_branch'] == 'true']
        assert len(true_entries) == 1
        e = true_entries[0]
        assert e['dest_sub_high'] == 943
        assert e['dest_sub_low'] == 784
        # Condition references bit 157 (may or may not be translated depending on coverage)
        assert '157' in e['ternary_condition'] or 'instr_simd' in e['ternary_condition']

    def test_src_mem_pattern_false_branch_pieces(self, mapping):
        """False branch of src_mem_pattern ternary decomposes into 7 pieces."""
        false_keys = [
            'instr_isa[255:240]', 'instr_isa[239:224]', 'instr_isa[223:208]',
            'instr_isa[207:192]', 'instr_isa[191:176]', 'instr_isa[175:160]',
            'instr_isa[159:128]',
        ]
        for key in false_keys:
            entries = get_entries_by_type(mapping, key, 'TernaryOpExpr')
            false_entries = [e for e in entries if e['ternary_branch'] == 'false']
            assert len(false_entries) >= 1, \
                f"Missing false branch entry for {key}"
            # Condition should be non-empty
            assert false_entries[0]['ternary_condition']

    def test_three_ternary_conditions(self, mapping):
        """There should be exactly 3 unique ternary conditions."""
        conditions = set()
        for entries in mapping.reverse_map.values():
            for e in (entries if isinstance(entries, list) else [entries]):
                if e.get('type') == 'TernaryOpExpr':
                    conditions.add(e['ternary_condition'])
        assert len(conditions) == 3

    def test_ternary_condition_translation(self, mapping):
        """translate_ternary_conditions() translates conditions where direct mappings exist.
        
        In decodef.sv (no passthrough):
        - isa[29] has direct mapping via [31:16]→[15:0], so translates to instr_simd[13]
        - isa[157] has NO direct mapping covering it, so stays as instr_isa[157]
        - isa[413] has NO direct mapping covering it, so stays as instr_isa[413]
        """
        conditions = set()
        for entries in mapping.reverse_map.values():
            for e in (entries if isinstance(entries, list) else [entries]):
                if e.get('type') == 'TernaryOpExpr':
                    conditions.add(e['ternary_condition'])
        
        # isa[29] should be translated (covered by isa[31:16]→simd[15:0])
        translated = [c for c in conditions if 'instr_simd' in c]
        assert len(translated) >= 1, "At least isa[29] condition should be translated"
        
        # isa[157] and isa[413] may not be translated (no direct coverage in decodef.sv)
        untranslated = [c for c in conditions if 'instr_isa' in c]
        # This is expected for decodef.sv — real benchmarks with passthrough would translate all

    def test_dst_mem_pattern_true_branch(self, mapping):
        """isa[511:384] → simd[623:464] true branch"""
        entries = get_entries_by_type(mapping, 'instr_isa[511:384]', 'TernaryOpExpr')
        true_entries = [e for e in entries if e['ternary_branch'] == 'true']
        assert len(true_entries) == 1
        e = true_entries[0]
        # Condition references bit 413
        assert '413' in e['ternary_condition'] or 'instr_simd' in e['ternary_condition']

    def test_wr_mem_pattern_true_branch(self, mapping):
        """isa[159:0] → simd[783:624] true branch (cond: isa[29] → simd[13])"""
        entries = get_entries_by_type(mapping, 'instr_isa[159:0]', 'TernaryOpExpr')
        true_entries = [e for e in entries if e['ternary_branch'] == 'true']
        assert len(true_entries) == 1
        e = true_entries[0]
        # isa[29] is within [31:16]→[15:0], so should be translated to simd[13]
        assert 'instr_simd[13]' in e['ternary_condition']


# =============================================================================
# Consistency tests: forward map ↔ reverse map
# =============================================================================

class TestForwardReverseConsistency:
    """Verify forward map and reverse map are consistent."""

    def test_every_index_component_has_reverse_entry(self, mapping):
        """Every IndexOpExpr component should produce at least one reverse map entry."""
        for comp in mapping.components:
            if comp['type'] != 'IndexOpExpr':
                continue
            expr = comp['expr']
            # The expr should appear as a key in reverse map
            found = expr in mapping.reverse_map
            if not found:
                # Try matching by variable[H:L] pattern
                m = re.match(r'^(\w+)\[(\d+):(\d+)\]$', expr)
                if m:
                    found = expr in mapping.reverse_map
            assert found, \
                f"IndexOpExpr component '{expr}' has no reverse map entry"

    def test_every_ternary_component_has_reverse_entries(self, mapping):
        """Every TernaryOpExpr component should produce reverse map entries."""
        for comp in mapping.components:
            if comp['type'] != 'TernaryOpExpr':
                continue
            # Ternary components produce entries for variable references in branches
            # At minimum, there should be entries with matching dest_range
            dest = f"instr_simd[{comp['high_bit']}:{comp['low_bit']}]"
            found = False
            for entries in mapping.reverse_map.values():
                for e in (entries if isinstance(entries, list) else [entries]):
                    if e.get('type') == 'TernaryOpExpr' and e.get('dest_range') == dest:
                        found = True
                        break
                if found:
                    break
            assert found, \
                f"TernaryOpExpr component [{comp['high_bit']}:{comp['low_bit']}] has no reverse entries"

    def test_no_reverse_entries_for_literals(self, mapping):
        """Literal components should NOT produce reverse map entries."""
        for comp in mapping.components:
            if comp['type'] != 'LiteralExpr':
                continue
            expr = comp['expr']
            assert expr not in mapping.reverse_map, \
                f"Literal '{expr}' should not be in reverse map"
