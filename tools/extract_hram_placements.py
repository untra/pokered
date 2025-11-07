#!/usr/bin/env python3
"""
Extract HRAM Placement Instrumentation

Reads the first N data placements logged by ASM code in HRAM.
The ASM logs placement data to $FFC0+ during PlaceDataModules.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    print("PyBoy not available - cannot extract instrumentation")
    sys.exit(1)


def extract_placements(rom_path, max_placements=30):
    """Extract placement instrumentation from HRAM after running ROM."""

    print(f"Running ROM: {rom_path}")
    print("Waiting for QR generation to complete...")
    print()

    with GameBoyTestHarness(rom_path) as harness:
        # Wait for generation to complete (breadcrumb at 0xC613)
        max_frames = 1000
        for frame in range(max_frames):
            harness.tick(frames=1)
            if harness.read_memory(0xC613) == 0xFF:
                print(f"QR generation complete after {frame} frames")
                break
        else:
            print(f"WARNING: QR generation didn't complete in {max_frames} frames")
            return []

        # Give it a bit more time
        harness.tick(frames=30)

        # Read HRAM placement log
        # Format: Each placement is 2 bytes: (row, col)
        # Stored at $FFC0+ for first 20 placements (actual placements, not reserve checks)
        HRAM_BASE = 0xFFC0
        BYTES_PER_PLACEMENT = 2

        placements = []
        for i in range(min(max_placements, 20)):  # ASM only logs first 20
            offset = HRAM_BASE + (i * BYTES_PER_PLACEMENT)
            row = harness.read_memory(offset)
            col = harness.read_memory(offset + 1)

            # Check if this is a valid placement (row/col in range)
            if row < 29 and col < 29:
                placements.append({
                    'index': i,
                    'row': row,
                    'col': col
                })
            else:
                # Uninitialized or invalid data
                break

        return placements


def main():
    rom_path = Path(__file__).parent.parent / "qr_test_v3.gbc"
    if not rom_path.exists():
        print(f"ROM not found: {rom_path}")
        print("Run 'make test-rom-v3' first")
        return 1

    placements = extract_placements(rom_path, max_placements=30)

    if not placements:
        print("No placement data extracted")
        return 1

    # Print results
    print()
    print("ASM Placement Data from HRAM:")
    print("=" * 70)
    print(f"{'Idx':>3} {'Row':>3} {'Col':>3}")
    print("-" * 70)

    for p in placements:
        print(f"{p['index']:3d} {p['row']:3d} {p['col']:3d}")

    print("=" * 70)
    print(f"\nTotal placements extracted: {len(placements)}")

    # Save to file
    output_file = Path(__file__).parent.parent / "debug_placement_actual.txt"
    with open(output_file, 'w') as f:
        f.write("ASM Placement Data from HRAM\n")
        f.write("=" * 70 + "\n")
        f.write(f"Idx Row Col\n")
        f.write("-" * 70 + "\n")
        for p in placements:
            f.write(f"{p['index']:3d} {p['row']:3d} {p['col']:3d}\n")

    print(f"Saved to: {output_file}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
