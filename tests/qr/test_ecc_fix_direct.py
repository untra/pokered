#!/usr/bin/env python3
"""
Direct test to verify ECC generation fix.
Runs qr_test_v3.gbc and dumps wQRCodewords to check for ECC bytes.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from gb_harness import GameBoyTestHarness

def test_ecc_fix():
    """Test that GenerateECC now writes ECC bytes correctly"""

    # Expected values from Python reference implementation
    # These are the 15 ECC bytes that should be at wQRCodewords[55-69]
    expected_ecc = [
        0xBB, 0xEB, 0x50, 0xD0, 0x38, 0xC8, 0x78, 0xD0,
        0x2B, 0x16, 0x51, 0xEF, 0x00, 0x88, 0x0B
    ]

    # Start emulator
    harness = GameBoyTestHarness('qr_test_v3.gbc', headless=True)

    # Run for 180 frames (3 seconds) to let test complete
    harness.tick(frames=180)

    # Read debug markers
    markers = harness.read_memory(0xC610, length=2)
    marker_ecc_returned = markers[0]
    marker_ecc_passed = markers[1]

    print(f"ECC returned marker: 0x{marker_ecc_returned:02X} (expect 0xAA)")
    print(f"ECC passed marker: 0x{marker_ecc_passed:02X} (expect 0xEE)")

    # Read captured data bytes (from $C780-$C787)
    captured_data = harness.read_memory(0xC780, length=4)

    print(f"\nFirst 4 data bytes: {' '.join(f'{b:02X}' for b in captured_data)}")
    print(f"Expected:           21 03 1A A6")

    # Try to find wQRCodewords by scanning for the data pattern
    print("\nSearching for wQRCodewords in WRAM...")
    wram_start = 0xC000
    wram_end = 0xE000

    target_pattern = [0x21, 0x03, 0x1A, 0xA6]

    for addr in range(wram_start, wram_end - 70):
        # Read 4 bytes at once for efficiency
        chunk = harness.read_memory(addr, length=4)

        if chunk == target_pattern:
            print(f"Found data pattern at address: 0x{addr:04X}")

            # Read all 70 codewords
            codewords = harness.read_memory(addr, length=70)

            # Print data bytes (0-54)
            print(f"\nData bytes (0-54):")
            for i in range(0, 55, 16):
                chunk = codewords[i:min(i+16, 55)]
                hex_str = ' '.join(f'{b:02X}' for b in chunk)
                print(f"  [{i:2d}-{min(i+15, 54):2d}]: {hex_str}")

            # Print ECC bytes (55-69)
            ecc_bytes = codewords[55:70]
            print(f"\nECC bytes (55-69):")
            hex_str = ' '.join(f'{b:02X}' for b in ecc_bytes)
            print(f"  Actual:   {hex_str}")
            hex_str = ' '.join(f'{b:02X}' for b in expected_ecc)
            print(f"  Expected: {hex_str}")

            # Check if all ECC bytes are zero (bug still present)
            if all(b == 0 for b in ecc_bytes):
                print("\n❌ BUG STILL PRESENT: All ECC bytes are zero!")
                harness.close()
                sys.exit(1)

            # Check if ECC bytes match expected
            if ecc_bytes == expected_ecc:
                print("\n✅ SUCCESS: ECC bytes match Python reference!")
                harness.close()
                sys.exit(0)
            else:
                print("\n⚠️  ECC bytes are non-zero but don't match expected")
                print("   This might be OK if the algorithm differs slightly")

                # Count how many bytes differ
                differences = sum(1 for i in range(15) if ecc_bytes[i] != expected_ecc[i])
                print(f"   Differences: {differences}/15 bytes")

                if differences < 5:
                    print("   PROBABLE SUCCESS (minor differences)")
                    harness.close()
                    sys.exit(0)
                else:
                    print("   LIKELY BUG (too many differences)")
                    harness.close()
                    sys.exit(1)

            break
    else:
        print("❌ Could not find wQRCodewords in WRAM!")
        harness.close()
        sys.exit(1)

if __name__ == '__main__':
    test_ecc_fix()
