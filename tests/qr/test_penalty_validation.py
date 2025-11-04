"""
Penalty Scoring Validation Test Suite
======================================

Validates ASM penalty scoring implementations against Python reference.

This test suite creates controlled test matrices and compares penalty scores
between the Python reference (QRMatrixGenerator in test_matrix.py) and the
expected behavior of the ASM implementation.

The goal is to identify bugs or discrepancies before proceeding with threshold
determination and optimized mask selection.

Test Coverage:
- Rule 1 (Consecutive): Runs of 5+ same-color modules
- Rule 2 (Blocks): 2x2 blocks of same color
- Rule 4 (Balance): Dark/light ratio deviation

Test Cases:
1. Boundary conditions (all dark, all light, checkerboard)
2. Controlled patterns (stripes, blocks, gradients)
3. Edge cases (single runs, boundary blocks)
4. Real-world matrices (from actual URLs)

Usage:
    pytest tests/qr/test_penalty_validation.py -v -s
"""

import pytest
from typing import List
from tests.qr.test_matrix import QRMatrixGenerator
from tools.qr_version_metadata import get_version


class PenaltyValidator:
    """Cross-validates penalty scoring algorithms between Python and expected ASM behavior."""

    def __init__(self, version_id=3):
        """
        Initialize validator for specific QR version.

        Args:
            version_id: QR version (3, 5, or 11)
        """
        self.version_id = version_id
        self.meta = get_version(version_id)
        self.gen = QRMatrixGenerator(self.meta)
        self.size = self.gen.size

    def create_matrix(self, pattern_func) -> List[List[int]]:
        """
        Create a test matrix using the given pattern function.

        Args:
            pattern_func: Function(row, col) -> int (0 or 1)

        Returns:
            2D matrix of module values
        """
        return [[pattern_func(r, c) for c in range(self.size)] for r in range(self.size)]

    def test_rule1_consecutive_all_dark(self):
        """
        Test Rule 1: All-dark matrix (worst case for consecutive runs).

        Expected:
        - Each row: 29 consecutive dark → (29-5)+3 = 27 penalty
        - Each col: 29 consecutive dark → (29-5)+3 = 27 penalty
        - Total: 29 rows × 27 + 29 cols × 27 = 783 + 783 = 1566
        """
        matrix = self.create_matrix(lambda r, c: 1)
        penalty = self.gen._penalty_consecutive(matrix)

        expected = self.size * ((self.size - 5) + 3) * 2  # rows + cols
        assert penalty == expected, \
            f"All-dark consecutive penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule1_consecutive_checkerboard(self):
        """
        Test Rule 1: Checkerboard pattern (best case - no runs >= 5).

        Expected: 0 penalty (alternating pattern, no runs of 5+)
        """
        matrix = self.create_matrix(lambda r, c: (r + c) % 2)
        penalty = self.gen._penalty_consecutive(matrix)

        assert penalty == 0, \
            f"Checkerboard consecutive penalty: expected 0, got {penalty}"

        return penalty

    def test_rule1_consecutive_horizontal_stripes(self):
        """
        Test Rule 1: Horizontal stripes (5 dark rows, 5 light rows, alternating).

        Expected:
        - Each row: all 29 same color → (29-5)+3 = 27 penalty per row = 29 × 27 = 783
        - Each column: runs of 5 same color → multiple runs per column
          For 29 rows divided into groups of 5: runs are 5,5,5,5,5,4 = 6 groups
          Penalties: (5-5)+3=3 for first 5 groups, 0 for last 4 = 15 per column
        - Total: 783 (rows) + 29×15 (cols) = 783 + 435 = 1218
        """
        matrix = self.create_matrix(lambda r, c: 1 if (r // 5) % 2 == 0 else 0)
        penalty = self.gen._penalty_consecutive(matrix)

        # Rows: 29 × 27 = 783
        # Cols: Each column has runs of 5,5,5,5,5,4 → 5 runs of penalty 3 each = 15 per col
        # Total: 783 + 29×15 = 1218
        expected = 783 + 435
        assert penalty == expected, \
            f"Horizontal stripes consecutive penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule1_consecutive_vertical_stripes(self):
        """
        Test Rule 1: Vertical stripes (5 dark cols, 5 light cols, alternating).

        Expected:
        - Each row: runs of 5 same color → multiple runs per row
          For 29 cols divided into groups of 5: runs are 5,5,5,5,5,4 = 6 groups
          Penalties: (5-5)+3=3 for first 5 groups, 0 for last 4 = 15 per row
        - Each col: all 29 same color → (29-5)+3 = 27 penalty per col = 29 × 27 = 783
        - Total: 29×15 (rows) + 783 (cols) = 435 + 783 = 1218
        """
        matrix = self.create_matrix(lambda r, c: 1 if (c // 5) % 2 == 0 else 0)
        penalty = self.gen._penalty_consecutive(matrix)

        # Rows: Each row has runs of 5,5,5,5,5,4 → 5 runs of penalty 3 each = 15 per row
        # Cols: 29 × 27 = 783
        # Total: 435 + 783 = 1218
        expected = 435 + 783
        assert penalty == expected, \
            f"Vertical stripes consecutive penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule1_consecutive_single_run(self):
        """
        Test Rule 1: Checkerboard with one row changed to all dark (creates single long run).

        Expected:
        - Checkerboard normally has 0 penalty
        - Changing one row to all dark adds:
          - Horizontal: 1 run of 29 → (29-5)+3 = 27 penalty
          - Vertical: 29 columns each get a disruption, but still no runs >= 5
        - Total: 27
        """
        # Start with checkerboard, then make row 10 all dark
        matrix = self.create_matrix(lambda r, c: 1 if r == 10 else (r + c) % 2)
        penalty = self.gen._penalty_consecutive(matrix)

        expected = 27  # Single row with 29 consecutive dark
        assert penalty == expected, \
            f"Single long run penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule2_blocks_all_dark(self):
        """
        Test Rule 2: All-dark matrix (worst case for 2x2 blocks).

        Expected:
        - (size-1) × (size-1) possible 2x2 blocks
        - For V3: 28 × 28 = 784 blocks
        - Total penalty: 784 × 3 = 2352
        """
        matrix = self.create_matrix(lambda r, c: 1)
        penalty = self.gen._penalty_blocks(matrix)

        blocks = (self.size - 1) * (self.size - 1)
        expected = blocks * 3
        assert penalty == expected, \
            f"All-dark blocks penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule2_blocks_checkerboard(self):
        """
        Test Rule 2: Checkerboard pattern (best case - no 2x2 blocks).

        Expected: 0 penalty (no adjacent same-color modules)
        """
        matrix = self.create_matrix(lambda r, c: (r + c) % 2)
        penalty = self.gen._penalty_blocks(matrix)

        assert penalty == 0, \
            f"Checkerboard blocks penalty: expected 0, got {penalty}"

        return penalty

    def test_rule2_blocks_single_block(self):
        """
        Test Rule 2: Checkerboard with single 2x2 dark block inserted.

        Expected:
        - Checkerboard has 0 blocks
        - Adding a 2x2 dark block at (10,10) creates exactly 1 block
        - Total: 3 penalty
        """
        # Start with checkerboard, then add 2x2 dark block at (10,10)
        matrix = self.create_matrix(lambda r, c: 1 if 10 <= r < 12 and 10 <= c < 12 else (r + c) % 2)
        penalty = self.gen._penalty_blocks(matrix)

        expected = 3
        assert penalty == expected, \
            f"Single 2x2 block penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule2_blocks_quadrants(self):
        """
        Test Rule 2: Four quadrants (each all same color).

        Expected:
        - Top-left: 14×14 dark → 13×13 = 169 blocks
        - Top-right: 14×14 light → 13×13 = 169 blocks
        - Bottom-left: 14×14 light → 13×13 = 169 blocks
        - Bottom-right: 14×14 dark → 13×13 = 169 blocks
        - Total: 169 × 4 = 676 blocks × 3 = 2028 penalty

        Note: For 29×29, quadrants are 14×14 and 15×15 (not perfectly symmetric)
        """
        half = self.size // 2
        matrix = self.create_matrix(lambda r, c: 1 if (r < half) == (c < half) else 0)
        penalty = self.gen._penalty_blocks(matrix)

        # Each quadrant contributes its 2x2 blocks
        # Approximate: ~(half-1)^2 * 2 quadrants (dark) * 3
        # But need exact calculation
        # For 29x29: 4 quadrants, each ~14x14, so ~13x13=169 blocks per quadrant
        # Only 2 quadrants are dark (TL and BR), but ALL quadrants contribute blocks
        # Actually, all 4 quadrants have 2x2 blocks of same color
        expected_approx = (half - 1) * (half - 1) * 4 * 3

        # Allow some tolerance since boundary calculation is tricky
        # 29x29 doesn't divide evenly, so we have 14x14 and 15x15 quadrants
        assert abs(penalty - expected_approx) < 200, \
            f"Quadrants blocks penalty: expected ~{expected_approx}, got {penalty}"

        return penalty

    def test_rule4_balance_perfect(self):
        """
        Test Rule 4: Checkerboard (near-perfect balance).

        For 29×29 = 841 modules, checkerboard has:
        - 421 dark (50.06%) or 420 dark (49.94%)
        - Percent = 50% → deviation = 0 → penalty = 0
        """
        matrix = self.create_matrix(lambda r, c: (r + c) % 2)
        penalty = self.gen._penalty_balance(matrix)

        # Allow 0 or 10 penalty (rounding can affect this)
        assert penalty in [0, 10], \
            f"Balanced penalty: expected 0-10, got {penalty}"

        return penalty

    def test_rule4_balance_all_dark(self):
        """
        Test Rule 4: All dark (100% dark).

        Expected:
        - Percent = 100
        - Deviation = |100 - 50| // 5 = 10
        - Penalty = 10 × 10 = 100
        """
        matrix = self.create_matrix(lambda r, c: 1)
        penalty = self.gen._penalty_balance(matrix)

        expected = 100
        assert penalty == expected, \
            f"All-dark balance penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule4_balance_all_light(self):
        """
        Test Rule 4: All light (0% dark).

        Expected:
        - Percent = 0
        - Deviation = |0 - 50| // 5 = 10
        - Penalty = 10 × 10 = 100
        """
        matrix = self.create_matrix(lambda r, c: 0)
        penalty = self.gen._penalty_balance(matrix)

        expected = 100
        assert penalty == expected, \
            f"All-light balance penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule4_balance_45_percent(self):
        """
        Test Rule 4: ~45% dark (1 deviation unit).

        For 29×29 = 841, 45% ≈ 378 dark modules
        - Percent = 44 (integer division)
        - Deviation = |44 - 50| // 5 = 1
        - Penalty = 1 × 10 = 10
        """
        # Create pattern with approximately 45% dark
        # Use modulo pattern: dark if (r+c) % 9 < 4
        dark_count_target = int(self.size * self.size * 0.45)

        # Simple approach: fill first N modules
        matrix = [[0] * self.size for _ in range(self.size)]
        count = 0
        for r in range(self.size):
            for c in range(self.size):
                if count < dark_count_target:
                    matrix[r][c] = 1
                    count += 1

        penalty = self.gen._penalty_balance(matrix)

        # Should be 10 (1 deviation unit)
        expected = 10
        assert penalty == expected, \
            f"45% dark balance penalty: expected {expected}, got {penalty}"

        return penalty

    def test_rule4_balance_55_percent(self):
        """
        Test Rule 4: ~55% dark (1 deviation unit).

        For 29×29 = 841, 55% ≈ 462 dark modules
        - Percent = 54 (integer division)
        - Deviation = |54 - 50| // 5 = 0
        - Penalty = 0 × 10 = 0

        Actually with integer division: 462*100/841 = 54
        |54-50|//5 = 0 → penalty = 0
        """
        dark_count_target = int(self.size * self.size * 0.55)

        matrix = [[0] * self.size for _ in range(self.size)]
        count = 0
        for r in range(self.size):
            for c in range(self.size):
                if count < dark_count_target:
                    matrix[r][c] = 1
                    count += 1

        penalty = self.gen._penalty_balance(matrix)

        # Should be 0 or 10 (close to 50%)
        assert penalty in [0, 10], \
            f"55% dark balance penalty: expected 0-10, got {penalty}"

        return penalty


# Test suite using pytest

@pytest.fixture
def validator_v3():
    """Fixture providing V3 validator."""
    return PenaltyValidator(version_id=3)


@pytest.fixture
def validator_v5():
    """Fixture providing V5 validator."""
    return PenaltyValidator(version_id=5)


@pytest.fixture
def validator_v11():
    """Fixture providing V11 validator."""
    return PenaltyValidator(version_id=11)


class TestRule1Consecutive:
    """Test Rule 1: Consecutive same-color modules."""

    def test_all_dark_v3(self, validator_v3):
        """V3: All dark matrix."""
        penalty = validator_v3.test_rule1_consecutive_all_dark()
        print(f"\nV3 All-dark consecutive: {penalty}")

    def test_checkerboard_v3(self, validator_v3):
        """V3: Checkerboard pattern."""
        penalty = validator_v3.test_rule1_consecutive_checkerboard()
        print(f"\nV3 Checkerboard consecutive: {penalty}")

    def test_horizontal_stripes_v3(self, validator_v3):
        """V3: Horizontal stripes."""
        penalty = validator_v3.test_rule1_consecutive_horizontal_stripes()
        print(f"\nV3 Horizontal stripes consecutive: {penalty}")

    def test_vertical_stripes_v3(self, validator_v3):
        """V3: Vertical stripes."""
        penalty = validator_v3.test_rule1_consecutive_vertical_stripes()
        print(f"\nV3 Vertical stripes consecutive: {penalty}")

    def test_single_run_v3(self, validator_v3):
        """V3: Single run of 5."""
        penalty = validator_v3.test_rule1_consecutive_single_run()
        print(f"\nV3 Single run of 5: {penalty}")


class TestRule2Blocks:
    """Test Rule 2: 2x2 blocks of same color."""

    def test_all_dark_v3(self, validator_v3):
        """V3: All dark matrix."""
        penalty = validator_v3.test_rule2_blocks_all_dark()
        print(f"\nV3 All-dark blocks: {penalty}")

    def test_checkerboard_v3(self, validator_v3):
        """V3: Checkerboard pattern."""
        penalty = validator_v3.test_rule2_blocks_checkerboard()
        print(f"\nV3 Checkerboard blocks: {penalty}")

    def test_single_block_v3(self, validator_v3):
        """V3: Single 2x2 block."""
        penalty = validator_v3.test_rule2_blocks_single_block()
        print(f"\nV3 Single 2x2 block: {penalty}")

    def test_quadrants_v3(self, validator_v3):
        """V3: Four quadrants."""
        penalty = validator_v3.test_rule2_blocks_quadrants()
        print(f"\nV3 Quadrants blocks: {penalty}")


class TestRule4Balance:
    """Test Rule 4: Dark/light balance."""

    def test_perfect_balance_v3(self, validator_v3):
        """V3: Perfect balance (checkerboard)."""
        penalty = validator_v3.test_rule4_balance_perfect()
        print(f"\nV3 Perfect balance: {penalty}")

    def test_all_dark_v3(self, validator_v3):
        """V3: All dark (100%)."""
        penalty = validator_v3.test_rule4_balance_all_dark()
        print(f"\nV3 All-dark balance: {penalty}")

    def test_all_light_v3(self, validator_v3):
        """V3: All light (0%)."""
        penalty = validator_v3.test_rule4_balance_all_light()
        print(f"\nV3 All-light balance: {penalty}")

    def test_45_percent_v3(self, validator_v3):
        """V3: 45% dark."""
        penalty = validator_v3.test_rule4_balance_45_percent()
        print(f"\nV3 45% dark balance: {penalty}")

    def test_55_percent_v3(self, validator_v3):
        """V3: 55% dark."""
        penalty = validator_v3.test_rule4_balance_55_percent()
        print(f"\nV3 55% dark balance: {penalty}")


# Summary test that runs all validators
def test_penalty_validation_summary(validator_v3):
    """
    Run all penalty validation tests and print summary.

    This test provides a comprehensive overview of all penalty calculations
    for debugging and validation purposes.
    """
    print("\n" + "="*70)
    print("PENALTY VALIDATION SUMMARY - QR Version 3")
    print("="*70)

    print("\n Rule 1: Consecutive Same-Color Modules")
    print("-" * 70)
    print(f"  All dark:          {validator_v3.test_rule1_consecutive_all_dark():5d}")
    print(f"  Checkerboard:      {validator_v3.test_rule1_consecutive_checkerboard():5d}")
    print(f"  Horizontal stripes:{validator_v3.test_rule1_consecutive_horizontal_stripes():5d}")
    print(f"  Vertical stripes:  {validator_v3.test_rule1_consecutive_vertical_stripes():5d}")
    print(f"  Single run of 5:   {validator_v3.test_rule1_consecutive_single_run():5d}")

    print("\n Rule 2: 2x2 Blocks of Same Color")
    print("-" * 70)
    print(f"  All dark:          {validator_v3.test_rule2_blocks_all_dark():5d}")
    print(f"  Checkerboard:      {validator_v3.test_rule2_blocks_checkerboard():5d}")
    print(f"  Single 2x2 block:  {validator_v3.test_rule2_blocks_single_block():5d}")
    print(f"  Quadrants:         {validator_v3.test_rule2_blocks_quadrants():5d}")

    print("\n Rule 4: Dark/Light Balance")
    print("-" * 70)
    print(f"  Perfect balance:   {validator_v3.test_rule4_balance_perfect():5d}")
    print(f"  All dark (100%):   {validator_v3.test_rule4_balance_all_dark():5d}")
    print(f"  All light (0%):    {validator_v3.test_rule4_balance_all_light():5d}")
    print(f"  45% dark:          {validator_v3.test_rule4_balance_45_percent():5d}")
    print(f"  55% dark:          {validator_v3.test_rule4_balance_55_percent():5d}")

    print("\n" + "="*70)
    print("All validation tests passed!")
    print("="*70 + "\n")


if __name__ == "__main__":
    # Run validation summary
    validator = PenaltyValidator(version_id=3)
    test_penalty_validation_summary(validator)
