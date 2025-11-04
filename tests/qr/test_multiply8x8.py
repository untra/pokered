"""
Unit tests for Multiply8x8 helper function

This module provides Python reference implementation and test cases for the
8-bit × 8-bit → 16-bit multiplication helper used in QR matrix generation.

The Multiply8x8 function is a critical utility needed for:
- GetModuleAddress: Calculate bit_index = row × module_count + col
- PenaltyBalance: Calculate total_modules = module_count × module_count

Function signature:
    Input:  d (multiplicand), e (multiplier)
    Output: hl (16-bit product)
    Destroys: a, bc
"""

import pytest


def multiply_8x8_reference(d: int, e: int) -> int:
    """
    Python reference implementation of Multiply8x8

    Computes d × e using shift-and-add algorithm (similar to ASM implementation)

    Args:
        d: First operand (0-255)
        e: Second operand (0-255)

    Returns:
        16-bit product (0-65025)

    Raises:
        ValueError: If inputs are out of range
    """
    if not (0 <= d <= 255):
        raise ValueError(f"d must be 0-255, got {d}")
    if not (0 <= e <= 255):
        raise ValueError(f"e must be 0-255, got {e}")

    # Simple multiplication for reference
    result = d * e

    # Ensure result fits in 16 bits
    assert result <= 65535, f"Product overflow: {d} × {e} = {result}"

    return result


class TestMultiply8x8Reference:
    """Test the Python reference implementation"""

    def test_zero_cases(self):
        """Test multiplication by zero"""
        assert multiply_8x8_reference(0, 0) == 0
        assert multiply_8x8_reference(0, 255) == 0
        assert multiply_8x8_reference(255, 0) == 0
        assert multiply_8x8_reference(100, 0) == 0
        assert multiply_8x8_reference(0, 100) == 0

    def test_identity_cases(self):
        """Test multiplication by 1"""
        assert multiply_8x8_reference(1, 1) == 1
        assert multiply_8x8_reference(1, 255) == 255
        assert multiply_8x8_reference(255, 1) == 255
        assert multiply_8x8_reference(42, 1) == 42
        assert multiply_8x8_reference(1, 42) == 42

    def test_small_values(self):
        """Test multiplication of small numbers"""
        assert multiply_8x8_reference(2, 3) == 6
        assert multiply_8x8_reference(5, 7) == 35
        assert multiply_8x8_reference(10, 10) == 100
        assert multiply_8x8_reference(12, 8) == 96
        assert multiply_8x8_reference(15, 15) == 225

    def test_qr_version_specific_values(self):
        """Test with actual QR version module counts"""
        # V3: 29 × 29 = 841 (total modules)
        assert multiply_8x8_reference(29, 29) == 841

        # V5: 37 × 37 = 1369 (total modules)
        assert multiply_8x8_reference(37, 37) == 1369

        # V11: 61 × 61 = 3721 (total modules)
        assert multiply_8x8_reference(61, 61) == 3721

        # Row × module_count for last row
        # V3: 28 × 29 = 812 (bit index for row 28, col 0)
        assert multiply_8x8_reference(28, 29) == 812

        # V5: 36 × 37 = 1332 (bit index for row 36, col 0)
        assert multiply_8x8_reference(36, 37) == 1332

        # V11: 60 × 61 = 3660 (bit index for row 60, col 0)
        assert multiply_8x8_reference(60, 61) == 3660

    def test_maximum_product(self):
        """Test maximum possible product (255 × 255 = 65025)"""
        assert multiply_8x8_reference(255, 255) == 65025

    def test_powers_of_two(self):
        """Test multiplication by powers of 2 (shift-equivalent cases)"""
        assert multiply_8x8_reference(16, 2) == 32
        assert multiply_8x8_reference(32, 4) == 128
        assert multiply_8x8_reference(64, 8) == 512
        assert multiply_8x8_reference(128, 2) == 256
        assert multiply_8x8_reference(1, 128) == 128

    def test_commutative_property(self):
        """Test that d × e = e × d (commutative)"""
        test_cases = [
            (5, 7),
            (12, 15),
            (29, 37),
            (61, 100),
            (200, 250),
        ]
        for d, e in test_cases:
            assert multiply_8x8_reference(d, e) == multiply_8x8_reference(e, d)

    def test_edge_cases(self):
        """Test boundary values"""
        # Maximum inputs
        assert multiply_8x8_reference(255, 255) == 65025

        # One input maximum, other small
        assert multiply_8x8_reference(255, 1) == 255
        assert multiply_8x8_reference(255, 2) == 510
        assert multiply_8x8_reference(255, 128) == 32640

        # Mid-range values
        assert multiply_8x8_reference(128, 128) == 16384
        assert multiply_8x8_reference(200, 200) == 40000

    def test_invalid_inputs(self):
        """Test that invalid inputs raise ValueError"""
        with pytest.raises(ValueError):
            multiply_8x8_reference(-1, 10)

        with pytest.raises(ValueError):
            multiply_8x8_reference(10, -1)

        with pytest.raises(ValueError):
            multiply_8x8_reference(256, 10)

        with pytest.raises(ValueError):
            multiply_8x8_reference(10, 256)


