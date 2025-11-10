"""
Identify the exact exit path taken by PlaceDataModules.

This test determines whether the function exited via:
1. ret c after right column placement (line ~182)
2. ret c after left column placement (line ~197)
3. ret at .done (column underflow, line ~239)
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness


ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


@pytest.fixture
def harness():
    """PyBoy emulator harness"""
    try:
        from pyboy import PyBoy
    except ImportError:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def test_exit_path(harness):
    """Identify which exit path was taken"""

    # Run to completion
    harness.tick(frames=60 * 10)

    print("\n" + "="*70)
    print("EXIT PATH ANALYSIS")
    print("="*70)

    # Read exit markers
    exit_right = harness.read_memory(0xC7E0, length=1)[0]  # $E1 if exited via right
    exit_left = harness.read_memory(0xC7E1, length=1)[0]   # $E2 if exited via left
    exit_done = harness.read_memory(0xC7E2, length=1)[0]   # $E3 if exited via .done
    exit_column = harness.read_memory(0xC7E3, length=1)[0] # Column at .done exit

    # Read bit mask state at exit
    bit_mask = harness.read_memory(0xC7E4, length=1)[0]    # wQRBitPosition
    byte_index = harness.read_memory(0xC7E5, length=1)[0]  # wQRByteIndex
    current_byte = harness.read_memory(0xC7E6, length=1)[0] # wQRCurrentByte

    print(f"\nExit Markers:")
    print(f"  $C7E0 (exit right): ${exit_right:02X} {'✓ EXITED HERE' if exit_right == 0xE1 else ''}")
    print(f"  $C7E1 (exit left):  ${exit_left:02X} {'✓ EXITED HERE' if exit_left == 0xE2 else ''}")
    print(f"  $C7E2 (exit done):  ${exit_done:02X} {'✓ EXITED HERE' if exit_done == 0xE3 else ''}")

    print(f"\nBit Mask State at Exit:")
    print(f"  wQRBitPosition: ${bit_mask:02X} (binary: {bin(bit_mask)})")
    print(f"  wQRByteIndex: {byte_index}")
    print(f"  wQRCurrentByte: ${current_byte:02X}")

    # Analyze bit mask
    if bit_mask == 0x00:
        print(f"  → Bit mask exhausted (all 8 bits placed)")
    elif bit_mask == 0x80:
        print(f"  → Bit mask at start (no bits placed from this byte)")
    else:
        # Count how many bits were placed
        bits_remaining = 0
        mask = bit_mask
        while mask > 0:
            bits_remaining += 1
            mask >>= 1
        bits_placed = 8 - bits_remaining
        print(f"  → {bits_placed} bits placed from byte {byte_index}, {bits_remaining} remaining")

    # Determine exit path
    print(f"\n{'='*70}")
    if exit_right == 0xE1:
        print("RESULT: Function exited via 'ret c' after RIGHT column placement")
        print("  Location: engine/qr/qr_matrix_data.asm line ~187")
        print("  Reason: .try_place_bit returned with carry set")
        print("  → Next step: Investigate why .try_place_bit set carry")
        print("    - Check if .fetch_next_byte was called and returned carry")
        print("    - Verify wQRTotalCodewords comparison")
    elif exit_left == 0xE2:
        print("RESULT: Function exited via 'ret c' after LEFT column placement")
        print("  Location: engine/qr/qr_matrix_data.asm line ~211")
        print("  Reason: .try_place_bit returned with carry set")
        print("  → Next step: Same as right column - investigate .try_place_bit")
    elif exit_done == 0xE3:
        print("RESULT: Function exited via '.done' (column underflow)")
        print("  Location: engine/qr/qr_matrix_data.asm line ~255")
        print(f"  Column at exit: {exit_column} (${exit_column:02X})")
        if exit_column & 0x80:
            print(f"  → Column underflowed (bit 7 set): went below 0")
        else:
            print(f"  ⚠️  Column is VALID ({exit_column}) - should NOT have exited!")
            print(f"     This indicates a logic error in the underflow check")
    else:
        print("⚠️  NO EXIT MARKER FOUND!")
        print("  Possible reasons:")
        print("  - Debug instrumentation didn't execute (QR_ENABLE_DEBUG_BUFFER not set?)")
        print("  - Function crashed/halted before reaching exit")
        print("  - Function still running (unlikely after 10 seconds)")

    # Additional context
    print(f"\n{'='*70}")
    print(f"Additional Context:")

    # Read actual memory values
    byte_index_actual = harness.read_memory(0xC127, length=1)[0]
    total_actual = harness.read_memory(0xC086, length=1)[0]
    temp_col = harness.read_memory(0xC12E, length=1)[0]

    print(f"  wQRByteIndex (actual): {byte_index_actual}")
    print(f"  wQRTotalCodewords: {total_actual}")
    print(f"  wQRDataTempCol: {temp_col}")

    # Read fetch_next_byte call count
    fetch_count = harness.read_memory(0xC7D5, length=1)[0]
    print(f"  .fetch_next_byte calls: {fetch_count}")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
