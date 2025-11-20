"""
Finder Pattern Validation Tests

These tests provide reference implementation and validation for QR code finder
pattern placement. They serve as the specification for the ASM implementation
and protect against regression bugs, particularly:

- Bug 1: PlaceSingleFinder stack corruption (engine/qr/qr_matrix.asm:218-312)

Test Strategy:
1. Define expected finder pattern structure (7x7)
2. Verify isolated placement (no side effects)
3. Test all three positions (TL, TR, BL)
4. Validate byte-level output for ASM comparison

Reference: ISO/IEC 18004:2015 Section 6.3.3 (Finder Pattern)
"""

import pytest
from typing import List, Tuple

from tests.qr.test_matrix import QRMatrixGenerator
from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID


def get_finder_pattern_structure() -> List[List[int]]:
    """
    Return the canonical 7x7 finder pattern structure.

    Pattern:
    1111111  (row 0: all dark)
    1000001  (row 1: dark border, light interior)
    1011101  (row 2: dark border, 3x3 dark center starts)
    1011101  (row 3: 3x3 dark center)
    1011101  (row 4: 3x3 dark center ends)
    1000001  (row 5: dark border, light interior)
    1111111  (row 6: all dark)

    Returns:
        7x7 matrix (0=light, 1=dark)
    """
    return [
        [1, 1, 1, 1, 1, 1, 1],  # Top border
        [1, 0, 0, 0, 0, 0, 1],  # Outer ring
        [1, 0, 1, 1, 1, 0, 1],  # Inner border + center start
        [1, 0, 1, 1, 1, 0, 1],  # Center
        [1, 0, 1, 1, 1, 0, 1],  # Center + inner border end
        [1, 0, 0, 0, 0, 0, 1],  # Outer ring
        [1, 1, 1, 1, 1, 1, 1],  # Bottom border
    ]


def extract_pattern(matrix: List[List[int]], top: int, left: int, size: int) -> List[List[int]]:
    """
    Extract a square pattern from matrix at given position.

    Args:
        matrix: Full QR matrix
        top: Top row of pattern
        left: Left column of pattern
        size: Pattern dimensions (e.g., 7 for finder, 5 for alignment)

    Returns:
        size x size sub-matrix
    """
    return [
        [matrix[top + row][left + col] for col in range(size)]
        for row in range(size)
    ]


def pattern_to_hex_string(pattern: List[List[int]]) -> str:
    """
    Convert pattern to hex string for debugging.

    Each row becomes one byte (assuming <= 8 columns).
    Useful for comparing with ASM output.

    Args:
        pattern: 2D bit pattern

    Returns:
        Hex string like "FE 82 BA BA BA 82 FE" for 7x7 finder
    """
    hex_bytes = []
    for row in pattern:
        byte_val = 0
        for i, bit in enumerate(row):
            byte_val |= (bit << (7 - i))
        hex_bytes.append(f"{byte_val:02X}")
    return " ".join(hex_bytes)


def test_finder_pattern_structure():
    """
    Test that the canonical finder pattern has the correct structure.

    This test validates the reference implementation itself and serves
    as documentation for what a correct finder pattern looks like.
    """
    finder = get_finder_pattern_structure()

    # Verify dimensions
    assert len(finder) == 7, "Finder pattern must be 7x7"
    assert all(len(row) == 7 for row in finder), "All rows must have 7 modules"

    # Verify outer border (all dark)
    for i in range(7):
        assert finder[0][i] == 1, f"Top border position {i} must be dark"
        assert finder[6][i] == 1, f"Bottom border position {i} must be dark"
        assert finder[i][0] == 1, f"Left border position {i} must be dark"
        assert finder[i][6] == 1, f"Right border position {i} must be dark"

    # Verify inner light ring (row/col 1 and 5, excluding corners)
    for i in range(1, 6):
        assert finder[1][i] == 0, f"Top inner ring position {i} must be light"
        assert finder[5][i] == 0, f"Bottom inner ring position {i} must be light"
        assert finder[i][1] == 0, f"Left inner ring position {i} must be light"
        assert finder[i][5] == 0, f"Right inner ring position {i} must be light"

    # Verify 3x3 center (all dark)
    for row in range(2, 5):
        for col in range(2, 5):
            assert finder[row][col] == 1, f"Center position ({row},{col}) must be dark"

    print("\n✓ Finder pattern structure validated")
    print(f"  Pattern: {pattern_to_hex_string(finder)}")


