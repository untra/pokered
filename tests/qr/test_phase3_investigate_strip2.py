"""
Phase 3: Investigate Second Strip Termination
==============================================

Phase 2 showed:
- 91 total placements
- First 58 placements: columns 28,27 (complete first strip)
- Next 33 placements: likely columns 26,25 (incomplete second strip)

Hypothesis: Second strip hits alignment pattern (22,22) and stops
"""
import pytest
from pathlib import Path

try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
SYM_PATH = ROM_PATH.with_suffix('.sym')


def debug_symbols_available():
    """Check if QR_ENABLE_DEBUG_BUFFER symbols exist in symbol file."""
    if not SYM_PATH.exists():
        return False
    with open(SYM_PATH) as f:
        content = f.read()
        return 'wQRDebugPlacementCounter' in content


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
@pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
def test_phase3_investigate_strip2():
    """
    Phase 3: Analyze why second strip stops at 33 placements.
    """
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    print("\n" + "="*70)
    print("PHASE 3: SECOND STRIP TERMINATION INVESTIGATION")
    print("="*70)

    with GameBoyTestHarness(ROM_PATH) as harness:
        # Wait for matrix generation (increased timeout for debug builds)
        harness.tick(frames=2000)

        # Load symbols
        sym_path = ROM_PATH.with_suffix('.sym')
        symbols = {}
        with open(sym_path) as f:
            for line in f:
                if ':' in line:
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        addr_str = parts[0].split(':')[1]
                        symbol = parts[1]
                        symbols[symbol] = int(addr_str, 16)

        # Read ALL placement coordinates (up to 91)
        placement_counter = harness.read_memory(symbols['wQRDebugPlacementCounter'], 1)[0]

        # We can only capture first 20 in debug buffer, but let's analyze what we have
        debug_coords = harness.read_memory(symbols['wQRDebugCoords'], 40)
        placements = []
        for i in range(20):
            row = debug_coords[i*2]
            col = debug_coords[i*2 + 1]
            placements.append((row, col))

        print(f"\n--- Placement Analysis (first 20 of {placement_counter} total) ---")

        # Group by column pairs
        by_column = {}
        for i, (row, col) in enumerate(placements):
            if col not in by_column:
                by_column[col] = []
            by_column[col].append((i, row))

        for col in sorted(by_column.keys(), reverse=True):
            rows = by_column[col]
            print(f"\nColumn {col}: {len(rows)} placements")
            print(f"  Rows: {', '.join(str(r) for _, r in rows)}")

        # Estimate strip boundaries
        print("\n--- Strip Estimation ---")
        print("Assuming each strip covers 29 rows × 2 columns = 58 placements:")
        print(f"  Strip 1 (cols 28,27): placements 0-57")
        print(f"  Strip 2 (cols 26,25): placements 58-90 (only 33 placed)")
        print(f"\n  Strip 2 stopped at placement {placement_counter}")

        # Calculate what row/col should be at placement 91
        # Strip 1: 0-57 (cols 28,27)
        # Strip 2 starts at 58 (cols 26,25, going DOWN since direction flipped)
        placements_in_strip2 = placement_counter - 58
        rows_completed_in_strip2 = placements_in_strip2 // 2  # 2 placements per row

        print(f"\n  Strip 2 placements: {placements_in_strip2}")
        print(f"  Rows completed in strip 2: {rows_completed_in_strip2}")
        print(f"  Direction in strip 2: DOWN (flipped after strip 1)")
        print(f"  Expected row at stop: {rows_completed_in_strip2} (0-indexed from top)")

        # V3 alignment pattern is at (22,22), spans rows 20-24, cols 20-24
        if rows_completed_in_strip2 >= 20:
            print("\n⚠️  Strip 2 reached alignment pattern area (rows 20-24)")
            print("  Columns 26,25 should NOT collide with alignment at col 20-24")
            print("  So alignment pattern is NOT the cause")

        # Check for other reserved patterns
        print("\n--- Reserved Module Analysis ---")
        print("V3 reserved modules:")
        print("  - Finder patterns: (0-6, 0-6), (0-6, 22-28), (22-28, 0-6)")
        print("  - Separators: (0-7, 0-7), (0-7, 21-28), (21-28, 0-7)")
        print("  - Timing patterns: row 6, col 6")
        print("  - Alignment pattern: (20-24, 20-24) centered at (22,22)")
        print("  - Format info: various positions")

        print("\n  Columns 26,25 in rows 0-16:")
        for row in range(17):
            reserved_26 = "RESERVED" if (row, 26) in [(6, c) for c in range(29)] else "free"
            reserved_25 = "RESERVED" if (row, 25) in [(6, c) for c in range(29)] else "free"
            if reserved_26 != "free" or reserved_25 != "free":
                print(f"    Row {row:2d}: col 26={reserved_26}, col 25={reserved_25}")

        # Read bitstream state to see if we ran out of data
        byte_index = harness.read_memory(symbols['wQRByteIndex'], 1)[0]
        total_codewords = harness.read_memory(symbols['wQRCharCount'], 1)[0]

        # Read debug values from .no_data_pop instrumentation
        no_data_debug = harness.read_memory(0xD020, 4)
        byte_index_at_exit = no_data_debug[0]
        total_at_exit = no_data_debug[1]
        e_value_at_exit = no_data_debug[2]
        marker = no_data_debug[3]

        print("\n--- .no_data_pop Debug Trace ---")
        if marker == 0xFE:
            print(f"✓ .no_data_pop was executed")
            print(f"  wQRByteIndex at exit: {byte_index_at_exit}")
            print(f"  wQRCharCount at exit: {total_at_exit}")
            print(f"  Value of 'e' (next index): {e_value_at_exit}")
            print(f"  Comparison: {total_at_exit} vs {e_value_at_exit}")

            if total_at_exit < e_value_at_exit:
                print(f"  → {total_at_exit} < {e_value_at_exit}: Correctly exited (out of data)")
            elif total_at_exit == e_value_at_exit:
                print(f"  → {total_at_exit} == {e_value_at_exit}: Correctly exited (at limit)")
            else:
                print(f"  → {total_at_exit} > {e_value_at_exit}: BUG! Should NOT have exited!")
        else:
            print(f"⚠️  .no_data_pop was NOT executed (marker = 0x{marker:02X})")
            print("  This means zigzag exited via a different path")

        # Check execution markers to see if PlaceDataModules exited
        markers = harness.read_memory(0xC600, 0x25)
        before_generate = markers[0x12]
        after_generate = markers[0x13]
        matrix_success = markers[0x14]

        print("\n--- Execution Flow ---")
        print(f"Before GenerateQRMatrix: 0x{before_generate:02X} (expect 0xDD)")
        print(f"After GenerateQRMatrix:  0x{after_generate:02X} (expect 0xFF)")
        print(f"Matrix success:          0x{matrix_success:02X} (expect 0xCC)")

        if after_generate == 0xFF:
            print("✓ GenerateQRMatrix returned (PlaceDataModules completed)")
        else:
            print("⚠️  GenerateQRMatrix didn't return - still executing or crashed")

        print("\n--- Bitstream State ---")
        print(f"Byte index: {byte_index} / {total_codewords}")

        if byte_index >= total_codewords:
            print("⚠️  Ran out of codewords - fetch_next_byte returned carry")
            print("  This is the cause of early termination")
        else:
            print("✓ Still have codewords available")
            print("  Termination must be due to loop logic, not data exhaustion")

        # Check if we exited mid-strip or completed strip 2
        remainder = (placement_counter - 58) % 2
        print(f"\n--- Loop Exit Point ---")
        print(f"Remainder: {remainder} (0=completed pair, 1=mid-pair)")
        if remainder == 0:
            print("  Exited after completing a row pair (right+left columns)")
        else:
            print("  Exited mid-pair (after right column only)")

        print("\n" + "="*70)
        print("PHASE 3 COMPLETE")
        print("="*70)

        # Final diagnosis
        print("\n--- DIAGNOSIS ---")
        if byte_index >= total_codewords:
            print("ROOT CAUSE: Ran out of codewords after 91 placements")
            print("EXPECTED: 560+ placements from 70 bytes (560 bits)")
            print("ACTUAL: 91 placements from 12 bytes (96 bits)")
            print("\n🔍 THIS MEANS: Each placement is consuming ~1 bit (correct)")
            print("   but we're only using 12/70 bytes before hitting the limit.")
            print("\n💡 CONCLUSION: wQRCharCount comparison logic is WRONG!")
            print("   fetch_next_byte is comparing incorrectly and returning carry too early")
        else:
            print("ROOT CAUSE: Unknown - needs deeper instrumentation")


if __name__ == "__main__":
    test_phase3_investigate_strip2()
