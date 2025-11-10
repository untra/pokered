"""Check diagnostic values captured during Phase 6 execution"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"

@pytest.fixture
def symbols():
    """Load symbol table from .sym file"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}")

    symbols = {}
    with open(sym_path) as f:
        for line in f:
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
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def test_check_diagnostics(harness, symbols):
    """Check all diagnostic values"""

    # Run for 10 seconds
    harness.tick(frames=60 * 10)

    print("\n=== DIAGNOSTIC VALUES ===")

    # Check wQRByteIndex
    if 'wQRByteIndex' in symbols:
        addr = symbols['wQRByteIndex']
        value = harness.read_memory(addr, length=1)[0]
        print(f"wQRByteIndex = {value}")

    # Check wQRTotalCodewords
    if 'wQRTotalCodewords' in symbols:
        addr = symbols['wQRTotalCodewords']
        value = harness.read_memory(addr, length=1)[0]
        print(f"wQRTotalCodewords = {value}")

    # Check wQRCharCount (should NOT be used for data placement anymore)
    if 'wQRCharCount' in symbols:
        addr = symbols['wQRCharCount']
        value = harness.read_memory(addr, length=1)[0]
        print(f"wQRCharCount = {value}")

    # Check diagnostic markers at $C7F0-$C7F7
    print("\n=== Loop Termination Diagnostics ===")
    print(f"$C7F0 (D - iteration): {harness.read_memory(0xC7F0, length=1)[0]}")
    print(f"$C7F1 (E - cached count): {harness.read_memory(0xC7F1, length=1)[0]}")
    print(f"$C7F2 (E at strip start): {harness.read_memory(0xC7F2, length=1)[0]}")

    print("\n=== Fetch Failure Diagnostics ===")
    print(f"$C7F5 (failure marker): {harness.read_memory(0xC7F5, length=1)[0]:02X}")
    print(f"$C7F6 (byte_index+1): {harness.read_memory(0xC7F6, length=1)[0]}")
    print(f"$C7F7 (total_codewords): {harness.read_memory(0xC7F7, length=1)[0]}")

    print("\n=== Other Debug Values ===")
    print(f"$D0FF (total_codewords at init): {harness.read_memory(0xD0FF, length=1)[0]}")
    print(f"$D100 (before PlaceDataModules): {harness.read_memory(0xD100, length=1)[0]}")
    print(f"$D101 (after PlaceDataModules): {harness.read_memory(0xD101, length=1)[0]}")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
