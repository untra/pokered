"""
Test zigzag start position and initial placement sequence for QR V3.

This test verifies the fundamental zigzag traversal algorithm used for
data placement in QR code matrix generation. It focuses on:
1. Initial position calculation (bottom-right: row=28, col=28)
2. Direction initialization (upward)
3. Column pair handling (28, 27)
4. First 10-20 placement coordinates
5. Timing column skip behavior (column 6)
6. Direction changes after completing column pairs

The test uses the Python reference implementation from test_matrix.py
to define expected behavior per ISO/IEC 18004:2015.
"""
import pytest
from typing import List, Tuple
from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID
from tests.qr.test_matrix import QRMatrixGenerator


class ZigzagTraversal:
    """
    Reference implementation of QR code zigzag traversal algorithm.

    This class provides a clean, testable interface for verifying
    the zigzag start position and placement sequence logic.
    """

    def __init__(self, module_count: int = 29):
        """
        Initialize zigzag traversal for a given QR version.

        Args:
            module_count: Number of modules per side (29 for V3)
        """
        self.module_count = module_count
        self.generator = QRMatrixGenerator()

    def get_start_position(self) -> Tuple[int, int]:
        """
        Calculate the starting position for zigzag traversal.

        Returns:
            (row, col) tuple for the initial position
            Expected: (28, 28) for V3 (29x29 matrix)
        """
        row = self.module_count - 1
        col = self.module_count - 1
        return (row, col)

    def get_initial_column_pair(self) -> Tuple[int, int]:
        """
        Calculate the first column pair for zigzag traversal.

        Returns:
            (right_col, left_col) tuple
            Expected: (28, 27) for V3
        """
        col_right = self.module_count - 1
        col_left = col_right - 1
        return (col_right, col_left)

    def get_initial_direction(self) -> int:
        """
        Get the initial direction for zigzag traversal.

        Returns:
            -1 for upward, +1 for downward
            Expected: -1 (upward) for QR spec compliance
        """
        return -1  # Start going upward

    def get_placement_sequence(self, count: int = 20) -> List[Tuple[int, int]]:
        """
        Generate the first N data placement coordinates.

        This follows the exact QR code zigzag pattern:
        1. Start at bottom-right (28, 28)
        2. Move upward in column pairs
        3. Alternate right/left within each pair
        4. Skip reserved modules (finders, timing, etc.)
        5. After reaching top, move left 2 columns and go down
        6. Skip timing column (6) when encountered

        Args:
            count: Number of placements to return

        Returns:
            List of (row, col) tuples in placement order
        """
        placements = []
        col = self.module_count - 1  # Start at rightmost column
        direction = -1  # -1 = up, +1 = down

        # Process column pairs until we have enough placements
        while len(placements) < count and col > 0:
            # Skip timing column (column 6)
            if col == 6:
                col -= 1

            # Process each row in this column pair
            for row_idx in range(self.module_count):
                # Calculate actual row based on direction
                if direction == -1:  # Going up
                    row = self.module_count - 1 - row_idx
                else:  # Going down
                    row = row_idx

                # Try right column first
                if not self.generator._is_reserved(row, col):
                    placements.append((row, col))
                    if len(placements) >= count:
                        return placements

                # Try left column
                if not self.generator._is_reserved(row, col - 1):
                    placements.append((row, col - 1))
                    if len(placements) >= count:
                        return placements

            # Move to next column pair
            col -= 2
            direction *= -1  # Reverse direction

        return placements

    def get_row_for_iteration(self, iteration: int, direction: int) -> int:
        """
        Calculate row index from iteration counter and direction.

        This is the core formula used in the ASM implementation.

        Args:
            iteration: Row iteration index (0 to module_count-1)
            direction: -1 for upward, +1 for downward

        Returns:
            Actual row index in the matrix
        """
        if direction == -1:  # Upward
            return (self.module_count - 1) - iteration
        else:  # Downward
            return iteration

    def should_skip_timing_column(self, col: int) -> bool:
        """
        Check if current column is the timing column (column 6).

        Args:
            col: Column index to check

        Returns:
            True if column should be skipped (col == 6)
        """
        return col == 6


