"""
Phase 2: Zigzag Termination Analysis
====================================

Phase 1 revealed that only 91 data placements occurred (should be ~560).
This phase investigates WHY the zigzag loop terminates early.

Hypothesis A: fetch_next_byte returns carry incorrectly
Hypothesis B: try_place_bit returns carry on a non-data path
Hypothesis C: Bitstream pointer corruption (wQRByteIndex overflows)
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
def test_phase2_zigzag_termination():
    """
    Phase 2: Analyze why zigzag stops after 91 placements.
    """
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    print("\n" + "="*70)
    print("PHASE 2: ZIGZAG TERMINATION ANALYSIS")
    print("="*70)

    with GameBoyTestHarness(ROM_PATH) as harness:
        # Wait for matrix generation
        harness.tick(frames=900)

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

        # Read bitstream state
        byte_index = harness.read_memory(symbols['wQRByteIndex'], 1)[0]
        current_byte = harness.read_memory(symbols['wQRCurrentByte'], 1)[0]
        bit_position = harness.read_memory(symbols['wQRBitPosition'], 1)[0]
        placement_counter = harness.read_memory(symbols['wQRDebugPlacementCounter'], 1)[0]
        total_codewords = harness.read_memory(symbols['wQRCharCount'], 1)[0]

        # CRITICAL: Also read actual codeword data to verify it exists
        codeword_buffer = harness.read_memory(symbols['wQRCodewords'], 20)

        print("\n--- Bitstream State at Exit ---")
        print(f"Byte index:         {byte_index:3d} / {total_codewords:3d} ({byte_index*100//total_codewords if total_codewords > 0 else 0}%)")
        print(f"Current byte:       0x{current_byte:02X}")
        print(f"Bit position:       0x{bit_position:02X}")
        print(f"Placement counter:  {placement_counter:3d}")
        print(f"Total codewords (wQRCharCount):    {total_codewords:3d}")
        print(f"\nFirst 20 codewords: {' '.join(f'{b:02X}' for b in codeword_buffer)}")

        if total_codewords != 70:
            print(f"\n⚠️⚠️⚠️  CRITICAL BUG: wQRCharCount = {total_codewords}, expected 70!")
            print("This explains why zigzag stopped after ~{} bits ({} bytes × 8)".format(
                total_codewords * 8, total_codewords
            ))

        # Calculate expected vs actual placements
        bits_consumed = (byte_index * 8) + (7 - (bit_position.bit_length() - 1))
        expected_placements = bits_consumed
        actual_placements = placement_counter

        print(f"\nBits consumed:      {bits_consumed:4d}")
        print(f"Expected placements: {expected_placements:3d}")
        print(f"Actual placements:   {actual_placements:3d}")

        if expected_placements != actual_placements:
            print(f"⚠️  MISMATCH: {expected_placements - actual_placements} bits were consumed but not placed!")

        # Analyze termination cause
        print("\n--- Termination Analysis ---")

        if byte_index >= total_codewords:
            print("✓ Zigzag exhausted all codewords (expected behavior)")
        elif byte_index >= 11:  # 11 bytes = 88 bits, close to 91 placements
            print(f"✓ Byte index ({byte_index}) matches placement count ({placement_counter})")
            print("  Conclusion: fetch_next_byte correctly stopped at byte limit")
        else:
            print(f"⚠️  Byte index ({byte_index}) too low for {placement_counter} placements")
            print("  Conclusion: Bitstream advanced less than expected")

        # Read first 20 placement coordinates
        debug_coords = harness.read_memory(symbols['wQRDebugCoords'], 40)
        placements = []
        for i in range(20):
            row = debug_coords[i*2]
            col = debug_coords[i*2 + 1]
            placements.append((row, col))

        print("\n--- First 20 Placements ---")
        for i, (row, col) in enumerate(placements):
            print(f"{i:2d}: ({row:2d},{col:2d})")

        # Verify coordinates are valid
        invalid_coords = []
        for i, (row, col) in enumerate(placements):
            if row > 28 or col > 28:
                invalid_coords.append((i, row, col))

        if invalid_coords:
            print(f"\n⚠️  INVALID COORDINATES DETECTED:")
            for i, row, col in invalid_coords:
                print(f"  Placement {i}: ({row},{col}) - OUT OF BOUNDS!")
        else:
            print("\n✓ All coordinates valid")

        # Check for patterns in placements
        print("\n--- Placement Pattern Analysis ---")
        cols = [col for _, col in placements]
        rows = [row for row, _ in placements]

        print(f"Column range: {min(cols)} - {max(cols)}")
        print(f"Row range:    {min(rows)} - {max(rows)}")

        # Expected: First strip is column 28,27 going UP from row 28 to 0
        if placements[0] == (28, 28):
            print("✓ First placement correct: (28,28)")
        else:
            print(f"⚠️  First placement wrong: {placements[0]} (expected (28,28))")

        # Check if we're stuck in one column
        unique_cols = len(set(cols))
        print(f"\nUnique columns in first 20: {unique_cols}")
        if unique_cols == 1:
            print("⚠️  Stuck in single column - column decrement may be broken")
        elif unique_cols < 5:
            print(f"⚠️  Only {unique_cols} columns visited - column iteration may be broken")
        else:
            print(f"✓ Multiple columns visited ({unique_cols})")

        # Check direction changes
        print("\n--- Direction Change Analysis ---")
        direction_changes = 0
        for i in range(1, len(rows)):
            if i > 0:
                if rows[i] > rows[i-1]:  # Going down
                    if i > 1 and rows[i-1] < rows[i-2]:  # Was going up
                        direction_changes += 1
                        print(f"  Direction change at placement {i}: UP→DOWN")
                elif rows[i] < rows[i-1]:  # Going up
                    if i > 1 and rows[i-1] > rows[i-2]:  # Was going down
                        direction_changes += 1
                        print(f"  Direction change at placement {i}: DOWN→UP")

        print(f"\nTotal direction changes: {direction_changes}")
        if direction_changes == 0:
            print("⚠️  No direction changes - may be stuck in one strip")

        # Read sequence markers to see how far we got
        seq_start = harness.read_memory(symbols['wQRDebugSequenceStart'], 1)[0]
        seq_start_strip = harness.read_memory(symbols['wQRDebugSequenceStartStrip'], 1)[0]
        seq_module_cache = harness.read_memory(symbols['wQRDebugSequenceModuleCache'], 1)[0]
        seq_strip_complete = harness.read_memory(symbols['wQRDebugSequenceStripComplete'], 1)[0]

        print("\n--- Sequence Markers ---")
        print(f"Start:         0x{seq_start:02X} (expect 0x01)")
        print(f"Start strip:   0x{seq_start_strip:02X} (expect 0x02)")
        print(f"Module cache:  0x{seq_module_cache:02X} (expect 0x03)")
        print(f"Strip complete: 0x{seq_strip_complete:02X} (expect 0x07)")

        if seq_strip_complete != 0x07:
            print("\n⚠️  Never completed first strip - loop exited mid-strip")
        else:
            print("\n✓ Completed at least one strip")

        print("\n" + "="*70)
        print("PHASE 2 COMPLETE")
        print("="*70)

        # Determine conclusion
        print("\n--- CONCLUSION ---")
        if byte_index >= total_codewords:
            print("Zigzag exhausted all codewords correctly")
            print("Next step: Investigate why only 91 modules accepted data")
            print("(Likely: IsModuleReserved returning 'reserved' incorrectly)")
        elif byte_index < 15 and placement_counter == 91:
            print("Bitstream stopped prematurely")
            print("Next step: Instrument fetch_next_byte to find early return")
        else:
            print("Unexpected state - needs deeper investigation")


if __name__ == "__main__":
    test_phase2_zigzag_termination()
