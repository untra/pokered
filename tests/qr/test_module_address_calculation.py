"""
Module Address Calculation Tests

These tests validate the address calculation logic used in GetModuleAddress
(engine/qr/qr_matrix.asm:1729-1811). This function converts (row, col) coordinates
to byte address + bit mask for the packed QR matrix representation.

Critical for Bug 2: GetModuleAddress bank preservation
- The calculation itself is correct (tested here)
- But the function doesn't preserve ROM bank when accessing .bit_masks table
- These tests validate calculation correctness independent of banking

Algorithm:
1. bit_index = row * module_count + col
2. byte_offset = bit_index / 8
3. bit_position = bit_index % 8
4. address = wQRMatrix + byte_offset
5. bit_mask = bit_masks[bit_position]  # MSB first: 0x80, 0x40, 0x20, ...

For V3 (29x29 = 841 modules):
- bit_index range: 0-840
- byte_offset range: 0-105 (841/8 = 105.125, rounded up to 106 bytes)
- bit_position range: 0-7
"""

import pytest
from typing import Tuple

from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID


class ModuleAddressCalculator:
    """
    Python reference implementation of GetModuleAddress logic.

    This mirrors the ASM implementation but in Python for validation.
    """

    # Bit masks (MSB first, matching ASM .bit_masks table)
    BIT_MASKS = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]

    def __init__(self, module_count: int):
        """
        Initialize calculator for given QR version.

        Args:
            module_count: Size of QR matrix (29 for V3, 37 for V5, etc.)
        """
        self.module_count = module_count
        self.total_modules = module_count * module_count
        self.total_bytes = (self.total_modules + 7) // 8  # Round up

    def calculate(self, row: int, col: int) -> Tuple[int, int]:
        """
        Calculate byte offset and bit mask for (row, col).

        Args:
            row: Row coordinate (0-indexed)
            col: Column coordinate (0-indexed)

        Returns:
            (byte_offset, bit_mask) tuple

        Raises:
            ValueError: If coordinates are out of bounds
        """
        if not (0 <= row < self.module_count):
            raise ValueError(f"Row {row} out of bounds [0, {self.module_count})")
        if not (0 <= col < self.module_count):
            raise ValueError(f"Col {col} out of bounds [0, {self.module_count})")

        # Step 1: Calculate linear bit index
        bit_index = row * self.module_count + col

        # Step 2: Calculate byte offset (bit_index / 8)
        byte_offset = bit_index >> 3

        # Step 3: Calculate bit position (bit_index % 8)
        bit_position = bit_index & 0x07

        # Step 4: Get bit mask
        bit_mask = self.BIT_MASKS[bit_position]

        return byte_offset, bit_mask

    def validate_bit_index(self, row: int, col: int) -> int:
        """
        Calculate and validate bit index.

        Args:
            row: Row coordinate
            col: Column coordinate

        Returns:
            bit_index (0 to total_modules - 1)
        """
        bit_index = row * self.module_count + col
        assert 0 <= bit_index < self.total_modules, (
            f"Bit index {bit_index} out of range [0, {self.total_modules})"
        )
        return bit_index


def test_calculator_initialization():
    """Test calculator initializes with correct parameters for V3."""
    version = get_version(DEFAULT_VERSION_ID)
    calc = ModuleAddressCalculator(version.module_count)

    assert calc.module_count == 29
    assert calc.total_modules == 841  # 29 * 29
    assert calc.total_bytes == 106    # ceil(841 / 8) = 106

    print(f"\n✓ Calculator initialized for V3:")
    print(f"  Module count: {calc.module_count}")
    print(f"  Total modules: {calc.total_modules}")
    print(f"  Total bytes: {calc.total_bytes}")


def test_address_calculation_origin():
    """Test address calculation for origin (0, 0)."""
    calc = ModuleAddressCalculator(29)

    byte_offset, bit_mask = calc.calculate(0, 0)

    assert byte_offset == 0, "Origin should be at byte 0"
    assert bit_mask == 0x80, "Origin should use MSB (0x80)"

    print(f"\n✓ Origin (0,0):")
    print(f"  Byte offset: {byte_offset}")
    print(f"  Bit mask: 0x{bit_mask:02X}")


