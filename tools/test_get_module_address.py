#!/usr/bin/env python3
"""
Test GetModuleAddress calculations with known coordinates.

Verifies that GetModuleAddress returns the correct byte offset and bit mask
for various (row, col) coordinates.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'tests' / 'qr'))

try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    print("ERROR: PyBoy not installed. Run: pip install pyboy")
    sys.exit(1)

ROM_PATH = project_root / 'qr_test_v3.gbc'
SYM_PATH = project_root / 'qr_test_v3.sym'

def load_symbols(sym_path):
    """Load symbol addresses from .sym file"""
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

def calculate_expected(row, col):
    """Calculate expected byte offset and bit mask for (row, col)"""
    bit_index = row * 29 + col
    byte_offset = bit_index // 8
    bit_position = bit_index % 8
    bit_mask = 0x80 >> bit_position  # MSB first

    wQRMatrix = 0xC086
    address = wQRMatrix + byte_offset

    return {
        'bit_index': bit_index,
        'byte_offset': byte_offset,
        'bit_position': bit_position,
        'address': address,
        'mask': bit_mask
    }

def test_coordinate(pyboy, row, col):
    """
    Test GetModuleAddress with specific coordinates.

    We'll check the actual matrix data after PlaceDataModules runs
    to see if the bit at (row, col) is set correctly.
    """
    expected = calculate_expected(row, col)

    # Read the actual matrix byte
    actual_byte = pyboy.memory[expected['address']]

    # Check if the bit is set correctly based on our debug log
    # From the zigzag log, we know which bits should be set

    return {
        'row': row,
        'col': col,
        'expected': expected,
        'actual_byte': actual_byte
    }

def main():
    if not ROM_PATH.exists():
        print(f"ERROR: ROM not found: {ROM_PATH}")
        print("Run: make test-rom-v3")
        sys.exit(1)

    print("Testing GetModuleAddress calculations...")
    print(f"ROM: {ROM_PATH.name}")
    print()

    # Define test cases based on our zigzag log
    # From the log, we know:
    # Entry 0: row=28, col=28, bit=0 (should be LIGHT)
    # Entry 2: row=27, col=28, bit=1 (should be DARK)
    # Entry 7: row=25, col=27, bit=1 (should be DARK)
    # Entry 14: row=21, col=28, bit=1 (should be DARK)
    # Entry 15: row=21, col=27, bit=1 (should be DARK)

    test_cases = [
        {'row': 28, 'col': 28, 'expected_bit': 0, 'entry': 0},
        {'row': 27, 'col': 28, 'expected_bit': 1, 'entry': 2},
        {'row': 25, 'col': 27, 'expected_bit': 1, 'entry': 7},
        {'row': 21, 'col': 28, 'expected_bit': 1, 'entry': 14},
        {'row': 21, 'col': 27, 'expected_bit': 1, 'entry': 15},
        # Test byte 1 area (where we saw errors)
        {'row': 0, 'col': 8, 'expected_bit': None, 'entry': None},  # Byte 1, bit 0
        {'row': 0, 'col': 15, 'expected_bit': None, 'entry': None}, # Byte 1, bit 7
    ]

    # Boot ROM
    print("Booting ROM...")
    pyboy = PyBoy(str(ROM_PATH), window='null')

    # Run for 120 frames
    for _ in range(120):
        pyboy.tick()

    print("ROM executed for 120 frames\n")
    print("="*70)
    print("TEST RESULTS")
    print("="*70)
    print()

    all_passed = True

    for tc in test_cases:
        row = tc['row']
        col = tc['col']
        expected_bit = tc['expected_bit']

        # Calculate expected address/mask
        exp = calculate_expected(row, col)

        # Read actual matrix byte
        actual_byte = pyboy.memory[exp['address']]

        # Check if bit is set
        actual_bit = 1 if (actual_byte & exp['mask']) else 0

        print(f"Test: (row={row:2d}, col={col:2d})")
        print(f"  Expected: byte_offset={exp['byte_offset']:3d}, address=0x{exp['address']:04X}, mask=0x{exp['mask']:02X}")
        print(f"  Actual matrix byte at 0x{exp['address']:04X}: 0x{actual_byte:02X} = {actual_byte:08b}")
        print(f"  Bit value: {actual_bit}", end='')

        if expected_bit is not None:
            if actual_bit == expected_bit:
                print(f" ✓ (expected {expected_bit})")
            else:
                print(f" ❌ (expected {expected_bit}, got {actual_bit})")
                all_passed = False
        else:
            print(" (no expected value)")
        print()

    pyboy.stop()

    print("="*70)
    if all_passed:
        print("✅ All tests PASSED!")
        print("\nGetModuleAddress calculations appear CORRECT.")
        print("The bug must be elsewhere (possibly in how fixed patterns are placed).")
    else:
        print("❌ Some tests FAILED!")
        print("\nBit values don't match expected - investigate:")
        print("1. Check if PlaceDataModules is calling SetModuleDark/Light correctly")
        print("2. Verify bit extraction logic in PlaceDataModules")
        print("3. Check if fixed patterns are overwriting data modules")

    return 0 if all_passed else 1

if __name__ == '__main__':
    sys.exit(main())
