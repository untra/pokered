"""
Test QR Code Matrix Generation for Version 3

This module implements and tests the QR code matrix generation for QR V3-L.
This is the most complex component, involving:
- Fixed pattern placement (finder, timing, alignment)
- Data module placement (zigzag from bottom-right)
- Mask testing (8 patterns)
- Format information encoding

QR Code V3 Specifications (default runtime target):
- Size: 29×29 modules
- Alignment pattern: 1 at position (20, 20)
- Error correction: Level L
- Format: 15 bits (ECC level + mask pattern + error correction)
"""
import pytest
from typing import List, Tuple, Optional

from tools.qr_version_metadata import DEFAULT_VERSION_ID, get_version

DEFAULT_VERSION = get_version(DEFAULT_VERSION_ID)

# Version IDs for parameterized tests (Phase 3)
ALL_VERSIONS = [3, 5, 11]
V3_ONLY = [3]  # Focus on V3 accuracy for now


class QRMatrixGenerator:
    """
    QR Code matrix generator for the descriptor-driven default version (V3-L).

    Generates a complete module matrix from codewords. Other versions can be
    supported by providing alternate metadata.
    """

    # Module states
    MODULE_LIGHT = 0
    MODULE_DARK = 1
    MODULE_RESERVED = -1  # Reserved for format/timing (not data)

    # Mask patterns (0-7)
    NUM_MASKS = 8

    def __init__(self, version_meta=None):
        """Initialize QR matrix generator"""
        self.meta = version_meta or get_version(DEFAULT_VERSION_ID)
        self.size = self.meta.module_count
        self.data_codewords = self.meta.data_codewords
        self.ecc_codewords = self.meta.ecc_codewords
        self.total_codewords = self.meta.total_codewords
        self.alignment_centers = self.meta.alignment_centers
        self.matrix = None

    def generate(self, codewords: List[int]) -> List[List[int]]:
        """
        Generate complete QR code matrix from codewords

        Args:
            codewords: data + ECC bytes for the configured version

        Returns:
            Matrix of size self.size×self.size (0=light, 1=dark)
        """
        if len(codewords) != self.total_codewords:
            raise ValueError(
                f"Expected {self.total_codewords} codewords, got {len(codewords)}"
            )

        # Initialize matrix
        self.matrix = [[self.MODULE_LIGHT for _ in range(self.size)]
                       for _ in range(self.size)]

        # 1. Place fixed patterns
        self._place_finder_patterns()
        self._place_separators()
        self._place_timing_patterns()
        self._place_alignment_patterns()
        self._reserve_format_areas()

        # 2. Place data modules (before masking)
        self._place_data_modules(codewords)

        # 3. Test all masks and choose best
        best_mask = self._choose_best_mask()

        # 4. Apply best mask
        self._apply_mask(best_mask)

        # 5. Write format information
        self._write_format_info(best_mask)

        return self.matrix

    def _place_finder_patterns(self):
        """
        Place three 7×7 finder patterns in corners

        Finder pattern (7×7):
        ███████
        █     █
        █ ███ █
        █ ███ █
        █ ███ █
        █     █
        ███████
        """
        # Top-left (0, 0)
        self._place_finder(0, 0)
        # Top-right (size-7, 0)
        self._place_finder(self.size - 7, 0)
        # Bottom-left (0, size-7)
        self._place_finder(0, self.size - 7)

    def _place_finder(self, left: int, top: int):
        """Place single 7×7 finder pattern"""
        # Outer 7×7 border (dark)
        for i in range(7):
            self.matrix[top][left + i] = self.MODULE_DARK  # Top row
            self.matrix[top + 6][left + i] = self.MODULE_DARK  # Bottom row
            self.matrix[top + i][left] = self.MODULE_DARK  # Left col
            self.matrix[top + i][left + 6] = self.MODULE_DARK  # Right col

        # Inner 5×5 (light)
        for row in range(1, 6):
            for col in range(1, 6):
                self.matrix[top + row][left + col] = self.MODULE_LIGHT

        # Center 3×3 (dark)
        for row in range(2, 5):
            for col in range(2, 5):
                self.matrix[top + row][left + col] = self.MODULE_DARK

    def _place_separators(self):
        """Place 1-module white separators around finder patterns"""
        # Top-left separator
        for i in range(8):
            self.matrix[7][i] = self.MODULE_LIGHT  # Horizontal
            self.matrix[i][7] = self.MODULE_LIGHT  # Vertical

        # Top-right separator
        for i in range(8):
            self.matrix[7][self.size - 8 + i] = self.MODULE_LIGHT  # Horizontal
            self.matrix[i][self.size - 8] = self.MODULE_LIGHT  # Vertical

        # Bottom-left separator
        for i in range(8):
            self.matrix[self.size - 8][i] = self.MODULE_LIGHT  # Horizontal
            self.matrix[self.size - 8 + i][7] = self.MODULE_LIGHT  # Vertical

    def _place_timing_patterns(self):
        """
        Place alternating timing patterns

        Horizontal: row 6, columns 8 to size-8
        Vertical: column 6, rows 8 to size-8
        """
        # Horizontal timing (row 6)
        for col in range(8, self.size - 8):
            self.matrix[6][col] = self.MODULE_DARK if col % 2 == 0 else self.MODULE_LIGHT

        # Vertical timing (column 6)
        for row in range(8, self.size - 8):
            self.matrix[row][6] = self.MODULE_DARK if row % 2 == 0 else self.MODULE_LIGHT

    def _place_alignment_patterns(self):
        """Place alignment patterns defined by the descriptor."""
        for center_x, center_y in self._alignment_positions():
            self._place_single_alignment(center_x, center_y)

    def _alignment_positions(self) -> List[Tuple[int, int]]:
        """Return valid alignment pattern centers for the descriptor."""
        if len(self.alignment_centers) == 0:
            return []

        # Special case: single alignment center (V3)
        if len(self.alignment_centers) == 1:
            center = self.alignment_centers[0]
            if not self._alignment_overlaps_finder(center, center):
                return [(center, center)]
            return []

        # Multi-center case: cross product of centers
        positions: List[Tuple[int, int]] = []
        for center_y in self.alignment_centers:
            for center_x in self.alignment_centers:
                if self._alignment_overlaps_finder(center_x, center_y):
                    continue
                positions.append((center_x, center_y))

        return positions

    def _alignment_overlaps_finder(self, center_x: int, center_y: int) -> bool:
        """Return True if a 5×5 alignment at (x, y) overlaps any finder."""
        pattern_min_x = center_x - 2
        pattern_max_x = center_x + 2
        pattern_min_y = center_y - 2
        pattern_max_y = center_y + 2

        finder_size = 7
        finder_origins = [
            (0, 0),
            (self.size - finder_size, 0),
            (0, self.size - finder_size),
        ]

        for fx, fy in finder_origins:
            fx_max = fx + finder_size - 1
            fy_max = fy + finder_size - 1
            if (
                pattern_max_x >= fx
                and pattern_min_x <= fx_max
                and pattern_max_y >= fy
                and pattern_min_y <= fy_max
            ):
                return True

        return False

    def _place_single_alignment(self, center_x: int, center_y: int):
        """
        Place a 5×5 alignment pattern centered at (center_x, center_y).

        Alignment pattern:
        █████
        █   █
        █ █ █
        █   █
        █████
        """
        for offset in range(-2, 3):
            self.matrix[center_y - 2][center_x + offset] = self.MODULE_DARK  # Top
            self.matrix[center_y + 2][center_x + offset] = self.MODULE_DARK  # Bottom
            self.matrix[center_y + offset][center_x - 2] = self.MODULE_DARK  # Left
            self.matrix[center_y + offset][center_x + 2] = self.MODULE_DARK  # Right

        # Inner 3×3 (light except center)
        for row in range(-1, 2):
            for col in range(-1, 2):
                if row == 0 and col == 0:
                    self.matrix[center_y][center_x] = self.MODULE_DARK
                else:
                    self.matrix[center_y + row][center_x + col] = self.MODULE_LIGHT

    def _reserve_format_areas(self):
        """Mark format information areas as reserved"""
        # Format areas are around finder patterns
        # We mark them as reserved so data doesn't go there
        # (Actual format info written at the end)
        pass  # For now, handled implicitly in data placement

    def _place_data_modules(self, codewords: List[int]):
        """
        Place data/ECC modules in zigzag pattern

        QR codes fill data from bottom-right, moving upward in 2-column strips,
        zigzagging left. Skip reserved areas (finders, timing, etc.)
        """
        # Convert codewords to bits
        bits = []
        for byte in codewords:
            for i in range(7, -1, -1):  # MSB first
                bits.append((byte >> i) & 1)

        bit_idx = 0
        col = self.size - 1  # Start from rightmost column
        direction = -1  # -1 = up, +1 = down

        while col > 0:
            # Skip timing column
            if col == 6:
                col -= 1

            # Process 2-column strip
            for _ in range(self.size):
                # Calculate current row based on direction
                if direction == -1:  # Going up
                    row = self.size - 1 - _
                else:  # Going down
                    row = _

                # Place bits in right-to-left order within the 2-column strip
                for c in [col, col - 1]:
                    if not self._is_reserved(row, c):
                        if bit_idx < len(bits):
                            self.matrix[row][c] = bits[bit_idx]
                            bit_idx += 1

            # Move to next 2-column strip
            col -= 2
            direction *= -1  # Reverse direction

    def _is_reserved(self, row: int, col: int) -> bool:
        """Check if module is reserved (finder, timing, alignment, format)"""
        # Finders (7×7 + 1 separator)
        # Top-left
        if row < 9 and col < 9:
            return True
        # Top-right
        if row < 9 and col >= self.size - 8:
            return True
        # Bottom-left
        if row >= self.size - 8 and col < 9:
            return True

        # Timing patterns
        if row == 6 or col == 6:
            return True

        # Alignment patterns (5×5 around descriptor-defined centers)
        for center_x, center_y in self._alignment_positions():
            if abs(row - center_y) <= 2 and abs(col - center_x) <= 2:
                return True

        # Format info areas (will be written later)
        # Around top-left finder
        if row == 8 and col < 9:
            return True
        if col == 8 and row < 9:
            return True
        # Top-right and bottom-left format strips
        if row == 8 and col >= self.size - 8:
            return True
        if col == 8 and row >= self.size - 7:
            return True

        return False

    def _choose_best_mask(self) -> int:
        """
        Test all 8 mask patterns and choose the one with lowest penalty

        Returns:
            Best mask pattern index (0-7)
        """
        best_mask = 0
        best_penalty = float('inf')

        for mask_idx in range(self.NUM_MASKS):
            # Create temporary masked matrix
            masked = self._get_masked_matrix(mask_idx)
            penalty = self._calculate_penalty(masked)

            if penalty < best_penalty:
                best_penalty = penalty
                best_mask = mask_idx

        return best_mask

    def _get_masked_matrix(self, mask_idx: int) -> List[List[int]]:
        """Apply mask pattern to matrix (returns copy)"""
        masked = [row[:] for row in self.matrix]  # Deep copy

        for row in range(self.size):
            for col in range(self.size):
                if not self._is_reserved(row, col):
                    if self._should_invert_mask(mask_idx, row, col):
                        masked[row][col] ^= 1  # Flip bit

        return masked

    def _should_invert_mask(self, mask_idx: int, row: int, col: int) -> bool:
        """
        Check if module should be inverted for given mask pattern

        Mask formulas (from QR spec):
        0: (row + col) % 2 == 0
        1: row % 2 == 0
        2: col % 3 == 0
        3: (row + col) % 3 == 0
        4: (row // 2 + col // 3) % 2 == 0
        5: (row * col) % 2 + (row * col) % 3 == 0
        6: ((row * col) % 2 + (row * col) % 3) % 2 == 0
        7: ((row + col) % 2 + (row * col) % 3) % 2 == 0
        """
        if mask_idx == 0:
            return (row + col) % 2 == 0
        elif mask_idx == 1:
            return row % 2 == 0
        elif mask_idx == 2:
            return col % 3 == 0
        elif mask_idx == 3:
            return (row + col) % 3 == 0
        elif mask_idx == 4:
            return (row // 2 + col // 3) % 2 == 0
        elif mask_idx == 5:
            return (row * col) % 2 + (row * col) % 3 == 0
        elif mask_idx == 6:
            return ((row * col) % 2 + (row * col) % 3) % 2 == 0
        elif mask_idx == 7:
            return ((row + col) % 2 + (row * col) % 3) % 2 == 0
        return False

    def _calculate_penalty(self, matrix: List[List[int]]) -> int:
        """
        Calculate penalty score for masked matrix

        Lower score = better mask
        Uses QR code penalty rules (simplified version)
        """
        penalty = 0

        # Rule 1: Consecutive modules in row/column
        penalty += self._penalty_consecutive(matrix)

        # Rule 2: 2×2 blocks of same color
        penalty += self._penalty_blocks(matrix)

        # Rule 3: Specific patterns (simplified)
        penalty += self._penalty_patterns(matrix)

        # Rule 4: Balance of dark/light modules
        penalty += self._penalty_balance(matrix)

        return penalty

    def _penalty_consecutive(self, matrix: List[List[int]]) -> int:
        """Penalty for 5+ consecutive same-color modules"""
        penalty = 0

        # Check rows
        for row in range(self.size):
            count = 1
            for col in range(1, self.size):
                if matrix[row][col] == matrix[row][col - 1]:
                    count += 1
                else:
                    if count >= 5:
                        penalty += (count - 5) + 3
                    count = 1
            if count >= 5:
                penalty += (count - 5) + 3

        # Check columns
        for col in range(self.size):
            count = 1
            for row in range(1, self.size):
                if matrix[row][col] == matrix[row - 1][col]:
                    count += 1
                else:
                    if count >= 5:
                        penalty += (count - 5) + 3
                    count = 1
            if count >= 5:
                penalty += (count - 5) + 3

        return penalty

    def _penalty_blocks(self, matrix: List[List[int]]) -> int:
        """Penalty for 2×2 blocks of same color"""
        penalty = 0

        for row in range(self.size - 1):
            for col in range(self.size - 1):
                color = matrix[row][col]
                if (matrix[row][col + 1] == color and
                    matrix[row + 1][col] == color and
                    matrix[row + 1][col + 1] == color):
                    penalty += 3

        return penalty

    def _penalty_patterns(self, matrix: List[List[int]]) -> int:
        """Penalty for specific patterns (simplified)"""
        # This is a simplified version
        # Full implementation would look for specific 1:1:3:1:1 patterns
        return 0

    def _penalty_balance(self, matrix: List[List[int]]) -> int:
        """Penalty for imbalance of dark/light modules"""
        dark_count = sum(sum(row) for row in matrix)
        total = self.size * self.size
        percent = (dark_count * 100) // total

        # Penalty based on deviation from 50%
        deviation = abs(percent - 50) // 5
        return deviation * 10

    def _apply_mask(self, mask_idx: int):
        """Apply mask pattern to matrix (in-place)"""
        for row in range(self.size):
            for col in range(self.size):
                if not self._is_reserved(row, col):
                    if self._should_invert_mask(mask_idx, row, col):
                        self.matrix[row][col] ^= 1

    def _write_format_info(self, mask_idx: int):
        """
        Write 15-bit format information

        Format: [EC level (2 bits)] [Mask pattern (3 bits)] [Error correction (10 bits)]
        For Level L with mask, this is specific to QR spec
        """
        # Error correction level L = 01
        # Mask pattern = mask_idx (3 bits)
        format_data = (0b01 << 3) | mask_idx  # 5 bits

        # Generate error correction bits (BCH code)
        format_bits = self._generate_format_bits(format_data)

        # Write format bits around top-left finder
        # (This is a simplified placement - full implementation follows QR spec exactly)
        self._write_format_bits_top_left(format_bits)
        self._write_format_bits_split(format_bits)

    def _generate_format_bits(self, data: int) -> int:
        """Generate 15-bit format string with BCH error correction"""
        # This is simplified - full implementation uses BCH(15,5) code
        # For now, use a lookup table or simplified version
        # Format: data (5 bits) + ECC (10 bits) = 15 bits

        # Simplified: just shift and add dummy ECC
        # Real implementation would calculate BCH error correction
        return (data << 10) | 0x00  # Placeholder

    def _write_format_bits_top_left(self, format_bits: int):
        """Write format bits around top-left finder"""
        # Simplified - write along row 8 and column 8
        for i in range(8):
            bit = (format_bits >> i) & 1
            if i < 6:
                self.matrix[8][i] = bit
            elif i == 6:
                self.matrix[8][7] = bit
            else:
                self.matrix[8][8] = bit

    def _write_format_bits_split(self, format_bits: int):
        """Write format bits in split locations (top-right, bottom-left)"""
        # Simplified implementation
        pass


# Test cases

def test_matrix_initialization():
    """Test QRMatrixGenerator initialization"""
    gen = QRMatrixGenerator()
    assert gen.size == DEFAULT_VERSION.module_count
    assert gen.meta.version_id == DEFAULT_VERSION.version_id


def test_finder_pattern_placement():
    """Test that finder patterns are placed correctly"""
    gen = QRMatrixGenerator()
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]
    gen._place_finder_patterns()

    # Check top-left finder (0,0)
    # Should be 7×7 with specific pattern
    assert gen.matrix[0][0] == gen.MODULE_DARK  # Top-left corner
    assert gen.matrix[0][6] == gen.MODULE_DARK  # Top-right of finder
    assert gen.matrix[6][0] == gen.MODULE_DARK  # Bottom-left of finder
    assert gen.matrix[6][6] == gen.MODULE_DARK  # Bottom-right of finder
    assert gen.matrix[3][3] == gen.MODULE_DARK  # Center

    # Check that separators area is correct
    assert gen.matrix[1][1] == gen.MODULE_LIGHT  # Inner light area


