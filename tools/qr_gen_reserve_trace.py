#!/usr/bin/env python3
"""
Generate Python reference trace for IsModuleReserved calls during zigzag data placement.

This simulates the exact zigzag traversal order and checks if each position is reserved,
matching the logic in PlaceDataModules (engine/qr/qr_matrix_data.asm).
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tests.qr.test_matrix import QRMatrixGenerator
from tools.qr_version_metadata import get_version

version = get_version(3)
gen = QRMatrixGenerator(version)

# Initialize matrix with fixed patterns (to get correct reserved positions)
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon

url = 'HTTP://GBQR.US/GAME01/AB/001C4EX'
encoder = AlphanumericEncoder()
data_codewords = encoder.encode(url)
while len(data_codewords) < version.data_codewords:
    data_codewords.append(0xEC if len(data_codewords) % 2 == 0 else 0x11)

ecc = QRReedSolomon(version_id=3)
ecc_codewords = ecc.generate_ecc(data_codewords)
all_codewords = data_codewords + ecc_codewords

# Initialize matrix
gen.matrix = [[False] * gen.size for _ in range(gen.size)]

# Place fixed patterns (this sets up reserved positions correctly)
gen._place_finder_patterns()
gen._place_separators()
gen._place_alignment_patterns()
gen._place_timing_patterns()
gen._reserve_format_areas()

# Place dark module manually (row 4*version+9, col 8)
# For V3: row = 4*3+9 = 21, col = 8
dark_row = 4 * 3 + 9
gen.matrix[dark_row][8] = True

# Simulate zigzag without actually placing data
print("First 30 IsModuleReserved calls in zigzag order:")
print("(row, col, is_reserved)")
print()

col = 28
direction = -1
call_count = 0

while col > 0 and call_count < 30:
    if col == 6:
        col -= 1

    for i in range(29):
        if direction == -1:  # Going up
            row = 28 - i
        else:  # Going down
            row = i

        # Try right column first, then left
        for c in [col, col - 1]:
            if c < 0:
                continue

            is_reserved = gen._is_reserved(row, c)
            res_str = "RESERVED" if is_reserved else "DATA     "
            print(f"{call_count:2d}: ({row:2d},{c:2d}) -> {res_str}")
            call_count += 1
            if call_count >= 30:
                break
        if call_count >= 30:
            break

    direction = -direction
    col -= 2
