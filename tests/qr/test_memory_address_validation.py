"""
Test to validate that wQRTotalCodewords and related variables are at the expected addresses
and that the diagnostic markers are reading the correct memory locations.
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
            line = line.strip()
            if not line or line.startswith(';'):
                continue
            parts = line.split()
            if len(parts) >= 2:
                addr_bank = parts[0].split(':')
                if len(addr_bank) == 2:
                    addr = int(addr_bank[1], 16)
                    name = parts[1]
                    symbols[name] = addr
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


def test_memory_address_validation(harness, symbols):
    """Validate memory addresses and check for aliasing issues"""

    # Run for 10 seconds to complete execution
    harness.tick(frames=60 * 10)

    print("\n" + "="*60)
    print("MEMORY ADDRESS VALIDATION")
    print("="*60)

    # Check all relevant addresses
    addr_map = {
        'wQRCodewords': None,
        'wQRTotalCodewords': None,
        'wQRMatrix': None,
        'wQRCurrentByte': None,
        'wQRByteIndex': None,
        'wQRModuleCount': None,
        'wQRDataTempCol': None,
    }

    for name in addr_map.keys():
        if name in symbols:
            addr_map[name] = symbols[name]

    print("\nSymbol Addresses:")
    for name, addr in addr_map.items():
        if addr:
            print(f"  {name}: ${addr:04X}")
        else:
            print(f"  {name}: NOT FOUND")

    # Check if wQRCodewords[70] == wQRTotalCodewords
    if addr_map['wQRCodewords'] and addr_map['wQRTotalCodewords']:
        expected = addr_map['wQRCodewords'] + 70
        actual = addr_map['wQRTotalCodewords']
        if expected == actual:
            print(f"\n✓ wQRTotalCodewords is at wQRCodewords[70] (${actual:04X})")
        else:
            print(f"\n❌ MISMATCH!")
            print(f"   Expected wQRTotalCodewords at ${expected:04X}")
            print(f"   But it's actually at ${actual:04X}")

    # Read values at diagnostic marker locations
    print("\nDiagnostic Marker Values:")
    print(f"  $C7F5 (termination marker): ${harness.read_memory(0xC7F5, length=1)[0]:02X}")
    print(f"  $C7F6 (byte_index+1): {harness.read_memory(0xC7F6, length=1)[0]}")
    print(f"  $C7F7 (wQRTotalCodewords at exit): {harness.read_memory(0xC7F7, length=1)[0]}")
    print(f"  $D0FF (wQRTotalCodewords after set): {harness.read_memory(0xD0FF, length=1)[0]}")

    # Read actual current values
    print("\nCurrent Variable Values:")
    for name, addr in addr_map.items():
        if addr:
            value = harness.read_memory(addr, length=1)[0]
            print(f"  {name}: {value} (${value:02X})")

    # Check if there's confusion between wQRCurrentByte and wQRByteIndex
    if addr_map['wQRCurrentByte'] and addr_map['wQRByteIndex']:
        current_byte_val = harness.read_memory(addr_map['wQRCurrentByte'], length=1)[0]
        byte_index_val = harness.read_memory(addr_map['wQRByteIndex'], length=1)[0]

        print(f"\nVariable Confusion Check:")
        print(f"  wQRCurrentByte = {current_byte_val}")
        print(f"  wQRByteIndex = {byte_index_val}")

        if current_byte_val == 28:
            print(f"  ⚠️  wQRCurrentByte contains 28!")
            print(f"      This might be the zigzag starting column getting stored here")

    # Check what's at address $C7F7 and see if it maps to any known variable
    c7f7_addr = 0xC7F7
    print(f"\n$C7F7 Analysis:")
    print(f"  Value at $C7F7: {harness.read_memory(c7f7_addr, length=1)[0]}")

    # Check if $C7F7 is inside any known buffer
    for name, addr in addr_map.items():
        if not addr:
            continue

        # Check various buffer sizes
        buffer_sizes = {
            'wQRCodewords': 70,
            'wQRMatrix': 106,
        }

        if name in buffer_sizes:
            size = buffer_sizes[name]
            if addr <= c7f7_addr < addr + size:
                offset = c7f7_addr - addr
                print(f"  ⚠️  $C7F7 is inside {name}!")
                print(f"      Offset: {offset} (${offset:02X})")
                print(f"      This is {name}[{offset}]")

    print("="*60)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
