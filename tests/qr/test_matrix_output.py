"""Test that the QR matrix is being generated correctly."""

import pytest
from pathlib import Path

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


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
def test_qr_matrix_generation():
    """Verify QR matrix is generated and check first few bytes."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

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

        matrix_addr = symbols.get('wQRMatrix')
        if not matrix_addr:
            pytest.fail("wQRMatrix symbol not found")

        # Read first 106 bytes of matrix (full V3 matrix)
        matrix_data = harness.read_memory(matrix_addr, 106)

        # Check that matrix is not all zeros (should have data)
        non_zero_count = sum(1 for b in matrix_data if b != 0)

        print(f"\n=== QR Matrix Status ===")
        print(f"Matrix address: 0x{matrix_addr:04X}")
        print(f"Matrix size: {len(matrix_data)} bytes")
        print(f"Non-zero bytes: {non_zero_count}/106 ({non_zero_count*100//106}%)")

        # Print first 20 bytes in hex
        print(f"\nFirst 20 bytes:")
        for i in range(20):
            print(f"  Byte {i:2d}: 0x{matrix_data[i]:02X} ({matrix_data[i]:08b})")

        # The matrix should have non-zero data (patterns + data)
        # For a valid QR code, we expect at least 40% of bytes to be non-zero
        if non_zero_count < 40:
            pytest.fail(f"Matrix appears empty or corrupted: only {non_zero_count}/106 bytes are non-zero")

        print("\n✅ QR matrix generation appears successful!")
