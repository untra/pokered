"""
Check diagnostic values captured during Phase 6 execution.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def load_symbols():
    """Load symbol table from .sym file"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        return None

    symbols = {}
    with open(sym_path) as f:
        for line in f:
            if ':' in line:
                parts = line.strip().split()
                if len(parts) >= 2:
                    addr_str = parts[0].split(':')[1]
                    symbol = parts[1]
                    symbols[symbol] = int(addr_str, 16)
    return symbols


def run_emulator_test(result_queue, symbols):
    """Run the emulator and read diagnostic values in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            # Run for 10 seconds
            harness.tick(frames=60 * 10)

            results = {}

            # Check wQRByteIndex
            if 'wQRByteIndex' in symbols:
                addr = symbols['wQRByteIndex']
                results['byte_index'] = harness.read_memory(addr, length=1)[0]

            # Check wQRTotalCodewords
            if 'wQRTotalCodewords' in symbols:
                addr = symbols['wQRTotalCodewords']
                results['total_codewords'] = harness.read_memory(addr, length=1)[0]

            # Check wQRCharCount
            if 'wQRCharCount' in symbols:
                addr = symbols['wQRCharCount']
                results['char_count'] = harness.read_memory(addr, length=1)[0]

            # Loop Termination Diagnostics at $C7F0-$C7F7
            results['c7f0'] = harness.read_memory(0xC7F0, length=1)[0]
            results['c7f1'] = harness.read_memory(0xC7F1, length=1)[0]
            results['c7f2'] = harness.read_memory(0xC7F2, length=1)[0]

            # Fetch Failure Diagnostics
            results['c7f5'] = harness.read_memory(0xC7F5, length=1)[0]
            results['c7f6'] = harness.read_memory(0xC7F6, length=1)[0]
            results['c7f7'] = harness.read_memory(0xC7F7, length=1)[0]

            # Other Debug Values
            results['d0ff'] = harness.read_memory(0xD0FF, length=1)[0]
            results['d100'] = harness.read_memory(0xD100, length=1)[0]
            results['d101'] = harness.read_memory(0xD101, length=1)[0]

            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_check_diagnostics():
    """Check all diagnostic values"""

    # Check prerequisites
    try:
        from pyboy import PyBoy
    except ImportError:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    symbols = load_symbols()
    if symbols is None:
        pytest.skip("Symbol file not found")

    # Run emulator in separate process with timeout
    result_queue = multiprocessing.Queue()
    process = multiprocessing.Process(
        target=run_emulator_test,
        args=(result_queue, symbols)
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
    print("\n=== DIAGNOSTIC VALUES ===")

    if 'byte_index' in results:
        print(f"wQRByteIndex = {results['byte_index']}")

    if 'total_codewords' in results:
        print(f"wQRTotalCodewords = {results['total_codewords']}")

    if 'char_count' in results:
        print(f"wQRCharCount = {results['char_count']}")

    print("\n=== Loop Termination Diagnostics ===")
    print(f"$C7F0 (D - iteration): {results['c7f0']}")
    print(f"$C7F1 (E - cached count): {results['c7f1']}")
    print(f"$C7F2 (E at strip start): {results['c7f2']}")

    print("\n=== Fetch Failure Diagnostics ===")
    print(f"$C7F5 (failure marker): {results['c7f5']:02X}")
    print(f"$C7F6 (byte_index+1): {results['c7f6']}")
    print(f"$C7F7 (total_codewords): {results['c7f7']}")

    print("\n=== Other Debug Values ===")
    print(f"$D0FF (total_codewords at init): {results['d0ff']}")
    print(f"$D100 (before PlaceDataModules): {results['d100']}")
    print(f"$D101 (after PlaceDataModules): {results['d101']}")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