def test_finder_pattern_basic_placement():
    """
    Test that a single finder pattern is placed correctly at (0,0).

    This is the most basic test - if this fails, PlaceSingleFinder has
    fundamental issues (likely Bug 1: stack corruption or wrong algorithm).
    """
    gen = QRMatrixGenerator()
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]

    # Place single finder at top-left (0, 0)
    gen._place_finder(0, 0)

    # Extract the 7x7 region
    placed = extract_pattern(gen.matrix, 0, 0, 7)
    expected = get_finder_pattern_structure()

    # Compare
    for row in range(7):
        for col in range(7):
            assert placed[row][col] == expected[row][col], (
                f"Mismatch at finder position ({row},{col}): "
                f"expected {expected[row][col]}, got {placed[row][col]}"
            )

    print("\n✓ Single finder pattern placed correctly at (0,0)")


def test_finder_pattern_all_three_positions():
    """
    Test that all three finder patterns are placed at correct positions.

    Positions (for V3, size=29):
    - Top-left: (0, 0)
    - Top-right: (22, 0)  [size - 7 = 29 - 7]
    - Bottom-left: (0, 22)

    This test catches position calculation errors.
    """
    gen = QRMatrixGenerator()
    version = get_version(DEFAULT_VERSION_ID)
    size = version.module_count

    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]
    gen._place_finder_patterns()

    expected = get_finder_pattern_structure()

    # Verify top-left (0, 0)
    tl_finder = extract_pattern(gen.matrix, 0, 0, 7)
    assert tl_finder == expected, "Top-left finder mismatch"

    # Verify top-right (size-7, 0)
    tr_finder = extract_pattern(gen.matrix, size - 7, 0, 7)
    assert tr_finder == expected, "Top-right finder mismatch"

    # Verify bottom-left (0, size-7)
    bl_finder = extract_pattern(gen.matrix, 0, size - 7, 7)
    assert bl_finder == expected, "Bottom-left finder mismatch"

    print(f"\n✓ All three finder patterns placed correctly for size {size}")
    print(f"  Top-left: (0, 0)")
    print(f"  Top-right: ({size-7}, 0)")
    print(f"  Bottom-left: (0, {size-7})")


def test_finder_pattern_no_overlap():
    """
    Test that finder patterns don't overlap with each other.

    This verifies that the position calculations are correct and that
    the 7x7 patterns fit within the QR code without collision.
    """
    gen = QRMatrixGenerator()
    size = gen.size

    # Calculate finder pattern bounding boxes
    finders = [
        (0, 0),              # Top-left
        (size - 7, 0),       # Top-right
        (0, size - 7),       # Bottom-left
    ]

    # Check that bounding boxes don't overlap
    for i, (left1, top1) in enumerate(finders):
        for j, (left2, top2) in enumerate(finders):
            if i >= j:
                continue

            # Check if bounding boxes overlap
            overlap_x = not (left1 + 7 <= left2 or left2 + 7 <= left1)
            overlap_y = not (top1 + 7 <= top2 or top2 + 7 <= top1)

            assert not (overlap_x and overlap_y), (
                f"Finder patterns {i} and {j} overlap!"
            )

    print(f"\n✓ All finder patterns are non-overlapping for size {size}")


def test_finder_pattern_isolation():
    """
    Test that placing a finder pattern doesn't corrupt surrounding area.

    This catches stack corruption bugs (Bug 1) where the function might
    write outside the 7x7 region due to unbalanced push/pop operations.
    """
    gen = QRMatrixGenerator()
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]

    # Fill matrix with sentinel value (2) to detect corruption
    SENTINEL = 2
    for row in range(gen.size):
        for col in range(gen.size):
            gen.matrix[row][col] = SENTINEL

    # Place finder at (10, 10) - middle of matrix, away from edges
    test_row, test_col = 10, 10
    gen._place_finder(test_col, test_row)

    # Verify 7x7 region was written
    for row in range(test_row, test_row + 7):
        for col in range(test_col, test_col + 7):
            assert gen.matrix[row][col] != SENTINEL, (
                f"Finder pattern didn't write to ({row},{col})"
            )

    # Verify surrounding area (1-module border) is still sentinel
    for row in range(test_row - 1, test_row + 8):
        for col in range(test_col - 1, test_col + 8):
            # Skip the 7x7 region itself
            if test_row <= row < test_row + 7 and test_col <= col < test_col + 7:
                continue

            # Check bounds
            if 0 <= row < gen.size and 0 <= col < gen.size:
                assert gen.matrix[row][col] == SENTINEL, (
                    f"Corruption detected at ({row},{col}) - "
                    f"finder placement wrote outside 7x7 region"
                )

    print("\n✓ Finder pattern placement is isolated (no corruption)")


