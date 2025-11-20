#!/usr/bin/env python3
"""
Extract actual ASM placement coordinates from wQRDebugCoords buffer.

This dumps the first 20 coordinates that the ASM zigzag algorithm
actually placed, then compares them with Python's expected sequence.
"""

from tests.qr.gb_harness import GameBoyTestHarness
from pathlib import Path

# Symbol addresses (from qr_test_v3.sym)
WQR_DEBUG_COORDS = 0xC178  # First 20 placements (40 bytes: row,col pairs)
WQR_MATRIX = 0xC0CD

ROM_PATH = Path("qr_test_v3.gbc")


def python_expected_coords():
    """Generate Python's expected first 20 placement coordinates."""
    module_count = 29
    col = module_count - 1  # 28
    direction = -1  # -1 = up, +1 = down

    def is_reserved(row, col):
        # Finders (7x7 + 1 separator = 9x9)
        if row < 9 and col < 9:
            return True
        if row < 9 and col >= 21:
            return True
        if row >= 21 and col < 9:
            return True
        # Timing
        if row == 6 or col == 6:
            return True
        # Alignment (5x5 centered at 22, 22)
        if abs(row - 22) <= 2 and abs(col - 22) <= 2:
            return True
        # Format info
        if row == 8 and col < 9:
            return True
        if col == 8 and row < 9:
            return True
        if row == 8 and col >= 21:
            return True
        if col == 8 and row >= 22:
            return True
        return False

    placements = []

    while col > 0 and len(placements) < 20:
        # Skip timing column
        if col == 6:
            col -= 1

        # Process strip
        for _ in range(module_count):
            if len(placements) >= 20:
                break

            # Calculate row
            if direction == -1:  # Going up
                row = module_count - 1 - _
            else:  # Going down
                row = _

            # Try right column, then left column
            for c in [col, col - 1]:
                if len(placements) >= 20:
                    break
                if not is_reserved(row, c):
                    placements.append((row, c))

        # Next strip
        col -= 2
        direction *= -1

    return placements


def extract_asm_coords():
    """Extract actual ASM coordinates from emulator."""
    print("Running test ROM in emulator...")

    with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
        # Run for sufficient frames
        wait_frames = 6000
        harness.tick(wait_frames)

        # Extract debug coordinate buffer (40 bytes = 20 placements)
        coords_bytes = harness.read_memory(WQR_DEBUG_COORDS, 40)

        # Parse into (row, col) pairs
        coords = []
        for i in range(0, 40, 2):
            row = coords_bytes[i]
            col = coords_bytes[i + 1]
            coords.append((row, col))

        return coords


def main():
    print("="*70)
    print(" ASM COORDINATE EXTRACTION & COMPARISON")
    print("="*70)

    # Get expected coordinates from Python
    print("\n1. Generating Python expected coordinates...")
    python_coords = python_expected_coords()

    print(f"   ✓ Generated {len(python_coords)} expected placements")
    print("\n   Expected first 20 placements:")
    for i, (row, col) in enumerate(python_coords):
        print(f"   {i:2d}: ({row:2d}, {col:2d})")

    # Extract actual ASM coordinates
    print("\n2. Extracting ASM coordinates from emulator...")
    asm_coords = extract_asm_coords()

    print(f"   ✓ Extracted {len(asm_coords)} placements")
    print("\n   ASM actual first 20 placements:")
    for i, (row, col) in enumerate(asm_coords):
        print(f"   {i:2d}: ({row:2d}, {col:2d})")

    # Compare
    print("\n" + "="*70)
    print(" COMPARISON")
    print("="*70)

    mismatches = []
    for i, (expected, actual) in enumerate(zip(python_coords, asm_coords)):
        exp_row, exp_col = expected
        act_row, act_col = actual

        if expected != actual:
            mismatches.append({
                'index': i,
                'expected': expected,
                'actual': actual
            })

    if mismatches:
        print(f"\n❌ Found {len(mismatches)} mismatches!\n")

        print("Index | Expected (r,c) | ASM Actual (r,c) | Status")
        print("-" * 60)

        for i in range(len(python_coords)):
            exp = python_coords[i]
            act = asm_coords[i]

            match_str = "✓" if exp == act else "✗ MISMATCH"
            exp_str = f"({exp[0]:2d}, {exp[1]:2d})"
            act_str = f"({act[0]:2d}, {act[1]:2d})"

            print(f"{i:5d} | {exp_str:14s} | {act_str:16s} | {match_str}")

        # Analyze pattern
        print("\n" + "="*70)
        print(" ANALYSIS")
        print("="*70)

        if mismatches[0]['index'] == 0:
            print("\n⚠️  FIRST PLACEMENT IS WRONG!")
            print(f"   Expected: {mismatches[0]['expected']}")
            print(f"   Got:      {mismatches[0]['actual']}")
            print("\n   This means the zigzag loop is starting at the wrong position.")
            print("   Check column initialization in PlaceDataModules.")
        else:
            print(f"\n⚠️  First mismatch at index {mismatches[0]['index']}")
            print(f"   Expected: {mismatches[0]['expected']}")
            print(f"   Got:      {mismatches[0]['actual']}")
            print("\n   This suggests a mid-traversal bug (direction flip, column skip, etc.)")

        # Check if it's an offset pattern
        if len(mismatches) > 5:
            offsets = [m['index'] for m in mismatches]
            if offsets == list(range(offsets[0], len(python_coords))):
                print("\n   PATTERN: All placements after index", offsets[0], "are shifted")
                print("   This indicates a synchronization loss (skipped or extra placement)")

    else:
        print("\n✅ ALL 20 PLACEMENTS MATCH PERFECTLY!")
        print("\n   The zigzag coordinate generation is 100% correct.")
        print("   The bug must be in bit extraction or module setting.")

    print("\n" + "="*70)


if __name__ == "__main__":
    main()
