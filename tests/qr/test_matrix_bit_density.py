"""
Analyze the bit density of the runtime matrix to understand
how much data was actually placed.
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


def test_matrix_bit_density(harness):
    """Count how many bits are set in the runtime matrix"""

    # Run to completion
    harness.tick(frames=60 * 10)

    print("\n" + "="*70)
    print("MATRIX BIT DENSITY ANALYSIS")
    print("="*70)

    # Read entire wQRMatrix (106 bytes for 29x29 = 841 modules)
    wqr_matrix_addr = 0xC0A0
    matrix_bytes = harness.read_memory(wqr_matrix_addr, length=106)

    # Count total bits set
    total_bits = 0
    for byte in matrix_bytes:
        # Count bits in byte
        for bit in range(8):
            if byte & (1 << bit):
                total_bits += 1

    # Expected for V3: 841 modules total (29*29)
    # But we only use 841 bits packed into 106 bytes (105.125 bytes, rounded up)
    # Last 3 bits of byte 105 are unused
    total_modules = 29 * 29  # = 841
    density_percentage = (total_bits / total_modules) * 100

    print(f"\nMatrix Statistics:")
    print(f"  Total modules (29×29): {total_modules}")
    print(f"  Total bits set: {total_bits}")
    print(f"  Bit density: {density_percentage:.1f}%")

    # Count non-zero bytes
    non_zero_bytes = sum(1 for b in matrix_bytes if b != 0)
    print(f"  Non-zero bytes: {non_zero_bytes}/106 ({100*non_zero_bytes/106:.1f}%)")

    # Show byte map (which bytes are non-zero)
    print(f"\nByte Map (X = non-zero, . = zero):")
    for i in range(0, 106, 16):
        byte_map = ""
        for j in range(16):
            if i + j < 106:
                byte_map += "X" if matrix_bytes[i + j] != 0 else "."
        print(f"  ${i:02X}: {byte_map}")

    # Check if this matches expected pattern from 12 bytes of data
    print(f"\nInterpretation:")
    if total_bits < 100:
        print(f"  ❌ VERY SPARSE: Only {total_bits} bits set (<12%)")
        print(f"     This is consistent with wQRByteIndex=11 (12 bytes placed)")
        print(f"     12 data bytes = 96 data bits, plus some fixed patterns")
    elif total_bits < 400:
        print(f"  ⚠️  SPARSE: {total_bits} bits set (12-48%)")
        print(f"     More than expected from 12 bytes, less than full QR")
    else:
        print(f"  ✓ DENSE: {total_bits} bits set (>48%)")
        print(f"     This would indicate significant data placement")

    # Also check wQRByteIndex
    byte_index_addr = 0xC127
    byte_index = harness.read_memory(byte_index_addr, length=1)[0]
    print(f"\nwQRByteIndex = {byte_index} (means {byte_index + 1} bytes placed)")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
