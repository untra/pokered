#!/usr/bin/env python3
"""
Check if wQRMatrix has ECC bytes after polynomial division.
This will help us determine if the bug is in:
1. The polynomial division (produces wrong/zero ECC)
2. The copy-back from wQRMatrix to wQRCodewords
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from gb_harness import GameBoyTestHarness

def test_matrix_ecc():
    """Check wQRMatrix for ECC bytes"""

    harness = GameBoyTestHarness('qr_test_v3.gbc', headless=True)
    harness.tick(frames=180)

    # wQRMatrix is at 0xC087 (from symbol file)
    matrix_addr = 0xC087
    print(f"wQRMatrix address: 0x{matrix_addr:04X}")

    # Read wQRMatrixSnapshot1 (snapshot taken INSIDE GenerateECC before copy-back)
    snapshot_addr = 0xC17A  # From symbol file
    matrix_ecc = harness.read_memory(snapshot_addr, length=15)

    print(f"\nwQRMatrix[55-69] (should be ECC bytes):")
    hex_str = ' '.join(f'{b:02X}' for b in matrix_ecc)
    print(f"  Actual: {hex_str}")

    expected_ecc = [
        0xBB, 0xEB, 0x50, 0xD0, 0x38, 0xC8, 0x78, 0xD0,
        0x2B, 0x16, 0x51, 0xEF, 0x00, 0x88, 0x0B
    ]
    hex_str = ' '.join(f'{b:02X}' for b in expected_ecc)
    print(f"  Expected: {hex_str}")

    if all(b == 0 for b in matrix_ecc):
        print("\n❌ wQRMatrix ECC bytes are ALL ZERO!")
        print("   BUG IS IN POLYNOMIAL DIVISION (not copy-back)")
        harness.close()
        sys.exit(1)
    elif matrix_ecc == expected_ecc:
        print("\n✅ wQRMatrix has CORRECT ECC bytes!")
        print("   BUG IS IN COPY-BACK LOGIC")
        harness.close()
        sys.exit(2)  # Different exit code
    else:
        print("\n⚠️  wQRMatrix has NON-ZERO ECC but they don't match")
        print("   BUG IS IN POLYNOMIAL DIVISION ALGORITHM")
        differences = sum(1 for i in range(15) if matrix_ecc[i] != expected_ecc[i])
        print(f"   Differences: {differences}/15 bytes")
        harness.close()
        sys.exit(3)

if __name__ == '__main__':
    test_matrix_ecc()
