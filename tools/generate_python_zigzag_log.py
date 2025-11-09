#!/usr/bin/env python3
"""
Generate Python reference zigzag placement log.

This creates a log of the first 100 module placements showing the exact
(index, row, col, bit_value) sequence that the Python reference implementation
produces. This will be compared against the ASM implementation's wQRDebugLog.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'tests' / 'qr'))
sys.path.insert(0, str(project_root / 'tools'))

from test_matrix import QRMatrixGenerator
from qr_version_metadata import get_version

# Test codewords (Bulbasaur - from test_fixtures_v3.asm)
CODEWORDS_HEX = (
    '21031AA65F9FCFA099D358BCF9D84EC160E6F8F0028814B8EC11EC11EC11EC11'
    'EC11EC11EC11EC11EC11EC11EC11EC11EC11EC11EC11ECBBEB50D038C878D02B'
    '1651EF00880B'
)

def main():
    # Get V3 metadata
    meta = get_version(3)

    # Parse codewords
    codewords = list(bytes.fromhex(CODEWORDS_HEX))

    print(f"Generating Python reference zigzag log for V3 QR code")
    print(f"Codewords: {len(codewords)} bytes")
    print(f"Module count: {meta.module_count}x{meta.module_count}")
    print()

    # Create generator with instrumented placement
    class InstrumentedGenerator(QRMatrixGenerator):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.placement_log = []

        def _place_data_modules(self, codewords):
            """Override to log placements"""
            bit_index = 0
            byte_index = 0
            current_byte = codewords[0]
            mask = 0x80

            # Start at bottom-right, moving up
            col = self.size - 1
            direction = -1  # -1 = up, +1 = down

            while col >= 0:
                # Skip timing column (column 6)
                if col == 6:
                    col -= 1
                    continue

                # Process column pair (col and col-1)
                for _ in range(self.size):
                    if direction == -1:  # Moving up
                        row = (self.size - 1) - (_ % self.size)
                    else:  # Moving down
                        row = _ % self.size

                    # Try right column (col)
                    if not self._is_reserved(row, col):
                        # Extract bit
                        bit = 1 if (current_byte & mask) else 0

                        # Log placement (first 100 only)
                        if len(self.placement_log) < 100:
                            self.placement_log.append({
                                'index': len(self.placement_log),
                                'row': row,
                                'col': col,
                                'bit': bit
                            })

                        # Place bit in matrix
                        self.matrix[row][col] = bit

                        # Advance to next bit
                        mask >>= 1
                        if mask == 0:
                            byte_index += 1
                            if byte_index < len(codewords):
                                current_byte = codewords[byte_index]
                                mask = 0x80

                    # Try left column (col-1)
                    if col - 1 >= 0 and not self._is_reserved(row, col - 1):
                        # Extract bit
                        bit = 1 if (current_byte & mask) else 0

                        # Log placement (first 100 only)
                        if len(self.placement_log) < 100:
                            self.placement_log.append({
                                'index': len(self.placement_log),
                                'row': row,
                                'col': col - 1,
                                'bit': bit
                            })

                        # Place bit in matrix
                        self.matrix[row][col - 1] = bit

                        # Advance to next bit
                        mask >>= 1
                        if mask == 0:
                            byte_index += 1
                            if byte_index < len(codewords):
                                current_byte = codewords[byte_index]
                                mask = 0x80

                # Flip direction for next column pair
                direction *= -1

                # Move to next column pair
                col -= 2

    # Generate matrix with instrumentation
    gen = InstrumentedGenerator(version_meta=meta)
    matrix = gen.generate(codewords)

    # Save log to file
    output_path = project_root / 'test_output' / 'python_zigzag_log.txt'
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w') as f:
        f.write(f"Python Reference Zigzag Placement Log\n")
        f.write(f"{'='*70}\n")
        f.write(f"Version: 3 (29x29 modules)\n")
        f.write(f"Codewords: {len(codewords)} bytes\n")
        f.write(f"Total placements logged: {len(gen.placement_log)}\n")
        f.write(f"\n")
        f.write(f"Format: index row col bit\n")
        f.write(f"{'='*70}\n\n")

        for entry in gen.placement_log:
            f.write(f"{entry['index']:3d}  {entry['row']:2d}  {entry['col']:2d}  {entry['bit']}\n")

    print(f"✓ Generated reference log with {len(gen.placement_log)} entries")
    print(f"✓ Saved to: {output_path}")
    print()

    # Print first 20 for preview
    print("First 20 placements:")
    print("Index  Row  Col  Bit")
    print("-" * 25)
    for entry in gen.placement_log[:20]:
        print(f"{entry['index']:3d}    {entry['row']:2d}   {entry['col']:2d}    {entry['bit']}")

if __name__ == '__main__':
    main()