def test_timing_patterns():
    """Test timing pattern placement"""
    gen = QRMatrixGenerator()
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]
    gen._place_timing_patterns()

    # Row 6 should alternate starting with dark (even columns)
    assert gen.matrix[6][8] == gen.MODULE_DARK   # col 8 (even)
    assert gen.matrix[6][9] == gen.MODULE_LIGHT  # col 9 (odd)
    assert gen.matrix[6][10] == gen.MODULE_DARK  # col 10 (even)

    # Column 6 should alternate
    assert gen.matrix[8][6] == gen.MODULE_DARK   # row 8 (even)
    assert gen.matrix[9][6] == gen.MODULE_LIGHT  # row 9 (odd)


def test_alignment_pattern():
    """Test alignment pattern placement using descriptor metadata"""
    gen = QRMatrixGenerator()
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]

    valid_positions = [
        (x, y)
        for y in gen.alignment_centers
        for x in gen.alignment_centers
        if not gen._alignment_overlaps_finder(x, y)
    ]
    assert valid_positions, "Expected at least one valid alignment position"

    for center_x, center_y in valid_positions:
        gen._place_single_alignment(center_x, center_y)

    center_x, center_y = valid_positions[-1]

    # Center should be dark
    assert gen.matrix[center_y][center_x] == gen.MODULE_DARK

    # Corners of 5×5 should be dark
    assert gen.matrix[center_y - 2][center_x - 2] == gen.MODULE_DARK
    assert gen.matrix[center_y - 2][center_x + 2] == gen.MODULE_DARK
    assert gen.matrix[center_y + 2][center_x - 2] == gen.MODULE_DARK
    assert gen.matrix[center_y + 2][center_x + 2] == gen.MODULE_DARK


