"""
Test to diagnose the exact cause of early termination in PlaceDataModules.

This test runs the QR generation and checks multiple exit-related markers:
1. wQRByteIndex - how many bytes were fetched
2. Column progression - which strips were processed
3. Direction flag - was direction toggling correctly
4. Fetch attempt markers - did we try to fetch byte 12?
"""

import subprocess
import pytest
from pyboy import PyBoy


def test_diagnose_early_termination():
    """Run QR generation and check why it stops at byte 11."""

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

    # Run for 10 seconds
    for _ in range(60 * 10):
        pyboy.tick()

    # Read key diagnostic values
    byte_index = pyboy.memory[0xC6A0]  # wQRByteIndex
    total_codewords = pyboy.memory[0xC699]  # wQRTotalCodewords
    current_byte = pyboy.memory[0xC69F]  # wQRCurrentByte
    bit_position = pyboy.memory[0xC6A7]  # wQRBitPosition
    temp_col = pyboy.memory[0xC6B7]  # wQRDataTempCol
    direction = pyboy.memory[0xC6B5]  # wQRTempBank (direction)

    # Read some codewords to verify data is present
    codeword_12 = pyboy.memory[0xC664 + 12]  # wQRCodewords[12]
    codeword_13 = pyboy.memory[0xC664 + 13]  # wQRCodewords[13]

    print("\n=== Early Termination Diagnosis ===")
    print(f"wQRByteIndex: {byte_index} (expected: 70)")
    print(f"wQRTotalCodewords: {total_codewords} (should be 70)")
    print(f"wQRCurrentByte: ${current_byte:02X}")
    print(f"wQRBitPosition: ${bit_position:02X} (should be $00 if fetching new byte)")
    print(f"wQRDataTempCol: {temp_col} (last column processed)")
    print(f"Direction: {direction} (0=up, 1=down)")
    print(f"\nData availability:")
    print(f"wQRCodewords[12]: ${codeword_12:02X} (next unfetched byte)")
    print(f"wQRCodewords[13]: ${codeword_13:02X}")

    # Analysis
    print("\n=== Analysis ===")

    if byte_index == 11:
        print("✗ Stopped at byte 11 (only 12 bytes placed: 0-11)")

        if bit_position == 0:
            print("  → Bit mask exhausted, should have called fetch_next_byte")
            print("  → But fetch didn't happen! Check fetch_next_byte logic")
        else:
            print(f"  → Bit mask not exhausted (${bit_position:02X})")
            print("  → Stopped mid-byte, likely hit column underflow")

        if temp_col >= 128:  # Negative (bit 7 set)
            print(f"  → Column underflow detected! temp_col = ${temp_col:02X}")
            print("  → This triggered the `.done` exit at line 217")
        elif temp_col == 6:
            print("  → Stopped at timing column 6")
        else:
            print(f"  → Stopped at column {temp_col} (unexpected)")

    # Check comparison logic manually
    if total_codewords == 70 and byte_index == 11:
        print(f"\nComparison check:")
        print(f"  cp {byte_index + 1} with {total_codewords}")
        print(f"  {total_codewords} > {byte_index + 1}? {total_codewords > byte_index + 1}")
        print(f"  Should fetch byte {byte_index + 1}")

    pyboy.stop()

    # Fail to show results (we're just diagnosing)
    pytest.fail("Diagnostic complete - check output above")


if __name__ == "__main__":
    test_diagnose_early_termination()
