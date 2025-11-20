#!/usr/bin/env python3
"""
Debug script to verify timing patterns in generated QR codes.
Compares Python reference implementation against ASM output.
"""

import sys
sys.path.insert(0, 'tests/qr')
sys.path.insert(0, 'tools')

from test_matrix import QRMatrixGenerator
from qr_version_metadata import get_version

# Test URL: HTTP://GBQR.US/GAME01/ABC4/001C4E
# TestFull_Bulbasaur from test_fixtures_v3.asm (70 bytes total: 55 data + 15 ECC)
CODEWORDS_HEX = (
    '21031AA65F9FCFA099D358BCF9D84EC160E6F8F0028814B8EC11EC11EC11EC11'
    'EC11EC11EC11EC11EC11EC11EC11EC11EC11EC11EC11ECBBEB50D038C878D02B'
    '1651EF00880B'
)

# Read ASM output from test ROM
ASM_MATRIX_HEX = 'FECCEBFC15DD506EBBBE'  # First 10 bytes from test output

def main():
    # Get V3 metadata
    meta = get_version(3)

    # Generate expected matrix with mask 0
    gen = QRMatrixGenerator(version_meta=meta)

    # Load codewords (55 data + 15 ECC = 70 total)
    codewords = list(bytes.fromhex(CODEWORDS_HEX))

    print(f"Generating QR matrix for V3 (29x29 modules)")
    print(f"Total codewords: {len(codewords)} bytes")
    print()

    # Generate matrix
    matrix = gen.generate(codewords)

    # Check timing patterns
    print("=" * 60)
    print("TIMING PATTERN VALIDATION")
    print("=" * 60)

    # Row 6 (horizontal timing)
    print("\nRow 6 (horizontal timing pattern):")
    print("Expected: Dark at even columns (8,10,12...), Light at odd (9,11,13...)")
    print("Visual: ", end='')
    row6_errors = []
    for col in range(29):
        module = matrix[6][col]
        print('█' if module else ' ', end='')

        # Check timing pattern area (cols 8-20)
        if 8 <= col <= 20:
            expected_dark = (col % 2 == 0)
            if module != expected_dark:
                row6_errors.append((col, expected_dark, module))
    print()

    if row6_errors:
        print(f"❌ Found {len(row6_errors)} errors in row 6:")
        for col, expected, actual in row6_errors:
            print(f"   Col {col:2d}: expected {'DARK' if expected else 'LIGHT'}, got {'DARK' if actual else 'LIGHT'}")
    else:
        print("✓ Row 6 timing pattern correct!")

    # Col 6 (vertical timing)
    print("\nCol 6 (vertical timing pattern):")
    print("Expected: Dark at even rows (8,10,12...), Light at odd (9,11,13...)")
    print("Visual: ", end='')
    col6_errors = []
    for row in range(29):
        module = matrix[row][6]
        print('█' if module else ' ', end='')

        # Check timing pattern area (rows 8-20)
        if 8 <= row <= 20:
            expected_dark = (row % 2 == 0)
            if module != expected_dark:
                col6_errors.append((row, expected_dark, module))
    print()

    if col6_errors:
        print(f"❌ Found {len(col6_errors)} errors in col 6:")
        for row, expected, actual in col6_errors:
            print(f"   Row {row:2d}: expected {'DARK' if expected else 'LIGHT'}, got {'DARK' if actual else 'LIGHT'}")
    else:
        print("✓ Col 6 timing pattern correct!")

    # Print full matrix
    print("\n" + "=" * 60)
    print("FULL EXPECTED MATRIX (29x29)")
    print("=" * 60)
    for row in range(29):
        print(f"Row {row:2d}: ", end='')
        for col in range(29):
            module = matrix[row][col]
            print('█' if module else ' ', end='')
        print()

    # Convert to packed bytes for comparison with ASM
    print("\n" + "=" * 60)
    print("PACKED BYTE FORMAT (for ASM comparison)")
    print("=" * 60)

    packed = []
    for row in range(29):
        row_bits = 0
        for col in range(29):
            if matrix[row][col]:
                row_bits |= (1 << (28 - col))

        # Pack into bytes (29 bits -> 4 bytes per row, MSB first)
        for byte_idx in range(4):
            if byte_idx < 3:
                # First 3 bytes: 8 bits each
                shift = 21 - (byte_idx * 8)
                packed.append((row_bits >> shift) & 0xFF)
            else:
                # 4th byte: only 5 bits (bits 4-0)
                packed.append((row_bits & 0x1F) << 3)

    # Print first 20 bytes
    print("First 20 bytes (hex):")
    hex_str = ''.join(f'{b:02X}' for b in packed[:20])
    print(f"  Python: {hex_str}")
    print(f"  ASM:    {ASM_MATRIX_HEX}")

    # Compare
    asm_bytes = bytes.fromhex(ASM_MATRIX_HEX)
    mismatches = 0
    for i in range(min(len(asm_bytes), len(packed))):
        if packed[i] != asm_bytes[i]:
            print(f"  Byte {i:2d}: Python=0x{packed[i]:02X} ASM=0x{asm_bytes[i]:02X} ❌")
            mismatches += 1

    if mismatches == 0:
        print("✓ All compared bytes match!")
    else:
        print(f"❌ {mismatches} byte(s) differ")

if __name__ == '__main__':
    main()
