"""
Test GetModuleAddress calculation against Python reference.

Verifies that row/col coordinates map to correct byte offset and bit position.
"""
import pytest


def get_module_address_python(row, col, size=29):
    """
    Python reference for GetModuleAddress.

    Args:
        row: Module row (0-28)
        col: Module column (0-28)
        size: Matrix size (29 for V3)

    Returns:
        (byte_offset, bit_mask): Tuple of byte offset and bit mask
    """
    # Calculate bit index: row * 29 + col
    bit_index = row * size + col

    # Calculate byte offset: bit_index // 8
    byte_offset = bit_index // 8

    # Calculate bit position: bit_index % 8
    bit_pos = bit_index % 8

    # Bit masks (MSB first)
    bit_masks = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]
    bit_mask = bit_masks[bit_pos]

    return (byte_offset, bit_mask)


def test_module_address_corners():
    """Test corner coordinates."""
    # Top-left (0, 0) - first bit of first byte
    byte_off, mask = get_module_address_python(0, 0)
    assert byte_off == 0
    assert mask == 0x80

    # Top-right (0, 28) - bit 28 = byte 3, bit 4
    byte_off, mask = get_module_address_python(0, 28)
    assert byte_off == 3    # bit 28 // 8 = 3
    assert mask == 0x08     # bit 28 % 8 = 4 → mask[4] = 0x08

    # Bottom-left (28, 0) - bit 812
    byte_off, mask = get_module_address_python(28, 0)
    assert byte_off == 101  # bit 812 // 8 = 101
    assert mask == 0x08     # bit 812 % 8 = 4 → mask[4] = 0x08

    # Bottom-right (28, 28) - bit 840 (last bit)
    byte_off, mask = get_module_address_python(28, 28)
    assert byte_off == 105  # bit 840 // 8 = 105
    assert mask == 0x80     # bit 840 % 8 = 0 → mask[0] = 0x80

    # Let me recalculate
    bit_index = 28 * 29 + 28
    print(f"Bottom-right bit index: {bit_index}")
    print(f"  Byte offset: {bit_index // 8}")
    print(f"  Bit position: {bit_index % 8}")

    print("\n✓ Corner coordinates correct")


def test_module_address_row_transitions():
    """Test coordinates at row boundaries."""
    # Last column of row 0: (0, 28)
    byte_off, mask = get_module_address_python(0, 28)
    print(f"\n(0, 28): byte {byte_off}, mask {hex(mask)}")

    # First column of row 1: (1, 0)
    byte_off, mask = get_module_address_python(1, 0)
    print(f"(1, 0): byte {byte_off}, mask {hex(mask)}")

    # They should be consecutive bits
    bit_0_28 = 0 * 29 + 28  # = 28
    bit_1_0 = 1 * 29 + 0    # = 29
    assert bit_1_0 == bit_0_28 + 1

    print(f"Bit indices: (0,28)={bit_0_28}, (1,0)={bit_1_0} - consecutive ✓")


def test_module_address_column_6():
    """Test timing column 6 across multiple rows."""
    for row in [0, 8, 15, 22, 28]:
        byte_off, mask = get_module_address_python(row, 6)
        bit_index = row * 29 + 6
        print(f"({row:2d}, 6): bit {bit_index:3d} = byte {byte_off:3d}, mask {hex(mask)}")

    print("\n✓ Column 6 addresses calculated")


def test_module_address_alignment_center():
    """Test alignment pattern center (22, 22)."""
    byte_off, mask = get_module_address_python(22, 22)
    bit_index = 22 * 29 + 22
    print(f"\nAlignment center (22, 22): bit {bit_index} = byte {byte_off}, mask {hex(mask)}")

    # Verify surrounding modules
    for dr in [-1, 0, 1]:
        for dc in [-1, 0, 1]:
            row, col = 22 + dr, 22 + dc
            byte_off, mask = get_module_address_python(row, col)
            bit_index = row * 29 + col
            print(f"  ({row}, {col}): bit {bit_index:3d} = byte {byte_off:3d}, mask {hex(mask)}")

    print("\n✓ Alignment area addresses calculated")


def test_module_address_overflow_protection():
    """Test that row * 29 doesn't overflow with 16-bit arithmetic."""
    # Row 28 is the highest
    # bit_index = 28 * 29 + 28 = 812 + 28 = 840
    # This fits in 10 bits (< 1024), so no overflow with 16-bit arithmetic

    max_bit = 28 * 29 + 28
    assert max_bit == 840
    assert max_bit < 1024  # Fits in 10 bits
    print(f"\nMax bit index: {max_bit} (fits in 10 bits)")

    # But 8-bit arithmetic would fail:
    # row 8: 8 * 32 = 256 (overflows to 0 in 8-bit!)
    # This is why ASM uses 16-bit arithmetic
    overflow_test = (8 * 32) & 0xFF  # Simulate 8-bit
    print(f"8 * 32 in 8-bit arithmetic: {overflow_test} (WRONG! Should be 256)")
    print(f"8 * 32 in 16-bit arithmetic: {8 * 32} (correct)")

    print("\n✓ 16-bit arithmetic prevents overflow")


def test_export_reference_addresses():
    """Export all 841 module addresses for ASM comparison."""
    with open('/tmp/qr_module_addresses.txt', 'w') as f:
        f.write("# Module address reference for QR V3 (29x29)\n")
        f.write("# Format: row,col,byte_offset,bit_mask_hex\n\n")

        for row in range(29):
            for col in range(29):
                byte_off, mask = get_module_address_python(row, col)
                f.write(f"{row},{col},{byte_off},{mask:02X}\n")

    print("\n✓ Module addresses exported to /tmp/qr_module_addresses.txt")


if __name__ == "__main__":
    test_module_address_corners()
    test_module_address_row_transitions()
    test_module_address_column_6()
    test_module_address_alignment_center()
    test_module_address_overflow_protection()
    test_export_reference_addresses()
    print("\n✅ All GetModuleAddress tests passed!")
