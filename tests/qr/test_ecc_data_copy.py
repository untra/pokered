#!/usr/bin/env python3
"""
Check if data was copied correctly to wQRMatrix before polynomial division.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def run_emulator_test(result_queue):
    """Run the emulator and read matrix data in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(str(ROM_PATH), headless=True) as harness:
            harness.tick(frames=180)

            # wQRMatrix is at 0xC087, wQRCodewords is at 0xC040
            matrix_addr = 0xC087
            codewords_addr = 0xC040

            # Read first 55 data bytes from both buffers
            matrix_data = list(harness.read_memory(matrix_addr, length=55))
            codewords_data = list(harness.read_memory(codewords_addr, length=55))

            result_queue.put({
                'matrix_data': matrix_data,
                'codewords_data': codewords_data
            })
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_matrix_data():
    """Check wQRMatrix data bytes"""

    # Check prerequisites
    try:
        from pyboy import PyBoy  # noqa: F401
    except ImportError:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    # Run emulator in separate process with timeout
    result_queue = multiprocessing.Queue()
    process = multiprocessing.Process(
        target=run_emulator_test,
        args=(result_queue,)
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

    # Print results
    matrix_data = results['matrix_data']
    codewords_data = results['codewords_data']

    print(f"wQRMatrix data bytes (0-54):")
    for i in range(0, 55, 16):
        chunk = matrix_data[i:min(i+16, 55)]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        print(f"  [{i:2d}-{min(i+15, 54):2d}]: {hex_str}")

    print(f"\nwQRCodewords data bytes (0-54):")
    for i in range(0, 55, 16):
        chunk = codewords_data[i:min(i+16, 55)]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        print(f"  [{i:2d}-{min(i+15, 54):2d}]: {hex_str}")

    if matrix_data == codewords_data:
        print("\n✅ Data was copied correctly to wQRMatrix")
    else:
        print("\n❌ Data copy to wQRMatrix FAILED!")
        differences = sum(1 for i in range(55) if matrix_data[i] != codewords_data[i])
        print(f"   Differences: {differences}/55 bytes")


if __name__ == '__main__':
    test_matrix_data()