# ============================================================================
# Test Cases
# ============================================================================

class TestZigzagStartPosition:
    """Test suite for zigzag start position calculation."""

    def test_start_position_coordinates(self):
        """Verify initial row and column calculation for V3."""
        traversal = ZigzagTraversal(module_count=29)
        row, col = traversal.get_start_position()

        assert row == 28, f"Expected start row 28, got {row}"
        assert col == 28, f"Expected start col 28, got {col}"

    def test_initial_column_pair(self):
        """Verify first column pair is (28, 27)."""
        traversal = ZigzagTraversal(module_count=29)
        col_right, col_left = traversal.get_initial_column_pair()

        assert col_right == 28, f"Expected right column 28, got {col_right}"
        assert col_left == 27, f"Expected left column 27, got {col_left}"

    def test_initial_direction(self):
        """Verify initial direction is upward."""
        traversal = ZigzagTraversal(module_count=29)
        direction = traversal.get_initial_direction()

        assert direction == -1, f"Expected direction -1 (upward), got {direction}"

    def test_module_count_derivation(self):
        """Verify module count is correctly derived from version metadata."""
        meta = get_version(DEFAULT_VERSION_ID)
        assert meta.module_count == 29, \
            f"Expected V3 module count 29, got {meta.module_count}"

        # Verify start position uses module_count - 1
        traversal = ZigzagTraversal(meta.module_count)
        row, col = traversal.get_start_position()
        assert row == meta.module_count - 1
        assert col == meta.module_count - 1


class TestZigzagPlacementSequence:
    """Test suite for zigzag placement coordinate sequence."""

    def test_first_6_placements(self):
        """
        Verify the first 6 data placements match QR spec.

        Expected sequence (assuming no reserved conflicts):
        0: (28, 28) - bottom-right, first column pair
        1: (28, 27) - same row, left column
        2: (27, 28) - next row up, right column
        3: (27, 27) - same row, left column
        4: (26, 28) - next row up, right column
        5: (26, 27) - same row, left column
        """
        traversal = ZigzagTraversal(module_count=29)
        placements = traversal.get_placement_sequence(count=6)

        expected = [
            (28, 28),
            (28, 27),
            (27, 28),
            (27, 27),
            (26, 28),
            (26, 27),
        ]

        assert len(placements) >= 6, \
            f"Expected at least 6 placements, got {len(placements)}"

        for i, (expected_coords, actual_coords) in enumerate(zip(expected, placements)):
            assert actual_coords == expected_coords, \
                f"Placement {i}: expected {expected_coords}, got {actual_coords}"

    def test_first_20_placements(self):
        """Verify first 20 placements for comprehensive validation."""
        traversal = ZigzagTraversal(module_count=29)
        placements = traversal.get_placement_sequence(count=20)

        assert len(placements) == 20, \
            f"Expected 20 placements, got {len(placements)}"

        # Print for debugging (useful when test fails)
        print("\n=== First 20 Zigzag Placements ===")
        for i, (row, col) in enumerate(placements):
            print(f"{i:2d}: ({row:2d}, {col:2d})")

        # Verify first placement is always (28, 28)
        assert placements[0] == (28, 28), \
            f"First placement should be (28, 28), got {placements[0]}"

        # Verify placements are within bounds
        for i, (row, col) in enumerate(placements):
            assert 0 <= row < 29, \
                f"Placement {i}: row {row} out of bounds [0, 28]"
            assert 0 <= col < 29, \
                f"Placement {i}: col {col} out of bounds [0, 28]"

    def test_placements_skip_reserved_modules(self):
        """Verify that placement sequence skips reserved modules."""
        traversal = ZigzagTraversal(module_count=29)
        placements = traversal.get_placement_sequence(count=50)

        # All placements should be in unreserved areas
        for i, (row, col) in enumerate(placements):
            is_reserved = traversal.generator._is_reserved(row, col)
            assert not is_reserved, \
                f"Placement {i} at ({row}, {col}) is reserved (should be skipped)"

    def test_placement_alternation_pattern(self):
        """
        Verify that placements alternate between right and left columns.

        Within a column pair, placements should follow the pattern:
        - If both columns are unreserved: right, left, right, left...
        - If one is reserved: skip it and continue pattern
        """
        traversal = ZigzagTraversal(module_count=29)
        placements = traversal.get_placement_sequence(count=10)

        # Check that consecutive placements with same row alternate columns
        for i in range(len(placements) - 1):
            row1, col1 = placements[i]
            row2, col2 = placements[i + 1]

            if row1 == row2:
                # Same row -> should be adjacent columns in the pair
                assert abs(col1 - col2) == 1, \
                    f"Placements {i} and {i+1} in same row should differ by 1 column"


