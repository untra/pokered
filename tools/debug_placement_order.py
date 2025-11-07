#!/usr/bin/env python3
"""
Debug Data Placement Order

Generates ground truth for QR data placement order to compare with ASM implementation.
Outputs the first N data bit placements with (bit_index, row, col, bit_value).
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tools.qr_version_metadata import get_version
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon


def generate_placement_order(version_id=3, max_placements=50):
    """Generate expected data placement order for debugging."""

    # Get version metadata
    version = get_version(version_id)

    # Generate test data (same as test ROM)
    url = 'HTTP://GBQR.US/GAME01/AB/001C4EX'
    encoder = AlphanumericEncoder(data_capacity=version.data_codewords)
    data_bytes = encoder.encode(url)

    # Generate ECC
    ecc = QRReedSolomon(version_id=version_id)
    ecc_bytes = ecc.generate_ecc(data_bytes)

    # Combine data + ECC
    all_codewords = data_bytes + ecc_bytes

    print(f"QR Code Version {version_id} Data Placement Order")
    print(f"=" * 70)
    print(f"URL: {url}")
    print(f"Total codewords: {len(all_codewords)} bytes")
    print(f"Module count: {version.module_count}x{version.module_count}")
    print()

    # Convert to bits (MSB first)
    bits = []
    for byte in all_codewords:
        for i in range(7, -1, -1):  # MSB first
            bits.append((byte >> i) & 1)

    print(f"Total data bits: {len(bits)}")
    print()

    # Simulate QR data placement (matching Python reference implementation)
    def is_reserved(row, col):
        """Check if module is reserved (simplified version)."""
        # Finders (7x7 + 1-module separator)
        if row < 9 and col < 9:  # Top-left
            return True
        if row < 9 and col >= version.module_count - 8:  # Top-right
            return True
        if row >= version.module_count - 8 and col < 9:  # Bottom-left
            return True

        # Timing patterns
        if row == 6 or col == 6:
            return True

        # Alignment pattern (V3 has one at (20, 20))
        if version_id == 3:
            if 18 <= row <= 22 and 18 <= col <= 22:
                return True

        # Format info strips
        if row == 8 and (col < 9 or col >= version.module_count - 8):
            return True
        if col == 8 and (row < 9 or row >= version.module_count - 7):
            return True

        return False

    # Place data bits in zigzag pattern
    placements = []
    bit_index = 0
    col = version.module_count - 1  # Start from rightmost column
    direction = -1  # -1 = up, 1 = down

    while col > 0:
        # Skip timing column
        if col == 6:
            col -= 1

        # Process current 2-column strip
        for _ in range(version.module_count):
            # Calculate row based on direction
            if direction == -1:  # Going up
                row = version.module_count - 1 - _
            else:  # Going down
                row = _

            # Try right column, then left column
            for c in [col, col - 1]:
                if not is_reserved(row, c):
                    if bit_index < len(bits):
                        placements.append({
                            'bit_index': bit_index,
                            'byte_index': bit_index // 8,
                            'bit_pos': bit_index % 8,
                            'row': row,
                            'col': c,
                            'bit_value': bits[bit_index]
                        })
                        bit_index += 1

                        if len(placements) >= max_placements:
                            break

            if len(placements) >= max_placements:
                break

        # Move to next column pair
        col -= 2
        direction = -direction  # Flip direction

        if len(placements) >= max_placements:
            break

    # Print placement table
    print(f"First {len(placements)} Data Bit Placements:")
    print(f"=" * 70)
    print(f"{'Bit':>4} {'Byte':>4} {'Pos':>3} {'Row':>3} {'Col':>3} {'Value':>5}")
    print(f"-" * 70)

    for p in placements:
        print(f"{p['bit_index']:4d} {p['byte_index']:4d} {p['bit_pos']:3d} "
              f"{p['row']:3d} {p['col']:3d} {p['bit_value']:5d}")

    print(f"=" * 70)
    print()

    # Also show first few bytes for reference
    print("First 10 codeword bytes (for reference):")
    print(" ".join(f"{b:02X}" for b in all_codewords[:10]))
    print()

    # Save to file for easy comparison
    output_file = project_root / "debug_placement_expected.txt"
    with open(output_file, 'w') as f:
        f.write(f"QR V{version_id} Expected Data Placement Order\n")
        f.write("=" * 70 + "\n")
        f.write(f"Bit  Byte Pos Row Col Value\n")
        f.write("-" * 70 + "\n")
        for p in placements:
            f.write(f"{p['bit_index']:4d} {p['byte_index']:4d} {p['bit_pos']:3d} "
                   f"{p['row']:3d} {p['col']:3d} {p['bit_value']:5d}\n")

    print(f"Saved to: {output_file}")
    print()

    return placements


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description='Generate QR data placement ground truth')
    parser.add_argument('--version', type=int, default=3, help='QR version (default: 3)')
    parser.add_argument('--max', type=int, default=50, help='Max placements to show (default: 50)')
    args = parser.parse_args()

    generate_placement_order(version_id=args.version, max_placements=args.max)
