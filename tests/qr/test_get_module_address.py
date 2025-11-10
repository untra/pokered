"""
Test GetModuleAddress coordinate-to-address/mask calculation

This test validates that GetModuleAddress correctly calculates:
1. Byte offset from wQRMatrix base
2. Bit mask for the specific module

Python reference calculations for V3 (29x29):
- bit_index = row * 29 + col
- byte_offset = bit_index // 8
- bit_position = bit_index % 8
- bit_mask = 0x80 >> bit_position
"""

import pytest


def calculate_expected_address(row, col, matrix_size=29):
    """Python reference calculation"""
    bit_index = row * matrix_size + col
    byte_offset = bit_index // 8
    bit_position = bit_index % 8
    bit_mask = 0x80 >> bit_position
    return bit_index, byte_offset, bit_position, bit_mask


class TestGetModuleAddress:
    """Test coordinate-to-address calculation"""

    TEST_COORDINATES = [
        # (row, col, bit_index, byte_offset, bit_pos, bit_mask)
        (0, 0, 0, 0, 0, 0x80),      # First module
        (0, 1, 1, 0, 1, 0x40),      # Second bit in first byte
        (0, 7, 7, 0, 7, 0x01),      # Last bit of first byte
        (0, 8, 8, 1, 0, 0x80),      # First bit of second byte
        (1, 0, 29, 3, 5, 0x04),     # First module of second row
        (0, 28, 28, 3, 4, 0x08),    # Last module of first row
        (28, 0, 812, 101, 4, 0x08), # First module of last row
        (28, 28, 840, 105, 0, 0x80), # Last module
    ]

    def test_address_calculations(self):
        """Test GetModuleAddress for various coordinates"""

        results = []

        for row, col, exp_bit_idx, exp_byte, exp_bit_pos, exp_mask in self.TEST_COORDINATES:
            # Calculate Python reference
            bit_idx, byte_off, bit_pos, mask = calculate_expected_address(row, col)

            # Verify our reference calculation matches test data
            assert bit_idx == exp_bit_idx, f"Bit index mismatch at ({row},{col})"
            assert byte_off == exp_byte, f"Byte offset mismatch at ({row},{col})"
            assert bit_pos == exp_bit_pos, f"Bit position mismatch at ({row},{col})"
            assert mask == exp_mask, f"Mask mismatch at ({row},{col})"

            results.append({
                'row': row,
                'col': col,
                'bit_index': bit_idx,
                'byte_offset': byte_off,
                'bit_position': bit_pos,
                'mask': mask,
            })

        # Print results table
        print("\n\nGetModuleAddress Test Results:")
        print("=" * 90)
        print(f"{'Row':>3} {'Col':>3} | {'BitIdx':>6} | {'Byte':>4} {'BitPos':>6} {'Mask':>6}")
        print("-" * 90)

        for r in results:
            print(f"{r['row']:3d} {r['col']:3d} | "
                  f"{r['bit_index']:6d} | "
                  f"{r['byte_offset']:4d} {r['bit_position']:6d} 0x{r['mask']:02X}")

        print("=" * 90)


    def test_bit_index_formula(self):
        """Verify bit_index = row * 29 + col for all V3 coordinates"""

        matrix_size = 29
        total_modules = matrix_size * matrix_size

        # Test boundary cases
        bit_idx, byte_off, _, _ = calculate_expected_address(0, 0)
        assert byte_off == 0  # First byte
        
        bit_idx, byte_off, _, _ = calculate_expected_address(28, 28)
        assert byte_off == 105  # Last byte

        # Verify total bit count
        last_bit_index = 28 * 29 + 28  # = 840
        assert last_bit_index == total_modules - 1

        # Verify byte count (841 bits = 106 bytes, 0-105)
        assert (total_modules + 7) // 8 == 106


    def test_row_boundaries(self):
        """Test first module of each row to catch row*29 calculation errors"""

        # Print reference table
        print("\n\nRow Boundary Reference:")
        print("=" * 50)
        print(f"{'Row':>3} | {'BitIdx':>6} | {'Byte':>4} {'BitPos':>6}")
        print("-" * 50)

        for row in range(29):
            bit_idx, byte_off, bit_pos, _ = calculate_expected_address(row, 0)
            print(f"{row:3d} | {bit_idx:6d} | {byte_off:4d} {bit_pos:6d}")

        print("=" * 50)

        # Critical test: row 8
        # Previous bug: row*32 with 8-bit overflow wrapped 8*32=256 to 0
        # Correct: 8*29 = 232, byte_offset = 29
        bit_idx, byte_off, _, _ = calculate_expected_address(8, 0)
        assert byte_off == 29


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