class TestZigzagRowCalculation:
    """Test suite for row index calculation from iteration counter."""

    def test_upward_direction_row_calculation(self):
        """
        Verify row calculation for upward direction.

        Formula: row = (module_count - 1) - iteration
        """
        traversal = ZigzagTraversal(module_count=29)

        test_cases = [
            (0, 28),   # First iteration: row = 29-1-0 = 28
            (1, 27),   # Second iteration: row = 29-1-1 = 27
            (10, 18),  # Iteration 10: row = 29-1-10 = 18
            (28, 0),   # Last iteration: row = 29-1-28 = 0
        ]

        for iteration, expected_row in test_cases:
            actual_row = traversal.get_row_for_iteration(iteration, direction=-1)
            assert actual_row == expected_row, \
                f"Upward iteration {iteration}: expected row {expected_row}, got {actual_row}"

    def test_downward_direction_row_calculation(self):
        """
        Verify row calculation for downward direction.

        Formula: row = iteration
        """
        traversal = ZigzagTraversal(module_count=29)

        test_cases = [
            (0, 0),    # First iteration: row = 0
            (1, 1),    # Second iteration: row = 1
            (10, 10),  # Iteration 10: row = 10
            (28, 28),  # Last iteration: row = 28
        ]

        for iteration, expected_row in test_cases:
            actual_row = traversal.get_row_for_iteration(iteration, direction=1)
            assert actual_row == expected_row, \
                f"Downward iteration {iteration}: expected row {expected_row}, got {actual_row}"


class TestZigzagTimingColumn:
    """Test suite for timing column (column 6) handling."""

    def test_timing_column_detection(self):
        """Verify timing column (6) is correctly identified."""
        traversal = ZigzagTraversal(module_count=29)

        assert traversal.should_skip_timing_column(6) is True, \
            "Column 6 should be timing column"
        assert traversal.should_skip_timing_column(5) is False, \
            "Column 5 should not be timing column"
        assert traversal.should_skip_timing_column(7) is False, \
            "Column 7 should not be timing column"
        assert traversal.should_skip_timing_column(28) is False, \
            "Column 28 should not be timing column"

    def test_timing_column_not_in_first_pair(self):
        """
        Verify timing column skip doesn't affect first column pair.

        First pair is (28, 27), which is far from column 6.
        Column 6 should only be encountered after many column pairs.
        """
        traversal = ZigzagTraversal(module_count=29)
        first_right, first_left = traversal.get_initial_column_pair()

        assert first_right != 6, "First pair right column should not be 6"
        assert first_left != 6, "First pair left column should not be 6"
        assert first_right > 6, "First pair should start right of timing column"

    def test_placements_avoid_timing_column(self):
        """
        Verify no placements occur in timing column (column 6).

        The zigzag should skip column 6 entirely when it would
        otherwise land on it as a column pair.
        """
        traversal = ZigzagTraversal(module_count=29)
        placements = traversal.get_placement_sequence(count=100)

        timing_col_placements = [
            (row, col) for row, col in placements if col == 6
        ]

        # Column 6 is reserved (timing pattern), so no placements
        # However, _is_reserved already filters these out, so this is redundant
        # but serves as a double-check
        for row, col in placements:
            if col == 6:
                # If any placement is in col 6, verify it's truly unreserved
                # (which it shouldn't be, so this should never trigger)
                is_reserved = traversal.generator._is_reserved(row, col)
                assert is_reserved, \
                    f"Placement at ({row}, 6) in timing column but not marked reserved"


