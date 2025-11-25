"""Test LoadCurrentVersion functionality.

This test verifies that LoadCurrentVersion correctly initializes the
wCurrentQRVersionPtr variable with a valid pointer to the version descriptor.

The test uses symbol file lookups to find the correct memory addresses,
making it resilient to memory layout changes.
"""

import pytest
from pathlib import Path

try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

# Find ROM
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
SYM_PATH = ROM_PATH.with_suffix('.sym')


def load_symbols():
    """Load symbol table from .sym file."""
    if not SYM_PATH.exists():
        return {}

    symbols = {}
    with open(SYM_PATH) as f:
        for line in f:
            if ':' in line:
                parts = line.strip().split()
                if len(parts) >= 2:
                    addr_str = parts[0].split(':')[1]
                    symbol = parts[1]
                    symbols[symbol] = int(addr_str, 16)
    return symbols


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
def test_load_current_version():
    """Verify LoadCurrentVersion initializes wCurrentQRVersionPtr correctly."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    if not SYM_PATH.exists():
        pytest.skip(f"Symbol file not found: {SYM_PATH}")

    symbols = load_symbols()

    # Required symbols
    required_symbols = ['wCurrentQRVersionPtr', 'wCurrentQRVersionBank']
    missing = [s for s in required_symbols if s not in symbols]
    if missing:
        pytest.skip(f"Required symbols not found: {missing}")

    ptr_addr = symbols['wCurrentQRVersionPtr']
    bank_addr = symbols['wCurrentQRVersionBank']

    with GameBoyTestHarness(ROM_PATH) as harness:
        # Run for enough frames to ensure LoadCurrentVersion is called
        harness.tick(frames=200)

        # Read wCurrentQRVersionPtr
        ptr_data = harness.read_memory(ptr_addr, 2)
        ptr_low = ptr_data[0]
        ptr_high = ptr_data[1]
        version_ptr = (ptr_high << 8) | ptr_low

        # Read wCurrentQRVersionBank
        bank_data = harness.read_memory(bank_addr, 1)
        version_bank = bank_data[0]

        print(f"\nLoadCurrentVersion Results:")
        print(f"  wCurrentQRVersionPtr (0x{ptr_addr:04X}): 0x{version_ptr:04X}")
        print(f"  wCurrentQRVersionBank (0x{bank_addr:04X}): {version_bank}")

        # Verify the pointer is set (not zero)
        assert version_ptr != 0, (
            f"wCurrentQRVersionPtr is 0x0000 - LoadCurrentVersion was not called "
            f"or failed to set the pointer"
        )

        # Verify the bank is set (should be non-zero for ROM bank)
        assert version_bank != 0, (
            f"wCurrentQRVersionBank is 0 - bank not properly initialized"
        )

        # Verify the pointer is in a reasonable ROM range (typically 0x4000-0x7FFF for ROMX)
        # or home bank range (0x0000-0x3FFF for ROM0)
        assert version_ptr < 0x8000, (
            f"wCurrentQRVersionPtr 0x{version_ptr:04X} doesn't look like a ROM address"
        )

        print(f"\n✅ LoadCurrentVersion works correctly!")
        print(f"   Version descriptor at ROM{version_bank:02X}:${version_ptr:04X}")
