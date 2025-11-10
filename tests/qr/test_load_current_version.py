"""Test LoadCurrentVersion debug instrumentation."""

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
def test_load_current_version_debug():
    """Check LoadCurrentVersion debug values."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    # Read symbol file to get wCurrentQRVersionPtr address
    sym_file = ROM_PATH.with_suffix('.sym')
    if not sym_file.exists():
        pytest.skip(f"Symbol file not found: {sym_file}")

    ptr_addr = None
    with open(sym_file) as f:
        for line in f:
            if 'wCurrentQRVersionPtr' in line:
                # Format: "00:c1e0 wCurrentQRVersionPtr"
                parts = line.strip().split()
                if len(parts) >= 2:
                    addr_str = parts[0].split(':')[1]  # Get "c1e0" from "00:c1e0"
                    ptr_addr = int(addr_str, 16)
                    break

    if ptr_addr is None:
        pytest.fail("Could not find wCurrentQRVersionPtr in symbol file")

    with GameBoyTestHarness(ROM_PATH) as harness:
        # Run for enough frames to ensure LoadCurrentVersion is called
        harness.tick(frames=200)

        # Read debug values written by LoadCurrentVersion
        # $C606-$C607: HL value (what ld hl, QRVersionDescriptor_V3 loaded)
        # $C608-$C609: Read back from wCurrentQRVersionPtr
        debug_data = harness.read_memory(0xC606, 4)

        hl_low = debug_data[0]
        hl_high = debug_data[1]
        readback_low = debug_data[2]
        readback_high = debug_data[3]

        print(f"\nLoadCurrentVersion Debug:")
        print(f"  HL register loaded:      0x{hl_high:02X}{hl_low:02X}")
        print(f"  wCurrentQRVersionPtr:    0x{readback_high:02X}{readback_low:02X}")

        # Also read wCurrentQRVersionPtr directly using address from symbol file
        ptr_data = harness.read_memory(ptr_addr, 2)
        ptr_low = ptr_data[0]
        ptr_high = ptr_data[1]
        print(f"  Direct read from 0x{ptr_addr:04X}: 0x{ptr_high:02X}{ptr_low:02X}")

        # Check if any of the values are zero (not initialized)
        if hl_low == 0 and hl_high == 0:
            pytest.fail("LoadCurrentVersion was not called (debug values are 0x0000)")

        # Check if they match
        if (hl_low != readback_low) or (hl_high != readback_high):
            pytest.fail(f"Mismatch! HL=0x{hl_high:02X}{hl_low:02X} but readback=0x{readback_high:02X}{readback_low:02X}")

        if (hl_low != ptr_low) or (hl_high != ptr_high):
            pytest.fail(f"Corruption! HL=0x{hl_high:02X}{hl_low:02X} but later read=0x{ptr_high:02X}{ptr_low:02X}")

        # Also check the copy that qr_startup_test.asm makes at $C438
        copy_data = harness.read_memory(0xC438, 3)
        copy_low = copy_data[0]
        copy_high = copy_data[1]
        copy_bank = copy_data[2]

        print(f"  Copy at 0xC438 (from qr_startup_test line 37-42): 0x{copy_high:02X}{copy_low:02X} bank={copy_bank}")

        if (copy_low != hl_low) or (copy_high != hl_high):
            pytest.fail(f"Copy mismatch! Direct HL=0x{hl_high:02X}{hl_low:02X} but copy=0x{copy_high:02X}{copy_low:02X}")

        print("\n✅ LoadCurrentVersion works correctly!")
