#!/usr/bin/env python3
"""
Compare expected QR matrix (from test_qr_matrix.asm) with actual ASM output.
Helps diagnose corruption patterns in matrix generation.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.test_matrix_integrity import wait_for_matrix_ready, ADDR_WQRMATRIX, MATRIX_SIZE_V3

# Expected matrix from data/qr/test_qr_matrix.asm
EXPECTED_MATRIX = bytes([
    0xFE, 0xCC, 0xEB, 0xFC, 0x15, 0xDD, 0x50, 0x6E, 0xBB, 0xBE, 0xBB, 0x74, 0xEE, 0xC5, 0xDB, 0xAA,
    0x22, 0x2E, 0xC1, 0x62, 0x2D, 0x07, 0xFA, 0xAA, 0xAF, 0xE0, 0x1D, 0xDE, 0x00, 0x23, 0xB3, 0x2B,
    0xBE, 0xE9, 0x99, 0xAF, 0x6B, 0xD1, 0x17, 0xFD, 0xA1, 0x22, 0x29, 0x4B, 0xA8, 0x89, 0xDD, 0xB2,
    0x8E, 0xE3, 0xDE, 0x0F, 0xEE, 0xB4, 0xFD, 0xB5, 0xDE, 0x97, 0x13, 0xF3, 0x2A, 0xC0, 0x89, 0x99,
    0x87, 0xEE, 0xD1, 0x11, 0xC0, 0x80, 0x22, 0x1F, 0x8A, 0x6E, 0x89, 0xFA, 0x80, 0x7E, 0xEC, 0x77,
    0xFA, 0x6E, 0xAB, 0xB0, 0x4D, 0xDF, 0x1E, 0xBA, 0x33, 0x3F, 0xED, 0xD0, 0x99, 0x69, 0x2E, 0xA1,
    0x14, 0x9B, 0x04, 0xE2, 0x34, 0xBF, 0xE2, 0x89, 0x9C, 0x80
])


def binary_diff(expected, actual):
    """Show bit-level differences between two byte arrays"""
    print("\n" + "=" * 80)
    print("BINARY DIFF (Bit-level comparison)")
    print("=" * 80)

    for i, (exp, act) in enumerate(zip(expected, actual)):
        if exp != act:
            exp_bin = format(exp, '08b')
            act_bin = format(act, '08b')

            # Show which bits differ
            diff_marker = ''.join('^' if e != a else ' ' for e, a in zip(exp_bin, act_bin))

            print(f"Byte {i:3d}:")
            print(f"  Expected: 0x{exp:02X} = {exp_bin}")
            print(f"  Actual:   0x{act:02X} = {act_bin}")
            print(f"  Diff:          {diff_marker}")

            if i >= 10:  # Limit output
                remaining = sum(1 for e, a in zip(expected[i:], actual[i:]) if e != a)
                print(f"\n... {remaining} more mismatches (showing first 10 only)")
                break


def analyze_corruption_pattern(expected, actual):
    """Analyze what kind of corruption is happening"""
    print("\n" + "=" * 80)
    print("CORRUPTION PATTERN ANALYSIS")
    print("=" * 80)

    mismatches = []
    for i, (exp, act) in enumerate(zip(expected, actual)):
        if exp != act:
            mismatches.append((i, exp, act, exp ^ act))

    print(f"\nTotal mismatches: {len(mismatches)}/{len(expected)} ({100*len(mismatches)/len(expected):.1f}%)")

    if not mismatches:
        print("✅ PERFECT MATCH!")
        return

    # Check for patterns
    xor_values = [xor for _, _, _, xor in mismatches]

    print(f"\nFirst mismatch at byte: {mismatches[0][0]}")
    print(f"Last correct byte: {mismatches[0][0] - 1}")

    # Check if XOR values are consistent (would indicate systematic bit shift/inversion)
    if len(set(xor_values)) == 1:
        print(f"\n⚠️ All corrupted bytes XORed with same value: 0x{xor_values[0]:02X}")
        print("   This suggests systematic bit inversion/mask error")

    # Check for bit shift pattern
    bit_flips = [bin(xor).count('1') for xor in xor_values]
    avg_flips = sum(bit_flips) / len(bit_flips)
    print(f"\nAverage bit flips per corrupted byte: {avg_flips:.2f}")

    if avg_flips < 2:
        print("   → Suggests single-bit errors (addressing issue?)")
    elif avg_flips > 6:
        print("   → Suggests byte inversion (mask issue?)")
    else:
        print("   → Suggests multi-bit corruption (logic error?)")


def hex_dump_comparison(expected, actual, context=16):
    """Show hex dump comparison"""
    print("\n" + "=" * 80)
    print("HEX DUMP COMPARISON")
    print("=" * 80)

    # Find first mismatch
    first_mismatch = next((i for i, (e, a) in enumerate(zip(expected, actual)) if e != a), None)

    if first_mismatch is None:
        print("✅ PERFECT MATCH!")
        return

    # Show context around first mismatch
    start = max(0, first_mismatch - context)
    end = min(len(expected), first_mismatch + context * 3)

    print(f"\nShowing bytes {start}-{end} (first mismatch at {first_mismatch}):\n")
    print("Offset  Expected                            Actual")
    print("-" * 80)

    for i in range(start, end, 16):
        exp_chunk = expected[i:i+16]
        act_chunk = actual[i:i+16]

        exp_hex = ' '.join(f'{b:02X}' for b in exp_chunk)
        act_hex = ' '.join(f'{b:02X}' for b in act_chunk)

        # Mark differences
        marker = ' ' * 8
        for j, (e, a) in enumerate(zip(exp_chunk, act_chunk)):
            if e != a:
                marker += '^^'
            else:
                marker += '  '
            if j < len(exp_chunk) - 1:
                marker += ' '

        print(f"{i:04X}    {exp_hex:<48}")
        print(f"        {act_hex:<48}")
        if '^^' in marker:
            print(marker)
        print()


def main():
    rom_path = Path(__file__).parent.parent / "qr_test_v3.gbc"

    if not rom_path.exists():
        print(f"❌ ROM not found: {rom_path}")
        print("   Run: make test-rom-v3")
        return 1

    print("Loading ROM and running matrix generation...")

    with GameBoyTestHarness(rom_path, headless=True) as harness:
        # Wait for matrix generation
        result = wait_for_matrix_ready(harness, max_frames=900, check_interval=10)

        if not result.success:
            print(f"❌ Matrix generation didn't complete in {result.frames_elapsed} frames")
            return 1

        print(f"✅ Matrix generation completed in {result.frames_elapsed} frames")

        # Read actual matrix from WRAM
        actual_matrix = harness.read_memory(ADDR_WQRMATRIX, MATRIX_SIZE_V3)

        # Compare
        hex_dump_comparison(EXPECTED_MATRIX, actual_matrix)
        analyze_corruption_pattern(EXPECTED_MATRIX, actual_matrix)
        binary_diff(EXPECTED_MATRIX, actual_matrix)

    return 0


if __name__ == "__main__":
    sys.exit(main())