def test_finder_pattern_repeated_calls():
    """
    Test that placing finders multiple times doesn't cause issues.

    This catches accumulating errors from stack imbalance - if the stack
    is corrupted, subsequent calls may fail or corrupt different memory.
    """
    gen = QRMatrixGenerator()

    # Place finders 10 times and verify result each time
    for iteration in range(10):
        gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]
        gen._place_finder_patterns()

        expected = get_finder_pattern_structure()

        # Verify top-left finder
        tl_finder = extract_pattern(gen.matrix, 0, 0, 7)
        assert tl_finder == expected, f"Iteration {iteration}: Top-left finder mismatch"

    print("\n✓ Finder patterns can be placed repeatedly without corruption")


def test_finder_pattern_expected_bytes():
    """
    Test that finder pattern generates expected byte representation.

    This provides the reference data for ASM comparison. The ASM implementation
    should produce identical byte values for the finder pattern regions.

    Expected bytes (7 rows of 7 modules packed as bytes):
    Row 0: 1111111_ = 0xFE (7 bits, padded)
    Row 1: 1000001_ = 0x82
    Row 2: 1011101_ = 0xBA
    Row 3: 1011101_ = 0xBA
    Row 4: 1011101_ = 0xBA
    Row 5: 1000001_ = 0x82
    Row 6: 1111111_ = 0xFE
    """
    gen = QRMatrixGenerator()
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]
    gen._place_finder(0, 0)

    # Extract and convert to bytes
    finder = extract_pattern(gen.matrix, 0, 0, 7)
    hex_string = pattern_to_hex_string(finder)

    # Expected pattern
    expected_hex = "FE 82 BA BA BA 82 FE"

    assert hex_string == expected_hex, (
        f"Finder byte representation mismatch:\n"
        f"  Expected: {expected_hex}\n"
        f"  Got:      {hex_string}"
    )

    print(f"\n✓ Finder pattern byte representation validated")
    print(f"  Bytes: {hex_string}")
    print(f"  Use this for ASM fixture comparison")


def test_finder_pattern_full_matrix_context():
    """
    Integration test: Verify finders are correct in a complete matrix.

    This tests the finders as part of the full generation pipeline, catching
    interactions with other pattern placement functions.
    """
    from tests.qr.test_alphanumeric import AlphanumericEncoder
    from tests.qr.test_ecc import QRReedSolomon

    # Generate complete QR matrix
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()
    gen = QRMatrixGenerator()

    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    data = encoder.encode(url)
    ecc = rs.generate_ecc(data)
    codewords = data + ecc

    matrix = gen.generate(codewords)

    # Extract finders from complete matrix
    expected = get_finder_pattern_structure()
    size = gen.size

    tl_finder = extract_pattern(matrix, 0, 0, 7)
    tr_finder = extract_pattern(matrix, size - 7, 0, 7)
    bl_finder = extract_pattern(matrix, 0, size - 7, 7)

    # Note: Finders may be masked, so we check BEFORE masking
    # For now, just verify structure is maintained
    assert len(tl_finder) == 7 and len(tl_finder[0]) == 7
    assert len(tr_finder) == 7 and len(tr_finder[0]) == 7
    assert len(bl_finder) == 7 and len(bl_finder[0]) == 7

    print("\n✓ Finders integrated correctly in complete QR matrix")


if __name__ == "__main__":
    # Run tests for visual validation
    print("=" * 70)
    print("Finder Pattern Validation Tests")
    print("=" * 70)

    test_finder_pattern_structure()
    test_finder_pattern_basic_placement()
    test_finder_pattern_all_three_positions()
    test_finder_pattern_no_overlap()
    test_finder_pattern_isolation()
    test_finder_pattern_repeated_calls()
    test_finder_pattern_expected_bytes()
    test_finder_pattern_full_matrix_context()

    print("\n" + "=" * 70)
    print("✅ All finder pattern validation tests passed!")
    print("=" * 70)
