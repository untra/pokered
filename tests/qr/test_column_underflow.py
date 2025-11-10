"""
Test to diagnose column underflow in PlaceDataModules.

Captures:
- $C7FD: Column value at .done exit (should show underflow if that's the cause)
- $C7FC: wQRByteIndex at .done exit
- $C7FB: wQRBitPosition at .done exit
"""

import subprocess
import pytest
from pyboy import PyBoy


def test_column_underflow_diagnosis():
    """Check if early termination is due to column underflow."""

    # Build test ROM
    result = subprocess.run(
        ['make', 'clean'],
        capture_output=True,
        cwd='/Users/samuelvolin/Documents/POKEMON/pokered'
    )

    result = subprocess.run(
        ['make', 'test-rom-v3'],
        capture_output=True,
        cwd='/Users/samuelvolin/Documents/POKEMON/pokered'
    )

    if result.returncode != 0:
        pytest.fail(f"Build failed: {result.stderr.decode()}")

    rom_path = '/Users/samuelvolin/Documents/POKEMON/pokered/qr_test_v3.gbc'

    pyboy = PyBoy(rom_path, window="null")
    pyboy.set_emulation_speed(0)

    # Run for 20 seconds to ensure completion
    for _ in range(60 * 20):
        pyboy.tick()

    # Read debug markers
    final_column = pyboy.memory[0xC7FD]
    final_byte_index = pyboy.memory[0xC7FC]
    final_bit_position = pyboy.memory[0xC7FB]

    # Read actual wQR values
    wQRByteIndex = pyboy.memory[0xC6A0]
    wQRBitPosition = pyboy.memory[0xC6A7]
    wQRDataTempCol = pyboy.memory[0xC6B7]
    wQRTotalCodewords = pyboy.memory[0xC699]

    # Read placement counter
    placement_counter = pyboy.memory[0xC6ED]  # wQRDebugPlacementCounter

    print("\n=== Column Underflow Diagnosis ===")
    print(f"\nDebug captures at .done exit:")
    print(f"  Column value (C register): ${final_column:02X} ({final_column if final_column < 128 else final_column - 256})")
    print(f"  wQRByteIndex: {final_byte_index}")
    print(f"  wQRBitPosition: ${final_bit_position:02X}")

    print(f"\nActual WRAM values:")
    print(f"  wQRByteIndex: {wQRByteIndex}")
    print(f"  wQRBitPosition: ${wQRBitPosition:02X}")
    print(f"  wQRDataTempCol: ${wQRDataTempCol:02X} ({wQRDataTempCol if wQRDataTempCol < 128 else wQRDataTempCol - 256})")
    print(f"  wQRTotalCodewords: {wQRTotalCodewords}")
    print(f"  Placement counter: {placement_counter} data modules placed")

    print(f"\n=== Analysis ===")

    if final_column >= 128:  # Negative value (bit 7 set)
        print(f"✓ Column underflow detected!")
        print(f"  Final column: {final_column - 256} (underflow triggered .done exit)")
        print(f"  Calculated from wQRDataTempCol - 2")

        # Calculate what wQRDataTempCol was before subtraction
        original_col = (final_column + 2) & 0xFF
        if original_col >= 128:
            original_col -= 256
        print(f"  Original wQRDataTempCol: {original_col}")

        print(f"\n  This means we ran out of column pairs BEFORE placing all 70 bytes!")
        print(f"  Only {final_byte_index} bytes were accessed (indices 0-{final_byte_index-1})")

        if final_bit_position != 0:
            print(f"  Bit position ${final_bit_position:02X} means byte {final_byte_index} was PARTIALLY placed")
            print(f"  Bits remaining: {bin(final_bit_position).count('1')}")
        else:
            print(f"  Bit position $00 means byte {final_byte_index} was fully consumed")

    else:
        print(f"✗ No column underflow detected")
        print(f"  Column was {final_column}, which is valid")
        print(f"  Early termination must be from a different cause")

    # Calculate expected number of modules
    total_bits_needed = 70 * 8
    bits_placed = final_byte_index * 8
    if final_bit_position != 0:
        # Count how many bits were consumed from current byte
        mask = final_bit_position
        bits_in_current_byte = 0
        initial_mask = 0x80
        while initial_mask != mask:
            bits_in_current_byte += 1
            initial_mask >>= 1
        bits_placed += bits_in_current_byte

    print(f"\n=== Bit Accounting ===")
    print(f"Total bits needed: {total_bits_needed} (70 bytes)")
    print(f"Bits placed: {bits_placed} ({placement_counter} modules)")
    print(f"Bits short: {total_bits_needed - bits_placed}")

    pyboy.stop()

    # Fail to show output
    pytest.fail("Diagnostic complete")


if __name__ == "__main__":
    test_column_underflow_diagnosis()