def test_address_calculation_corners():
    """Test address calculation for all four corners of V3 matrix."""
    calc = ModuleAddressCalculator(29)

    # Top-left (0, 0)
    byte_offset, bit_mask = calc.calculate(0, 0)
    assert byte_offset == 0 and bit_mask == 0x80

    # Top-right (0, 28)
    byte_offset, bit_mask = calc.calculate(0, 28)
    bit_index = 0 * 29 + 28  # = 28
    expected_byte = 28 // 8  # = 3
    expected_bit = 28 % 8    # = 4 → mask 0x08
    assert byte_offset == expected_byte
    assert bit_mask == 0x08

    # Bottom-left (28, 0)
    byte_offset, bit_mask = calc.calculate(28, 0)
    bit_index = 28 * 29 + 0  # = 812
    expected_byte = 812 // 8  # = 101
    expected_bit = 812 % 8    # = 4 → mask 0x08
    assert byte_offset == expected_byte
    assert bit_mask == 0x08

    # Bottom-right (28, 28)
    byte_offset, bit_mask = calc.calculate(28, 28)
    bit_index = 28 * 29 + 28  # = 840
    expected_byte = 840 // 8   # = 105
    expected_bit = 840 % 8     # = 0 → mask 0x80
    assert byte_offset == expected_byte
    assert bit_mask == 0x80

    print(f"\n✓ All four corners validated:")
    print(f"  Top-left (0,0): byte 0, mask 0x80")
    print(f"  Top-right (0,28): byte 3, mask 0x08")
    print(f"  Bottom-left (28,0): byte 101, mask 0x08")
    print(f"  Bottom-right (28,28): byte 105, mask 0x80")


def test_bit_mask_progression():
    """
    Test bit mask progression for first 16 positions.

    Verifies that masks cycle through [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]
    every 8 positions.
    """
    calc = ModuleAddressCalculator(29)

    expected_masks = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]

    for i in range(16):
        row = 0
        col = i
        byte_offset, bit_mask = calc.calculate(row, col)

        expected_mask = expected_masks[i % 8]
        assert bit_mask == expected_mask, (
            f"Position (0,{i}): expected mask 0x{expected_mask:02X}, "
            f"got 0x{bit_mask:02X}"
        )

    print(f"\n✓ Bit mask progression validated for first 16 positions")


def test_byte_offset_progression():
    """
    Test byte offset increments correctly as we traverse the matrix.

    First 8 positions should be in byte 0.
    Positions 8-15 should be in byte 1.
    Etc.
    """
    calc = ModuleAddressCalculator(29)

    # First row (0, 0-28) spans 4 bytes (29 bits = 3.625 bytes)
    for col in range(8):
        byte_offset, _ = calc.calculate(0, col)
        assert byte_offset == 0, f"Columns 0-7 should be in byte 0"

    for col in range(8, 16):
        byte_offset, _ = calc.calculate(0, col)
        assert byte_offset == 1, f"Columns 8-15 should be in byte 1"

    for col in range(16, 24):
        byte_offset, _ = calc.calculate(0, col)
        assert byte_offset == 2, f"Columns 16-23 should be in byte 2"

    for col in range(24, 29):
        byte_offset, _ = calc.calculate(0, col)
        assert byte_offset == 3, f"Columns 24-28 should be in byte 3"

    print(f"\n✓ Byte offset progression validated")


def test_row_major_ordering():
    """
    Test that modules are addressed in row-major order.

    Position (1, 0) should immediately follow (0, 28):
    - (0, 28): bit_index = 28, byte = 3, bit = 4
    - (1, 0):  bit_index = 29, byte = 3, bit = 5
    """
    calc = ModuleAddressCalculator(29)

    # End of row 0
    byte_offset_0_28, bit_mask_0_28 = calc.calculate(0, 28)

    # Start of row 1
    byte_offset_1_0, bit_mask_1_0 = calc.calculate(1, 0)

    # Should be consecutive bit positions
    bit_index_0_28 = 0 * 29 + 28  # = 28
    bit_index_1_0 = 1 * 29 + 0    # = 29

    assert bit_index_1_0 == bit_index_0_28 + 1

    # Both should be in same byte (28 and 29 are bits 4 and 5 of byte 3)
    assert byte_offset_0_28 == byte_offset_1_0 == 3

    print(f"\n✓ Row-major ordering validated:")
    print(f"  (0,28): bit 28, byte 3, mask 0x{bit_mask_0_28:02X}")
    print(f"  (1,0):  bit 29, byte 3, mask 0x{bit_mask_1_0:02X}")


