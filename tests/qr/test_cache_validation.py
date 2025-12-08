"""
Validate that the wQRPairCount cache is working correctly.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def load_symbols():
    """Load symbol table"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        return None

    symbols = {}
    with open(sym_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(';'):
                continue
            parts = line.split()
            if len(parts) >= 2:
                addr_bank = parts[0].split(':')
                if len(addr_bank) == 2:
                    addr = int(addr_bank[1], 16)
                    name = parts[1]
                    symbols[name] = addr
    return symbols


def run_emulator_test(result_queue, symbols):
    """Run the emulator test in a separate process (can be killed)"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            # Run to completion
            harness.tick(frames=60 * 10)

            # Key addresses
            module_count_addr = symbols.get('wQRModuleCount')
            pair_count_addr = symbols.get('wQRPairCount')
            byte_index_addr = symbols.get('wQRByteIndex')

            if not all([module_count_addr, pair_count_addr, byte_index_addr]):
                result_queue.put({'error': 'symbols_not_found'})
                return

            # Read values
            results = {
                'module_count': harness.read_memory(module_count_addr, length=1)[0],
                'pair_count': harness.read_memory(pair_count_addr, length=1)[0],
                'byte_index': harness.read_memory(byte_index_addr, length=1)[0],
                'module_count_addr': module_count_addr,
                'pair_count_addr': pair_count_addr,
                'byte_index_addr': byte_index_addr,
            }
            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_cache_values():
    """Check if wQRPairCount cache is set and used correctly"""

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
        # Process hung - kill it
        process.terminate()
        process.join(timeout=5)
        if process.is_alive():
            process.kill()
            process.join(timeout=5)
        pytest.fail(f"Test timed out after {TIMEOUT_SECONDS} seconds (emulator hung)")

    # Get results
    if result_queue.empty():
        pytest.fail("Emulator process died without returning results")

    results = result_queue.get()

    if 'error' in results:
        if results['error'] == 'symbols_not_found':
            pytest.skip("Required symbols not found")
        pytest.fail(f"Emulator error: {results['error']}")

    # Print results
    module_count = results['module_count']
    pair_count = results['pair_count']
    byte_index = results['byte_index']

    print("\n" + "="*70)
    print("CACHE VALIDATION TEST")
    print("="*70)

    print(f"\nMemory Values:")
    print(f"  wQRModuleCount at ${results['module_count_addr']:04X} = {module_count}")
    print(f"  wQRPairCount at ${results['pair_count_addr']:04X} = {pair_count}")
    print(f"  wQRByteIndex at ${results['byte_index_addr']:04X} = {byte_index}")

    print(f"\nCache Validation:")
    if pair_count == 29:
        print(f"  ✓ wQRPairCount cached correctly (29)")
    else:
        print(f"  ❌ wQRPairCount NOT cached correctly (expected 29, got {pair_count})")

    if module_count == 29:
        print(f"  ✓ wQRModuleCount is correct (29)")
    else:
        print(f"  ⚠️  wQRModuleCount corrupted (expected 29, got {module_count})")

    print(f"\nResult:")
    if byte_index == 11:
        print(f"  ❌ STILL FAILING: Only {byte_index + 1} bytes placed")
        if pair_count != 29:
            print(f"     ROOT CAUSE: Cache not working!")
        elif module_count != 29:
            print(f"     MYSTERY: Cache is correct but still failing")
            print(f"     Possible: Code still reading from wQRModuleCount instead of cache")
        else:
            print(f"     MYSTERY: Both values correct, unknown cause")
    else:
        print(f"  ✓ SUCCESS: {byte_index + 1} bytes placed")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