class TestMultiply8x8Algorithm:
    """Test shift-and-add algorithm (mirrors ASM implementation)"""

    def multiply_shift_and_add(self, d: int, e: int) -> int:
        """
        Shift-and-add algorithm (mirrors ASM implementation)

        This is how the Z80 ASM version will work:
        1. Initialize result (hl) = 0
        2. For each bit in e (multiplier):
           - If bit is 1, add d to result
           - Shift d left (multiply d by 2)
        3. Return result

        Example: 5 × 3 = 15
        e = 3 = 0b00000011
        Bit 0 = 1: result += 5 (= 5), d = 10
        Bit 1 = 1: result += 10 (= 15), d = 20
        Bits 2-7 = 0: skip
        Final: 15
        """
        result = 0
        multiplicand = d

        for bit in range(8):
            if e & (1 << bit):
                result += multiplicand
            multiplicand <<= 1

        return result & 0xFFFF  # Ensure 16-bit result

    def test_shift_and_add_matches_reference(self):
        """Verify shift-and-add algorithm produces correct results"""
        test_cases = [
            (0, 0),
            (1, 1),
            (5, 3),
            (29, 29),
            (37, 37),
            (61, 61),
            (100, 200),
            (255, 255),
        ]

        for d, e in test_cases:
            expected = multiply_8x8_reference(d, e)
            actual = self.multiply_shift_and_add(d, e)
            assert actual == expected, f"Shift-and-add failed: {d} × {e} = {actual}, expected {expected}"

    def test_shift_and_add_all_bit_patterns(self):
        """Test with various bit patterns in multiplier"""
        # All bits set
        assert self.multiply_shift_and_add(1, 0xFF) == 255

        # Single bit set (powers of 2)
        assert self.multiply_shift_and_add(10, 0b00000001) == 10   # 10 × 1
        assert self.multiply_shift_and_add(10, 0b00000010) == 20   # 10 × 2
        assert self.multiply_shift_and_add(10, 0b00000100) == 40   # 10 × 4
        assert self.multiply_shift_and_add(10, 0b00001000) == 80   # 10 × 8
        assert self.multiply_shift_and_add(10, 0b00010000) == 160  # 10 × 16

        # Alternating bits
        assert self.multiply_shift_and_add(3, 0b01010101) == 3 * 85  # = 255
        assert self.multiply_shift_and_add(3, 0b10101010) == 3 * 170  # = 510


class TestMultiply8x8UseCases:
    """Test actual use cases from QR code generation"""

    def test_get_module_address_calculations(self):
        """Test calculations needed for GetModuleAddress"""
        # GetModuleAddress calculates: bit_index = row × module_count + col
        # We test the row × module_count part

        # V3 test cases
        module_count_v3 = 29
        test_rows = [0, 1, 10, 20, 28]
        expected = [0, 29, 290, 580, 812]

        for row, exp in zip(test_rows, expected):
            assert multiply_8x8_reference(row, module_count_v3) == exp

        # V5 test cases
        module_count_v5 = 37
        assert multiply_8x8_reference(0, module_count_v5) == 0
        assert multiply_8x8_reference(18, module_count_v5) == 666
        assert multiply_8x8_reference(36, module_count_v5) == 1332

        # V11 test cases
        module_count_v11 = 61
        assert multiply_8x8_reference(0, module_count_v11) == 0
        assert multiply_8x8_reference(30, module_count_v11) == 1830
        assert multiply_8x8_reference(60, module_count_v11) == 3660

    def test_penalty_balance_calculations(self):
        """Test calculations needed for PenaltyBalance"""
        # PenaltyBalance calculates: total_modules = module_count × module_count
        # Then threshold = total_modules / 2

        # V3: 29 × 29 = 841, threshold = 420
        total_v3 = multiply_8x8_reference(29, 29)
        assert total_v3 == 841
        assert total_v3 // 2 == 420

        # V5: 37 × 37 = 1369, threshold = 684
        total_v5 = multiply_8x8_reference(37, 37)
        assert total_v5 == 1369
        assert total_v5 // 2 == 684

        # V11: 61 × 61 = 3721, threshold = 1860
        total_v11 = multiply_8x8_reference(61, 61)
        assert total_v11 == 3721
        assert total_v11 // 2 == 1860

    def test_no_overflow_for_qr_use_cases(self):
        """Ensure QR code use cases never overflow 16 bits"""
        # Maximum possible value in QR code generation:
        # V11: 60 × 61 + 60 = 3660 + 60 = 3720 (well under 65535)

        max_bit_index_v11 = multiply_8x8_reference(60, 61) + 60
        assert max_bit_index_v11 == 3720
        assert max_bit_index_v11 < 65536

        # Maximum total modules: V11 = 61 × 61 = 3721
        max_total_modules = multiply_8x8_reference(61, 61)
        assert max_total_modules == 3721
        assert max_total_modules < 65536


class TestMultiply8x8ComparisonTable:
    """Generate comparison table for manual ASM verification"""

    def test_generate_test_vectors(self):
        """Generate test vectors for manual ASM testing"""
        # These values can be used to manually test the ASM implementation
        test_vectors = [
            (0, 0, 0),
            (1, 1, 1),
            (10, 10, 100),
            (29, 29, 841),
            (37, 37, 1369),
            (61, 61, 3721),
            (255, 1, 255),
            (255, 2, 510),
            (128, 128, 16384),
            (200, 200, 40000),
            (255, 255, 65025),
        ]

        print("\n\n=== Multiply8x8 Test Vectors ===")
        print("d    e    hl (product)")
        print("-" * 30)

        for d, e, expected in test_vectors:
            result = multiply_8x8_reference(d, e)
            assert result == expected
            print(f"${d:02X} × ${e:02X} = ${result:04X} ({result})")

        print("=" * 30 + "\n")


if __name__ == "__main__":
    # Run tests with verbose output
    pytest.main([__file__, "-v", "-s"])
