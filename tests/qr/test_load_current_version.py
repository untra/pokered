"""Test LoadCurrentVersion functionality.

This test verifies that LoadCurrentVersion correctly initializes the
wCurrentQRVersionPtr variable with a valid pointer to the version descriptor.

The test uses symbol file lookups to find the correct memory addresses,
making it resilient to memory layout changes.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

# Find ROM
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
SYM_PATH = ROM_PATH.with_suffix('.sym')
TIMEOUT_SECONDS = 10


def load_symbols():
    """Load symbol table from .sym file."""
    if not SYM_PATH.exists():
        return None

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


def run_emulator_test(result_queue, ptr_addr, bank_addr):
    """Run the emulator and read version data in a killable subprocess"""
    try:
        from pyboy import PyBoy

        pyboy = PyBoy(str(ROM_PATH), window="null")
        try:
            # Run for enough frames to ensure LoadCurrentVersion is called
            for _ in range(200):
                pyboy.tick()

            results = {}

            # Read wCurrentQRVersionPtr
            ptr_low = pyboy.memory[ptr_addr]
            ptr_high = pyboy.memory[ptr_addr + 1]
            results['version_ptr'] = (ptr_high << 8) | ptr_low

            # Read wCurrentQRVersionBank
            results['version_bank'] = pyboy.memory[bank_addr]

            result_queue.put(results)
        finally:
            pyboy.stop()
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_load_current_version():
    """Verify LoadCurrentVersion initializes wCurrentQRVersionPtr correctly."""

    # Check prerequisites
    try:
        from pyboy import PyBoy  # noqa: F401
    except ImportError:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    if not SYM_PATH.exists():
        pytest.skip(f"Symbol file not found: {SYM_PATH}")

    symbols = load_symbols()
    if symbols is None:
        pytest.skip("Failed to load symbols")

    # Required symbols
    required_symbols = ['wCurrentQRVersionPtr', 'wCurrentQRVersionBank']
    missing = [s for s in required_symbols if s not in symbols]
    if missing:
        pytest.skip(f"Required symbols not found: {missing}")

    ptr_addr = symbols['wCurrentQRVersionPtr']
    bank_addr = symbols['wCurrentQRVersionBank']

    # Run emulator in separate process with timeout
    result_queue = multiprocessing.Queue()
    process = multiprocessing.Process(
        target=run_emulator_test,
        args=(result_queue, ptr_addr, bank_addr)
    )

    process.start()
    process.join(timeout=TIMEOUT_SECONDS)

    if process.is_alive():
        process.terminate()
        process.join(timeout=5)
        if process.is_alive():
            process.kill()
            process.join(timeout=5)
        pytest.fail(f"Test timed out after {TIMEOUT_SECONDS} seconds (emulator hung)")

    if result_queue.empty():
        pytest.fail("Emulator process died without returning results")

    results = result_queue.get()

    if 'error' in results:
        pytest.fail(f"Emulator error: {results['error']}")

    # Print and verify results
    version_ptr = results['version_ptr']
    version_bank = results['version_bank']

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
