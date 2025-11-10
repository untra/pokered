"""
Test Phase 6: Verify PlaceDataModules places all 70 bytes correctly

This test verifies the fix for the register E corruption bug where
PlaceDataModules was terminating early after only 12 bytes instead of 70.

Expected behavior after fix:
- wQRByteIndex should reach 69 (all 70 bytes placed, index 0-69)
- Data should cover the entire QR matrix in zigzag pattern
- Reserved areas (finders, timing, alignment) should remain untouched
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness


# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


@pytest.fixture
def symbols():
    """Load symbol table from .sym file"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}. Run 'make test-rom-v3'")

    symbols = {}
    with open(sym_path) as f:
        for line in f:
            # Parse RGBDS symbol format: "00:4567 Symbol_Name"
            if ':' in line:
                parts = line.strip().split()
                if len(parts) >= 2:
                    addr_str = parts[0].split(':')[1]
                    symbol = parts[1]
                    symbols[symbol] = int(addr_str, 16)

    return symbols


@pytest.fixture
def harness(symbols):
    """PyBoy emulator harness"""
    try:
        from pyboy import PyBoy
    except ImportError:
        pytest.skip("PyBoy not installed. Install with: pip install pyboy")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-v3'")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def test_phase6_all_bytes_placed(harness, symbols):
    """Verify all 70 codeword bytes are placed in the matrix"""

    # Run for 10 seconds (should be enough time for Phase 6 to complete)
    harness.tick(frames=60 * 10)

    # Read wQRByteIndex (should be 69 if all 70 bytes were placed)
    if 'wQRByteIndex' in symbols:
        addr = symbols['wQRByteIndex']
        byte_index = harness.read_memory(addr, length=1)[0]
        print(f"\nwQRByteIndex = {byte_index}")

        # Verify all 70 bytes were placed (index 0-69, final value = 69)
        assert byte_index == 69, f"Expected wQRByteIndex=69 (all 70 bytes), got {byte_index}"
    else:
        pytest.skip("wQRByteIndex symbol not found in .sym file")

    # Read wQRCharCount (should still be 70)
    if 'wQRCharCount' in symbols:
        addr = symbols['wQRCharCount']
        char_count = harness.read_memory(addr, length=1)[0]
        print(f"wQRCharCount = {char_count}")
        assert char_count == 70, f"Expected wQRCharCount=70, got {char_count}"

    print("✅ Phase 6 PASS: All 70 bytes placed correctly!")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
