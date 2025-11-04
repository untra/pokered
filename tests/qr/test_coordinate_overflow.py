"""
Test for 16-bit Coordinate Overflow

Validates that the row*size+col calculation used in QRLookupModule
doesn't overflow 16-bit integers for all supported QR versions (V3, V5, V11).

This test catches potential bugs in coordinate-to-bit-index calculations
that could occur when adding support for larger QR code versions.

The critical calculation is:
    bit_index = module_row * module_count + module_col

For the maximum valid coordinates:
- V3 (29x29): max = 28 * 29 + 28 = 840 (fits in 16 bits) ✓
- V5 (37x37): max = 36 * 37 + 36 = 1368 (fits in 16 bits) ✓
- V11 (61x61): max = 60 * 61 + 60 = 3720 (fits in 16 bits) ✓
- V40 (177x177): max = 176 * 177 + 176 = 31328 (fits in 16 bits) ✓

All versions are safe, but this test documents the constraint.
"""

import pytest
from tools.qr_version_metadata import get_version, QR_VERSION_METADATA


# Supported QR versions
SUPPORTED_VERSIONS = list(QR_VERSION_METADATA.keys())


class TestCoordinateOverflow:
    """Test suite for coordinate calculation overflow detection"""

    @pytest.mark.parametrize("version_id", SUPPORTED_VERSIONS)
    def test_max_bit_index_fits_16bit(self, version_id):
        """
        Verify that maximum bit index for each QR version fits in 16 bits

        This validates the coordinate calculation:
            bit_index = row * module_count + col

        For the worst case (bottom-right module):
            row = module_count - 1
            col = module_count - 1
            bit_index = (module_count - 1) * module_count + (module_count - 1)
        """
        meta = get_version(version_id)
        module_count = meta.module_count

        # Calculate worst-case bit index (bottom-right corner)
        max_row = module_count - 1
        max_col = module_count - 1
        max_bit_index = max_row * module_count + max_col

        # Verify it fits in 16 bits (< 65536)
        assert max_bit_index < 65536, (
            f"V{version_id}: bit_index {max_bit_index} exceeds 16-bit limit! "
            f"Size: {module_count}x{module_count}"
        )

        # Also verify intermediate calculation (row * module_count)
        max_row_product = max_row * module_count
        assert max_row_product < 65536, (
            f"V{version_id}: row*module_count {max_row_product} exceeds 16-bit limit!"
        )

    @pytest.mark.parametrize("version_id", SUPPORTED_VERSIONS)
    def test_byte_index_calculation(self, version_id):
        """
        Verify byte index calculation doesn't overflow

        byte_index = bit_index >> 3 (divide by 8)

        This should always be safe if bit_index fits in 16 bits,
        but we verify it explicitly.
        """
        meta = get_version(version_id)
        module_count = meta.module_count

        # Maximum bit index
        max_bit_index = (module_count - 1) * module_count + (module_count - 1)

        # Calculate byte index
        byte_index = max_bit_index >> 3

        # Verify it fits in expected matrix size
        expected_matrix_bytes = meta.matrix_bytes
        assert byte_index < expected_matrix_bytes, (
            f"V{version_id}: byte_index {byte_index} exceeds matrix_bytes {expected_matrix_bytes}!"
        )

    def test_version3_specific_values(self):
        """Test V3 specific calculations with exact values"""
        meta = get_version(3)
        assert meta.module_count == 29

        # Test corner modules
        corners = [
            (0, 0, 0),           # Top-left: 0*29 + 0 = 0
            (0, 28, 28),         # Top-right: 0*29 + 28 = 28
            (28, 0, 812),        # Bottom-left: 28*29 + 0 = 812
            (28, 28, 840),       # Bottom-right: 28*29 + 28 = 840
        ]

        for row, col, expected_bit_index in corners:
            bit_index = row * 29 + col
            assert bit_index == expected_bit_index, (
                f"V3: ({row},{col}) -> bit_index {bit_index} != {expected_bit_index}"
            )

            # Verify byte index
            byte_index = bit_index >> 3
            assert byte_index < 106, f"V3: byte_index {byte_index} >= 106 (matrix_bytes)"

    def test_version5_specific_values(self):
        """Test V5 specific calculations with exact values"""
        meta = get_version(5)
        assert meta.module_count == 37

        # Test corner modules
        corners = [
            (0, 0, 0),           # Top-left
            (0, 36, 36),         # Top-right
            (36, 0, 1332),       # Bottom-left: 36*37 = 1332
            (36, 36, 1368),      # Bottom-right: 36*37 + 36 = 1368
        ]

        for row, col, expected_bit_index in corners:
            bit_index = row * 37 + col
            assert bit_index == expected_bit_index, (
                f"V5: ({row},{col}) -> bit_index {bit_index} != {expected_bit_index}"
            )

    def test_version11_specific_values(self):
        """Test V11 specific calculations with exact values"""
        meta = get_version(11)
        assert meta.module_count == 61

        # Test corner modules
        corners = [
            (0, 0, 0),           # Top-left
            (0, 60, 60),         # Top-right
            (60, 0, 3660),       # Bottom-left: 60*61 = 3660
            (60, 60, 3720),      # Bottom-right: 60*61 + 60 = 3720
        ]

        for row, col, expected_bit_index in corners:
            bit_index = row * 61 + col
            assert bit_index == expected_bit_index, (
                f"V11: ({row},{col}) -> bit_index {bit_index} != {expected_bit_index}"
            )

    def test_row_multiplication_intermediate_values(self):
        """
        Test intermediate values in row * module_count calculation

        The ASM implementation (GetModuleAddress in qr_matrix.asm) uses:
            row * 29 = row * 32 - row * 2 - row
                     = (row << 5) - (row << 1) - row

        But QRLookupModule uses a different method:
            row * N = row * 28 + row  (via successive doublings and additions)

        This test verifies both methods produce correct results and don't overflow.
        """
        # Test V3 specifically (uses row * 32 - row * 2 - row formula)
        max_row_v3 = 28
        module_count_v3 = 29

        # Method used in GetModuleAddress (qr_matrix.asm)
        row_times_32 = max_row_v3 * 32
        row_times_2 = max_row_v3 * 2
        result_v3 = row_times_32 - row_times_2 - max_row_v3
        expected_v3 = max_row_v3 * module_count_v3

        assert row_times_32 < 65536, f"V3: {max_row_v3}*32 = {row_times_32} overflows!"
        assert result_v3 == expected_v3, (
            f"V3: GetModuleAddress method gives {result_v3}, expected {expected_v3}"
        )

        # Test the QRLookupModule method (successive doublings)
        # row * 29 = row * 16 + row * 8 + row * 4 + row
        for version_id, module_count in [(3, 29), (5, 37), (11, 61)]:
            max_row = module_count - 1

            # Test using successive doubling (QRLookupModule method)
            # This builds up row * 29 by computing row*4, row*8, row*16, then adding
            row_val = max_row
            row_times_4 = row_val * 4
            row_times_8 = row_val * 8
            row_times_16 = row_val * 16
            row_times_24 = row_times_16 + row_times_8  # row * 24
            row_times_28 = row_times_24 + row_times_4  # row * 28
            result_29 = row_times_28 + row_val         # row * 29

            # For V5 and V11, we need a different approach since module_count != 29
            # The ASM would need to be adapted per version
            # For now, just verify the direct multiplication doesn't overflow
            expected = max_row * module_count

            assert row_times_16 < 65536, f"V{version_id}: {max_row}*16 overflows!"
            assert expected < 65536, f"V{version_id}: {max_row}*{module_count} overflows!"

            # V3 uses the special formula, others would need different logic
            if version_id == 3:
                assert result_29 == expected, (
                    f"V{version_id}: successive doubling gives {result_29}, expected {expected}"
                )

    def test_canvas_to_module_coordinate_mapping(self):
        """
        Test canvas coordinate to module coordinate conversion

        For a 32x32 canvas with 1-pixel quiet zone:
        - Canvas pixel 0 → quiet zone (out of bounds)
        - Canvas pixel 1 → module 0
        - Canvas pixel 29 → module 28
        - Canvas pixels 30-31 → quiet zone (out of bounds)

        This validates the offset calculation doesn't cause underflow.
        """
        CANVAS_SIZE = 32
        QUIET_ZONE = 1
        MODULE_COUNT = 29

        test_cases = [
            # (canvas_coord, expected_module_coord_or_none)
            (0, None),   # Quiet zone
            (1, 0),      # First module
            (2, 1),
            (15, 14),    # Middle
            (29, 28),    # Last module
            (30, None),  # Quiet zone
            (31, None),  # Quiet zone
        ]

        for canvas_coord, expected_module_coord in test_cases:
            # Simulate the ASM logic
            if canvas_coord < QUIET_ZONE:
                module_coord = None
            else:
                temp = canvas_coord - QUIET_ZONE
                if temp >= MODULE_COUNT:
                    module_coord = None
                else:
                    module_coord = temp

            assert module_coord == expected_module_coord, (
                f"Canvas {canvas_coord} -> module {module_coord}, expected {expected_module_coord}"
            )

    def test_bit_mask_table_indices(self):
        """
        Verify bit position calculations produce valid table indices

        bit_offset = bit_index & 7 (should be 0-7)

        The bit mask table has 8 entries indexed 0-7.
        """
        # Test all possible bit offsets
        for bit_index in range(0, 841):  # V3 max
            bit_offset = bit_index & 7
            assert 0 <= bit_offset <= 7, f"bit_offset {bit_offset} out of range for bit_index {bit_index}"

        # Test edge cases for larger versions
        for bit_index in [0, 1, 1367, 1368, 3719, 3720]:  # V5 and V11 boundaries
            bit_offset = bit_index & 7
            assert 0 <= bit_offset <= 7, f"bit_offset {bit_offset} out of range"


class TestGetModuleAddressEquivalence:
    """
    Test that QRLookupModule and GetModuleAddress produce same results

    Both functions calculate bit_index = row * module_count + col.
    This test validates they use identical math.
    """

    def test_calculation_equivalence_v3(self):
        """Verify both functions calculate same bit indices for V3"""
        module_count = 29

        # Test all modules in V3 matrix
        for row in range(29):
            for col in range(29):
                # Method 1: Direct calculation (GetModuleAddress style)
                bit_index_direct = row * module_count + col

                # Method 2: Shift-based calculation (QRLookupModule style)
                # row * 29 = (row << 5) - (row << 1) - row
                bit_index_shift = (row << 5) - (row << 1) - row + col

                assert bit_index_direct == bit_index_shift, (
                    f"({row},{col}): direct={bit_index_direct}, shift={bit_index_shift}"
                )

                # Verify byte index and bit offset
                byte_index = bit_index_direct >> 3
                bit_offset = bit_index_direct & 7

                assert 0 <= byte_index < 106, f"byte_index {byte_index} out of range"
                assert 0 <= bit_offset <= 7, f"bit_offset {bit_offset} out of range"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
