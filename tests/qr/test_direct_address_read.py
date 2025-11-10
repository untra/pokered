"""
Direct address read test - bypass symbols and read directly from $C086
to confirm what value is actually stored there vs what the diagnostic captured.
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
        pytest.skip(f"ROM not found: {ROM_PATH}")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def test_direct_address_read(harness):
    """Read directly from $C086 (wQRTotalCodewords address) at multiple points"""

    # Run to completion
    harness.tick(frames=60 * 10)

    print("\n" + "="*60)
    print("DIRECT ADDRESS READ TEST")
    print("="*60)

    # Direct reads from known addresses
    c086_value = harness.read_memory(0xC086, length=1)[0]  # wQRTotalCodewords
    d0ff_value = harness.read_memory(0xD0FF, length=1)[0]  # Debug capture after set
    c7f7_value = harness.read_memory(0xC7F7, length=1)[0]  # Diagnostic at line 277

    print(f"\nDirect Memory Reads:")
    print(f"  $C086 (wQRTotalCodewords actual location): {c086_value}")
    print(f"  $D0FF (debug capture at qr_matrix.asm:162): {d0ff_value}")
    print(f"  $C7F7 (diagnostic at qr_matrix_data.asm:277): {c7f7_value}")

    print(f"\nAnalysis:")
    if c086_value == 70 and d0ff_value == 70:
        print(f"  ✓ wQRTotalCodewords correctly set to 70")
        print(f"  ✓ Debug capture shows 70")

        if c7f7_value == 28:
            print(f"  ❌ But diagnostic captured 28 instead of 70!")
            print(f"     This means line 277: `ld a, [wQRTotalCodewords]`")
            print(f"     is NOT reading from $C086!")
            print(f"     Possible causes:")
            print(f"       1. Symbol wQRTotalCodewords resolves to wrong address in qr_matrix_data.asm")
            print(f"       2. Assembler bug")
            print(f"       3. Line 277 is actually reading from a different location")

            # Check what's at various addresses that might contain 28
            print(f"\nSearching for value 28 ($1C) in nearby memory:")
            for addr in range(0xC000, 0xC200):
                val = harness.read_memory(addr, length=1)[0]
                if val == 28:
                    print(f"      ${addr:04X} = 28")

            # Specifically check wQRDataTempCol (starts with 28)
            c12e_value = harness.read_memory(0xC12E, length=1)[0]  # wQRDataTempCol
            print(f"\n  wQRDataTempCol at $C12E: {c12e_value}")
            if c12e_value == 24:
                print(f"     (This is the ending zigzag column, not the starting column 28)")

    print("="*60)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
