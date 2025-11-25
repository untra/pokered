#!/usr/bin/env python3
"""
Check if data was copied correctly to wQRMatrix before polynomial division.
"""

import sys
import os
import pytest
from pathlib import Path
sys.path.insert(0, os.path.dirname(__file__))
from gb_harness import GameBoyTestHarness

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


def test_matrix_data():
    """Check wQRMatrix data bytes"""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    harness = GameBoyTestHarness(str(ROM_PATH), headless=True)
    harness.tick(frames=180)

    # wQRMatrix is at 0xC087, wQRCodewords is at 0xC040
    matrix_addr = 0xC087
    codewords_addr = 0xC040

    # Read first 55 data bytes from both buffers
    matrix_data = harness.read_memory(matrix_addr, length=55)
    codewords_data = harness.read_memory(codewords_addr, length=55)

    print(f"wQRMatrix data bytes (0-54):")
    for i in range(0, 55, 16):
        chunk = matrix_data[i:min(i+16, 55)]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        print(f"  [{i:2d}-{min(i+15, 54):2d}]: {hex_str}")

    print(f"\nwQRCodewords data bytes (0-54):")
    for i in range(0, 55, 16):
        chunk = codewords_data[i:min(i+16, 55)]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        print(f"  [{i:2d}-{min(i+15, 54):2d}]: {hex_str}")

    if matrix_data == codewords_data:
        print("\n✅ Data was copied correctly to wQRMatrix")
    else:
        print("\n❌ Data copy to wQRMatrix FAILED!")
        differences = sum(1 for i in range(55) if matrix_data[i] != codewords_data[i])
        print(f"   Differences: {differences}/55 bytes")

    harness.close()

if __name__ == '__main__':
    test_matrix_data()
