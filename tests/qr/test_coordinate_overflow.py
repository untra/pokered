"""
Coordinate/bit-index sanity tests for QR V3.

The assembly code maps (row, col) -> bit index using 16-bit math. These tests
document the expected bounds so we know if future edits ever overflow.
"""

from tools.qr_version_metadata import get_version


def test_v3_bit_index_bounds():
    """Ensure the worst-case bit/byte indices for V3 fit within the matrix."""
    meta = get_version(3)
    module_count = meta.module_count
    assert module_count == 29

    max_row = module_count - 1
    max_col = module_count - 1
    max_bit_index = max_row * module_count + max_col

    assert max_bit_index == 840
    assert max_bit_index < 65536
    assert (max_bit_index >> 3) < meta.matrix_bytes  # 840 >> 3 = 105


def test_v3_corner_indices():
    """Spot-check the four corner coordinates."""
    meta = get_version(3)

    expected = {
        (0, 0): 0,
        (0, 28): 28,
        (28, 0): 812,
        (28, 28): 840,
    }

    for (row, col), bit_index in expected.items():
        calc = row * meta.module_count + col
        assert calc == bit_index
        assert (bit_index >> 3) < meta.matrix_bytes
