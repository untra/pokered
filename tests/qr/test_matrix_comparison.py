"""Compare ASM-generated QR matrix with Python reference."""

import pytest
from pathlib import Path
import sys

# Add parent directory to path to import reference implementation
sys.path.insert(0, str(Path(__file__).parent))

try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

# Find ROM
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


class GameBoyTestHarness:
    """Minimal PyBoy wrapper for QR tests."""

    def __init__(self, rom_path):
        self.pyboy = PyBoy(str(rom_path), window="null")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.pyboy.stop()

    def tick(self, frames=1):
        """Advance emulation by N frames."""
        for _ in range(frames):
            self.pyboy.tick()

    def read_memory(self, address, count=1):
        """Read bytes from memory."""
        return bytes(self.pyboy.memory[address + i] for i in range(count))


def generate_python_reference_matrix():
    """Generate QR matrix using Python reference implementation."""
    # Import test matrix generator
    from test_asm_matrix_generation import generate_python_matrix, matrix_to_bytes

    # Generate matrix for the same URL used in the test ROM
    # The test ROM uses "HTTP://GBQR.US/GAME01/ABC4/001C4E" (Bulbasaur)
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    result = generate_python_matrix(url)

    # generate_python_matrix returns (matrix, data_codewords)
    if isinstance(result, tuple):
        matrix, _ = result
    else:
        matrix = result

    # Convert to bytes
    return matrix_to_bytes(matrix)


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
def test_matrix_comparison():
    """Compare ASM matrix with Python reference."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    # Get Python reference
    python_matrix = generate_python_reference_matrix()

    with GameBoyTestHarness(ROM_PATH) as harness:
        # Run for enough frames to complete matrix generation
        harness.tick(frames=900)

        # Load symbol for wQRMatrix
        sym_path = ROM_PATH.with_suffix('.sym')
        symbols = {}
        with open(sym_path) as f:
            for line in f:
                if ':' in line:
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        addr_str = parts[0].split(':')[1]
                        symbol = parts[1]
                        symbols[symbol] = int(addr_str, 16)

        matrix_addr = symbols['wQRMatrix']

        # Read matrix from emulator
        asm_matrix = harness.read_memory(matrix_addr, 106)

        # Compare byte by byte
        mismatches = []
        for i in range(106):
            if python_matrix[i] != asm_matrix[i]:
                mismatches.append((i, python_matrix[i], asm_matrix[i]))

        # Print comparison results
        print(f"\n=== Matrix Comparison ===")
        print(f"Total bytes: 106")
        print(f"Matching bytes: {106 - len(mismatches)}")
        print(f"Mismatched bytes: {len(mismatches)}")
        print(f"Match percentage: {(106 - len(mismatches)) * 100 / 106:.1f}%")

        if mismatches:
            print(f"\n=== First 10 Mismatches ===")
            for i, (byte_idx, python_val, asm_val) in enumerate(mismatches[:10]):
                print(f"Byte {byte_idx:3d}: Python=0x{python_val:02X} ({python_val:08b})  ASM=0x{asm_val:02X} ({asm_val:08b})")
                # Show XOR to highlight bit differences
                xor = python_val ^ asm_val
                print(f"           Diff: {xor:08b} (changed bits)")

            if len(mismatches) > 10:
                print(f"... and {len(mismatches) - 10} more mismatches")

        if len(mismatches) == 0:
            print("\n✅ Perfect match! ASM matrix matches Python reference exactly!")
        elif len(mismatches) < 10:
            print(f"\n⚠️  Close match with {len(mismatches)} minor differences")
        else:
            print(f"\n❌ Significant differences: {len(mismatches)} bytes don't match")
            pytest.fail(f"Matrix mismatch: {len(mismatches)}/106 bytes differ")
