"""
Direct address read test - bypass symbols and read directly from $C086
to confirm what value is actually stored there vs what the diagnostic captured.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def run_emulator_test(result_queue):
    """Run the emulator and read memory values in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            # Run to completion
            harness.tick(frames=60 * 10)

            results = {}

            # Direct reads from known addresses
            results['c086'] = harness.read_memory(0xC086, length=1)[0]  # wQRTotalCodewords
            results['d0ff'] = harness.read_memory(0xD0FF, length=1)[0]  # Debug capture
            results['c7f7'] = harness.read_memory(0xC7F7, length=1)[0]  # Diagnostic

            # Check wQRDataTempCol
            results['c12e'] = harness.read_memory(0xC12E, length=1)[0]

            # Search for value 28 in nearby memory
            addresses_with_28 = []
            for addr in range(0xC000, 0xC200):
                val = harness.read_memory(addr, length=1)[0]
                if val == 28:
                    addresses_with_28.append(addr)
            results['addresses_with_28'] = addresses_with_28

            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_direct_address_read():
    """Read directly from $C086 (wQRTotalCodewords address) at multiple points"""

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
    print("\n" + "="*60)
    print("DIRECT ADDRESS READ TEST")
    print("="*60)

    c086_value = results['c086']
    d0ff_value = results['d0ff']
    c7f7_value = results['c7f7']

    print(f"\nDirect Memory Reads:")
    print(f"  $C086 (wQRTotalCodewords actual location): {c086_value}")
    print(f"  $D0FF (debug capture at qr_matrix.asm:162): {d0ff_value}")
    print(f"  $C7F7 (diagnostic at qr_matrix_data.asm:277): {c7f7_value}")

    print(f"\nAnalysis:")
    if c086_value == 70 and d0ff_value == 70:
        print(f"  ✓ wQRTotalCodewords correctly set to 70")
        print(f"  ✓ Debug capture shows 70")

        if c7f7_value == 28:
            print(f"  ❌ But diagnostic captured 28 instead of 70!")
            print(f"     This means line 277: `ld a, [wQRTotalCodewords]`")
            print(f"     is NOT reading from $C086!")
            print(f"     Possible causes:")
            print(f"       1. Symbol wQRTotalCodewords resolves to wrong address in qr_matrix_data.asm")
            print(f"       2. Assembler bug")
            print(f"       3. Line 277 is actually reading from a different location")

            # Show addresses that contain 28
            print(f"\nSearching for value 28 ($1C) in nearby memory:")
            for addr in results['addresses_with_28']:
                print(f"      ${addr:04X} = 28")

            # Show wQRDataTempCol
            c12e_value = results['c12e']
            print(f"\n  wQRDataTempCol at $C12E: {c12e_value}")
            if c12e_value == 24:
                print(f"     (This is the ending zigzag column, not the starting column 28)")

    print("="*60)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