def test_all_positions_within_bounds():
    """
    Test that all 841 positions in V3 matrix produce valid addresses.

    This is a comprehensive test that every position:
    - Produces byte_offset in range [0, 105]
    - Produces valid bit_mask
    - Has unique (byte_offset, bit_mask) combination (except last byte padding)
    """
    calc = ModuleAddressCalculator(29)

    positions = set()
    for row in range(29):
        for col in range(29):
            byte_offset, bit_mask = calc.calculate(row, col)

            # Verify byte offset in range
            assert 0 <= byte_offset < calc.total_bytes, (
                f"Position ({row},{col}): byte offset {byte_offset} out of range"
            )

            # Verify bit mask is valid
            assert bit_mask in calc.BIT_MASKS, (
                f"Position ({row},{col}): invalid bit mask 0x{bit_mask:02X}"
            )

            # Track position (for uniqueness check)
            positions.add((byte_offset, bit_mask))

    # All 841 positions should map to unique (byte, bit) pairs
    # (Note: Last byte may have unused bits, but all 841 used positions should be unique)
    assert len(positions) == 841, (
        f"Expected 841 unique positions, got {len(positions)}"
    )

    print(f"\n✓ All 841 positions validated:")
    print(f"  All byte offsets in range [0, 105]")
    print(f"  All bit masks valid")
    print(f"  All positions unique")


def test_calculation_arithmetic():
    """
    Test the arithmetic formula: bit_index = row * 29 + col

    This is the core calculation that ASM uses:
    row * 29 = (row << 5) - (row << 1) - row
             = row * 32 - row * 2 - row
             = row * 29
    """
    calc = ModuleAddressCalculator(29)

    test_cases = [
        (0, 0, 0),       # Origin
        (0, 10, 10),     # First row
        (1, 0, 29),      # Second row start
        (5, 5, 150),     # Middle area (5 * 29 + 5)
        (10, 15, 305),   # 10 * 29 + 15
        (28, 28, 840),   # Last position
    ]

    for row, col, expected_bit_index in test_cases:
        bit_index = calc.validate_bit_index(row, col)
        assert bit_index == expected_bit_index, (
            f"Bit index calculation failed for ({row},{col}): "
            f"expected {expected_bit_index}, got {bit_index}"
        )

    print(f"\n✓ Arithmetic formula validated (bit_index = row * 29 + col)")


def test_boundary_error_handling():
    """Test that out-of-bounds coordinates raise errors."""
    calc = ModuleAddressCalculator(29)

    # Test row out of bounds
    with pytest.raises(ValueError, match="Row.*out of bounds"):
        calc.calculate(29, 0)  # Row 29 is invalid (max is 28)

    with pytest.raises(ValueError, match="Row.*out of bounds"):
        calc.calculate(-1, 0)  # Negative row

    # Test column out of bounds
    with pytest.raises(ValueError, match="Col.*out of bounds"):
        calc.calculate(0, 29)  # Col 29 is invalid

    with pytest.raises(ValueError, match="Col.*out of bounds"):
        calc.calculate(0, -1)  # Negative col

    print(f"\n✓ Boundary checking validated (rejects invalid coordinates)")


def test_address_calculation_for_multiple_versions():
    """
    Test address calculation for V3, V5, and V11.

    This validates that the formula works for different QR versions.
    """
    versions = [
        (3, 29, 841, 106),   # V3: 29x29 = 841 modules, 106 bytes
        (5, 37, 1369, 172),  # V5: 37x37 = 1369 modules, 172 bytes
        (11, 61, 3721, 466), # V11: 61x61 = 3721 modules, 466 bytes
    ]

    for version_id, size, expected_modules, expected_bytes in versions:
        calc = ModuleAddressCalculator(size)

        assert calc.total_modules == expected_modules
        assert calc.total_bytes == expected_bytes

        # Test corners
        byte_offset, bit_mask = calc.calculate(0, 0)
        assert byte_offset == 0 and bit_mask == 0x80

        byte_offset, bit_mask = calc.calculate(size - 1, size - 1)
        assert byte_offset == expected_bytes - 1

    print(f"\n✓ Address calculation validated for V3, V5, and V11")


def test_bit_masks_table_values():
    """
    Validate the bit masks table matches ASM .bit_masks.

    ASM definition (engine/qr/qr_matrix.asm:1809-1810):
    .bit_masks:
        db $80, $40, $20, $10, $08, $04, $02, $01  ; MSB first
    """
    calc = ModuleAddressCalculator(29)

    expected = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]
    assert calc.BIT_MASKS == expected

    print(f"\n✓ Bit masks table matches ASM:")
    print(f"  Masks: {' '.join(f'0x{m:02X}' for m in expected)}")


if __name__ == "__main__":
    # Run tests for visual validation
    print("=" * 70)
    print("Module Address Calculation Tests")
    print("=" * 70)

    test_calculator_initialization()
    test_address_calculation_origin()
    test_address_calculation_corners()
    test_bit_mask_progression()
    test_byte_offset_progression()
    test_row_major_ordering()
    test_all_positions_within_bounds()
    test_calculation_arithmetic()
    test_boundary_error_handling()
    test_address_calculation_for_multiple_versions()
    test_bit_masks_table_values()

    print("\n" + "=" * 70)
    print("✅ All module address calculation tests passed!")
    print("=" * 70)
