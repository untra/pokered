"""
Alignment Pattern Tests (V3 Only)

These tests exercise the alignment-pattern helpers used by the assembly
implementation. Version 3 places a single 5×5 pattern centered at (22, 22);
there are no multi-center grids to worry about anymore.
"""

from typing import List

from tests.qr.test_matrix import QRMatrixGenerator
from tools.qr_version_metadata import get_version


def _canonical_alignment_pattern() -> List[List[int]]:
    """Return the expected 5×5 pattern used by QR alignment modules."""
    return [
        [1, 1, 1, 1, 1],
        [1, 0, 0, 0, 1],
        [1, 0, 1, 0, 1],
        [1, 0, 0, 0, 1],
        [1, 1, 1, 1, 1],
    ]


def _extract(matrix: List[List[int]], top: int, left: int, size: int) -> List[List[int]]:
    """Slice a square region from the matrix."""
    return [
        [matrix[top + row][left + col] for col in range(size)]
        for row in range(size)
    ]


def test_alignment_pattern_structure():
    """Sanity-check the canonical 5×5 alignment structure."""
    pattern = _canonical_alignment_pattern()
    assert len(pattern) == 5
    assert all(len(row) == 5 for row in pattern)
    assert pattern[2][2] == 1  # center
    assert all(pattern[0][c] == 1 for c in range(5))
    assert all(pattern[4][c] == 1 for c in range(5))
    assert all(pattern[r][0] == 1 for r in range(5))
    assert all(pattern[r][4] == 1 for r in range(5))
    assert pattern[1][1] == pattern[1][3] == pattern[3][1] == pattern[3][3] == 0


def test_alignment_zero_count_simulation():
    """
    Simulate an empty alignment table and ensure the matrix stays untouched.
    """
    version = get_version(3)
    gen = QRMatrixGenerator(version_meta=version)
    gen.alignment_centers = tuple()  # simulate count=0 from descriptor
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]

    gen._place_alignment_patterns()

    assert all(
        module == gen.MODULE_LIGHT for row in gen.matrix for module in row
    ), "Matrix should remain light when no alignment patterns are defined"


def test_alignment_single_center_v3():
    """Ensure the lone V3 alignment pattern lands at (22, 22) per QR spec."""
    version = get_version(3)
    gen = QRMatrixGenerator(version_meta=version)
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]

    gen._place_alignment_patterns()

    center = version.alignment_centers[0]
    pattern = _extract(gen.matrix, center - 2, center - 2, 5)
    assert pattern == _canonical_alignment_pattern()


def test_alignment_repeated_calls_are_safe():
    """Call the placement routine multiple times to guard against stack issues."""
    version = get_version(3)
    for _ in range(5):
        gen = QRMatrixGenerator(version_meta=version)
        gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]
        gen._place_alignment_patterns()
        center = version.alignment_centers[0]
        assert _extract(gen.matrix, center - 2, center - 2, 5) == _canonical_alignment_pattern()
