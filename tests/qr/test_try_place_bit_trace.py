"""
Detailed trace of the last .try_place_bit execution to understand
why it returned with carry set.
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


def test_try_place_bit_trace(harness):
    """Detailed trace of .try_place_bit execution"""

    # Run to completion
    harness.tick(frames=60 * 10)

    print("\n" + "="*70)
    print(".TRY_PLACE_BIT INTERNAL TRACE")
    print("="*70)

    # Read all trace values
    entry_row = harness.read_memory(0xC7F0, length=1)[0]
    entry_col = harness.read_memory(0xC7F1, length=1)[0]
    reserved_result = harness.read_memory(0xC7F2, length=1)[0]
    dark_light_flag = harness.read_memory(0xC7F3, length=1)[0]
    mask_before = harness.read_memory(0xC7F4, length=1)[0]
    mask_after = harness.read_memory(0xC7F5, length=1)[0]
    mask_is_zero = harness.read_memory(0xC7F6, length=1)[0]
    fetch_marker = harness.read_memory(0xC7F7, length=1)[0]
    fetch_carry = harness.read_memory(0xC7F8, length=1)[0]
    new_mask = harness.read_memory(0xC7F9, length=1)[0]
    exit_path = harness.read_memory(0xC7FA, length=1)[0]
    exit_carry = harness.read_memory(0xC7FB, length=1)[0]

    print(f"\nEntry State:")
    print(f"  Row: {entry_row}")
    print(f"  Column: {entry_col}")

    print(f"\nIsModuleReserved Check:")
    if reserved_result == 0:
        print(f"  ✓ Module NOT reserved (carry clear)")
        print(f"    → Continue to place bit")
    elif reserved_result == 1:
        print(f"  ⚠️  Module IS reserved (carry set)")
        print(f"    → Should skip and return carry clear")
    else:
        print(f"  ❌ No data captured (IsModuleReserved not called?)")

    if reserved_result == 0:  # Only show if not reserved
        print(f"\nBit Placement:")
        if dark_light_flag == 0:
            print(f"  Module set LIGHT")
        elif dark_light_flag == 1:
            print(f"  Module set DARK")
        else:
            print(f"  ❌ No data (bit placement didn't happen)")

        print(f"\nMask Advancement:")
        print(f"  Mask before shift: ${mask_before:02X} (binary: {bin(mask_before)})")
        print(f"  Mask after shift:  ${mask_after:02X} (binary: {bin(mask_after)})")

        if mask_is_zero == 0:
            print(f"  → Mask NOT zero, will jump to .done_advance")
        elif mask_is_zero == 1:
            print(f"  → Mask IS zero (exhausted), will call .fetch_next_byte")

        if fetch_marker == 0xFA:
            print(f"\n.fetch_next_byte Call:")
            print(f"  ✓ Fetch was called (marker $FA present)")
            if fetch_carry == 0:
                print(f"  → .fetch_next_byte returned carry CLEAR (data available)")
                print(f"  → New mask: ${new_mask:02X}")
            elif fetch_carry == 1:
                print(f"  → .fetch_next_byte returned carry SET (no more data)")
                print(f"    This would cause ret c at line 398")
            else:
                print(f"  ❌ Carry flag not captured")
        else:
            print(f"\n.fetch_next_byte Call:")
            print(f"  Fetch was NOT called (no $FA marker)")
            print(f"  This is expected if mask was not exhausted")

    print(f"\nExit Analysis:")
    exit_paths = {
        0x01: ".done_advance (mask not exhausted or fetch succeeded)",
        0x02: ".skip_module (module was reserved)",
        0x03: "After ret c line (SHOULD NOT SEE THIS)",
    }

    exit_desc = exit_paths.get(exit_path, "UNKNOWN/NO DATA")
    print(f"  Exit path: {exit_desc} (code ${exit_path:02X})")

    if exit_carry == 0:
        print(f"  Carry at exit: CLEAR")
        print(f"    → Caller should continue (not exit)")
    elif exit_carry == 1:
        print(f"  Carry at exit: SET")
        print(f"    → Caller will exit via ret c")
    else:
        print(f"  Carry at exit: NO DATA")

    print(f"\n{'='*70}")
    print("DIAGNOSIS:")
    print("="*70)

    # Analyze the trace
    if reserved_result == 1 and exit_carry == 1:
        print("❌ BUG FOUND: Reserved module returned carry SET!")
        print("   .skip_module should do 'xor a' (clear carry) before ret")
    elif fetch_marker == 0xFA and fetch_carry == 1 and exit_carry == 1:
        print("✓ EXPECTED: .fetch_next_byte returned carry SET (no more data)")
        print("  This is the normal exit path when data is exhausted")
    elif fetch_marker == 0xFA and fetch_carry == 0 and exit_carry == 1:
        print("❌ BUG FOUND: .fetch_next_byte returned carry CLEAR")
        print("   But exit shows carry SET!")
        print("   → Carry flag corrupted between fetch and exit")
    elif fetch_marker != 0xFA and exit_carry == 1:
        print("❌ MYSTERY: Carry SET at exit but .fetch_next_byte never called")
        print("   Mask not exhausted, so fetch shouldn't happen")
        print("   → Possible register/flag corruption")
    elif exit_path == 0x02 and exit_carry == 0:
        print("✓ EXPECTED: Module reserved, skipped with carry clear")
    elif exit_path == 0x01 and exit_carry == 0:
        print("✓ EXPECTED: Bit placed successfully, returned carry clear")
    else:
        print(f"⚠️  Unusual state:")
        print(f"   Exit path: ${exit_path:02X}, carry: {exit_carry}")

    # Cross-reference with earlier test results
    print(f"\n{'='*70}")
    print("CROSS-REFERENCE:")
    print("="*70)

    byte_index = harness.read_memory(0xC127, length=1)[0]
    bit_position = harness.read_memory(0xC120, length=1)[0]
    placement_counter = harness.read_memory(0xC174, length=1)[0]

    print(f"  wQRByteIndex: {byte_index}")
    print(f"  wQRBitPosition: ${bit_position:02X}")
    print(f"  Placement counter: {placement_counter} bits")
    print(f"  Last trace row/col: ({entry_row}, {entry_col})")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
