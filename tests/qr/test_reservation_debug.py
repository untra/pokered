"""Test to read IsModuleReserved debug instrumentation."""

import pytest
from pathlib import Path

try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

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
def test_is_module_reserved_debug():
    """Check IsModuleReserved debug instrumentation."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    with GameBoyTestHarness(ROM_PATH) as harness:
        # Run for enough frames to complete matrix generation
        harness.tick(frames=900)

        # Read debug instrumentation at 0xC700-0xC702
        debug_data = harness.read_memory(0xC700, 3)
        first_row = debug_data[0]
        first_col = debug_data[1]
        branch_code = debug_data[2]

        # Load symbols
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

        # Read first 16 actual placements from wQRDebugCoords
        debug_coords_addr = symbols.get('wQRDebugCoords')
        if debug_coords_addr:
            placements = harness.read_memory(debug_coords_addr, 32)
            actual_placements = [(placements[i*2], placements[i*2+1]) for i in range(16)]
        else:
            actual_placements = []

        # Decode branch code
        branch_names = {
            0x00: "Not reserved",
            0xF1: "Finder pattern (top-left)",
            0xF2: "Finder pattern (top-right)",
            0xF3: "Finder pattern (bottom-left)",
            0xA1: "Alignment pattern",
            0xFD: "Format information",
        }
        branch_name = branch_names.get(branch_code, f"Unknown (0x{branch_code:02X})")

        print(f"\n=== IsModuleReserved Debug ===")
        print(f"First call: IsModuleReserved({first_row}, {first_col})")
        print(f"Branch code: 0x{branch_code:02X} = {branch_name}")

        if actual_placements:
            print(f"\n=== First 16 Actual Placements ===")
            for i, (row, col) in enumerate(actual_placements):
                if row == 0 and col == 0 and i > 0:
                    break  # Stop at first zero (uninitialized)
                print(f"  {i:2d}: ({row:2d},{col:2d})")

        # Expected behavior
        print(f"\n=== Analysis ===")
        if first_row == 28 and first_col == 28:
            print("✓ First IsModuleReserved call is for (28,28) as expected")
            if branch_code == 0x00:
                print("✓ (28,28) correctly identified as NOT reserved")
            else:
                print(f"❌ (28,28) INCORRECTLY identified as reserved: {branch_name}")
                pytest.fail(f"IsModuleReserved bug: (28,28) flagged as {branch_name}")
        else:
            print(f"⚠️  First call is ({first_row},{first_col}), not (28,28)")

        if actual_placements and actual_placements[0] != (0, 0):
            first_placement = actual_placements[0]
            if first_placement == (28, 28):
                print(f"✓ First placement at (28,28) - zigzag starting correctly!")
            else:
                print(f"❌ First placement at {first_placement} - should be (28,28)")
                print(f"   This suggests IsModuleReserved is skipping valid positions")