def test_mask_patterns():
    """Test that all 8 mask patterns work"""
    gen = QRMatrixGenerator()

    for mask_idx in range(8):
        # Should not raise exception
        result = gen._should_invert_mask(mask_idx, 10, 10)
        assert isinstance(result, bool)


def test_reserved_detection():
    """Test that reserved areas are correctly identified"""
    gen = QRMatrixGenerator()
    gen.matrix = [[gen.MODULE_LIGHT for _ in range(gen.size)] for _ in range(gen.size)]

    # Finder areas should be reserved
    assert gen._is_reserved(0, 0) == True  # Top-left finder
    assert gen._is_reserved(0, 28) == True  # Top-right finder
    assert gen._is_reserved(28, 0) == True  # Bottom-left finder

    # Timing should be reserved
    assert gen._is_reserved(6, 15) == True  # Timing row
    assert gen._is_reserved(15, 6) == True  # Timing column

    # Alignment should be reserved
    assert gen._is_reserved(20, 20) == True  # Alignment center

    # Data area should not be reserved
    assert gen._is_reserved(15, 15) == False


def test_generate_complete_matrix():
    """Test generating complete matrix from codewords"""
    gen = QRMatrixGenerator()

    # Create test codewords for descriptor data size
    codewords = list(range(gen.total_codewords))

    # Generate matrix
    matrix = gen.generate(codewords)

    # Should match descriptor dimensions
    assert len(matrix) == gen.size
    assert all(len(row) == gen.size for row in matrix)

    # All modules should be 0 or 1 (not reserved markers)
    assert all(all(m in [0, 1] for m in row) for row in matrix)