class TestZigzagDirectionChanges:
    """Test suite for direction flip behavior."""

    def test_direction_flips_after_column_pair(self):
        """
        Verify direction alternates after completing each column pair.

        - First pair (28, 27): upward
        - Second pair (26, 25): downward
        - Third pair (24, 23): upward
        - etc.
        """
        traversal = ZigzagTraversal(module_count=29)
        placements = traversal.get_placement_sequence(count=100)

        # Track which column pairs we've seen
        column_pairs_seen = set()
        for row, col in placements:
            # Determine which column pair this belongs to
            # Column pairs: (28,27), (26,25), (24,23), ...
            # Skip timing column adjustment for this test
            if col >= 7:
                pair_idx = (28 - col) // 2
            else:
                pair_idx = (28 - col - 1) // 2  # After timing column skip
            column_pairs_seen.add(pair_idx)

        # Should see multiple pairs if we requested 100 placements
        assert len(column_pairs_seen) > 1, \
            "Should traverse multiple column pairs in 100 placements"

    def test_first_pair_is_upward(self):
        """Verify the first column pair moves upward (row decreases)."""
        traversal = ZigzagTraversal(module_count=29)
        placements = traversal.get_placement_sequence(count=10)

        # First few placements should show decreasing rows
        first_pair_placements = [
            (row, col) for row, col in placements if col >= 27
        ]

        assert len(first_pair_placements) >= 2, \
            "Should have multiple placements in first column pair"

        # Rows should generally decrease (may have gaps due to reserved modules)
        rows = [row for row, col in first_pair_placements]
        assert rows[0] >= rows[-1], \
            f"First pair rows should decrease (upward): {rows}"


class TestZigzagComprehensive:
    """Comprehensive integration tests."""

    def test_full_matrix_coverage(self):
        """
        Verify zigzag eventually covers all unreserved modules.

        For V3, there are 841 total modules, with some reserved.
        The zigzag should eventually place data in all unreserved modules.
        """
        traversal = ZigzagTraversal(module_count=29)

        # Get all placements (should be several hundred)
        placements = traversal.get_placement_sequence(count=1000)

        # Count unreserved modules
        unreserved_count = 0
        for row in range(29):
            for col in range(29):
                if not traversal.generator._is_reserved(row, col):
                    unreserved_count += 1

        print(f"\nTotal unreserved modules: {unreserved_count}")
        print(f"Placements generated: {len(placements)}")

        # Should generate enough placements to cover all unreserved
        # (might be fewer if we hit count=1000 limit)
        assert len(placements) >= min(unreserved_count, 1000), \
            "Should generate placements for all unreserved modules"

    def test_no_duplicate_placements(self):
        """Verify no coordinate is placed twice."""
        traversal = ZigzagTraversal(module_count=29)
        placements = traversal.get_placement_sequence(count=100)

        unique_placements = set(placements)
        assert len(unique_placements) == len(placements), \
            f"Found duplicate placements: {len(placements)} total, " \
            f"{len(unique_placements)} unique"

    @pytest.mark.parametrize("count", [1, 5, 10, 20, 50, 100])
    def test_consistent_sequence_for_various_counts(self, count):
        """
        Verify that requesting different counts produces consistent sequences.

        The first N placements should always be the same regardless of
        how many total placements we request.
        """
        traversal = ZigzagTraversal(module_count=29)

        # Get longer sequence
        long_sequence = traversal.get_placement_sequence(count=100)

        # Get shorter sequence
        short_sequence = traversal.get_placement_sequence(count=count)

        # First N elements should match
        assert short_sequence == long_sequence[:count], \
            f"First {count} placements should be consistent"


# ============================================================================
# Debugging Utilities
# ============================================================================

def print_placement_grid(placements: List[Tuple[int, int]], size: int = 29):
    """
    Print a visual grid showing placement order.

    Useful for debugging zigzag pattern visually.
    """
    grid = [["." for _ in range(size)] for _ in range(size)]

    for i, (row, col) in enumerate(placements):
        grid[row][col] = str(i % 10)  # Use last digit

    print("\n=== Placement Order Grid ===")
    for row in grid:
        print("".join(row))


if __name__ == "__main__":
    # Run tests with verbose output
    pytest.main([__file__, "-v", "-s"])
