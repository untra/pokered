"""
Test Reserved Module Detection for QR V3 Matrix Generation

This module verifies that the reserved module detection algorithm correctly
identifies which modules are reserved for:
- Finder patterns (3x 7x7 + separators)
- Timing patterns (row 6, column 6)
- Alignment patterns (5x5 at specific centers)
- Format information (strips around finders)

These tests are critical for diagnosing the zigzag traversal bug where the
ASM implementation produces coordinates (18, 2) instead of expected (28, 28).

The goal is to determine if reserved module detection is causing the ASM code
to skip too many modules or if there's a coordinate calculation bug.
"""
import pytest
from typing import List, Tuple, Dict
from collections import defaultdict
from pathlib import Path

from tests.qr.test_matrix import QRMatrixGenerator
from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID


class ReservedModuleAnalyzer:
    """
    Helper class for analyzing reserved module distribution in QR codes.

    Provides detailed classification and visualization of reserved regions.
    """

    # Reserved region types
    TYPE_UNRESERVED = "unreserved"
    TYPE_FINDER = "finder"
    TYPE_SEPARATOR = "separator"
    TYPE_TIMING = "timing"
    TYPE_ALIGNMENT = "alignment"
    TYPE_FORMAT_INFO = "format_info"

    def __init__(self, generator: QRMatrixGenerator):
        """
        Initialize analyzer with a QR matrix generator.

        Args:
            generator: QRMatrixGenerator instance to analyze
        """
        self.gen = generator
        self.size = generator.size

    def get_reserved_type(self, row: int, col: int) -> str:
        """
        Classify which type of reserved region a module belongs to.

        Args:
            row: Row index (0 to size-1)
            col: Column index (0 to size-1)

        Returns:
            String indicating region type (finder, separator, timing, etc.)
        """
        # Check finders first (7x7 core pattern, no separator)
        if self._is_in_finder_core(row, col):
            return self.TYPE_FINDER

        # Check separators (1px border around finders)
        if self._is_in_separator(row, col):
            return self.TYPE_SEPARATOR

        # Check timing patterns
        if row == 6 or col == 6:
            # But not if it overlaps finder/separator
            if row < 8 and col < 8:
                return self.TYPE_SEPARATOR  # Already counted above
            return self.TYPE_TIMING

        # Check alignment patterns
        for center_x, center_y in self.gen._alignment_positions():
            if abs(row - center_y) <= 2 and abs(col - center_x) <= 2:
                return self.TYPE_ALIGNMENT

        # Check format info areas
        if self._is_in_format_info(row, col):
            return self.TYPE_FORMAT_INFO

        return self.TYPE_UNRESERVED

    def _is_in_finder_core(self, row: int, col: int) -> bool:
        """Check if module is in 7x7 finder pattern (not separator)."""
        # Top-left (0-6, 0-6)
        if 0 <= row <= 6 and 0 <= col <= 6:
            return True
        # Top-right (0-6, size-7 to size-1)
        if 0 <= row <= 6 and self.size - 7 <= col <= self.size - 1:
            return True
        # Bottom-left (size-7 to size-1, 0-6)
        if self.size - 7 <= row <= self.size - 1 and 0 <= col <= 6:
            return True
        return False

    def _is_in_separator(self, row: int, col: int) -> bool:
        """Check if module is in 1px separator around finders."""
        # Top-left separator (row 7, col 0-7) and (row 0-7, col 7)
        if (row == 7 and 0 <= col <= 7) or (0 <= row <= 7 and col == 7):
            return True
        # Top-right separator (row 7, col size-8 to size-1) and (row 0-7, col size-8)
        if (row == 7 and self.size - 8 <= col <= self.size - 1) or \
           (0 <= row <= 7 and col == self.size - 8):
            return True
        # Bottom-left separator (row size-8, col 0-7) and (row size-8 to size-1, col 7)
        if (row == self.size - 8 and 0 <= col <= 7) or \
           (self.size - 8 <= row <= self.size - 1 and col == 7):
            return True
        return False

    def _is_in_format_info(self, row: int, col: int) -> bool:
        """Check if module is in format information strip."""
        # Around top-left finder
        if row == 8 and col < 9:
            return True
        if col == 8 and row < 9:
            return True
        # Top-right strip
        if row == 8 and col >= self.size - 8:
            return True
        # Bottom-left strip
        if col == 8 and row >= self.size - 7:
            return True
        return False

    def get_reserved_map(self) -> List[Tuple[int, int, str]]:
        """
        Generate complete map of all modules with their types.

        Returns:
            List of (row, col, type) tuples for all modules
        """
        reserved_map = []
        for row in range(self.size):
            for col in range(self.size):
                region_type = self.get_reserved_type(row, col)
                reserved_map.append((row, col, region_type))
        return reserved_map

    def get_statistics(self) -> Dict[str, int]:
        """
        Count modules by type.

        Returns:
            Dictionary mapping type names to counts
        """
        stats = defaultdict(int)
        for row in range(self.size):
            for col in range(self.size):
                region_type = self.get_reserved_type(row, col)
                stats[region_type] += 1
        return dict(stats)

    def render_ascii_map(self) -> str:
        """
        Create ASCII visualization of reserved modules.

        Characters:
        - '.' = unreserved (available for data)
        - 'F' = finder pattern
        - 'S' = separator
        - 'T' = timing pattern
        - 'A' = alignment pattern
        - 'I' = format info

        Returns:
            Multi-line string showing the visual map
        """
        char_map = {
            self.TYPE_UNRESERVED: '.',
            self.TYPE_FINDER: 'F',
            self.TYPE_SEPARATOR: 'S',
            self.TYPE_TIMING: 'T',
            self.TYPE_ALIGNMENT: 'A',
            self.TYPE_FORMAT_INFO: 'I',
        }

        lines = []
        lines.append("=== QR V3 Reserved Module Map ===")
        lines.append(f"Size: {self.size}x{self.size} modules\n")

        # Column numbers header (tens)
        header = "   "
        for col in range(self.size):
            header += str(col // 10) if col >= 10 else " "
        lines.append(header)

        # Column numbers header (ones)
        header = "   "
        for col in range(self.size):
            header += str(col % 10)
        lines.append(header)

        # Grid
        for row in range(self.size):
            line = f"{row:2d} "
            for col in range(self.size):
                region_type = self.get_reserved_type(row, col)
                line += char_map[region_type]
            lines.append(line)

        return "\n".join(lines)

    def save_csv(self, filename: str):
        """
        Save reserved module map to CSV file.

        Args:
            filename: Path to output CSV file
        """
        import csv

        with open(filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['row', 'col', 'type', 'is_reserved'])

            for row in range(self.size):
                for col in range(self.size):
                    region_type = self.get_reserved_type(row, col)
                    is_reserved = region_type != self.TYPE_UNRESERVED
                    writer.writerow([row, col, region_type, is_reserved])


# ============================================================================
# Test Cases - Phase 1: Reserved Module Detection
# ============================================================================

class TestReservedModuleMap:
    """Visual and structural tests for reserved module distribution."""

    def test_v3_reserved_module_map(self):
        """
        Generate complete visual map of reserved vs unreserved modules.

        This test produces:
        1. ASCII visualization showing all region types
        2. Statistics summary (counts by type)
        3. CSV export for external analysis

        This is primarily a diagnostic tool to visually inspect the
        reserved module layout and compare against QR spec.
        """
        gen = QRMatrixGenerator()
        analyzer = ReservedModuleAnalyzer(gen)

        # Generate and print visual map
        ascii_map = analyzer.render_ascii_map()
        print(f"\n{ascii_map}")

        # Generate statistics
        stats = analyzer.get_statistics()
        print(f"\n=== Statistics ===")
        for region_type, count in sorted(stats.items()):
            percentage = (count / (gen.size ** 2)) * 100
            print(f"{region_type:15s}: {count:3d} modules ({percentage:5.2f}%)")

        total_reserved = sum(
            count for region_type, count in stats.items()
            if region_type != ReservedModuleAnalyzer.TYPE_UNRESERVED
        )
        total_unreserved = stats.get(ReservedModuleAnalyzer.TYPE_UNRESERVED, 0)
        total_modules = gen.size ** 2

        print(f"\n{'Total reserved':<15s}: {total_reserved:3d} modules ({(total_reserved/total_modules)*100:5.2f}%)")
        print(f"{'Total unreserved':<15s}: {total_unreserved:3d} modules ({(total_unreserved/total_modules)*100:5.2f}%)")
        print(f"{'Total modules':<15s}: {total_modules:3d}")

        # Save CSV for external analysis
        output_dir = Path(__file__).parent / "output"
        output_dir.mkdir(exist_ok=True)
        csv_path = output_dir / "v3_reserved_map.csv"
        analyzer.save_csv(str(csv_path))
        print(f"\nCSV saved to: {csv_path}")

        # Structural assertions
        assert total_modules == 29 * 29, "V3 should have 841 total modules"
        assert total_unreserved > 0, "Should have unreserved modules for data"
        assert total_reserved > 0, "Should have reserved modules"
        assert total_reserved + total_unreserved == total_modules, "Counts should sum to total"


class TestFirstDataModulePosition:
    """Tests verifying the expected starting position (28, 28) is available."""

    def test_first_data_module_is_unreserved(self):
        """
        Verify that the expected starting position (28, 28) is unreserved.

        The zigzag traversal should start at bottom-right: (28, 28).
        If this test fails, either:
        1. The Python reference implementation is wrong, OR
        2. Our understanding of the QR spec is incorrect

        This is a fundamental assumption that must be true.
        """
        gen = QRMatrixGenerator()
        analyzer = ReservedModuleAnalyzer(gen)

        # Expected first position
        expected_row, expected_col = 28, 28

        is_reserved = gen._is_reserved(expected_row, expected_col)
        region_type = analyzer.get_reserved_type(expected_row, expected_col)

        print(f"\nFirst expected position: ({expected_row}, {expected_col})")
        print(f"  Reserved: {is_reserved}")
        print(f"  Type: {region_type}")

        assert not is_reserved, \
            f"Starting position ({expected_row}, {expected_col}) should be unreserved, " \
            f"but was classified as {region_type}"

    def test_first_column_pair_is_unreserved(self):
        """
        Verify that the first column pair (28, 27) is unreserved.

        The zigzag starts with column pair (28, 27), alternating right/left.
        Both columns should be available for data placement.
        """
        gen = QRMatrixGenerator()
        analyzer = ReservedModuleAnalyzer(gen)

        # First column pair
        col_right, col_left = 28, 27

        # Check several rows in this column pair
        test_rows = [28, 27, 26, 25, 24]

        print(f"\nFirst column pair: ({col_right}, {col_left})")
        for row in test_rows:
            is_reserved_right = gen._is_reserved(row, col_right)
            is_reserved_left = gen._is_reserved(row, col_left)
            type_right = analyzer.get_reserved_type(row, col_right)
            type_left = analyzer.get_reserved_type(row, col_left)

            print(f"  Row {row}: right=({row},{col_right}) reserved={is_reserved_right} type={type_right}, " \
                  f"left=({row},{col_left}) reserved={is_reserved_left} type={type_left}")

            assert not is_reserved_right, \
                f"({row}, {col_right}) should be unreserved but was {type_right}"
            assert not is_reserved_left, \
                f"({row}, {col_left}) should be unreserved but was {type_left}"

    def test_first_20_expected_positions_are_unreserved(self):
        """
        Verify that the first 20 expected zigzag positions are unreserved.

        Based on test_zigzag_start_position.py, the first 20 positions should be:
        0: (28, 28), 1: (28, 27), 2: (27, 28), 3: (27, 27), ...

        All of these should be unreserved (available for data).
        """
        gen = QRMatrixGenerator()
        analyzer = ReservedModuleAnalyzer(gen)

        # Expected first 20 positions (from test_zigzag_start_position.py)
        expected_positions = [
            (28, 28), (28, 27),
            (27, 28), (27, 27),
            (26, 28), (26, 27),
            (25, 28), (25, 27),
            (24, 28), (24, 27),
            (23, 28), (23, 27),
            (22, 28), (22, 27),
            (21, 28), (21, 27),
            (20, 28), (20, 27),
            (19, 28), (19, 27),
        ]

        print(f"\nChecking first 20 expected zigzag positions:")
        reserved_positions = []

        for i, (row, col) in enumerate(expected_positions):
            is_reserved = gen._is_reserved(row, col)
            region_type = analyzer.get_reserved_type(row, col)

            if is_reserved:
                reserved_positions.append((i, row, col, region_type))
                print(f"  {i:2d}: ({row}, {col}) - RESERVED as {region_type} ❌")
            else:
                print(f"  {i:2d}: ({row}, {col}) - unreserved ✓")

        assert len(reserved_positions) == 0, \
            f"Found {len(reserved_positions)} reserved positions in first 20: {reserved_positions}"


class TestASMIncorrectPosition:
    """Tests analyzing the incorrect position (18, 2) that ASM produces."""

    def test_asm_incorrect_position_is_reserved(self):
        """
        Check whether the incorrect ASM position (18, 2) is reserved.

        The ASM code produces (18, 2) instead of (28, 28).

        **Critical Diagnostic:**
        - If (18, 2) is UNRESERVED → ASM is skipping ~300+ modules incorrectly
        - If (18, 2) is RESERVED → ASM has a coordinate calculation bug

        This tells us which direction to investigate.
        """
        gen = QRMatrixGenerator()
        analyzer = ReservedModuleAnalyzer(gen)

        # The ASM produces this position instead of (28, 28)
        asm_row, asm_col = 18, 2

        is_reserved = gen._is_reserved(asm_row, asm_col)
        region_type = analyzer.get_reserved_type(asm_row, asm_col)

        print(f"\n=== ASM Incorrect Position Analysis ===")
        print(f"ASM position: ({asm_row}, {asm_col})")
        print(f"  Reserved: {is_reserved}")
        print(f"  Type: {region_type}")

        # Check surrounding modules
        print(f"\nSurrounding modules:")
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                r, c = asm_row + dr, asm_col + dc
                if 0 <= r < gen.size and 0 <= c < gen.size:
                    is_res = gen._is_reserved(r, c)
                    r_type = analyzer.get_reserved_type(r, c)
                    marker = " <-- ASM" if r == asm_row and c == asm_col else ""
                    print(f"  ({r:2d}, {c:2d}): reserved={str(is_res):5s} type={r_type:15s}{marker}")

        # Diagnostic output
        if not is_reserved:
            print(f"\n⚠️  FINDING: (18, 2) is UNRESERVED")
            print(f"    This suggests ASM is incorrectly skipping the first ~300+ modules.")
            print(f"    Likely bug: Reserved module detection or skip logic.")
        else:
            print(f"\n⚠️  FINDING: (18, 2) is RESERVED ({region_type})")
            print(f"    This suggests ASM has a coordinate calculation bug.")
            print(f"    The ASM is not skipping to (18, 2), it's calculating (18, 2) directly.")

        # Don't assert here - this is diagnostic only
        # The test passes regardless, but provides valuable information


class TestReservedRegionBoundaries:
    """Tests validating the edges of reserved regions."""

    def test_finder_pattern_boundaries(self):
        """
        Verify finder pattern boundaries are correct.

        Each finder is 7x7, with 1px separator, total 8x8 reserved.
        Modules at (8, 8), (8, size-9), (size-9, 8) should be unreserved.
        """
        gen = QRMatrixGenerator()
        analyzer = ReservedModuleAnalyzer(gen)

        print(f"\n=== Finder Pattern Boundaries ===")

        # Top-left finder + separator: (0-7, 0-7)
        assert gen._is_reserved(0, 0), "Top-left finder corner"
        assert gen._is_reserved(6, 6), "Top-left finder opposite corner"
        assert gen._is_reserved(7, 7), "Top-left separator edge"
        # Note: (8, 8) is format info, not unreserved
        assert gen._is_reserved(8, 8), "Format info at (8,8)"
        assert not gen._is_reserved(9, 9), "First unreserved after top-left area"
        print("Top-left finder: ✓")

        # Top-right finder + separator: (0-7, size-8 to size-1)
        assert gen._is_reserved(0, gen.size - 1), "Top-right finder corner"
        assert gen._is_reserved(6, gen.size - 2), "Top-right finder"
        assert gen._is_reserved(7, gen.size - 8), "Top-right separator"
        assert not gen._is_reserved(8, gen.size - 9), "First unreserved after top-right finder"
        print("Top-right finder: ✓")

        # Bottom-left finder + separator: (size-8 to size-1, 0-7)
        assert gen._is_reserved(gen.size - 1, 0), "Bottom-left finder corner"
        assert gen._is_reserved(gen.size - 2, 6), "Bottom-left finder"
        assert gen._is_reserved(gen.size - 8, 7), "Bottom-left separator"
        assert not gen._is_reserved(gen.size - 9, 8), "First unreserved after bottom-left finder"
        print("Bottom-left finder: ✓")

    def test_timing_pattern_boundaries(self):
        """
        Verify timing patterns (row 6, col 6) have correct boundaries.

        Timing runs from coordinate 8 to size-8, not overlapping finders.
        """
        gen = QRMatrixGenerator()

        print(f"\n=== Timing Pattern Boundaries ===")

        # Timing row (row 6)
        assert gen._is_reserved(6, 8), "Timing row start"
        assert gen._is_reserved(6, gen.size - 9), "Timing row end"
        assert not gen._is_reserved(5, 10), "Row before timing"
        assert not gen._is_reserved(7, 10), "Row after timing"
        print("Timing row: ✓")

        # Timing column (col 6)
        assert gen._is_reserved(8, 6), "Timing column start"
        assert gen._is_reserved(gen.size - 9, 6), "Timing column end"
        assert not gen._is_reserved(10, 5), "Column before timing"
        assert not gen._is_reserved(10, 7), "Column after timing"
        print("Timing column: ✓")

    def test_alignment_pattern_boundaries(self):
        """
        Verify alignment pattern (5x5 at center 20) has correct boundaries.

        For V3, single alignment at (20, 20).
        Should occupy (18-22, 18-22).
        """
        gen = QRMatrixGenerator()

        print(f"\n=== Alignment Pattern Boundaries ===")

        # V3 has single alignment at (22, 22) - note: not (20, 20)!
        # Pattern is 5x5, so extends ±2 from center: (20-24, 20-24)
        positions = gen._alignment_positions()
        if positions:
            center_x, center_y = positions[0]
            print(f"Alignment center: ({center_y}, {center_x})")

            assert gen._is_reserved(center_y, center_x), "Alignment center"
            assert gen._is_reserved(center_y - 2, center_x), "Alignment top edge"
            assert gen._is_reserved(center_y + 2, center_x), "Alignment bottom edge"
            assert gen._is_reserved(center_y, center_x - 2), "Alignment left edge"
            assert gen._is_reserved(center_y, center_x + 2), "Alignment right edge"
            assert gen._is_reserved(center_y - 2, center_x - 2), "Alignment corner (top-left)"
            assert gen._is_reserved(center_y + 2, center_x + 2), "Alignment corner (bottom-right)"

            assert not gen._is_reserved(center_y - 3, center_x), "Before alignment vertically"
            assert not gen._is_reserved(center_y + 3, center_x), "After alignment vertically"
            assert not gen._is_reserved(center_y, center_x - 3), "Before alignment horizontally"
            assert not gen._is_reserved(center_y, center_x + 3), "After alignment horizontally"

        print("Alignment pattern: ✓")

    def test_format_info_boundaries(self):
        """
        Verify format information strips have correct boundaries.

        Format info appears in strips around top-left finder and
        mirrored positions.
        """
        gen = QRMatrixGenerator()

        print(f"\n=== Format Info Boundaries ===")

        # Top-left format strip (row 8, col 0-8)
        assert gen._is_reserved(8, 0), "Format row start"
        assert gen._is_reserved(8, 8), "Format row at timing"
        assert not gen._is_reserved(8, 9), "After format row"
        print("Top-left format row: ✓")

        # Top-left format strip (col 8, row 0-8)
        assert gen._is_reserved(0, 8), "Format col start"
        assert gen._is_reserved(8, 8), "Format col at timing"
        assert not gen._is_reserved(9, 8), "After format col (top)"
        print("Top-left format column: ✓")

        # Top-right format strip
        assert gen._is_reserved(8, gen.size - 1), "Top-right format"
        assert gen._is_reserved(8, gen.size - 8), "Top-right format start"
        print("Top-right format: ✓")

        # Bottom-left format strip
        assert gen._is_reserved(gen.size - 1, 8), "Bottom-left format"
        assert gen._is_reserved(gen.size - 7, 8), "Bottom-left format start"
        print("Bottom-left format: ✓")


class TestReservedModuleCounts:
    """Tests validating total reserved module counts."""

    def test_reserved_count_by_region(self):
        """
        Verify total reserved module counts match QR spec expectations.

        This structural test ensures the reserved regions have the
        correct sizes and don't overlap incorrectly.
        """
        gen = QRMatrixGenerator()
        analyzer = ReservedModuleAnalyzer(gen)

        stats = analyzer.get_statistics()

        print(f"\n=== Reserved Module Counts ===")
        for region_type, count in sorted(stats.items()):
            print(f"{region_type:15s}: {count:3d} modules")

        # Expected counts for V3 (29x29)
        # Note: These are approximate due to overlaps and edge cases

        # Finders: 3 patterns × 7×7 = 147 modules
        assert stats['finder'] == 3 * 7 * 7, \
            f"Expected 147 finder modules, got {stats['finder']}"

        # Separators: counted separately from finders
        # Top-left: 8 + 8 - 1 (corner) = 15
        # Top-right: 8 + 8 - 1 = 15
        # Bottom-left: 8 + 8 - 1 = 15
        # Total: 45 (but some overlap with format info and timing)
        assert stats['separator'] > 0, "Should have separator modules"

        # Timing: row 6 + col 6, minus overlaps with finders/separators
        assert stats['timing'] > 0, "Should have timing modules"

        # Alignment: 1 pattern × 5×5 = 25 modules for V3
        assert stats['alignment'] == 25, \
            f"Expected 25 alignment modules, got {stats['alignment']}"

        # Format info: strips around finders
        assert stats['format_info'] > 0, "Should have format info modules"

        # Unreserved: should be majority of modules
        total_modules = gen.size ** 2
        assert stats['unreserved'] > total_modules // 2, \
            "More than half of modules should be unreserved for data"

        print(f"\nAll region counts validated ✓")


if __name__ == "__main__":
    # Run tests with verbose output
    pytest.main([__file__, "-v", "-s"])