def test_generate_with_real_data(sample_urls):
    """Test generating QR matrix with real encoded data"""
    from tests.qr.test_alphanumeric import AlphanumericEncoder
    from tests.qr.test_ecc import QRReedSolomon

    # Encode URL
    encoder = AlphanumericEncoder()
    url = sample_urls[0]
    data = encoder.encode(url)

    # Generate ECC
    rs = QRReedSolomon()
    ecc = rs.generate_ecc(data)

    # Combine
    codewords = data + ecc

    # Generate matrix
    gen = QRMatrixGenerator()
    matrix = gen.generate(codewords)

    # Verify
    assert len(matrix) == gen.size
    assert len(matrix[0]) == gen.size

    # Print first few rows for visual inspection
    print("\nGenerated QR Matrix (first 10 rows):")
    for i, row in enumerate(matrix[:10]):
        row_str = ''.join('█' if m else ' ' for m in row)
        print(f"  {row_str}")


def test_penalty_calculation():
    """Test penalty score calculation"""
    gen = QRMatrixGenerator()

    # Create test matrix (all same color = high penalty)
    all_dark = [[1 for _ in range(gen.size)] for _ in range(gen.size)]
    penalty_dark = gen._calculate_penalty(all_dark)

    # Should have high penalty due to consecutive and balance
    assert penalty_dark > 0

    # Checkerboard pattern (lower penalty)
    checkerboard = [[(row + col) % 2 for col in range(gen.size)] for row in range(gen.size)]
    penalty_check = gen._calculate_penalty(checkerboard)

    # Checkerboard should have lower penalty than solid
    assert penalty_check < penalty_dark


if __name__ == "__main__":
    # Quick visual test
    from tests.qr.test_alphanumeric import AlphanumericEncoder
    from tests.qr.test_ecc import QRReedSolomon

    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()
    gen = QRMatrixGenerator()

    url = "HTTP://GBQR.US/GAME01/AB/001C4EX"
    data = encoder.encode(url)
    ecc = rs.generate_ecc(data)
    codewords = data + ecc

    matrix = gen.generate(codewords)

    print(f"Generated QR Code for: {url}")
    print(f"Matrix size: {len(matrix)}×{len(matrix[0])}")
    print()
    print("QR Code:")
    for row in matrix:
        print(''.join('██' if m else '  ' for m in row))
