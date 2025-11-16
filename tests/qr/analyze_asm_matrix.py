#!/usr/bin/env python3
"""
Analyze ASM matrix output from test ROM snapshot.
Extract timing patterns and compare with Python reference.
"""

import sys
sys.path.insert(0, 'tests/qr')
sys.path.insert(0, 'tools')

from test_matrix import QRMatrixGenerator
from qr_version_metadata import get_version

# ASM matrix output from test_output/debug/claude_snapshot_v3.txt
ASM_MATRIX_HEX = (
    'FEB3A3FC158950'
    '6EB120BB74CD65DBAC'
    'C3AEC12661'
    '07FAAAAFE01A820023940'
    '3B8AE22AF53CBBFFD63866945B491DDB04'
    '9D3DCE8ACB4E12F8A974B1EEAC2C42287F7BDB9C0408'
    '65F88BF91FA8059DC77FA8CABB0488B1EBAEFFEEDD2E269'
    '2EBDBC9B048A74BFE0519C80'
)

# Expected matrix (from test_fixtures_v3.asm)
EXPECTED_HEX = (
    'FECCEBFC15DD506EBBBEBB74EEC5DBAA222EC162'
    '2D07FAAAAFE01DDE0023B32BBEE999AF6BD117FDA122294BA889DDB2'
    '8EE3DE0FEEB4FDB5DE9713F32AC0899987EED111C080221F8A6E89FA'
    '807EEEC77FA6EABB04DDF1EBA333FEDD09969'
    '2EA1149B04E234BFE2899C80'
)

# Expected codewords (55 data + 15 ECC = 70 total)
CODEWORDS_HEX = (
    '21031AA65F9FCFA099D358BCF9D84EC160E6F8F0028814B8EC11EC11EC11EC11'
    'EC11EC11EC11EC11EC11EC11EC11EC11EC11EC11EC11ECBBEB50D038C878D02B'
    '1651EF00880B'
)

def hex_to_matrix(hex_str):
    """Convert packed hex string to 29x29 matrix"""
    bytes_data = bytes.fromhex(hex_str)

    matrix = []
    bit_index = 0

    for row in range(29):
        row_data = []
        for col in range(29):
            byte_idx = bit_index // 8
            bit_pos = 7 - (bit_index % 8)

            if byte_idx < len(bytes_data):
                bit = (bytes_data[byte_idx] >> bit_pos) & 1
                row_data.append(bit)
            else:
                row_data.append(0)

            bit_index += 1
        matrix.append(row_data)

    return matrix

def check_timing_patterns(matrix, label):
    """Check if timing patterns are correct"""
    print(f"\n{'='*60}")
    print(f"{label} - TIMING PATTERN CHECK")
    print(f"{'='*60}")

    # Row 6 (horizontal timing)
    print("\nRow 6 (horizontal timing - should alternate dark/light):")
    print("Visual: ", end='')
    row6_errors = []
    for col in range(29):
        module = matrix[6][col]
        print('█' if module else ' ', end='')

        # Check timing area (cols 8-20)
        if 8 <= col <= 20:
            expected_dark = (col % 2 == 0)
            if module != expected_dark:
                row6_errors.append((col, expected_dark, module))
    print()

    if row6_errors:
        print(f"❌ {len(row6_errors)} errors in row 6:")
        for col, expected, actual in row6_errors[:5]:
            print(f"   Col {col:2d}: expected {'DARK' if expected else 'LIGHT'}, got {'DARK' if actual else 'LIGHT'}")
        if len(row6_errors) > 5:
            print(f"   ... and {len(row6_errors) - 5} more errors")
    else:
        print("✓ Row 6 timing pattern CORRECT!")

    # Col 6 (vertical timing)
    print("\nCol 6 (vertical timing - should alternate dark/light):")
    print("Visual: ", end='')
    col6_errors = []
    for row in range(29):
        module = matrix[row][6]
        print('█' if module else ' ', end='')

        # Check timing area (rows 8-20)
        if 8 <= row <= 20:
            expected_dark = (row % 2 == 0)
            if module != expected_dark:
                col6_errors.append((row, expected_dark, module))
    print()

    if col6_errors:
        print(f"❌ {len(col6_errors)} errors in col 6:")
        for row, expected, actual in col6_errors[:5]:
            print(f"   Row {row:2d}: expected {'DARK' if expected else 'LIGHT'}, got {'DARK' if actual else 'LIGHT'}")
        if len(col6_errors) > 5:
            print(f"   ... and {len(col6_errors) - 5} more errors")
    else:
        print("✓ Col 6 timing pattern CORRECT!")

    return len(row6_errors) == 0 and len(col6_errors) == 0

def compare_matrices(expected, asm, first_n_bytes=20):
    """Compare matrices byte by byte"""
    print(f"\n{'='*60}")
    print(f"BYTE-LEVEL COMPARISON")
    print(f"{'='*60}")

    exp_bytes = bytes.fromhex(expected)
    asm_bytes = bytes.fromhex(asm)

    mismatches = []
    for i in range(min(len(exp_bytes), len(asm_bytes))):
        if exp_bytes[i] != asm_bytes[i]:
            mismatches.append(i)

    print(f"\nFirst {first_n_bytes} bytes:")
    print(f"Expected: {expected[:first_n_bytes*2]}")
    print(f"ASM:      {asm[:first_n_bytes*2]}")
    print()

    if mismatches:
        print(f"❌ {len(mismatches)}/106 bytes differ")
        print("\nFirst 10 mismatches:")
        for i in mismatches[:10]:
            exp = exp_bytes[i]
            got = asm_bytes[i]
            print(f"  Byte {i:3d}: Expected 0x{exp:02X} ({exp:08b}), Got 0x{got:02X} ({got:08b})")
    else:
        print("✓ All bytes match!")

    return len(mismatches)

def main():
    # Generate expected matrix
    meta = get_version(3)
    gen = QRMatrixGenerator(version_meta=meta)
    codewords = list(bytes.fromhex(CODEWORDS_HEX))
    expected_matrix = gen.generate(codewords)

    # Parse ASM matrix
    asm_matrix = hex_to_matrix(ASM_MATRIX_HEX)

    # Check timing patterns
    print("\n" + "="*60)
    print("EXPECTED MATRIX (Python Reference)")
    print("="*60)
    exp_timing_ok = check_timing_patterns(expected_matrix, "EXPECTED")

    print("\n" + "="*60)
    print("ASM MATRIX (From Game Boy)")
    print("="*60)
    asm_timing_ok = check_timing_patterns(asm_matrix, "ASM")

    # Compare byte-level
    error_count = compare_matrices(EXPECTED_HEX, ASM_MATRIX_HEX)

    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"Expected timing patterns: {'✓ CORRECT' if exp_timing_ok else '❌ BROKEN'}")
    print(f"ASM timing patterns:      {'✓ CORRECT' if asm_timing_ok else '❌ BROKEN'}")
    print(f"Byte differences:         {error_count}/106 bytes ({error_count/106*100:.1f}%)")

    if asm_timing_ok:
        print("\n✅ TIMING PATTERNS ARE NOW PRESENT!")
        print("   The wQRPairCount fix worked!")
    else:
        print("\n❌ Timing patterns still missing")

    if error_count > 0:
        print(f"\n⚠️  Still have {error_count} byte errors to debug")
        print("   Likely issues:")
        print("   - Data placement zigzag algorithm")
        print("   - Bit ordering within bytes")
        print("   - Column traversal order")

if __name__ == '__main__':
    main()
